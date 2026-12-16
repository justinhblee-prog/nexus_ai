"""HTTP contract tests for the TikTok creator-inbox review endpoints.

Covers the two read-only endpoints that had no HTTP-level test:
  GET /api/hosted/workspaces/{workspace_id}/tiktok/approved-variants
  GET /api/hosted/workspaces/{workspace_id}/tiktok/variants/{variant_id}/inbox-preview
"""
import importlib
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
from starlette.requests import Request

USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
VARIANT_ID = "44444444-4444-4444-8444-444444444444"
JOB_ID = "55555555-5555-4555-8555-555555555555"
CHANNEL_ID = "66666666-6666-4666-8666-666666666666"
CONNECTION_ID = "77777777-7777-4777-8777-777777777777"
SIGNED_URL = (
    "https://example-project.supabase.co/storage/v1/object/sign/nexus-shorts/"
    "wsp/clip.mp4?token=signed"
)


def _approved_variant(**overrides):
    variant = {
        "variant_id": VARIANT_ID,
        "workspace_id": WORKSPACE_ID,
        "job_id": JOB_ID,
        "platform_id": "tiktok",
        "target_channel_id": CHANNEL_ID,
        "status": "approved",
        "storage_key": f"{WORKSPACE_ID}/{JOB_ID}/clip.mp4",
        "locale": "en-US",
        "metadata": {
            "content": {
                "title": "Reviewed TikTok title",
                "description": "Reviewed description",
                "hashtags": ["NEXUS", "#Shorts"],
            }
        },
    }
    variant.update(overrides)
    return variant


class HostedTikTokInboxApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env_patch = patch.dict(os.environ, {
            "NEXUS_API_PASSWORD": "unit-test-password-12",
            "NEXUS_SESSION_SECRET": "s" * 48,
            "NEXUS_HOSTED_AUTH_ENABLED": "true",
            "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
            "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key",
            "NEXUS_TIKTOK_VERIFIED_MEDIA_URL_PREFIX":
                "https://example-project.supabase.co/storage/v1/object/sign/nexus-shorts/",
            "NEXUS_TIKTOK_INBOX_UPLOAD_ENABLED": "true",
        })
        cls.env_patch.start()
        cls.stubs = {
            "video_maker": types.ModuleType("video_maker"),
            "yt_uploader": types.ModuleType("yt_uploader"),
            "trend_radar": types.ModuleType("trend_radar"),
        }
        cls.module_patch = patch.dict(sys.modules, cls.stubs)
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
            "method": "GET", "scheme": "https", "path": path,
            "raw_path": path.encode(), "query_string": b"", "headers": [],
            "server": ("testserver", 443), "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "owner"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def _approved_list_request(self):
        return self.request(f"/api/hosted/workspaces/{WORKSPACE_ID}/tiktok/approved-variants")

    def _preview_request(self):
        return self.request(
            f"/api/hosted/workspaces/{WORKSPACE_ID}/tiktok/variants/{VARIANT_ID}/inbox-preview"
        )

    # --- approved-variants -------------------------------------------------

    def test_approved_variant_list_is_scoped_and_reports_only_consent_ready_items(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [
                _approved_variant(),
                # Missing editable copy / media identity cannot be reviewed, so it is skipped.
                _approved_variant(
                    variant_id="88888888-8888-4888-8888-888888888888",
                    storage_key=None,
                    metadata={"content": {"title": "", "description": "", "hashtags": []}},
                ),
            ],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_tiktok_approved_inbox_variants(
                WORKSPACE_ID, self._approved_list_request()
            )
        self.assertEqual(len(result["items"]), 1)
        item = result["items"][0]
        self.assertEqual(item["variant_id"], VARIANT_ID)
        self.assertEqual(item["job_id"], JOB_ID)
        self.assertEqual(item["title"], "Reviewed TikTok title")
        self.assertEqual(item["hashtags"], ["NEXUS", "Shorts"])
        self.assertEqual(len(item["content_sha256"]), 64)
        self.assertTrue(result["inbox_upload_enabled"])

        member_query = client.select.call_args_list[0].args[1]
        self.assertEqual(member_query["workspace_id"], f"eq.{WORKSPACE_ID}")
        self.assertEqual(member_query["user_id"], f"eq.{USER_ID}")
        variant_query = client.select.call_args_list[1].args[1]
        self.assertEqual(variant_query["workspace_id"], f"eq.{WORKSPACE_ID}")
        self.assertEqual(variant_query["platform_id"], "eq.tiktok")
        self.assertEqual(variant_query["status"], "eq.approved")
        self.assertEqual(variant_query["limit"], "100")

    def test_approved_variant_list_requires_owner_or_admin(self):
        client = Mock()
        client.select.return_value = [{"role": "editor"}]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_tiktok_approved_inbox_variants(
                    WORKSPACE_ID, self._approved_list_request()
                )
        self.assertEqual(raised.exception.status_code, 403)
        self.assertEqual(client.select.call_count, 1)

    def test_approved_variant_list_discloses_the_operator_switch(self):
        client = Mock()
        client.select.side_effect = [[{"role": "admin"}], []]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.dict(os.environ, {"NEXUS_TIKTOK_INBOX_UPLOAD_ENABLED": "false"}):
            result = self.api.hosted_tiktok_approved_inbox_variants(
                WORKSPACE_ID, self._approved_list_request()
            )
        self.assertEqual(result["items"], [])
        self.assertFalse(result["inbox_upload_enabled"])

    def test_invalid_workspace_id_is_rejected_before_any_query(self):
        client = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_tiktok_approved_inbox_variants(
                    "workspace-not-scoped", self._approved_list_request()
                )
        self.assertEqual(raised.exception.status_code, 404)
        client.select.assert_not_called()

    # --- inbox-preview -----------------------------------------------------

    def _context_queries(self):
        return [
            [{"role": "owner"}],
            [_approved_variant()],
            [{"job_id": JOB_ID, "approval_status": "approved"}],
            [{"channel_id": CHANNEL_ID, "connection_id": CONNECTION_ID}],
            [{
                "connection_id": CONNECTION_ID,
                "provider": "tiktok",
                "display_name": "NEXUS TikTok",
                "status": "connected",
                "scopes": ["video.upload"],
            }],
        ]

    def test_preview_returns_the_exact_private_media_and_editable_copy(self):
        client = Mock()
        client.select.side_effect = self._context_queries()
        admin = Mock()
        admin.create_signed_url.return_value = SIGNED_URL
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "SupabaseAdminRestClient", return_value=admin), \
             patch.object(self.api.TikTokOAuthConfig, "from_env",
                          return_value=types.SimpleNamespace(inbox_upload_enabled=True)):
            result = self.api.hosted_tiktok_inbox_preview(
                WORKSPACE_ID, VARIANT_ID, self._preview_request()
            )
        self.assertEqual(result["variant_id"], VARIANT_ID)
        self.assertEqual(result["connection_id"], CONNECTION_ID)
        self.assertEqual(result["destination_account"], "NEXUS TikTok")
        self.assertEqual(result["signed_url"], SIGNED_URL)
        self.assertEqual(result["expires_in"], 900)
        self.assertTrue(result["consent_required"])
        self.assertFalse(result["publicly_published"])
        self.assertEqual(result["title"], "Reviewed TikTok title")
        self.assertEqual(result["consent_version"], "tiktok-inbox-v1")
        admin.create_signed_url.assert_called_once_with(_approved_variant()["storage_key"], 900)

    def test_preview_requires_owner_or_admin(self):
        client = Mock()
        client.select.return_value = [{"role": "viewer"}]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_tiktok_inbox_preview(
                    WORKSPACE_ID, VARIANT_ID, self._preview_request()
                )
        self.assertEqual(raised.exception.status_code, 403)

    def test_preview_requires_final_approval_on_both_variant_and_job(self):
        for overrides, expected in (
            ({"status": "review_pending"}, 409),
            ({"platform_id": "youtube"}, 409),
            ({"storage_key": None}, 409),
        ):
            client = Mock()
            queries = self._context_queries()
            queries[1] = [_approved_variant(**overrides)]
            client.select.side_effect = queries
            with patch.object(self.api, "_hosted_rest_client", return_value=client):
                with self.assertRaises(HTTPException) as raised:
                    self.api.hosted_tiktok_inbox_preview(
                        WORKSPACE_ID, VARIANT_ID, self._preview_request()
                    )
            self.assertEqual(raised.exception.status_code, expected)

    def test_preview_fails_closed_when_the_operator_switch_is_off(self):
        client = Mock()
        client.select.side_effect = self._context_queries()
        admin = Mock()
        admin.create_signed_url.return_value = SIGNED_URL
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "SupabaseAdminRestClient", return_value=admin), \
             patch.object(self.api.TikTokOAuthConfig, "from_env",
                          return_value=types.SimpleNamespace(inbox_upload_enabled=False)):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_tiktok_inbox_preview(
                    WORKSPACE_ID, VARIANT_ID, self._preview_request()
                )
        self.assertEqual(raised.exception.status_code, 409)

    def test_preview_requires_a_verified_media_url_prefix(self):
        client = Mock()
        client.select.side_effect = self._context_queries()
        admin = Mock()
        admin.create_signed_url.return_value = SIGNED_URL
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "SupabaseAdminRestClient", return_value=admin), \
             patch.object(self.api.TikTokOAuthConfig, "from_env",
                          return_value=types.SimpleNamespace(inbox_upload_enabled=True)), \
             patch.dict(os.environ, {"NEXUS_TIKTOK_VERIFIED_MEDIA_URL_PREFIX": ""}):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_tiktok_inbox_preview(
                    WORKSPACE_ID, VARIANT_ID, self._preview_request()
                )
        self.assertEqual(raised.exception.status_code, 503)

    def test_preview_never_returns_more_than_a_fifteen_minute_link(self):
        client = Mock()
        client.select.side_effect = self._context_queries()
        admin = Mock()
        admin.create_signed_url.return_value = SIGNED_URL
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "SupabaseAdminRestClient", return_value=admin), \
             patch.object(self.api.TikTokOAuthConfig, "from_env",
                          return_value=types.SimpleNamespace(inbox_upload_enabled=True)):
            result = self.api.hosted_tiktok_inbox_preview(
                WORKSPACE_ID, VARIANT_ID, self._preview_request()
            )
        self.assertLessEqual(result["expires_in"], 900)
        self.assertEqual(admin.create_signed_url.call_args.args[1], 900)


if __name__ == "__main__":
    unittest.main()
