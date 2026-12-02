import importlib
import os
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
from starlette.requests import Request
from supabase_rest import SupabaseRestError

USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"


class HostedWorkspacePreferencesApiTests(unittest.TestCase):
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

    def request(self, role="authenticated"):
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "GET", "scheme": "https",
            "path": f"/api/hosted/workspaces/{WORKSPACE_ID}/preferences",
            "raw_path": f"/api/hosted/workspaces/{WORKSPACE_ID}/preferences".encode(),
            "query_string": b"", "headers": [], "server": ("testserver", 443),
            "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": role},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def payload(self, dashboard_widgets=None):
        return self.api.HostedWorkspacePreferencesReq(
            layout="global", theme="charcoal", accent="#9b87f5",
            card="glass", density="compact", font="system", chart="compact",
            dashboard_widgets=dashboard_widgets or {},
            dashboard_widget_sizes={},
        )

    def test_live_public_trend_fallback_is_enabled_by_default_for_empty_shared_markets(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        shared = {
            "items": [],
            "market_summary": {"KR": {"fresh_signal_count": 0, "signal_count": 0}},
            "country_coverage": [{"region": "KR"}],
        }
        snapshot = {
            "items": [{"region": "KR", "topic": "Live public signal", "rank_no": 1,
                       "source_name": "Google Trends KR", "source_url": "https://trends.google.com/"}],
            "market_summary": {"KR": {"signal_count": 1, "fresh_signal_count": 1,
                                       "coverage_status": "observed"}},
            "country_coverage": [{"region": "KR", "signal_count": 1, "coverage_status": "observed"}],
            "scan": {"status": "success"},
        }
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NEXUS_TREND_ON_DEMAND_ENABLED", None)
            with patch.object(self.api, "_hosted_rest_client", return_value=client), \
                 patch.object(self.api, "read_shared_trends", return_value=shared), \
                 patch.object(self.api.trend_radar, "fetch_public_trend_snapshot", return_value=snapshot, create=True) as fetch:
                result = self.api.hosted_workspace_trends(WORKSPACE_ID, self.request(), "daily")
        fetch.assert_called_once_with(period_type="daily")
        self.assertEqual(result["scope"], "on_demand_public_feeds")
        self.assertEqual(result["items"][0]["topic"], "Live public signal")
        self.assertEqual(result["global_summary"]["observed_signal_count"], 1)
        self.assertEqual(result["global_summary"]["observed_market_count"], 1)
        self.assertEqual(result["global_summary"]["observed_region_codes"], ["KR"])
        self.assertEqual(result["category_summary"][0]["category"], "Unclassified")
        self.assertEqual(result["category_summary"][0]["signal_count"], 1)

    def test_live_public_trend_fallback_can_be_disabled_explicitly(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        shared = {"items": [], "market_summary": {}, "country_coverage": []}
        with patch.dict(os.environ, {"NEXUS_TREND_ON_DEMAND_ENABLED": "false"}), \
             patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "read_shared_trends", return_value=shared), \
             patch.object(self.api.trend_radar, "fetch_public_trend_snapshot", create=True) as fetch:
            result = self.api.hosted_workspace_trends(WORKSPACE_ID, self.request(), "daily")
        fetch.assert_not_called()
        self.assertEqual(result, shared)

    def test_get_returns_safe_defaults_when_no_saved_row_exists(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], []]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_preferences_get(WORKSPACE_ID, self.request())
        self.assertEqual(result["storage"], "server")
        self.assertFalse(result["configured"])
        self.assertEqual(result["settings"]["layout"], "intelligence")
        client.select.assert_called_with("workspace_preferences", {
            "select": "layout,theme,accent,card,density,font,chart,dashboard_widgets,dashboard_widget_sizes,updated_at",
            "workspace_id": f"eq.{WORKSPACE_ID}",
            "user_id": f"eq.{USER_ID}",
            "limit": "1",
        })

    def test_put_inserts_for_verified_user_and_workspace(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], []]
        client.insert.return_value = [{"layout": "global"}]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_preferences_put(WORKSPACE_ID, self.payload(), self.request())
        self.assertTrue(result["saved"])
        self.assertEqual(result["storage"], "server")
        inserted = client.insert.call_args.args[1]
        self.assertEqual(inserted["workspace_id"], WORKSPACE_ID)
        self.assertEqual(inserted["user_id"], USER_ID)
        self.assertEqual(inserted["layout"], "global")
        self.assertEqual(inserted["accent"], "#9b87f5")

    def test_put_updates_existing_row_without_changing_owner_scope(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [{"layout": "creator"}]]
        client.update.return_value = [{"layout": "global"}]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_preferences_put(WORKSPACE_ID, self.payload(), self.request())
        self.assertTrue(result["saved"])
        client.update.assert_called_once()
        self.assertEqual(client.update.call_args.args[1], {
            "workspace_id": f"eq.{WORKSPACE_ID}",
            "user_id": f"eq.{USER_ID}",
        })

    def test_put_rejects_invalid_accent_and_layout(self):
        with self.assertRaises(Exception):
            self.api.HostedWorkspacePreferencesReq(layout="unknown")
        with self.assertRaises(Exception):
            self.api.HostedWorkspacePreferencesReq(accent="red")


    def test_put_persists_theme_scoped_dashboard_widgets(self):
        config = {
            "spotify": ["market", "signals", "queue"],
            "pinterest": ["market", "crossmarket", "category"],
        }
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], []]
        client.insert.return_value = [{"layout": "global"}]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_preferences_put(
                WORKSPACE_ID, self.payload(config), self.request()
            )
        self.assertTrue(result["saved"])
        self.assertEqual(client.insert.call_args.args[1]["dashboard_widgets"], config)
        self.assertEqual(result["settings"]["dashboard_widgets"], config)

    def test_put_rejects_unknown_theme_widget_and_duplicate_widget_ids(self):
        invalid_configs = [
            {"unknown": ["market"]},
            {"spotify": ["not-a-widget"]},
            {"spotify": ["market", "market"]},
            {"spotify": ["market", {"bad": "type"}]},
        ]
        for config in invalid_configs:
            with self.subTest(config=config):
                client = Mock()
                with patch.object(self.api, "_hosted_rest_client", return_value=client):
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_workspace_preferences_put(
                            WORKSPACE_ID, self.payload(config), self.request()
                        )
                self.assertEqual(raised.exception.status_code, 422)
                client.select.assert_not_called()

    def test_put_persists_theme_scoped_widget_sizes(self):
        sizes = {"spotify": {"market": "wide", "signals": "compact"}, "apple": {"analytics": "medium"}}
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], []]
        client.insert.return_value = [{"layout": "global"}]
        payload = self.payload()
        payload.dashboard_widget_sizes = sizes
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_preferences_put(WORKSPACE_ID, payload, self.request())
        self.assertEqual(client.insert.call_args.args[1]["dashboard_widget_sizes"], sizes)
        self.assertEqual(result["settings"]["dashboard_widget_sizes"], sizes)

    def test_put_rejects_unknown_widget_size_or_size_value(self):
        for sizes in (
            {"unknown": {"market": "wide"}},
            {"spotify": {"not-a-widget": "wide"}},
            {"spotify": {"market": "giant"}},
            {"spotify": {"market": ["wide"]}},
            {"spotify": ["wide"]},
        ):
            with self.subTest(sizes=sizes):
                client = Mock()
                payload = self.payload()
                payload.dashboard_widget_sizes = sizes
                with patch.object(self.api, "_hosted_rest_client", return_value=client):
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_workspace_preferences_put(WORKSPACE_ID, payload, self.request())
                self.assertEqual(raised.exception.status_code, 422)
                client.select.assert_not_called()

    def test_missing_migration_fails_closed_with_actionable_status(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], SupabaseRestError(404, "missing relation")]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_preferences_get(WORKSPACE_ID, self.request())
        self.assertEqual(raised.exception.status_code, 503)
        self.assertIn("마이그레이션", raised.exception.detail)

    def test_invalid_workspace_is_rejected_before_database_access(self):
        with patch.object(self.api, "_hosted_rest_client") as make_client:
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_preferences_get("invalid", self.request())
        self.assertEqual(raised.exception.status_code, 404)
        make_client.assert_not_called()


if __name__ == "__main__":
    unittest.main()
