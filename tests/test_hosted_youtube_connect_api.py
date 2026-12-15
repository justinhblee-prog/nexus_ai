import importlib
import os
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import HTTPException
from starlette.requests import Request


USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"


class HostedYouTubeConnectApiTests(unittest.TestCase):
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
        path = f"/api/hosted/workspaces/{WORKSPACE_ID}/youtube/connect"
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "POST", "scheme": "https", "path": path,
            "raw_path": path.encode(), "query_string": b"", "headers": [],
            "server": ("testserver", 443), "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def test_editor_is_rejected_before_oauth_state_or_admin_storage(self):
        client = Mock()
        client.select.return_value = [{"role": "editor"}]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "SupabaseAdminRestClient") as admin, \
             patch.object(self.api, "create_oauth_state") as create_state:
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_youtube_connect(WORKSPACE_ID, self.request())
        self.assertEqual(raised.exception.status_code, 403)
        create_state.assert_not_called()
        admin.assert_not_called()

    def test_owner_gets_google_authorization_url_and_short_lived_hashed_pkce_state(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        admin = Mock()
        config = Mock()
        config.app_url = "https://nexus.example.test"
        config.redirect_uri = "https://api.example.test/api/hosted/youtube/callback"
        config.authorization_url.return_value = "https://accounts.google.com/o/oauth2/v2/auth?state=raw-state"
        now = datetime(2026, 12, 15, 0, 0, tzinfo=timezone.utc)
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "GoogleOAuthConfig") as config_factory, \
             patch.object(self.api, "SupabaseAdminRestClient", return_value=admin), \
             patch.object(self.api, "create_oauth_state", return_value=("raw-state", "state-hash")) as create_state, \
             patch.object(self.api, "create_pkce_pair", return_value=("pkce-verifier", "pkce-challenge")) as create_pkce, \
             patch.object(self.api, "datetime") as clock:
            config_factory.from_env.return_value = config
            clock.now.return_value = now
            result = self.api.hosted_youtube_connect(WORKSPACE_ID, self.request())

        self.assertEqual(result["authorization_url"], config.authorization_url.return_value)
        create_state.assert_called_once_with()
        create_pkce.assert_called_once_with()
        config.authorization_url.assert_called_once_with("raw-state", "pkce-challenge")
        args = admin.store_oauth_state.call_args.args
        self.assertEqual(args[:6], (
            "state-hash", USER_ID, WORKSPACE_ID,
            config.redirect_uri, config.app_url + "/signup", "pkce-verifier",
        ))
        expiry = datetime.fromisoformat(args[6])
        self.assertEqual(expiry, now + timedelta(minutes=5))

    def test_admin_role_is_also_allowed(self):
        client = Mock()
        client.select.return_value = [{"role": "admin"}]
        config = Mock(app_url="https://nexus.example.test", redirect_uri="https://api.example.test/api/hosted/youtube/callback")
        config.authorization_url.return_value = "https://accounts.google.com/o/oauth2/v2/auth"
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "GoogleOAuthConfig") as config_factory, \
             patch.object(self.api, "SupabaseAdminRestClient"), \
             patch.object(self.api, "create_oauth_state", return_value=("state", "hash")), \
             patch.object(self.api, "create_pkce_pair", return_value=("verifier", "challenge")):
            config_factory.from_env.return_value = config
            result = self.api.hosted_youtube_connect(WORKSPACE_ID, self.request())
        self.assertEqual(result["authorization_url"], config.authorization_url.return_value)


    def test_workspace_connect_button_calls_matching_hosted_youtube_route(self):
        workspace = (Path(__file__).resolve().parents[1] / "workspace.html").read_text(encoding="utf-8")
        self.assertIn("$('connect-youtube').onclick=()=>startSocialConnect('youtube',$('connect-youtube'))", workspace)
        self.assertIn("'/api/hosted/workspaces/'+encodeURIComponent(active.workspace_id)+'/'+encodeURIComponent(provider)+'/connect'", workspace)
        self.assertIn("if(provider!=='youtube'||!['owner','admin'].includes(active.member_role))", workspace)
        self.assertIn("target.protocol!=='https:'||!allowed.includes(target.hostname)||target.username||target.password", workspace)
        self.assertIn("['accounts.google.com']", workspace)
        self.assertIn("button.removeAttribute('aria-busy')", workspace)


if __name__ == "__main__":
    unittest.main()
