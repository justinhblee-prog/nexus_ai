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

    def payload(self):
        return self.api.HostedWorkspacePreferencesReq(
            layout="global", theme="runwayml", accent="#c9ccd1",
            card="glass", density="compact", font="system", chart="compact",
        )

    def test_get_returns_safe_defaults_when_no_saved_row_exists(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], []]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_preferences_get(WORKSPACE_ID, self.request())
        self.assertEqual(result["storage"], "server")
        self.assertFalse(result["configured"])
        self.assertEqual(result["settings"]["layout"], "intelligence")
        self.assertEqual(result["settings"]["theme"], "spotify")
        self.assertEqual(result["settings"]["accent"], "#1ed760")
        client.select.assert_called_with("workspace_preferences", {
            "select": "layout,theme,accent,card,density,font,chart,updated_at",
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
        self.assertEqual(inserted["theme"], "charcoal")
        self.assertEqual(inserted["accent"], "#c9ccd1")
        self.assertEqual(result["settings"]["theme"], "runwayml")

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

    def test_get_migrates_legacy_theme_row_to_current_visual_theme(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [{
            "layout": "global", "theme": "navy", "accent": "#4d8dff",
            "card": "rounded", "density": "comfortable", "font": "pretendard",
            "chart": "expanded", "updated_at": "2026-12-03T10:00:00Z",
        }]]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_preferences_get(WORKSPACE_ID, self.request())
        self.assertEqual(result["settings"]["theme"], "spotify")
        self.assertEqual(result["settings"]["accent"], "#1ed760")

    def test_palette_accent_identifies_theme_even_when_legacy_theme_is_stale(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [{
            "layout": "global", "theme": "navy", "accent": "#e60023",
            "card": "rounded", "density": "comfortable", "font": "pretendard",
            "chart": "expanded", "updated_at": "2026-12-03T10:00:00Z",
        }]]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_preferences_get(WORKSPACE_ID, self.request())
        self.assertEqual(result["settings"]["theme"], "pinterest")
        self.assertEqual(result["settings"]["accent"], "#e60023")
    def test_put_rejects_invalid_accent_and_layout(self):
        with self.assertRaises(Exception):
            self.api.HostedWorkspacePreferencesReq(layout="unknown")
        with self.assertRaises(Exception):
            self.api.HostedWorkspacePreferencesReq(accent="red")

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
