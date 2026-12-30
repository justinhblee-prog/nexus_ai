"""Manual SNS/blog channel registration: contract, permission and safety tests.

Manual registrations are stored as tagged rows in the existing hosted
`youtube_connections` table (no pending migration) so the feature works on the
live hosted schema. These tests cover the provider catalogue, ownership/role
guards, input validation, merge into the existing connections/channels APIs and
non-500 error handling.
"""
from __future__ import annotations

import base64
import importlib
import json
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
from starlette.requests import Request

from social_platforms import (
    MANUAL_CARRIER_PROVIDERS,
    MANUAL_PLATFORM_IDS,
    MANUAL_SCOPE_MARKER,
    decode_manual_connection,
    get_manual_channel_catalog,
    get_social_platform_catalog,
    is_manual_registration_scopes,
)
from supabase_admin import SupabaseAdminRestClient
from supabase_rest import SupabaseRestError

USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
CONNECTION_ID = "44444444-4444-4444-8444-444444444444"


def _stubs():
    return {
        "video_maker": types.ModuleType("video_maker"),
        "yt_uploader": types.ModuleType("yt_uploader"),
        "trend_radar": types.ModuleType("trend_radar"),
    }


def _carrier_row(platform="naver_blog", handle="nexustrend", url="https://blog.naver.com/nexustrend",
                 name="NEXUS 트렌드 노트", connection_id=CONNECTION_ID, created_at="2026-12-18T10:00:00+00:00"):
    return {
        "connection_id": connection_id,
        "workspace_id": WORKSPACE_ID,
        "provider": MANUAL_CARRIER_PROVIDERS[platform],
        "provider_account_id": f"manual:{platform}:{handle.lower()}",
        "display_name": name,
        "status": "disconnected",
        "scopes": [
            MANUAL_SCOPE_MARKER, "nexus_manual_v1",
            f"manual_platform={platform}", f"handle={handle}",
            f"url={url}", "publish_mode=watcher_or_direct",
        ],
        "connected_by": USER_ID,
        "created_at": created_at,
        "updated_at": created_at,
        "disconnected_at": created_at,
    }


class ManualPlatformCatalogTests(unittest.TestCase):
    def test_manual_catalog_keeps_the_five_original_platforms_first_and_adds_presets(self):
        items = get_manual_channel_catalog()
        self.assertEqual(
            [item["id"] for item in items],
            [
                "youtube", "tiktok", "instagram", "naver_blog", "tistory",
                "facebook", "linkedin", "threads", "x", "custom",
            ],
        )
        self.assertEqual(
            [item["label"] for item in items[:5]],
            ["YouTube", "TikTok", "Instagram", "네이버 블로그", "티스토리"],
        )
        self.assertEqual(items[-1]["label"], "기타 (직접 입력)")
        self.assertEqual(items[-1]["kind"], "custom")
        for item in items:
            self.assertFalse(item["auto_publish_supported"])
            self.assertTrue(item["status_label"].startswith("수동 등록"))
            self.assertTrue(item["display_name_label"])
            self.assertTrue(item["handle_label"])
            self.assertTrue(item["url_label"])

    def test_manual_catalog_reports_honest_non_oauth_statuses(self):
        by_id = {item["id"]: item for item in get_manual_channel_catalog()}
        self.assertIn("OAuth", by_id["youtube"]["status_label"])
        self.assertEqual(by_id["tiktok"]["status_label"], "수동 등록 · 직접 발행")
        self.assertEqual(by_id["instagram"]["status_label"], "수동 등록 · 직접 발행")
        self.assertEqual(by_id["naver_blog"]["status_label"], "수동 등록 · 워처/직접 발행")
        self.assertEqual(by_id["tistory"]["status_label"], "수동 등록 · 워처/직접 발행")
        self.assertEqual(by_id["naver_blog"]["publish_mode"], "watcher_or_direct")
        self.assertEqual(by_id["tistory"]["publish_mode"], "watcher_or_direct")
        self.assertEqual(by_id["tiktok"]["publish_mode"], "direct_publish")
        self.assertEqual(by_id["instagram"]["publish_mode"], "direct_publish")

    def test_carrier_providers_stay_inside_the_live_schema_provider_domain(self):
        allowed = {"youtube", "tiktok", "instagram", "facebook", "linkedin"}
        self.assertEqual(set(MANUAL_CARRIER_PROVIDERS), set(MANUAL_PLATFORM_IDS))
        self.assertTrue(set(MANUAL_CARRIER_PROVIDERS.values()).issubset(allowed))
        # Every manual platform still reuses an existing value of the live CHECK constraint.
        self.assertEqual(MANUAL_CARRIER_PROVIDERS["naver_blog"], "facebook")
        self.assertEqual(MANUAL_CARRIER_PROVIDERS["tistory"], "linkedin")
        self.assertEqual(MANUAL_CARRIER_PROVIDERS["facebook"], "facebook")
        self.assertEqual(MANUAL_CARRIER_PROVIDERS["linkedin"], "linkedin")
        self.assertEqual(MANUAL_CARRIER_PROVIDERS["threads"], "facebook")
        self.assertEqual(MANUAL_CARRIER_PROVIDERS["x"], "linkedin")
        self.assertEqual(MANUAL_CARRIER_PROVIDERS["custom"], "linkedin")

    def test_oauth_catalog_membership_is_unchanged(self):
        self.assertEqual(
            {item["id"] for item in get_social_platform_catalog({})},
            {"youtube", "tiktok", "instagram", "facebook", "linkedin"},
        )

    def test_decode_manual_connection_round_trip_and_rejects_oauth_rows(self):
        decoded = decode_manual_connection(_carrier_row())
        self.assertEqual(decoded["provider"], "naver_blog")
        self.assertEqual(decoded["platform"], "naver_blog")
        self.assertEqual(decoded["connection_mode"], "manual")
        self.assertEqual(decoded["handle"], "nexustrend")
        self.assertEqual(decoded["profile_url"], "https://blog.naver.com/nexustrend")
        self.assertEqual(decoded["status"], "manual_registered")
        self.assertEqual(decoded["publish_status_label"], "수동 등록 · 워처/직접 발행")
        self.assertFalse(decoded["auto_publish_supported"])
        self.assertFalse(decoded["selectable_for_jobs"])
        self.assertTrue(decoded["manual_registered"])
        oauth_row = {
            "connection_id": CONNECTION_ID, "provider": "youtube", "display_name": "OAuth channel",
            "provider_account_id": "UC123", "status": "connected", "scopes": ["openid", "youtube.upload"],
        }
        self.assertIsNone(decode_manual_connection(oauth_row))
        self.assertFalse(is_manual_registration_scopes(oauth_row["scopes"]))
        self.assertFalse(is_manual_registration_scopes(None))


class HostedManualSocialChannelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env_patch = patch.dict(os.environ, {
            "NEXUS_API_PASSWORD": "unit-test-password-12",
            "NEXUS_SESSION_SECRET": "s" * 48,
            "NEXUS_HOSTED_AUTH_ENABLED": "true",
            "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
            "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key",
        })
        cls.env_patch.start()
        cls.module_patch = patch.dict(sys.modules, _stubs())
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def request(self, path):
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "GET", "scheme": "https", "path": path, "raw_path": path.encode(),
            "query_string": b"", "headers": [], "server": ("testserver", 443),
            "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def model(self, **overrides):
        values = dict(
            platform="naver_blog", display_name="  NEXUS  트렌드 노트 ",
            handle="@nexustrend", profile_url="https://blog.naver.com/nexustrend",
        )
        values.update(overrides)
        return self.api.ManualSocialChannelReq(**values)

    def test_owner_and_admin_can_register_manual_blog_and_channel(self):
        for role, platform, carrier in (
            ("owner", "naver_blog", "facebook"),
            ("admin", "tistory", "linkedin"),
            ("owner", "instagram", "instagram"),
            ("admin", "youtube", "youtube"),
            ("owner", "tiktok", "tiktok"),
        ):
            with self.subTest(role=role, platform=platform):
                client = Mock()
                client.select.side_effect = [[{"role": role}], []]
                def insert(table, payload, _platform=platform, _carrier=carrier):
                    return [_carrier_row(
                        platform=_platform, handle=payload["provider_account_id"].split(":", 2)[2],
                        url=payload["scopes"][4].split("=", 1)[1], name=payload["display_name"],
                    ) | {"provider": _carrier, "provider_account_id": payload["provider_account_id"]}]
                client.insert.side_effect = insert
                inserted_rows = []
                def update(table, filters, payload):
                    inserted_rows[0].update({"status": payload["status"], "disconnected_at": payload["disconnected_at"]})
                    return [dict(inserted_rows[0])]
                def record_insert(table, payload):
                    rows = insert(table, payload)
                    inserted_rows.extend(rows)
                    return rows
                client.insert.side_effect = record_insert
                client.update.side_effect = update
                req = self.api.ManualSocialChannelReq(
                    platform=platform, display_name="NEXUS 테스트", handle="@nexus_test",
                    profile_url=f"https://example.test/{platform}/nexus_test",
                )
                with patch.object(self.api, "_hosted_rest_client", return_value=client):
                    result = self.api.hosted_manual_social_channel_create(
                        WORKSPACE_ID, req, self.request(f"/api/hosted/workspaces/{WORKSPACE_ID}/social/manual-channels"),
                    )
                self.assertEqual(result["connection_mode"], "manual")
                item = result["item"]
                self.assertEqual(item["connection_mode"], "manual")
                self.assertEqual(item["provider"], platform)
                self.assertEqual(item["platform"], platform)
                self.assertEqual(item["handle"], "nexus_test")
                self.assertEqual(item["profile_url"], f"https://example.test/{platform}/nexus_test")
                self.assertEqual(item["status"], "manual_registered")
                self.assertFalse(item["auto_publish_supported"])
                self.assertEqual(client.insert.call_args.args[0], "youtube_connections")
                payload = client.insert.call_args.args[1]
                self.assertEqual(payload["provider"], carrier)
                self.assertEqual(payload["provider_account_id"], f"manual:{platform}:nexus_test")
                self.assertEqual(payload["connected_by"], USER_ID)
                self.assertEqual(payload["display_name"], "NEXUS 테스트")
                self.assertIn(MANUAL_SCOPE_MARKER, payload["scopes"])
                self.assertIn(f"manual_platform={platform}", payload["scopes"])
                self.assertIn("handle=nexus_test", payload["scopes"])
                self.assertIn(f"url=https://example.test/{platform}/nexus_test", payload["scopes"])
                # The carrier row is stored as disconnected so OAuth worker paths ignore it.
                update_payload = client.update.call_args.args[2]
                self.assertEqual(update_payload["status"], "disconnected")
                self.assertEqual(client.update.call_args.args[0], "youtube_connections")

    def test_naver_blog_and_tistory_keep_watcher_direct_honest_status(self):
        for platform in ("naver_blog", "tistory"):
            client = Mock()
            client.select.side_effect = [[{"role": "owner"}], []]
            client.insert.return_value = [_carrier_row(platform=platform, handle="nexus")]
            client.update.return_value = [_carrier_row(platform=platform, handle="nexus")]
            req = self.api.ManualSocialChannelReq(
                platform=platform, display_name="NEXUS 블로그", handle="nexus",
                profile_url="https://blog.example.test/nexus",
            )
            with patch.object(self.api, "_hosted_rest_client", return_value=client):
                result = self.api.hosted_manual_social_channel_create(WORKSPACE_ID, req, self.request("/x"))
            self.assertEqual(result["item"]["status_label"], "수동 등록 · 워처/직접 발행")
            self.assertEqual(result["item"]["publish_mode"], "watcher_or_direct")
            self.assertEqual(result["item"]["publish_status_label"], "수동 등록 · 워처/직접 발행")

    def test_editor_and_viewer_cannot_register_or_delete(self):
        for role in ("editor", "viewer"):
            with self.subTest(role=role):
                client = Mock()
                client.select.return_value = [{"role": role}]
                with patch.object(self.api, "_hosted_rest_client", return_value=client):
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_manual_social_channel_create(WORKSPACE_ID, self.model(), self.request("/x"))
                self.assertEqual(raised.exception.status_code, 403)
                client.insert.assert_not_called()
                client.update.assert_not_called()
                with patch.object(self.api, "_hosted_rest_client", return_value=client):
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_manual_social_channel_delete(
                            WORKSPACE_ID, __import__("uuid").UUID(CONNECTION_ID), self.request("/x"),
                        )
                self.assertEqual(raised.exception.status_code, 403)
                client.delete.assert_not_called()

    def test_non_member_gets_404_before_write(self):
        client = Mock()
        client.select.return_value = []
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channel_create(WORKSPACE_ID, self.model(), self.request("/x"))
            self.assertEqual(raised.exception.status_code, 404)
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channel_delete(
                    WORKSPACE_ID, __import__("uuid").UUID(CONNECTION_ID), self.request("/x"),
                )
            self.assertEqual(raised.exception.status_code, 404)
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channels(WORKSPACE_ID, self.request("/x"))
            self.assertEqual(raised.exception.status_code, 404)
        client.insert.assert_not_called()
        client.update.assert_not_called()
        client.delete.assert_not_called()
        self.assertTrue(all(call.args[0] == "workspace_members" for call in client.select.call_args_list))

    def test_input_validation_rejects_unknown_platform_bad_handle_and_unsafe_urls(self):
        bad_models = [
            dict(platform="myspace"),
            dict(platform="threads\n"),
            dict(platform="custom"),
            dict(platform="custom", platform_label="   "),
            dict(platform="naver_blog", platform_label="브런치"),
            dict(platform="naver_blog\n"),
            dict(platform=""),
            dict(handle=""),
            dict(handle="@"),
            dict(handle="bad handle"),
            dict(handle="한글핸들"),
            dict(handle="a" * 81),
            dict(display_name="   "),
            dict(profile_url="javascript:alert(1)"),
            dict(profile_url="data:text/html,<script>alert(1)</script>"),
            dict(profile_url="ftp://blog.naver.com/nexusc"),
            dict(profile_url="https://user:pass@blog.naver.com/nexus"),
            dict(profile_url="https://blog.naver.com/nexus trend"),
            dict(profile_url="https://blog.naver.com/nexus\n"),
            dict(profile_url="http://"),
            dict(profile_url="https://blog.naver.com:99999/nexus"),
            dict(profile_url="https://blog.naver.com/" + "a" * 2100),
        ]
        for kwargs in bad_models:
            with self.subTest(kwargs={k: str(v)[:40] for k, v in kwargs.items()}):
                client = Mock()
                client.select.return_value = [{"role": "owner"}]
                try:
                    req = self.api.ManualSocialChannelReq(**(self.model().dict() | kwargs))
                except Exception:  # Pydantic ValidationError is mapped to HTTP 422 by FastAPI
                    continue
                with patch.object(self.api, "_hosted_rest_client", return_value=client):
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_manual_social_channel_create(WORKSPACE_ID, req, self.request("/x"))
                self.assertEqual(raised.exception.status_code, 422)
                client.insert.assert_not_called()

    def test_model_forbids_unexpected_fields(self):
        with self.assertRaises(Exception):
            self.api.ManualSocialChannelReq(
                platform="youtube", display_name="x", handle="x",
                profile_url="https://youtube.com/@x", connection_mode="oauth",
            )

    def test_duplicate_registration_returns_409_before_insert(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [{"connection_id": CONNECTION_ID, "scopes": [MANUAL_SCOPE_MARKER, "manual_platform=naver_blog"]}],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channel_create(WORKSPACE_ID, self.model(), self.request("/x"))
        self.assertEqual(raised.exception.status_code, 409)
        client.insert.assert_not_called()
        duplicate_query = client.select.call_args_list[1].args[1]
        self.assertEqual(duplicate_query["provider"], "eq.facebook")
        self.assertEqual(duplicate_query["provider_account_id"], "eq.manual:naver_blog:nexustrend")

    def test_delete_only_removes_tagged_manual_rows(self):
        owner = Mock()
        owner.select.side_effect = [[{"role": "owner"}], [_carrier_row()]]
        with patch.object(self.api, "_hosted_rest_client", return_value=owner):
            result = self.api.hosted_manual_social_channel_delete(
                WORKSPACE_ID, __import__("uuid").UUID(CONNECTION_ID), self.request("/x"),
            )
        self.assertEqual(result, {
            "deleted": True, "channel_id": CONNECTION_ID,
            "connection_id": CONNECTION_ID, "connection_mode": "manual",
        })
        owner.delete.assert_called_once_with("youtube_connections", {
            "workspace_id": f"eq.{WORKSPACE_ID}", "connection_id": f"eq.{CONNECTION_ID}",
        })

        oauth = Mock()
        oauth.select.side_effect = [[{"role": "owner"}], [{
            "connection_id": CONNECTION_ID, "provider": "youtube",
            "scopes": ["openid", "https://www.googleapis.com/auth/youtube.upload"],
        }]]
        with patch.object(self.api, "_hosted_rest_client", return_value=oauth):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channel_delete(
                    WORKSPACE_ID, __import__("uuid").UUID(CONNECTION_ID), self.request("/x"),
                )
        self.assertEqual(raised.exception.status_code, 404)
        oauth.delete.assert_not_called()

        missing = Mock()
        missing.select.side_effect = [[{"role": "admin"}], []]
        with patch.object(self.api, "_hosted_rest_client", return_value=missing):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channel_delete(
                    WORKSPACE_ID, __import__("uuid").UUID(CONNECTION_ID), self.request("/x"),
                )
        self.assertEqual(raised.exception.status_code, 404)
        missing.delete.assert_not_called()

    def test_social_connections_merges_manual_entries_with_mode_flag(self):
        oauth_row = {
            "connection_id": "33333333-3333-4333-8333-333333333333", "provider": "youtube",
            "provider_account_id": "UC123", "display_name": "OAuth YouTube", "status": "connected",
            "scopes": ["openid"], "created_at": "2026-12-18T09:00:00+00:00",
            "updated_at": "2026-12-18T09:00:00+00:00", "disconnected_at": None,
        }
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [oauth_row, _carrier_row()]]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_social_connections(WORKSPACE_ID, self.request("/x"))
        self.assertEqual(result["manual_count"], 1)
        oauth_item, manual_item = result["items"]
        self.assertEqual(oauth_item["connection_mode"], "oauth")
        self.assertFalse(oauth_item["manual_registered"])
        self.assertEqual(oauth_item["provider"], "youtube")
        self.assertEqual(oauth_item["status"], "connected")
        self.assertEqual(manual_item["connection_mode"], "manual")
        self.assertTrue(manual_item["manual_registered"])
        self.assertEqual(manual_item["provider"], "naver_blog")
        self.assertEqual(manual_item["display_name"], "NEXUS 트렌드 노트")
        self.assertEqual(manual_item["status_label"], "수동 등록 · 워처/직접 발행")
        self.assertEqual(manual_item["profile_url"], "https://blog.naver.com/nexustrend")
        self.assertEqual(manual_item["provider_account_id"], "nexustrend")
        self.assertNotIn(MANUAL_SCOPE_MARKER, manual_item)

    def test_channels_list_includes_manual_entries_marked_not_selectable_for_jobs(self):
        channel_row = {
            "channel_id": "55555555-5555-4555-8555-555555555555", "platform": "youtube",
            "provider_channel_id": "UC123", "display_name": "OAuth Channel",
            "persona": "전문가 톤", "is_active": True,
            "created_at": "2026-12-18T09:00:00+00:00", "updated_at": "2026-12-18T09:00:00+00:00",
        }
        client = Mock()
        client.select.side_effect = [[{"role": "viewer"}], [channel_row], [_carrier_row()]]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_channels(WORKSPACE_ID, self.request("/x"))
        self.assertEqual(result["manual_count"], 1)
        oauth_channel, manual_channel = result["items"]
        self.assertEqual(oauth_channel["channel_id"], channel_row["channel_id"])
        self.assertEqual(oauth_channel["connection_mode"], "oauth")
        self.assertTrue(oauth_channel["selectable_for_jobs"])
        self.assertEqual(manual_channel["channel_id"], CONNECTION_ID)
        self.assertEqual(manual_channel["platform"], "naver_blog")
        self.assertEqual(manual_channel["display_name"], "NEXUS 트렌드 노트")
        self.assertEqual(manual_channel["persona"], "수동 등록")
        self.assertEqual(manual_channel["connection_mode"], "manual")
        self.assertTrue(manual_channel["is_active"])
        self.assertFalse(manual_channel["selectable_for_jobs"])
        self.assertEqual(manual_channel["provider_channel_id"], "nexustrend")

    def test_manual_list_and_platform_counts_are_separated_from_oauth(self):
        oauth_row = {"provider": "youtube", "status": "connected", "scopes": ["openid"]}
        manual_row = _carrier_row()
        platforms_client = Mock()
        platforms_client.select.side_effect = [
            [{"role": "owner"}],
            [oauth_row, manual_row, _carrier_row(platform="tistory", handle="nexuslife", connection_id="77777777-7777-4777-8777-777777777777")],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=platforms_client):
            platforms = self.api.hosted_social_platforms(WORKSPACE_ID, self.request("/x"))
        by_id = {item["id"]: item for item in platforms["items"]}
        self.assertEqual(by_id["youtube"]["connected_account_count"], 1)
        self.assertEqual(by_id["youtube"]["manual_account_count"], 0)
        self.assertIsNone(by_id.get("naver_blog"))  # manual-only blog platforms stay in manual_platforms
        manual_by_id = {item["id"]: item for item in platforms["manual_platforms"]}
        self.assertEqual(
            set(manual_by_id),
            {"youtube", "tiktok", "instagram", "naver_blog", "tistory",
             "facebook", "linkedin", "threads", "x", "custom"},
        )
        self.assertEqual(manual_by_id["naver_blog"]["registered_count"], 1)
        self.assertEqual(manual_by_id["tistory"]["registered_count"], 1)
        self.assertEqual(manual_by_id["youtube"]["connected_account_count"], 1)
        self.assertTrue(manual_by_id["naver_blog"]["registration_supported"])
        self.assertNotIn("carrier_provider", manual_by_id["naver_blog"])

        list_client = Mock()
        list_client.select.side_effect = [[{"role": "editor"}], [_carrier_row(), {
            "connection_id": "33333333-3333-4333-8333-333333333333",
            "provider": "youtube", "display_name": "OAuth", "status": "connected", "scopes": ["openid"],
        }]]
        with patch.object(self.api, "_hosted_rest_client", return_value=list_client):
            listed = self.api.hosted_manual_social_channels(WORKSPACE_ID, self.request("/x"))
        self.assertEqual(listed["count"], 1)
        self.assertEqual(listed["connection_mode"], "manual")
        self.assertEqual(listed["items"][0]["platform"], "naver_blog")

        youtube_client = Mock()
        youtube_client.select.side_effect = [[{"role": "owner"}], [
            {"connection_id": "33333333-3333-4333-8333-333333333333", "provider": "youtube",
             "display_name": "OAuth", "status": "connected", "scopes": ["openid"]},
            _carrier_row(platform="youtube", handle="nexusyt", name="Manual YouTube"),
        ]]
        with patch.object(self.api, "_hosted_rest_client", return_value=youtube_client):
            result = self.api.hosted_youtube_connections(WORKSPACE_ID, self.request("/x"))
        self.assertEqual([item["display_name"] for item in result["items"]], ["OAuth"])
        self.assertEqual(result["items"][0]["connection_mode"], "oauth")

    def test_storage_and_schema_failures_never_surface_as_500(self):
        owner_client = Mock()
        owner_client.select.side_effect = [[{"role": "owner"}], []]
        owner_client.insert.side_effect = SupabaseRestError(404, "Requested workspace data was not found", table="youtube_connections", operation="POST")
        with patch.object(self.api, "_hosted_rest_client", return_value=owner_client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channel_create(WORKSPACE_ID, self.model(), self.request("/x"))
        self.assertEqual(raised.exception.status_code, 503)

        check_client = Mock()
        check_client.select.side_effect = [[{"role": "owner"}], []]
        check_client.insert.side_effect = SupabaseRestError(400, "Supabase rejected the workspace data request", provider_code="23514", table="youtube_connections", operation="POST")
        with patch.object(self.api, "_hosted_rest_client", return_value=check_client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channel_create(WORKSPACE_ID, self.model(), self.request("/x"))
        self.assertEqual(raised.exception.status_code, 422)

        unique_client = Mock()
        unique_client.select.side_effect = [[{"role": "owner"}], []]
        unique_client.insert.side_effect = SupabaseRestError(409, "Workspace data conflicts with an existing record", provider_code="23505", table="youtube_connections", operation="POST")
        with patch.object(self.api, "_hosted_rest_client", return_value=unique_client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channel_create(WORKSPACE_ID, self.model(), self.request("/x"))
        self.assertEqual(raised.exception.status_code, 409)

        rollback_client = Mock()
        rollback_client.select.side_effect = [[{"role": "owner"}], []]
        rollback_client.insert.return_value = [_carrier_row()]
        rollback_client.update.side_effect = SupabaseRestError(502, "Supabase data service is temporarily unavailable", table="youtube_connections", operation="PATCH")
        with patch.object(self.api, "_hosted_rest_client", return_value=rollback_client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channel_create(WORKSPACE_ID, self.model(), self.request("/x"))
        self.assertEqual(raised.exception.status_code, 502)
        rollback_client.delete.assert_called_once()

        unconfirmed_client = Mock()
        unconfirmed_client.select.side_effect = [[{"role": "owner"}], []]
        unconfirmed_client.insert.return_value = [_carrier_row()]
        unconfirmed_client.update.return_value = []
        with patch.object(self.api, "_hosted_rest_client", return_value=unconfirmed_client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channel_create(WORKSPACE_ID, self.model(), self.request("/x"))
        self.assertEqual(raised.exception.status_code, 502)
        unconfirmed_client.delete.assert_called_once()

        delete_client = Mock()
        delete_client.select.side_effect = [[{"role": "owner"}], [_carrier_row()]]
        delete_client.delete.side_effect = SupabaseRestError(502, "Supabase data service is temporarily unavailable", table="youtube_connections", operation="DELETE")
        with patch.object(self.api, "_hosted_rest_client", return_value=delete_client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channel_delete(
                    WORKSPACE_ID, __import__("uuid").UUID(CONNECTION_ID), self.request("/x"),
                )
        self.assertEqual(raised.exception.status_code, 502)

        list_client = Mock()
        list_client.select.side_effect = [
            [{"role": "owner"}],
            SupabaseRestError(502, "Supabase data service is temporarily unavailable", table="shorts_channels", operation="GET"),
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=list_client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_channels(WORKSPACE_ID, self.request("/x"))
        self.assertEqual(raised.exception.status_code, 502)

    def test_admin_connection_inventory_excludes_manual_carrier_rows(self):
        payload = base64.urlsafe_b64encode(json.dumps({"role": "service_role"}).encode()).decode().rstrip("=")
        env = {
            "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
            "NEXUS_SUPABASE_SERVICE_ROLE_KEY": "header." + payload + ".signature",
        }
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [
            {"connection_id": CONNECTION_ID, "workspace_id": WORKSPACE_ID, "provider": "youtube",
             "provider_account_id": "UC123", "status": "connected", "scopes": ["openid"]},
            _carrier_row(),
        ]
        http.return_value = response
        client = SupabaseAdminRestClient(env, http_request=http)
        rows = client.list_social_connections_for_workspaces([WORKSPACE_ID])
        self.assertEqual([row["connection_id"] for row in rows], [CONNECTION_ID])
        self.assertNotIn(MANUAL_SCOPE_MARKER, rows[0]["scopes"])

    # ------------------------------------------------------------------
    # Extensible manual registration (2026-12-30): Facebook / LinkedIn /
    # Threads / X presets and 기타(custom) with an operator-typed label.
    # ------------------------------------------------------------------

    def _patch_request(self, **overrides):
        values = dict(
            platform="threads", display_name="NEXUS 스레드", handle="nexus.official",
            profile_url="https://www.threads.net/@nexus.official",
        )
        values.update(overrides)
        return self.api.ManualSocialChannelReq(**values)

    def test_legacy_five_rows_still_decode_and_keep_their_honest_labels(self):
        for platform, status_label in (
            ("youtube", "수동 등록 · 자동 업로드는 OAuth 연결 필요"),
            ("tiktok", "수동 등록 · 직접 발행"),
            ("instagram", "수동 등록 · 직접 발행"),
            ("naver_blog", "수동 등록 · 워처/직접 발행"),
            ("tistory", "수동 등록 · 워처/직접 발행"),
        ):
            with self.subTest(platform=platform):
                row = _carrier_row(platform=platform, handle="legacy")
                # A row written before this change carries exactly the six legacy scopes.
                self.assertEqual(len(row["scopes"]), 6)
                self.assertFalse(any(scope.startswith("manual_platform_label=") for scope in row["scopes"]))
                decoded = decode_manual_connection(row)
                self.assertEqual(decoded["platform"], platform)
                self.assertEqual(decoded["platform_label"], dict(
                    (item["id"], item["label"]) for item in get_manual_channel_catalog()
                )[platform])
                self.assertFalse(decoded["custom_platform"])
                self.assertEqual(decoded["status_label"], status_label)
                self.assertEqual(decoded["handle"], "legacy")

    def test_preset_platform_registration_borrows_only_allowed_carrier_providers(self):
        for platform, carrier in (
            ("facebook", "facebook"),
            ("linkedin", "linkedin"),
            ("threads", "facebook"),
            ("x", "linkedin"),
        ):
            with self.subTest(platform=platform):
                client = Mock()
                client.select.side_effect = [[{"role": "owner"}], []]
                holder = {}

                def insert(table, payload, _platform=platform):
                    row = _carrier_row(platform=_platform, handle="nexus", url=f"https://example.test/{_platform}")
                    row.update({
                        "provider": payload["provider"],
                        "provider_account_id": payload["provider_account_id"],
                        "display_name": payload["display_name"],
                        "scopes": payload["scopes"],
                    })
                    holder["row"] = row
                    return [row]

                def update(table, filters, payload):
                    holder["row"] = {**holder["row"], **payload}
                    return [dict(holder["row"])]

                client.insert.side_effect = insert
                client.update.side_effect = update
                req = self.api.ManualSocialChannelReq(
                    platform=platform, display_name=f"NEXUS {platform}", handle="nexus",
                    profile_url=f"https://example.test/{platform}",
                )
                with patch.object(self.api, "_hosted_rest_client", return_value=client):
                    result = self.api.hosted_manual_social_channel_create(WORKSPACE_ID, req, self.request("/x"))
                payload = client.insert.call_args.args[1]
                self.assertEqual(payload["provider"], carrier)
                self.assertEqual(payload["provider_account_id"], f"manual:{platform}:nexus")
                self.assertIn(f"manual_platform={platform}", payload["scopes"])
                self.assertFalse(any(scope.startswith("manual_platform_label=") for scope in payload["scopes"]))
                item = result["item"]
                self.assertEqual(item["platform"], platform)
                self.assertFalse(item["custom_platform"])
                self.assertEqual(item["handle"], "nexus")

    def test_custom_platform_registration_stores_label_and_slug_without_migration(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], []]
        holder = {}

        def insert(table, payload):
            row = _carrier_row(platform="custom", handle="nexusbrunch", url="https://brunch.co.kr/@nexusbrunch")
            row.update({
                "provider": payload["provider"],
                "provider_account_id": payload["provider_account_id"],
                "display_name": payload["display_name"],
                "scopes": payload["scopes"],
            })
            holder["row"] = row
            return [row]

        def update(table, filters, payload):
            holder["row"] = {**holder["row"], **payload}
            return [dict(holder["row"])]

        client.insert.side_effect = insert
        client.update.side_effect = update
        req = self.api.ManualSocialChannelReq(
            platform="custom", platform_label="  브런치  ", display_name="NEXUS 브런치",
            handle="@nexusbrunch", profile_url="https://brunch.co.kr/@nexusbrunch",
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_manual_social_channel_create(WORKSPACE_ID, req, self.request("/x"))
        payload = client.insert.call_args.args[1]
        self.assertEqual(payload["provider"], "linkedin")
        scopes = payload["scopes"]
        self.assertIn("manual_platform=custom", scopes)
        self.assertIn("manual_platform_label=브런치", scopes)
        slug = next(scope[len("manual_platform_slug="):] for scope in scopes if scope.startswith("manual_platform_slug="))
        self.assertTrue(slug.startswith("custom-"))
        self.assertEqual(payload["provider_account_id"], f"manual:custom:{slug}:nexusbrunch")
        self.assertLessEqual(len(payload["provider_account_id"]), 120)
        item = result["item"]
        self.assertEqual(item["platform"], "custom")
        self.assertEqual(item["platform_label"], "브런치")
        self.assertTrue(item["custom_platform"])
        self.assertEqual(item["platform_slug"], slug)
        self.assertEqual(item["display_name"], "NEXUS 브런치")
        self.assertEqual(item["handle"], "nexusbrunch")
        self.assertEqual(item["profile_url"], "https://brunch.co.kr/@nexusbrunch")
        self.assertEqual(item["status"], "manual_registered")
        # Stored as a disconnected carrier row so OAuth workers never treat it as a grant.
        self.assertEqual(client.update.call_args.args[2]["status"], "disconnected")

    def test_custom_platform_ascii_label_gets_a_readable_slug(self):
        normalized = self.api._normalize_manual_channel_request(
            self.api.ManualSocialChannelReq(
                platform="custom", platform_label="Blogspot KR", display_name="블로그스팟",
                handle="nexusblog", profile_url="https://nexusblog.blogspot.com/",
            )
        )
        self.assertEqual(normalized["platform_slug"], "blogspot-kr")
        self.assertEqual(normalized["platform_label"], "Blogspot KR")
        self.assertEqual(normalized["publish_mode"], "manual_only")

    def test_admin_can_edit_manual_channel_and_legacy_rows_are_editable(self):
        legacy = _carrier_row()
        client = Mock()
        client.select.side_effect = [[{"role": "admin"}], [dict(legacy)]]
        client.update.side_effect = lambda table, filters, payload: [{**legacy, **payload}]
        req = self.api.ManualSocialChannelReq(
            platform="naver_blog", display_name="NEXUS 트렌드 노트 v2", handle="nexustrend",
            profile_url="https://blog.naver.com/nexustrend2",
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_manual_social_channel_update(
                WORKSPACE_ID, __import__("uuid").UUID(CONNECTION_ID), req, self.request("/x"),
            )
        self.assertTrue(result["updated"])
        self.assertEqual(result["item"]["display_name"], "NEXUS 트렌드 노트 v2")
        self.assertEqual(result["item"]["profile_url"], "https://blog.naver.com/nexustrend2")
        update_payload = client.update.call_args.args[2]
        self.assertEqual(update_payload["provider"], "facebook")
        self.assertEqual(update_payload["provider_account_id"], "manual:naver_blog:nexustrend")
        self.assertEqual(update_payload["status"], "disconnected")
        self.assertEqual(update_payload["disconnected_at"], legacy["disconnected_at"])
        self.assertIn("handle=nexustrend", update_payload["scopes"])

    def test_edit_switches_platform_and_handle_but_blocks_duplicates(self):
        legacy = _carrier_row()
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [dict(legacy)], []]
        client.update.side_effect = lambda table, filters, payload: [{**legacy, **payload}]
        req = self.api.ManualSocialChannelReq(
            platform="custom", platform_label="브런치", display_name="NEXUS 브런치",
            handle="nexusbrunch", profile_url="https://brunch.co.kr/@nexusbrunch",
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_manual_social_channel_update(
                WORKSPACE_ID, __import__("uuid").UUID(CONNECTION_ID), req, self.request("/x"),
            )
        self.assertEqual(result["item"]["platform"], "custom")
        self.assertEqual(result["item"]["platform_label"], "브런치")
        tried = client.select.call_args_list[2].args[1]
        self.assertEqual(tried["provider"], "eq.linkedin")
        self.assertTrue(tried["provider_account_id"].startswith("eq.manual:custom:custom-"))

        duplicate_client = Mock()
        duplicate_client.select.side_effect = [
            [{"role": "owner"}], [dict(legacy)], [{"connection_id": "99999999-9999-4999-8999-999999999999"}],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=duplicate_client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channel_update(
                    WORKSPACE_ID, __import__("uuid").UUID(CONNECTION_ID), req, self.request("/x"),
                )
        self.assertEqual(raised.exception.status_code, 409)
        duplicate_client.update.assert_not_called()

    def test_edit_rejects_oauth_rows_missing_rows_and_read_only_roles(self):
        oauth = Mock()
        oauth.select.side_effect = [[{"role": "owner"}], [{
            "connection_id": CONNECTION_ID, "provider": "youtube",
            "scopes": ["openid", "https://www.googleapis.com/auth/youtube.upload"],
        }]]
        with patch.object(self.api, "_hosted_rest_client", return_value=oauth):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channel_update(
                    WORKSPACE_ID, __import__("uuid").UUID(CONNECTION_ID), self._patch_request(), self.request("/x"),
                )
        self.assertEqual(raised.exception.status_code, 404)
        oauth.update.assert_not_called()

        missing = Mock()
        missing.select.side_effect = [[{"role": "owner"}], []]
        with patch.object(self.api, "_hosted_rest_client", return_value=missing):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channel_update(
                    WORKSPACE_ID, __import__("uuid").UUID(CONNECTION_ID), self._patch_request(), self.request("/x"),
                )
        self.assertEqual(raised.exception.status_code, 404)
        missing.update.assert_not_called()

        for role in ("editor", "viewer"):
            with self.subTest(role=role):
                client = Mock()
                client.select.return_value = [{"role": role}]
                with patch.object(self.api, "_hosted_rest_client", return_value=client):
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_manual_social_channel_update(
                            WORKSPACE_ID, __import__("uuid").UUID(CONNECTION_ID), self._patch_request(), self.request("/x"),
                        )
                self.assertEqual(raised.exception.status_code, 403)
                client.update.assert_not_called()

    def test_edit_storage_failures_never_surface_as_500(self):
        legacy = _carrier_row()
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [dict(legacy)], []]
        client.update.side_effect = SupabaseRestError(
            400, "Supabase rejected the workspace data request", provider_code="23514",
            table="youtube_connections", operation="PATCH",
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channel_update(
                    WORKSPACE_ID, __import__("uuid").UUID(CONNECTION_ID), self._patch_request(), self.request("/x"),
                )
        self.assertEqual(raised.exception.status_code, 422)

        empty_client = Mock()
        empty_client.select.side_effect = [[{"role": "owner"}], [dict(legacy)], []]
        empty_client.update.return_value = []
        with patch.object(self.api, "_hosted_rest_client", return_value=empty_client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_manual_social_channel_update(
                    WORKSPACE_ID, __import__("uuid").UUID(CONNECTION_ID), self._patch_request(), self.request("/x"),
                )
        self.assertEqual(raised.exception.status_code, 502)

    def test_platform_counts_include_new_presets_and_custom_rows(self):
        rows = [
            {"provider": "youtube", "status": "connected", "scopes": ["openid"]},
            _carrier_row(platform="facebook", handle="nexuspage", connection_id="aaaaaaa1-1111-4111-8111-111111111111"),
            _carrier_row(platform="threads", handle="nexusth", connection_id="aaaaaaa2-2222-4222-8222-222222222222"),
            _carrier_row(platform="x", handle="nexusx", connection_id="aaaaaaa3-3333-4333-8333-333333333333"),
            {
                "connection_id": "aaaaaaa4-4444-4444-8444-444444444444",
                "provider": "linkedin",
                "provider_account_id": "manual:custom:custom-1a2b3c4d:nexusbrunch",
                "display_name": "NEXUS 브런치",
                "status": "disconnected",
                "scopes": [
                    MANUAL_SCOPE_MARKER, "nexus_manual_v1", "manual_platform=custom",
                    "manual_platform_label=브런치", "manual_platform_slug=custom-1a2b3c4d",
                    "handle=nexusbrunch", "url=https://brunch.co.kr/@nexusbrunch", "publish_mode=manual_only",
                ],
                "created_at": "2026-12-30T01:00:00+00:00",
            },
        ]
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], rows]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            platforms = self.api.hosted_social_platforms(WORKSPACE_ID, self.request("/x"))
        by_id = {item["id"]: item for item in platforms["items"]}
        # The OAuth catalogue counts stay untouched by manual carrier rows.
        self.assertEqual(by_id["youtube"]["connected_account_count"], 1)
        self.assertEqual(by_id["facebook"]["manual_account_count"], 1)
        self.assertEqual(by_id["linkedin"]["manual_account_count"], 0)  # custom rows count under "custom"
        self.assertEqual(by_id["facebook"]["connected_account_count"], 0)
        manual_by_id = {item["id"]: item for item in platforms["manual_platforms"]}
        self.assertEqual(manual_by_id["facebook"]["registered_count"], 1)
        self.assertEqual(manual_by_id["threads"]["registered_count"], 1)
        self.assertEqual(manual_by_id["x"]["registered_count"], 1)
        self.assertEqual(manual_by_id["custom"]["registered_count"], 1)
        self.assertEqual(manual_by_id["custom"]["label"], "기타 (직접 입력)")
        self.assertEqual(manual_by_id["threads"]["connected_account_count"], 0)

    def test_connections_api_exposes_custom_platform_label(self):
        custom_row = {
            "connection_id": "aaaaaaa4-4444-4444-8444-444444444444",
            "provider": "linkedin",
            "provider_account_id": "manual:custom:custom-1a2b3c4d:nexusbrunch",
            "display_name": "NEXUS 브런치",
            "status": "disconnected",
            "scopes": [
                MANUAL_SCOPE_MARKER, "nexus_manual_v1", "manual_platform=custom",
                "manual_platform_label=브런치", "manual_platform_slug=custom-1a2b3c4d",
                "handle=nexusbrunch", "url=https://brunch.co.kr/@nexusbrunch", "publish_mode=manual_only",
            ],
            "created_at": "2026-12-30T01:00:00+00:00",
        }
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [custom_row]]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_social_connections(WORKSPACE_ID, self.request("/x"))
        item = result["items"][0]
        self.assertEqual(item["platform"], "custom")
        self.assertEqual(item["platform_label"], "브런치")
        self.assertTrue(item["custom_platform"])
        self.assertEqual(item["handle"], "nexusbrunch")
        self.assertEqual(item["connection_mode"], "manual")


if __name__ == "__main__":
    unittest.main()
