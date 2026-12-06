import importlib
import asyncio
import base64
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch
from uuid import UUID

from fastapi import HTTPException
from pydantic import ValidationError
from starlette.requests import Request


USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
CHANNEL_ID = UUID("33333333-3333-4333-8333-333333333333")
IDEMPOTENCY_KEY = "job-create-20261201-0001"


class HostedJobCreateIdempotencyApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env_patch = patch.dict(os.environ, {"NEXUS_API_PASSWORD": "unit-test-password-12", "NEXUS_SESSION_SECRET": "s" * 48, "NEXUS_HOSTED_AUTH_ENABLED": "true", "NEXUS_SUPABASE_URL": "https://example-project.supabase.co", "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key"})
        cls.env_patch.start()
        cls.stubs = {"video_maker": types.ModuleType("video_maker"), "yt_uploader": types.ModuleType("yt_uploader"), "trend_radar": types.ModuleType("trend_radar")}
        cls.stubs["trend_radar"].MARKET_REGIONS = tuple((code,) for code in ("KR", "US", "JP", "GB", "CA", "KE"))
        cls.module_patch = patch.dict(sys.modules, cls.stubs)
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def request(self):
        path = f"/api/hosted/workspaces/{WORKSPACE_ID}/jobs"
        return Request(
            {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": "POST",
                "scheme": "https",
                "path": path,
                "raw_path": path.encode(),
                "query_string": b"",
                "headers": [],
                "server": ("testserver", 443),
                "client": ("127.0.0.1", 12345),
                "state": {"hosted_user": {"user_id": USER_ID, "role": "authenticated"}, "hosted_access_token": "verified.user.jwt"},
            }
        )

    def request_body(self, key=IDEMPOTENCY_KEY):
        return self.api.HostedJobCreateReq(channel_id=CHANNEL_ID, idempotency_key=key, topic="NEXUS idempotency test")

    def call_with_rpc_result(self, rpc_result):
        client = Mock()
        client.rpc.return_value = rpc_result
        client.select.return_value = []
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="owner"):
            result = self.api.hosted_create_job(WORKSPACE_ID, self.request_body(), self.request())
        return result, client

    def test_delegated_authority_requires_delegator_to_remain_workspace_admin(self):
        client = Mock()
        client.select.side_effect = [[{"scope": {"countries": [], "platforms": [], "channels": [], "categories": []}, "expires_at": "2099-01-01T00:00:00+00:00", "delegator_user_id": "44444444-4444-4444-8444-444444444444"}], []]
        allowed = self.api._hosted_user_has_delegated_authority(client, WORKSPACE_ID, USER_ID, {"country_code": "KR", "platform_ids": ["youtube"]})
        self.assertFalse(allowed)
        self.assertEqual(client.select.call_count, 2)
        self.assertEqual(client.select.call_args_list[1].args[0], "workspace_members")

        client.reset_mock()
        client.select.side_effect = [[{"scope": {"countries": [], "platforms": [], "channels": [], "categories": []}, "expires_at": "2099-01-01T00:00:00+00:00", "delegator_user_id": "44444444-4444-4444-8444-444444444444"}], [{"user_id": "44444444-4444-4444-8444-444444444444", "role": "admin"}]]
        allowed = self.api._hosted_user_has_delegated_authority(client, WORKSPACE_ID, USER_ID, {"country_code": "KR", "platform_ids": ["youtube"]})
        self.assertTrue(allowed)

    def test_delegated_authority_is_revoked_when_delegator_loses_admin_role(self):
        delegator_id = "44444444-4444-4444-8444-444444444444"
        client = Mock()
        client.select.side_effect = [[{"scope": {"countries": [], "platforms": [], "channels": [], "categories": []}, "expires_at": "2099-01-01T00:00:00+00:00", "delegator_user_id": delegator_id}], []]
        self.assertFalse(self.api._hosted_user_has_delegated_authority(client, WORKSPACE_ID, USER_ID, {"country_code": "KR", "platform_ids": ["youtube"]}))
        membership_query = client.select.call_args_list[1]
        self.assertEqual(membership_query.args[0], "workspace_members")
        membership_filters = membership_query.args[1]
        self.assertEqual(membership_filters["role"], "in.(owner,admin)")
        self.assertEqual(membership_filters["user_id"], f"in.({delegator_id})")

    def test_delegation_scope_requires_every_requested_dimension_to_match(self):
        job = {"country_code": "KR", "channel_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "category": "Technology", "platform_ids": ["youtube", "tiktok"]}
        base = {"countries": ["kr"], "channels": ["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"], "categories": ["technology"], "platforms": ["YouTube", "TikTok", "instagram"]}
        self.assertTrue(self.api._hosted_delegation_scope_matches(base, job))
        self.assertTrue(self.api._hosted_delegation_scope_matches({**base, "channels": ["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"]}, {**job, "channel_ids": ["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"]}))
        self.assertFalse(self.api._hosted_delegation_scope_matches({**base, "channels": ["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"]}, {**job, "channel_ids": ["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"]}))
        self.assertFalse(self.api._hosted_delegation_scope_matches({**base, "channels": ["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"]}, {**job, "channel_ids": [""]}))
        self.assertTrue(self.api._hosted_delegation_scope_matches({**base, "channels": ["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"]}, {**job, "channel_ids": []}))
        for key, value in (("countries", ["US"]), ("channels", ["bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"]), ("categories", ["finance"]), ("platforms", ["youtube"])):
            with self.subTest(scope_dimension=key):
                self.assertFalse(self.api._hosted_delegation_scope_matches({**base, key: value}, job))

    def test_delegation_scope_fails_closed_for_malformed_or_missing_job_dimensions(self):
        job = {"country_code": "KR", "platform_ids": ["youtube"]}
        self.assertFalse(self.api._hosted_delegation_scope_matches({"countries": "KR"}, job))
        self.assertFalse(self.api._hosted_delegation_scope_matches({"channels": ["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"]}, job))
        self.assertFalse(self.api._hosted_delegation_scope_matches({"platforms": "youtube"}, job))

    def test_delegated_authority_query_excludes_revoked_and_expired_records(self):
        client = Mock()
        client.select.side_effect = [[{"scope": {"countries": [], "platforms": [], "channels": [], "categories": []}, "expires_at": "2099-01-01T00:00:00+00:00", "delegator_user_id": "44444444-4444-4444-8444-444444444444"}], [{"user_id": "44444444-4444-4444-8444-444444444444", "role": "admin"}]]
        self.assertTrue(self.api._hosted_user_has_delegated_authority(client, WORKSPACE_ID, USER_ID, {"country_code": "KR", "platform_ids": ["youtube"]}))
        delegation_filters = client.select.call_args_list[0].args[1]
        self.assertEqual(delegation_filters["revoked_at"], "is.null")
        self.assertTrue(delegation_filters["expires_at"].startswith("gt."))
        self.assertEqual(client.select.call_args_list[1].args[0], "workspace_members")

    def test_create_without_optional_studio_settings_still_uses_production_gate(self):
        client = Mock()
        client.select.return_value = [{"production_approval_mode": "delegated"}]
        client.rpc.return_value = {"job_id": "job-no-studio", "idempotent_replay": False, "studio_settings_saved": True, "stage": "production_approval_pending"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="editor"):
            result = self.api.hosted_create_job(WORKSPACE_ID, self.request_body(), self.request())
        self.assertEqual(result["job"]["stage"], "production_approval_pending")
        self.assertEqual(client.rpc.call_args.args[0], "create_hosted_shorts_job_with_studio_settings")
        self.assertEqual(client.rpc.call_args.args[1]["p_studio_settings"], {})

    def test_create_passes_stable_idempotency_key_to_atomic_rpc(self):
        result, client = self.call_with_rpc_result({"job_id": "job-1", "idempotent_replay": False})
        self.assertEqual(result["job"]["job_id"], "job-1")
        self.assertFalse(result["idempotent_replay"])
        self.assertEqual(client.rpc.call_args.args[0], "create_hosted_shorts_job_with_studio_settings")
        self.assertEqual(client.rpc.call_args.args[1]["p_studio_settings"], {})
        self.assertEqual(client.rpc.call_args.args[1]["p_idempotency_key"], IDEMPOTENCY_KEY)
        self.assertEqual(client.rpc.call_args.args[1]["p_workspace_id"], WORKSPACE_ID)

    def test_studio_settings_are_saved_with_the_created_job(self):
        body = self.api.HostedJobCreateReq(
            channel_id=CHANNEL_ID,
            idempotency_key=IDEMPOTENCY_KEY,
            topic="NEXUS studio settings test",
            title="Edited title",
            script="첫 문장입니다. 둘째 문장입니다. 셋째 문장입니다. 넷째 문장입니다.",
            studio_settings={
                "voice_profile": "ko-KR-InJoonNeural",
                "voice_rate": 8,
                "voice_pitch": -2,
                "caption_style": "high_contrast",
                "caption_language": "ko-KR",
                "scene_plan": ["opening shot"],
                "trend_context": {
                    "trend_approval_id": "55555555-5555-4555-8555-555555555555",
                    "region": "CA",
                    "category": "Technology",
                    "source_name": "Google Trends CA",
                    "source_url": "https://trends.google.com/trends/trendingsearches/daily?geo=CA",
                    "source_score": 120,
                    "source_score_label": "Approximate traffic",
                    "source_rank": 2,
                    "observed_at": "2026-12-02T10:00:00+00:00",
                },
            },
        )
        client = Mock()
        client.select.side_effect = [
            [{"production_approval_mode": "required"}],
            [{"approval_id": "55555555-5555-4555-8555-555555555555", "topic": "NEXUS studio settings test", "region": "CA", "category": "Technology", "source_name": "Google Trends CA", "source_url": "https://trends.google.com/trends/trendingsearches/daily?geo=CA", "status": "approved"}],
        ]
        client.rpc.return_value = {"job_id": "job-studio-1", "idempotent_replay": False, "studio_settings_saved": True}
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="owner"):
            result = self.api.hosted_create_job(WORKSPACE_ID, body, self.request())
        self.assertEqual(result["job"]["job_id"], "job-studio-1")
        client.rpc.assert_called_once()
        self.assertEqual(client.rpc.call_args.args[0], "create_hosted_shorts_job_with_studio_settings")
        settings = client.rpc.call_args.args[1]["p_studio_settings"]
        self.assertEqual(settings["voice_profile"], "ko-KR-InJoonNeural")
        self.assertEqual(settings["scene_plan"], ["opening shot"])
        self.assertEqual(settings["trend_context"]["region"], "CA")
        self.assertEqual(settings["trend_context"]["source_name"], "Google Trends CA")
        self.assertEqual(settings["trend_context"]["source_rank"], 2)
        self.assertEqual(settings["trend_context"]["trend_approval_id"], "55555555-5555-4555-8555-555555555555")
        self.assertEqual(settings["trend_context"]["category"], "Technology")

    def test_english_and_japanese_voice_and_caption_settings_are_accepted(self):
        for voice, locale in (("en-US-JennyNeural", "en-US"), ("ja-JP-NanamiNeural", "ja-JP")):
            with self.subTest(locale=locale):
                body = self.api.HostedJobCreateReq(channel_id=CHANNEL_ID, idempotency_key=IDEMPOTENCY_KEY, topic="Multilingual voice test", studio_settings={"voice_profile": voice, "caption_language": locale})
                client = Mock()
                client.select.return_value = [{"production_approval_mode": "required"}]
                client.rpc.return_value = {"job_id": "job-multilingual", "studio_settings_saved": True}
                with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="owner"):
                    result = self.api.hosted_create_job(WORKSPACE_ID, body, self.request())
                self.assertEqual(result["job"]["job_id"], "job-multilingual")
                saved = client.rpc.call_args.args[1]["p_studio_settings"]
                self.assertEqual(saved["voice_profile"], voice)
                self.assertEqual(saved["caption_language"], locale)
        self.assertEqual(self.api.HostedVoicePreviewReq(text="Hello", voice_profile="en-US-JennyNeural").voice_profile, "en-US-JennyNeural")
        self.assertEqual(self.api.HostedVoicePreviewReq(text="こんにちは", voice_profile="ja-JP-NanamiNeural").voice_profile, "ja-JP-NanamiNeural")

    def test_invalid_voice_settings_are_rejected_before_job_creation(self):
        body = self.api.HostedJobCreateReq(channel_id=CHANNEL_ID, idempotency_key=IDEMPOTENCY_KEY, topic="Invalid voice", studio_settings={"voice_profile": "unsupported-voice"})
        client = Mock()
        client.select.return_value = []
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="owner"):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_job(WORKSPACE_ID, body, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

    def test_trend_context_must_match_the_approved_workspace_record(self):
        approval_id = "55555555-5555-4555-8555-555555555555"
        approved = {
            "approval_id": approval_id,
            "topic": "Approved trend",
            "region": "CA",
            "category": "Technology",
            "source_name": "Google Trends CA",
            "source_url": "https://trends.google.com/trends/trendingsearches/daily?geo=CA",
            "status": "approved",
        }
        mismatches = (
            ("topic", "Different topic", "Approved trend"),
            ("region", "US", "Approved trend"),
            ("category", "Finance", "Approved trend"),
            ("source_name", "Different source", "Approved trend"),
            ("source_url", "https://example.com/other", "Approved trend"),
        )
        for field, supplied_value, topic in mismatches:
            with self.subTest(field=field):
                body_topic = supplied_value if field == "topic" else topic
                context = {
                    "trend_approval_id": approval_id,
                    "region": supplied_value if field == "region" else approved["region"],
                    "category": supplied_value if field == "category" else approved["category"],
                    "source_name": supplied_value if field == "source_name" else approved["source_name"],
                    "source_url": supplied_value if field == "source_url" else approved["source_url"],
                }
                body = self.api.HostedJobCreateReq(
                    channel_id=CHANNEL_ID,
                    idempotency_key=IDEMPOTENCY_KEY,
                    topic=body_topic,
                    studio_settings={"trend_context": context},
                )
                client = Mock()
                client.select.side_effect = [
                    [{"production_approval_mode": "required"}],
                    [approved],
                ]
                with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="editor"):
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_create_job(WORKSPACE_ID, body, self.request())
                self.assertEqual(raised.exception.status_code, 403)
                client.rpc.assert_not_called()

    def test_malformed_approved_trend_topic_fails_closed_without_job_creation(self):
        approval_id = "55555555-5555-4555-8555-555555555555"
        for malformed_topic in (None, 17, ""):
            with self.subTest(approved_topic=malformed_topic):
                body = self.api.HostedJobCreateReq(
                    channel_id=CHANNEL_ID,
                    idempotency_key=IDEMPOTENCY_KEY,
                    topic="Approved trend",
                    studio_settings={"trend_context": {
                        "trend_approval_id": approval_id,
                        "region": "CA",
                        "category": "Technology",
                        "source_name": "Google Trends CA",
                        "source_url": "https://trends.google.com/trends/trendingsearches/daily?geo=CA",
                    }},
                )
                approved = {
                    "approval_id": approval_id,
                    "topic": malformed_topic,
                    "region": "CA",
                    "category": "Technology",
                    "source_name": "Google Trends CA",
                    "source_url": "https://trends.google.com/trends/trendingsearches/daily?geo=CA",
                    "status": "approved",
                }
                client = Mock()
                client.select.side_effect = [
                    [{"production_approval_mode": "required"}],
                    [approved],
                ]
                with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="editor"):
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_create_job(WORKSPACE_ID, body, self.request())
                self.assertEqual(raised.exception.status_code, 403)
                client.rpc.assert_not_called()

    def test_malformed_approved_trend_row_and_metadata_fail_closed(self):
        approval_id = "55555555-5555-4555-8555-555555555555"
        valid_context = {
            "trend_approval_id": approval_id,
            "region": "CA",
            "category": "Technology",
            "source_name": "Google Trends CA",
            "source_url": "https://trends.google.com/trends/trendingsearches/daily?geo=CA",
        }
        malformed_rows = (
            None,
            "not-a-row",
            {"topic": "Approved trend", "region": [], "category": "Technology", "source_name": "Google Trends CA", "source_url": valid_context["source_url"]},
            {"topic": "Approved trend", "region": "CA", "category": {}, "source_name": "Google Trends CA", "source_url": valid_context["source_url"]},
            {"topic": "Approved trend", "region": "CA", "category": "Technology", "source_name": None, "source_url": valid_context["source_url"]},
            {"topic": "Approved trend", "region": "CA", "category": "Technology", "source_name": "Google Trends CA", "source_url": []},
        )
        for malformed_row in malformed_rows:
            with self.subTest(approved_row=malformed_row):
                body = self.api.HostedJobCreateReq(
                    channel_id=CHANNEL_ID,
                    idempotency_key=IDEMPOTENCY_KEY,
                    topic="Approved trend",
                    studio_settings={"trend_context": valid_context},
                )
                client = Mock()
                client.select.side_effect = [
                    [{"production_approval_mode": "required"}],
                    [malformed_row],
                ]
                with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="editor"):
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_create_job(WORKSPACE_ID, body, self.request())
                self.assertEqual(raised.exception.status_code, 403)
                client.rpc.assert_not_called()

    def test_malformed_request_trend_metadata_is_rejected_before_approval_lookup(self):
        approval_id = "55555555-5555-4555-8555-555555555555"
        for field, value in (
            ("region", None),
            ("source_url", ["https://example.com"]),
            ("category", {}),
            ("source_name", 17),
            ("source_score_label", {"label": "approximate"}),
            ("observed_at", 1234567890),
        ):
            with self.subTest(field=field, value=value):
                context = {
                    "trend_approval_id": approval_id,
                    "region": "CA",
                    "category": "Technology",
                    "source_name": "Google Trends CA",
                    "source_url": "https://trends.google.com/trends/trendingsearches/daily?geo=CA",
                }
                context[field] = value
                body = self.api.HostedJobCreateReq(
                    channel_id=CHANNEL_ID,
                    idempotency_key=IDEMPOTENCY_KEY,
                    topic="Malformed request context",
                    studio_settings={"trend_context": context},
                )
                client = Mock()
                client.select.return_value = [{"production_approval_mode": "required"}]
                with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="owner"):
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_create_job(WORKSPACE_ID, body, self.request())
                self.assertEqual(raised.exception.status_code, 422)
                self.assertEqual(client.select.call_count, 1)
                client.rpc.assert_not_called()

    def test_invalid_trend_source_scores_are_rejected(self):
        approval_id = "55555555-5555-4555-8555-555555555555"
        for score in (True, float("nan"), float("inf"), float("-inf"), -0.01, "120"):
            with self.subTest(source_score=score):
                body = self.api.HostedJobCreateReq(
                    channel_id=CHANNEL_ID,
                    idempotency_key=IDEMPOTENCY_KEY,
                    topic="Invalid trend score",
                    studio_settings={"trend_context": {
                        "trend_approval_id": approval_id,
                        "region": "CA",
                        "category": "Technology",
                        "source_name": "Google Trends CA",
                        "source_score": score,
                    }},
                )
                client = Mock()
                client.select.side_effect = [
                    [{"production_approval_mode": "required"}],
                    [{"approval_id": approval_id, "topic": "Invalid trend score", "region": "CA", "category": "Technology", "source_name": "Google Trends CA", "source_url": "", "status": "approved"}],
                ]
                with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="owner"):
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_create_job(WORKSPACE_ID, body, self.request())
                self.assertEqual(raised.exception.status_code, 422)
                client.rpc.assert_not_called()

    def test_invalid_trend_context_region_or_non_https_source_is_rejected(self):
        approval_id = "55555555-5555-4555-8555-555555555555"
        invalid_contexts = (
            {"trend_approval_id": approval_id, "region": "XX", "category": "", "source_name": "Unknown"},
            {"trend_approval_id": approval_id, "region": "CA", "category": "", "source_name": "Unknown", "source_url": "javascript:alert(1)"},
            {"trend_approval_id": approval_id, "region": "CA", "category": "", "source_name": "Unknown", "source_url": "https://user:secret@example.com/story"},
            {"trend_approval_id": approval_id, "region": "CA", "category": "", "source_name": "Unknown", "source_url": "https://example.com\\\\@evil.test/story"},
            {"trend_approval_id": approval_id, "region": "CA", "category": "", "source_name": "Unknown", "source_url": "https://example.com/story with spaces"},
        )
        for context in invalid_contexts:
            body = self.api.HostedJobCreateReq(channel_id=CHANNEL_ID, idempotency_key=IDEMPOTENCY_KEY, topic="Invalid trend context", studio_settings={"trend_context": context})
            client = Mock()
            client.select.side_effect = [
                [{"production_approval_mode": "required"}],
                [{"approval_id": approval_id, "topic": "Invalid trend context", "region": context["region"], "category": context["category"], "source_name": context["source_name"], "source_url": context.get("source_url", ""), "status": "approved"}],
            ]
            with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="owner"):
                with self.assertRaises(HTTPException) as raised:
                    self.api.hosted_create_job(WORKSPACE_ID, body, self.request())
            self.assertEqual(raised.exception.status_code, 422)
            client.rpc.assert_not_called()

    def test_exact_retry_returns_existing_job_without_duplicate_creation(self):
        result, client = self.call_with_rpc_result({"job_id": "job-existing", "idempotent_replay": True})
        self.assertEqual(result["job"]["job_id"], "job-existing")
        self.assertTrue(result["idempotent_replay"])
        client.rpc.assert_called_once()

    def test_trend_endpoint_supports_weekly_market_read_model(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [], [], []]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="owner"):
            result = self.api.hosted_workspace_trends(WORKSPACE_ID, self.request(), period="weekly")
        self.assertEqual(result["period_type"], "weekly")
        self.assertEqual(result["market_summary"]["KR"]["signal_count"], 0)
        self.assertFalse(result["global_ranking_available"])
        self.assertEqual(client.select.call_args_list[1].args[1]["period_type"], "eq.weekly")

    def test_trend_endpoint_fills_only_missing_markets_from_on_demand_public_feeds(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [{"region": "KR", "topic": "Stored KR trend", "source_name": "Google News KR", "rank_no": 1, "stale": False}], [{"status": "success", "source_summary": {}}], []]
        snapshot = {
            "items": [
                {"region": "KR", "topic": "Fallback KR trend", "source_name": "Google Trends KR"},
                {"region": "US", "topic": "Fallback US trend", "source_name": "Google Trends US", "stale": False},
                {"region": "JP", "topic": "Fallback JP trend", "source_name": "Google Trends JP", "stale": False},
            ],
            "market_summary": {"KR": {"signal_count": 1, "source_count": 1}, "US": {"signal_count": 1, "source_count": 1}, "JP": {"signal_count": 1, "source_count": 1}, "GB": {"signal_count": 0, "source_count": 0}},
            "scan": {"status": "partial"},
        }
        with (
            patch.dict(os.environ, {"NEXUS_TREND_ON_DEMAND_ENABLED": "true"}),
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "trend_radar", create=True) as radar,
            patch.object(
                self.api,
                "read_shared_trends",
                return_value={
                    "items": [{"region": "KR", "topic": "Stored KR trend", "stale": False}],
                    "market_summary": {"KR": {"signal_count": 1, "stale_signal_count": 0}, "US": {"signal_count": 0, "stale_signal_count": 0}, "JP": {"signal_count": 0, "stale_signal_count": 0}, "GB": {"signal_count": 0, "stale_signal_count": 0}},
                    "scan": {"status": "success"},
                },
            ),
        ):
            radar.fetch_public_trend_snapshot.return_value = snapshot
            result = self.api.hosted_workspace_trends(WORKSPACE_ID, self.request(), period="daily")
        topics = [item["topic"] for item in result["items"]]
        self.assertIn("Stored KR trend", topics)
        self.assertNotIn("Fallback KR trend", topics)
        self.assertIn("Fallback US trend", topics)
        self.assertIn("Fallback JP trend", topics)
        self.assertEqual(result["fallback_regions"], ["JP", "US"])
        self.assertEqual(result["scope"], "mixed_shared_and_on_demand_public_feeds")
        self.assertEqual(result["market_summary"]["KR"]["signal_count"], 1)
        radar.fetch_public_trend_snapshot.assert_called_once_with(period_type="daily")

    def test_trend_fallback_preserves_successful_empty_market_coverage(self):
        client = Mock()
        snapshot = {
            "items": [],
            "market_summary": {
                "KR": {"signal_count": 0, "source_count": 0, "successful_source_count": 2, "failed_source_count": 0, "coverage_status": "scanned_no_signals"},
                "US": {"signal_count": 0, "source_count": 0, "successful_source_count": 0, "failed_source_count": 2, "coverage_status": "source_failed"},
            },
            "scan": {"status": "partial", "successful_sources": 2, "failed_sources": 2},
        }
        with (
            patch.dict(os.environ, {"NEXUS_TREND_ON_DEMAND_ENABLED": "true"}),
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "trend_radar", create=True) as radar,
            patch.object(
                self.api,
                "read_shared_trends",
                return_value={
                    "items": [],
                    "market_summary": {"KR": {"signal_count": 0, "stale_signal_count": 0, "fresh_signal_count": 0}, "US": {"signal_count": 0, "stale_signal_count": 0, "fresh_signal_count": 0}},
                    "country_coverage": [{"region": "KR", "name": "대한민국", "coverage_status": "not_observed", "signal_count": 0}, {"region": "US", "name": "미국", "coverage_status": "not_observed", "signal_count": 0}],
                    "scan": {"status": "success"},
                    "scope": "shared_public_signals",
                },
            ),
        ):
            radar.fetch_public_trend_snapshot.return_value = snapshot
            result = self.api.hosted_workspace_trends(WORKSPACE_ID, self.request(), period="daily")

        self.assertEqual(result["items"], [])
        self.assertEqual(result["market_summary"]["KR"]["coverage_status"], "scanned_no_signals")
        self.assertEqual(result["market_summary"]["US"]["coverage_status"], "source_failed")
        coverage_by_region = {item["region"]: item for item in result["country_coverage"]}
        self.assertEqual(coverage_by_region["KR"]["coverage_status"], "scanned_no_signals")
        self.assertEqual(coverage_by_region["US"]["coverage_status"], "source_failed")
        self.assertEqual(result["fallback_scanned_regions"], ["KR", "US"])
        self.assertEqual(result["fallback_scan"]["status"], "partial")

    def test_trend_fallback_uses_full_market_summary_not_visible_page(self):
        client = Mock()
        snapshot = {
            "items": [{"region": "JP", "topic": f"JP fallback {i}", "rank_no": i + 1} for i in range(30)] + [{"region": "GB", "topic": "GB fallback", "rank_no": 1}],
            "market_summary": {"JP": {"signal_count": 30, "source_count": 1}, "GB": {"signal_count": 1, "source_count": 1}},
            "scan": {"status": "partial"},
        }
        shared_items = [{"region": "KR", "topic": f"KR stored {i}", "stale": False} for i in range(100)]
        shared_summary = {
            "KR": {"signal_count": 100, "stale_signal_count": 0, "fresh_signal_count": 100},
            "US": {"signal_count": 2, "stale_signal_count": 0, "fresh_signal_count": 2},
            "JP": {"signal_count": 0, "stale_signal_count": 0, "fresh_signal_count": 0},
            "GB": {"signal_count": 0, "stale_signal_count": 0, "fresh_signal_count": 0},
        }
        with (
            patch.dict(os.environ, {"NEXUS_TREND_ON_DEMAND_ENABLED": "true"}),
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "trend_radar", create=True) as radar,
            patch.object(self.api, "read_shared_trends", return_value={"items": shared_items, "market_summary": shared_summary, "scan": {"status": "success"}, "scope": "shared_public_signals"}),
        ):
            radar.fetch_public_trend_snapshot.return_value = snapshot
            result = self.api.hosted_workspace_trends(WORKSPACE_ID, self.request(), period="daily")
        self.assertEqual(result["fallback_regions"], ["GB", "JP"])
        self.assertEqual(result["market_summary"]["US"]["signal_count"], 2)
        self.assertNotIn("US", [item.get("region") for item in result["items"] if item.get("scope") == "on_demand_public_feeds"])
        self.assertEqual(len(result["items"]), 100)
        self.assertEqual(sum(item.get("scope") == "on_demand_public_feeds" for item in result["items"]), 26)
        self.assertEqual(sum(item.get("scope") == "shared_public_signals" for item in result["items"]), 74)

    def test_trend_endpoint_rejects_unsupported_period(self):
        client = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="owner"):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_trends(WORKSPACE_ID, self.request(), period="monthly")
        self.assertEqual(raised.exception.status_code, 422)
        client.select.assert_not_called()

    def test_reusing_key_for_different_payload_returns_conflict(self):
        client = Mock()
        client.select.return_value = []
        client.rpc.return_value = {"error": "idempotency_conflict"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="owner"):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_job(WORKSPACE_ID, self.request_body(), self.request())
        self.assertEqual(raised.exception.status_code, 409)

    def test_voice_preview_generates_ephemeral_audio_for_workspace_member(self):
        class FakeCommunicate:
            def __init__(self, text, voice, rate, pitch):
                self.args = (text, voice, rate, pitch)

            async def save(self, path):
                from pathlib import Path

                Path(path).write_bytes(b"nexus-voice-preview" * 80)

        fake_edge_tts = types.SimpleNamespace(Communicate=FakeCommunicate)
        client = Mock()
        body = self.api.HostedVoicePreviewReq(text="NEXUS 음성 미리듣기 테스트", voice_profile="ko-KR-InJoonNeural", voice_rate=8, voice_pitch=-2)
        with patch.dict(sys.modules, {"edge_tts": fake_edge_tts}), patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="editor"):
            result = asyncio.run(self.api.hosted_voice_preview(WORKSPACE_ID, body, self.request()))
        self.assertEqual(result["content_type"], "audio/mpeg")
        self.assertEqual(result["voice_profile"], "ko-KR-InJoonNeural")
        self.assertEqual(len(base64.b64decode(result["audio_base64"])), len(b"nexus-voice-preview" * 80))
        self.assertEqual(client.select.call_count, 0)

    def test_voice_preview_rejects_non_member_before_generating_audio(self):
        body = self.api.HostedVoicePreviewReq(text="NEXUS")
        client = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", side_effect=HTTPException(status_code=404)):
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(self.api.hosted_voice_preview(WORKSPACE_ID, body, self.request()))
        self.assertEqual(raised.exception.status_code, 404)

    def test_voice_preview_schema_bounds_text_voice_rate_and_pitch(self):
        invalid = [{"text": ""}, {"text": "x" * 501}, {"text": "NEXUS", "voice_profile": "unsupported-voice"}, {"text": "NEXUS", "voice_rate": 31}, {"text": "NEXUS", "voice_pitch": -11}]
        for payload in invalid:
            with self.subTest(payload=payload), self.assertRaises(ValidationError):
                self.api.HostedVoicePreviewReq(**payload)

    def test_short_or_malformed_idempotency_keys_are_rejected_by_request_schema(self):
        for value in ("short", "bad key with spaces", "bad/key/value"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                self.request_body(value)

    def test_production_approval_queue_blocks_requester_and_allows_scoped_delegate(self):
        approval_id = "55555555-5555-4555-8555-555555555555"
        other_user = "66666666-6666-4666-8666-666666666666"
        job_id = "77777777-7777-4777-8777-777777777777"
        approvals = [{"approval_id": approval_id, "job_id": job_id, "requested_by": other_user, "status": "pending", "created_at": "2026-12-03T00:00:00+00:00"}]
        client = Mock()
        client.select.side_effect = [
            approvals,
            [{"job_id": job_id, "channel_id": str(CHANNEL_ID), "topic": "Queue test", "title": "Queue test", "stage": "production_approval_pending", "created_by": other_user}],
            [{"job_id": job_id, "settings": {"trend_context": {"region": "KR", "category": "Technology"}}}],
            [{"job_id": job_id, "platform_id": "youtube", "target_channel_id": str(CHANNEL_ID)}],
            [{"production_approval_mode": "delegated"}],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="editor"), patch.object(self.api, "_hosted_user_has_delegated_authority", return_value=True):
            result = self.api.hosted_production_approvals_list(WORKSPACE_ID, self.request(), status="pending")
        self.assertEqual(result["approval_mode"], "delegated")
        self.assertTrue(result["items"][0]["can_review"])

        client = Mock()
        approvals[0]["requested_by"] = USER_ID
        client.select.side_effect = [
            approvals,
            [{"job_id": job_id, "channel_id": str(CHANNEL_ID), "topic": "Queue test", "title": "Queue test", "stage": "production_approval_pending", "created_by": USER_ID}],
            [{"job_id": job_id, "settings": {"trend_context": {"region": "KR", "category": "Technology"}}}],
            [{"job_id": job_id, "platform_id": "youtube", "target_channel_id": str(CHANNEL_ID)}],
            [{"production_approval_mode": "delegated"}],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="editor"), patch.object(self.api, "_hosted_user_has_delegated_authority", return_value=True):
            result = self.api.hosted_production_approvals_list(WORKSPACE_ID, self.request(), status="pending")
        self.assertFalse(result["items"][0]["can_review"])

    def test_production_approval_queue_scopes_all_variant_target_channels(self):
        approval_id = "55555555-5555-4555-8555-555555555555"
        other_user = "66666666-6666-4666-8666-666666666666"
        job_id = "77777777-7777-4777-8777-777777777777"
        primary_channel = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        target_channels = ["bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", "cccccccc-cccc-4ccc-8ccc-cccccccccccc"]
        client = Mock()
        client.select.side_effect = [
            [{"approval_id": approval_id, "job_id": job_id, "requested_by": other_user, "status": "pending"}],
            [{"job_id": job_id, "channel_id": primary_channel, "topic": "Multi-channel scope", "title": "Multi-channel scope", "stage": "production_approval_pending", "created_by": other_user}],
            [{"job_id": job_id, "settings": {"trend_context": {"region": "KR", "category": "Technology"}}}],
            [{"job_id": job_id, "platform_id": "youtube", "target_channel_id": target_channels[0]}, {"job_id": job_id, "platform_id": "tiktok", "target_channel_id": target_channels[1]}],
            [{"production_approval_mode": "delegated"}],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="editor"), patch.object(self.api, "_hosted_user_has_delegated_authority", return_value=True) as delegated:
            result = self.api.hosted_production_approvals_list(WORKSPACE_ID, self.request(), status="pending")
        self.assertTrue(result["items"][0]["can_review"])
        self.assertEqual(delegated.call_args.args[3]["channel_ids"], target_channels)
        self.assertEqual(delegated.call_args.args[3]["channel_id"], primary_channel)

    def test_production_approval_review_calls_atomic_scoped_review_rpc(self):
        approval_id = UUID("55555555-5555-4555-8555-555555555555")
        client = Mock()
        client.rpc.return_value = {"approval": {"approval_id": str(approval_id)}, "job": {"stage": "queued"}}
        request = self.request()
        body = self.api.HostedProductionApprovalReviewReq(decision="approve")
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="editor"):
            result = self.api.hosted_production_approval_review(WORKSPACE_ID, approval_id, body, request)
        self.assertEqual(result["job"]["stage"], "queued")
        self.assertEqual(client.rpc.call_args.args[0], "review_workspace_production_approval")
        self.assertEqual(client.rpc.call_args.args[1], {"p_approval_id": str(approval_id), "p_decision": "approve"})


if __name__ == "__main__":
    unittest.main()
