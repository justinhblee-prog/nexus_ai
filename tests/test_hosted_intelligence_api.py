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


class HostedGlobalIntelligenceApiTests(unittest.TestCase):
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
        path = f"/api/hosted/workspaces/{WORKSPACE_ID}/intelligence"
        return Request({
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "https",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "headers": [],
            "server": ("testserver", 443),
            "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def test_route_requires_workspace_membership_before_reading_shared_trends(self):
        client = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", side_effect=HTTPException(status_code=403)
        ), patch.object(self.api, "read_shared_trends") as read:
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_global_intelligence(WORKSPACE_ID, self.request())
        self.assertEqual(raised.exception.status_code, 403)
        read.assert_not_called()

    def test_route_maps_real_provider_scores_and_ranks_without_fabricating_metrics(self):
        client = Mock()
        rows = [{
            "topic": "AI workflow agents",
            "region": "KR",
            "rank_no": 4,
            "source_name": "Google Trends",
            "source_url": "https://trends.example.test/ai",
            "source_score": 73,
            "source_score_label": "interest index",
            "rank_scope": "same_region_and_source",
            "source_status": "success",
            "growth_pct": None,
            "created_at": "2026-12-03T00:00:00Z",
        }]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ), patch.object(self.api, "read_shared_trends", return_value={"items": rows, "scan": {"status": "success"}}) as read:
            result = self.api.hosted_workspace_global_intelligence(WORKSPACE_ID, self.request(), limit=10)
        read.assert_called_once_with(client, limit=10, period_type="daily")
        self.assertEqual(result["scope"], "shared_public_signals")
        self.assertEqual(result["trends"][0]["country_code"], "KR")
        self.assertEqual(result["trends"][0]["source"], "Google Trends")
        self.assertEqual(result["trends"][0]["source_score"], 73)
        self.assertEqual(result["trends"][0]["source_rank"], 4)
        self.assertEqual(result["trends"][0]["rank_scope"], "same_region_and_source")
        self.assertEqual(result["trends"][0]["source_status"], "success")
        self.assertEqual(result["trends"][0]["category"], "")
        self.assertIsNone(result["trends"][0]["velocity_pct"])
        self.assertIsNone(result["trends"][0]["reach_estimate"])

    def test_route_rejects_out_of_range_limit_before_database_access(self):
        with patch.object(self.api, "_hosted_rest_client") as make_client:
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_global_intelligence(WORKSPACE_ID, self.request(), limit=501)
        self.assertEqual(raised.exception.status_code, 422)
        make_client.assert_not_called()


if __name__ == "__main__":
    unittest.main()
