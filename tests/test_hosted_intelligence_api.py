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
        cls.stubs["trend_radar"].MARKET_REGIONS = tuple((code,) for code in ("KR", "US", "JP", "GB"))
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
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "GET", "scheme": "https",
            "path": f"/api/hosted/workspaces/{WORKSPACE_ID}/intelligence",
            "raw_path": f"/api/hosted/workspaces/{WORKSPACE_ID}/intelligence".encode(),
            "query_string": b"", "headers": [],
            "server": ("testserver", 443), "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def test_member_gets_source_attributed_snapshot_without_synthetic_metrics(self):
        client = Mock()
        source_rows = {
            "items": [{
                "topic": "AI agents", "region": "KR", "category": "Technology",
                "source_name": "Google Trends", "source_url": "https://example.test/trends",
                "source_score": 0, "source_score_label": "Trends index",
                "rank_no": 2, "growth_pct": -3.5,
                "created_at": "2026-12-03T10:00:00Z",
            }],
            "scan": {"completed_at": "2026-12-03T10:01:00Z"},
            "country_coverage": [{"country_code": "KR", "status": "success"}],
        }
        request = self.request()
        with patch.object(
            self.api, "hosted_workspace_trends", return_value=source_rows
        ) as read_trends:
            result = self.api.hosted_workspace_global_intelligence(WORKSPACE_ID, request, limit=100)

        read_trends.assert_called_once_with(WORKSPACE_ID, request, period="daily")
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["trends"][0]["country_code"], "KR")
        self.assertEqual(result["trends"][0]["source_score"], 0)
        self.assertEqual(result["trends"][0]["source_rank"], 2)
        self.assertEqual(result["trends"][0]["velocity_pct"], -3.5)
        self.assertIsNone(result["trends"][0]["reach_estimate"])
        self.assertEqual(result["scope"], "shared_public_signals")
        self.assertEqual(result["scan"]["completed_at"], "2026-12-03T10:01:00Z")

    def test_non_member_is_rejected_before_shared_trend_read(self):
        client = Mock()
        with patch.object(
            self.api, "hosted_workspace_trends", side_effect=HTTPException(status_code=403)
        ) as read_trends:
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_global_intelligence(WORKSPACE_ID, self.request())
        self.assertEqual(raised.exception.status_code, 403)
        read_trends.assert_called_once()


    def test_on_demand_public_feed_scope_is_preserved_for_empty_shared_store(self):
        source_rows = {
            "items": [{
                "topic": "Open source models", "region": "US", "source_name": "Hacker News",
                "source_url": "https://example.test/hn", "source_score": 42, "rank_no": 1,
                "scope": "on_demand_public_feeds",
            }],
            "scope": "on_demand_public_feeds",
            "fallback_scan": {"status": "partial"},
            "fallback_regions": ["US"],
        }
        with patch.object(self.api, "hosted_workspace_trends", return_value=source_rows):
            result = self.api.hosted_workspace_global_intelligence(WORKSPACE_ID, self.request())
        self.assertEqual(result["scope"], "on_demand_public_feeds")
        self.assertEqual(result["trends"][0]["scope"], "on_demand_public_feeds")
        self.assertEqual(result["fallback_regions"], ["US"])
        self.assertEqual(result["scan"]["status"], "partial")
    def test_hosted_static_routes_expose_only_the_two_radar_assets(self):
        paths = {getattr(route, "path", None) for route in self.api.app.routes}
        self.assertIn("/frontend/global-intelligence.js", paths)
        self.assertIn("/frontend/global-intelligence.css", paths)

    def test_limit_is_bounded(self):
        with patch.object(self.api, "_hosted_rest_client") as rest_client:
            for limit in (0, 101):
                with self.assertRaises(HTTPException) as raised:
                    self.api.hosted_workspace_global_intelligence(WORKSPACE_ID, self.request(), limit=limit)
                self.assertEqual(raised.exception.status_code, 422)
        rest_client.assert_not_called()
