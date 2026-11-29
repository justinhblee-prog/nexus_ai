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
CHANNEL_ID = "33333333-3333-4333-8333-333333333333"


class HostedJobPlatformVariantApiTests(unittest.TestCase):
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

    def request(self):
        path = f"/api/hosted/workspaces/{WORKSPACE_ID}/jobs"
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "POST", "scheme": "https", "path": path,
            "raw_path": path.encode(), "query_string": b"", "headers": [],
            "server": ("testserver", 443), "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "owner"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def catalog(self):
        return [
            {"id": "youtube", "adapter_ready": True},
            {"id": "tiktok", "adapter_ready": True},
            {"id": "instagram", "adapter_ready": False},
            {"id": "facebook", "adapter_ready": False},
            {"id": "linkedin", "adapter_ready": False},
        ]

    def test_job_creation_uses_atomic_rpc_for_selected_connected_platforms(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        expected = {"job_id": "44444444-4444-4444-8444-444444444444", "topic": "topic"}
        client.rpc.return_value = expected
        req = self.api.HostedJobCreateReq(
            channel_id=CHANNEL_ID, topic=" topic ",
            platform_ids=["youtube", "tiktok"],
            platform_locales={"youtube": "en-US", "tiktok": "ja-JP"},
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            result = self.api.hosted_create_job(WORKSPACE_ID, req, self.request())
        self.assertEqual(result, {"job": expected})
        client.rpc.assert_called_once_with("create_hosted_shorts_job", {
            "p_workspace_id": WORKSPACE_ID,
            "p_channel_id": CHANNEL_ID,
            "p_topic": "topic",
            "p_title": "",
            "p_script": "",
            "p_platform_ids": ["youtube", "tiktok"],
            "p_platform_locales": {"youtube": "en-US", "tiktok": "ja-JP"},
        })
        client.insert.assert_not_called()

    def test_legacy_job_request_defaults_to_selected_channel_platform(self):
        client = Mock()
        client.select.return_value = [{"role": "editor"}]
        client.rpc.return_value = {"job_id": "44444444-4444-4444-8444-444444444444"}
        req = self.api.HostedJobCreateReq(channel_id=CHANNEL_ID, topic="topic")
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            self.api.hosted_create_job(WORKSPACE_ID, req, self.request())
        self.assertIsNone(client.rpc.call_args.args[1]["p_platform_ids"])
        self.assertEqual(client.rpc.call_args.args[1]["p_platform_locales"], {})

    def test_duplicate_platforms_are_rejected_before_rpc(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        req = self.api.HostedJobCreateReq(
            channel_id=CHANNEL_ID, topic="topic",
            platform_ids=["youtube", "youtube"],
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_job(WORKSPACE_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

    def test_unready_platform_is_rejected_before_rpc(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        req = self.api.HostedJobCreateReq(
            channel_id=CHANNEL_ID, topic="topic", platform_ids=["instagram"]
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_job(WORKSPACE_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()


    def test_platform_locale_must_be_valid_and_match_selected_platform(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        invalid = self.api.HostedJobCreateReq(
            channel_id=CHANNEL_ID, topic="topic",
            platform_ids=["youtube"], platform_locales={"youtube": "not a locale"},
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_job(WORKSPACE_ID, invalid, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

        mismatch = self.api.HostedJobCreateReq(
            channel_id=CHANNEL_ID, topic="topic",
            platform_ids=["youtube"], platform_locales={"tiktok": "ja-JP"},
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_job(WORKSPACE_ID, mismatch, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

    def test_variant_preview_is_workspace_authorized_and_signed(self):
        client = Mock()
        client.select.side_effect = [
            [{"job_id": "44444444-4444-4444-8444-444444444444", "workspace_id": WORKSPACE_ID}],
            [{"role": "owner"}],
            [{
                "variant_id": "55555555-5555-4555-8555-555555555555",
                "platform_id": "youtube", "status": "review_pending",
                "metadata": {"width": 1080, "height": 1920},
                "failure_code": None, "storage_key": WORKSPACE_ID + "/44444444-4444-4444-8444-444444444444/" + "a" * 32 + ".mp4",
                "updated_at": "2026-11-30T00:00:00Z",
            }],
        ]
        admin = Mock()
        admin.create_signed_url.return_value = "https://private.example/signed"
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
            result = self.api.hosted_job_platform_variants(
                "44444444-4444-4444-8444-444444444444", self.request()
            )
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["platform_id"], "youtube")
        self.assertEqual(result["items"][0]["signed_url"], "https://private.example/signed")
        admin.create_signed_url.assert_called_once()

    def test_variant_preview_rejects_non_member_before_reading_variants(self):
        client = Mock()
        client.select.side_effect = [
            [{"job_id": "44444444-4444-4444-8444-444444444444", "workspace_id": WORKSPACE_ID}],
            [],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_job_platform_variants(
                    "44444444-4444-4444-8444-444444444444", self.request()
                )
        self.assertEqual(raised.exception.status_code, 404)
        self.assertEqual(client.select.call_count, 2)


    def test_approve_and_reject_use_one_atomic_job_variant_review_rpc(self):
        job_id = "44444444-4444-4444-8444-444444444444"
        for decision, route in [
            ("approve", self.api.hosted_approve_job),
            ("reject", self.api.hosted_reject_job),
        ]:
            client = Mock()
            client.rpc.return_value = {
                "job": {"job_id": job_id, "approval_status": "approved" if decision == "approve" else "rejected"},
                "decision": decision,
                "variant_count": 2,
                "variant_status_sync": "complete",
            }
            with patch.object(self.api, "_hosted_rest_client", return_value=client):
                result = route(job_id, self.request())
            self.assertEqual(result["variant_count"], 2)
            self.assertEqual(result["variant_status_sync"], "complete")
            client.rpc.assert_called_once_with("review_hosted_shorts_job", {
                "p_job_id": job_id,
                "p_decision": decision,
            })
            client.select.assert_not_called()
            client.update.assert_not_called()

    def test_atomic_review_rpc_conflict_is_reported_as_409(self):
        client = Mock()
        client.rpc.return_value = {"error": "not_reviewable"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_approve_job(
                    "44444444-4444-4444-8444-444444444444", self.request()
                )
        self.assertEqual(raised.exception.status_code, 409)

if __name__ == "__main__":
    unittest.main()
