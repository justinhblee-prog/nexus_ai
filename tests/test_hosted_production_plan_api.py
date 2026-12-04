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


class HostedProductionPlanApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env_patch = patch.dict(
            os.environ,
            {
                "NEXUS_API_PASSWORD": "unit-test-password-12",
                "NEXUS_SESSION_SECRET": "s" * 48,
                "NEXUS_HOSTED_AUTH_ENABLED": "true",
                "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
                "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key",
            },
        )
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
        return Request(
            {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": "POST",
                "scheme": "https",
                "path": f"/api/hosted/workspaces/{WORKSPACE_ID}/production-plan",
                "raw_path": f"/api/hosted/workspaces/{WORKSPACE_ID}/production-plan".encode(),
                "query_string": b"",
                "headers": [],
                "server": ("testserver", 443),
                "client": ("127.0.0.1", 12345),
                "state": {
                    "hosted_user": {"user_id": USER_ID, "role": "owner"},
                    "hosted_access_token": "verified.user.jwt",
                },
            }
        )

    def test_calculates_hybrid_plan_for_selected_sites_without_writing_jobs(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        req = self.api.HostedProductionPlanReq(
            platform_ids=["youtube", "tiktok", "instagram", "facebook", "linkedin", "x"],
        )
        # Unknown platforms are rejected before a plan can be returned.
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(
                self.api,
                "get_social_platform_catalog",
                return_value=[
                    {
                        "id": "youtube",
                        "label": "YouTube",
                        "adapter_ready": True,
                        "connectable": True,
                        "status": "ready",
                    },
                    {
                        "id": "tiktok",
                        "label": "TikTok",
                        "adapter_ready": True,
                        "connectable": False,
                        "status": "setup_required",
                    },
                    {
                        "id": "instagram",
                        "label": "Instagram",
                        "adapter_ready": False,
                        "connectable": False,
                        "status": "coming_soon",
                    },
                    {
                        "id": "facebook",
                        "label": "Facebook",
                        "adapter_ready": False,
                        "connectable": False,
                        "status": "coming_soon",
                    },
                    {
                        "id": "linkedin",
                        "label": "LinkedIn",
                        "adapter_ready": False,
                        "connectable": False,
                        "status": "coming_soon",
                    },
                ],
            ),
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_production_plan(WORKSPACE_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.insert.assert_not_called()

        req = self.api.HostedProductionPlanReq(
            platform_ids=["youtube", "tiktok", "instagram", "facebook", "linkedin"],
        )
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(
                self.api,
                "get_social_platform_catalog",
                return_value=[
                    {
                        "id": "youtube",
                        "label": "YouTube",
                        "adapter_ready": True,
                        "connectable": True,
                        "status": "ready",
                    },
                    {
                        "id": "tiktok",
                        "label": "TikTok",
                        "adapter_ready": True,
                        "connectable": False,
                        "status": "setup_required",
                    },
                    {
                        "id": "instagram",
                        "label": "Instagram",
                        "adapter_ready": False,
                        "connectable": False,
                        "status": "coming_soon",
                    },
                    {
                        "id": "facebook",
                        "label": "Facebook",
                        "adapter_ready": False,
                        "connectable": False,
                        "status": "coming_soon",
                    },
                    {
                        "id": "linkedin",
                        "label": "LinkedIn",
                        "adapter_ready": False,
                        "connectable": False,
                        "status": "coming_soon",
                    },
                ],
            ),
        ):
            result = self.api.hosted_production_plan(WORKSPACE_ID, req, self.request())
        self.assertEqual(result["daily_target"], 30)
        self.assertEqual(result["original_content_count"], 13)
        self.assertEqual(result["adapted_variant_count"], 17)
        self.assertEqual(result["mix_strategy"], "dynamic_destination_count")
        self.assertEqual(set(result["site_targets"].values()), {6})
        self.assertTrue(result["site_minimums_satisfied"])
        self.assertEqual(result["execution_status"], "plan_only")
        self.assertEqual(result["publishing_status"], "requires_human_approval")
        self.assertFalse(result["platforms"][2]["adapter_ready"])
        client.insert.assert_not_called()
        client.update.assert_not_called()

    def test_rejects_duplicate_platform_ids(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        req = self.api.HostedProductionPlanReq(platform_ids=["youtube", "youtube"])
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(
                self.api,
                "get_social_platform_catalog",
                return_value=[
                    {
                        "id": "youtube",
                        "label": "YouTube",
                        "adapter_ready": True,
                        "connectable": True,
                        "status": "ready",
                    },
                ],
            ),
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_production_plan(WORKSPACE_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 422)

    def test_invalid_workspace_is_rejected_before_database_access(self):
        client_factory = Mock()
        req = self.api.HostedProductionPlanReq(platform_ids=["youtube"])
        with patch.object(self.api, "_hosted_rest_client", client_factory):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_production_plan("invalid", req, self.request())
        self.assertEqual(raised.exception.status_code, 404)
        client_factory.assert_not_called()


if __name__ == "__main__":
    unittest.main()
