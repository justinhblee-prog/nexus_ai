"""HTTP-contract tests for the hosted Instagram Reels endpoints."""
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


def _variant(**overrides):
    value = {
        "variant_id": VARIANT_ID, "workspace_id": WORKSPACE_ID, "job_id": JOB_ID,
        "platform_id": "instagram", "target_channel_id": CHANNEL_ID, "status": "approved",
        "storage_key": f"{WORKSPACE_ID}/{JOB_ID}/0123456789abcdef0123456789abcdef.mp4",
        "locale": "ko-KR",
        "metadata": {"content": {"title": "릴스", "description": "설명", "hashtags": ["nexus"]}},
    }
    value.update(overrides)
    return value


class HostedInstagramApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env_patch = patch.dict(os.environ, {
            "NEXUS_API_PASSWORD": "unit-test-password-12",
            "NEXUS_SESSION_SECRET": "s" * 48,
            "NEXUS_HOSTED_AUTH_ENABLED": "true",
            "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
            "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key",
            "NEXUS_INSTAGRAM_APP_ID": "1234567890",
            "NEXUS_INSTAGRAM_APP_SECRET": "secret",
            "NEXUS_INSTAGRAM_OAUTH_REDIRECT_URI": "https://app.example.test/api/hosted/instagram/callback",
            "NEXUS_HOSTED_APP_URL": "https://app.example.test",
            "NEXUS_INSTAGRAM_PUBLISH_ENABLED": "true",
        })
        cls.env_patch.start()
        cls.module_patch = patch.dict(sys.modules, {
            name: types.ModuleType(name) for name in ("video_maker", "yt_uploader", "trend_radar")
        })
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def request(self, path="/api/hosted/x", method="GET"):
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": method, "scheme": "https", "path": path, "raw_path": path.encode(),
            "query_string": b"", "headers": [], "server": ("testserver", 443),
            "client": ("127.0.0.1", 1), "state": {
                "hosted_user": {"user_id": USER_ID, "role": "owner"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def context_client(self, role="owner", variant=None, scopes=None):
        client = Mock()
        client.select.side_effect = [
            [{"role": role}],
            [variant or _variant()],
            [{"job_id": JOB_ID, "approval_status": "approved"}],
            [{"channel_id": CHANNEL_ID, "connection_id": CONNECTION_ID}],
            [{"connection_id": CONNECTION_ID, "provider": "instagram", "provider_account_id": "1789",
              "display_name": "@nexus", "status": "connected",
              "scopes": scopes or ["instagram_business_basic", "instagram_business_content_publish"]}],
        ]
        return client

    def publish_req(self, **overrides):
        body = {
            "consent_confirmed": True, "public_visibility_acknowledged": True,
            "preview_sha256": "0" * 64, "description": "설명", "hashtags": ["nexus"],
            "idempotency_key": "nexus-ig-0123456789abcdef",
        }
        body.update(overrides)
        return self.api.HostedInstagramReelsPublishReq(**body)

    def test_connect_requires_owner_or_admin(self):
        client = Mock()
        client.select.return_value = [{"role": "editor"}]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_instagram_connect(WORKSPACE_ID, self.request(method="POST"))
        self.assertEqual(ctx.exception.status_code, 403)

    def test_connect_returns_instagram_authorization_url(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        admin = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
            result = self.api.hosted_instagram_connect(WORKSPACE_ID, self.request(method="POST"))
        self.assertTrue(result["authorization_url"].startswith("https://www.instagram.com/oauth/authorize?"))
        self.assertEqual(admin.store_oauth_state.call_args.kwargs["provider"], "instagram")

    def test_publish_requires_both_consents(self):
        for field in ("consent_confirmed", "public_visibility_acknowledged"):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_instagram_publish(WORKSPACE_ID, VARIANT_ID, self.publish_req(**{field: False}), self.request(method="POST"))
            self.assertEqual(ctx.exception.status_code, 400)

    def test_publish_rejects_changed_preview(self):
        with patch.object(self.api, "_hosted_rest_client", return_value=self.context_client()):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_instagram_publish(WORKSPACE_ID, VARIANT_ID, self.publish_req(), self.request(method="POST"))
        self.assertEqual(ctx.exception.status_code, 409)

    def test_unapproved_variant_cannot_be_previewed(self):
        client = self.context_client(variant=_variant(status="pending_review"))
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_instagram_publish_preview(WORKSPACE_ID, VARIANT_ID, self.request())
        self.assertEqual(ctx.exception.status_code, 409)

    def test_missing_publish_scope_blocks_preview(self):
        client = self.context_client(scopes=["instagram_business_basic"])
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_instagram_publish_preview(WORKSPACE_ID, VARIANT_ID, self.request())
        self.assertEqual(ctx.exception.status_code, 409)

    def test_publish_starts_delivery_with_reviewed_snapshot(self):
        snapshot = self.api.build_instagram_reels_consent_snapshot(_variant(), CONNECTION_ID)
        admin = Mock()
        admin.create_signed_url.return_value = "https://example-project.supabase.co/storage/v1/object/sign/nexus-shorts/a.mp4?token=x"
        with patch.object(self.api, "_hosted_rest_client", return_value=self.context_client()), \
             patch.object(self.api, "SupabaseAdminRestClient", return_value=admin), \
             patch.object(self.api, "resolve_instagram_access_token",
                          return_value={"access_token": "tok", "granted_scopes": ["instagram_business_content_publish"]}), \
             patch.object(self.api, "fetch_publishing_quota", return_value={"quota_usage": 1, "quota_total": 100}), \
             patch.object(self.api, "start_instagram_reels_delivery",
                          return_value={"delivery_id": "d", "status": "container_created", "publicly_published": False}) as start:
            result = self.api.hosted_instagram_publish(
                WORKSPACE_ID, VARIANT_ID, self.publish_req(preview_sha256=snapshot["content_sha256"]), self.request(method="POST"))
        self.assertEqual(result["status"], "container_created")
        kwargs = start.call_args.kwargs
        self.assertEqual(kwargs["ig_user_id"], "1789")
        self.assertEqual(kwargs["consent_user_id"], USER_ID)
        self.assertEqual(kwargs["verified_url_prefix"], "https://example-project.supabase.co/storage/v1/object/sign/nexus-shorts/")
        self.assertEqual(kwargs["caption"], "설명\n\n#nexus")

    def test_publish_disabled_by_operator(self):
        snapshot = self.api.build_instagram_reels_consent_snapshot(_variant(), CONNECTION_ID)
        with patch.dict(os.environ, {"NEXUS_INSTAGRAM_PUBLISH_ENABLED": "false"}), \
             patch.object(self.api, "_hosted_rest_client", return_value=self.context_client()):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_instagram_publish(
                    WORKSPACE_ID, VARIANT_ID, self.publish_req(preview_sha256=snapshot["content_sha256"]), self.request(method="POST"))
        self.assertEqual(ctx.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
