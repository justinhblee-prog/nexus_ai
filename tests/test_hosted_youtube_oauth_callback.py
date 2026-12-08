import hashlib
import unittest
from contextlib import ExitStack
from unittest.mock import Mock, patch

from starlette.requests import Request

import api_server


USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
CONNECTION_ID = "33333333-3333-4333-8333-333333333333"
STATE = "one-time-oauth-state"


def callback_request():
    return Request({
        "type": "http",
        "method": "GET",
        "path": "/api/hosted/youtube/callback",
        "headers": [(b"x-vercel-id", b"oauth-callback-test")],
        "query_string": b"",
        "server": ("nexus.invalid", 443),
        "scheme": "https",
        "http_version": "1.1",
    })


class HostedYouTubeOAuthCallbackTests(unittest.TestCase):
    def setUp(self):
        self.admin = Mock()
        self.admin.consume_oauth_state.return_value = {
            "user_id": USER_ID,
            "workspace_id": WORKSPACE_ID,
            "redirect_uri": "https://api.example.test/api/hosted/youtube/callback",
            "return_uri": "https://app.example.test/signup",
            "code_verifier": "stored-pkce-verifier",
        }
        self.admin.list_account_user_memberships.return_value = [
            {"workspace_id": WORKSPACE_ID, "role": "owner"}
        ]
        self.admin.upsert_connection.return_value = [{"connection_id": CONNECTION_ID}]
        self.config = Mock()
        self.config.redirect_uri = "https://api.example.test/api/hosted/youtube/callback"
        self.config.app_url = "https://app.example.test"
        self.config.exchange_code.return_value = {
            "access_token": "access-token",
            "refresh_token": "refresh-token",
            "expires_in": 3600,
            "scope": "openid https://www.googleapis.com/auth/youtube.upload",
        }
        self.config.fetch_account.return_value = {
            "account_id": "google-subject-123",
            "email": "owner@example.test",
            "name": "Workspace Owner",
        }
        self.config.fetch_channels.return_value = [
            {"channel_id": "UC_NEXUS", "title": "NEXUS Channel"}
        ]

    def invoke(self, code="authorization-code", state=STATE, error=None):
        return api_server.hosted_youtube_callback(
            callback_request(), code=code, state=state, error=error
        )

    def patches(self):
        stack = ExitStack()
        stack.enter_context(patch.object(api_server, "SupabaseAdminRestClient", return_value=self.admin))
        stack.enter_context(patch.object(api_server.GoogleOAuthConfig, "from_env", return_value=self.config))
        stack.enter_context(patch.object(api_server, "encrypt_refresh_token", return_value={
            "ciphertext_hex": "encrypted-refresh-token",
            "key_version": "test-key-v1",
        }))
        return stack

    def test_missing_state_is_rejected_before_creating_admin_client(self):
        with patch("api_server.SupabaseAdminRestClient") as admin_factory:
            with self.assertRaises(api_server.HTTPException) as raised:
                self.invoke(state=None)
        self.assertEqual(raised.exception.status_code, 400)
        admin_factory.assert_not_called()

    def test_invalid_or_replayed_state_is_rejected(self):
        self.admin.consume_oauth_state.return_value = None
        with self.patches():
            with self.assertRaises(api_server.HTTPException) as raised:
                self.invoke()
        self.assertEqual(raised.exception.status_code, 400)
        self.config.exchange_code.assert_not_called()

    def test_provider_denial_consumes_state_and_does_not_exchange_code(self):
        with self.patches():
            response = api_server.hosted_youtube_callback(
                callback_request(), code=None, state=STATE, error="access_denied"
            )
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "https://app.example.test/signup?youtube=denied")
        self.config.exchange_code.assert_not_called()
        self.admin.upsert_connection.assert_not_called()

    def test_missing_refresh_token_requires_reauthorization_without_persisting(self):
        self.config.exchange_code.return_value = {"access_token": "access-token"}
        with self.patches():
            response = self.invoke()
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "https://app.example.test/signup?youtube=reauth_required")
        self.config.fetch_account.assert_not_called()
        self.admin.upsert_connection.assert_not_called()
        self.admin.upsert_credential.assert_not_called()

    def test_missing_required_upload_scope_fails_before_account_or_persistence(self):
        self.config.exchange_code.return_value = {
            "access_token": "access-token",
            "refresh_token": "refresh-token",
            "expires_in": 3600,
            "scope": "openid email https://www.googleapis.com/auth/youtube.readonly",
        }
        with self.patches():
            response = self.invoke()

        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "https://app.example.test/signup?youtube=error")
        self.config.fetch_account.assert_not_called()
        self.config.fetch_channels.assert_not_called()
        self.admin.upsert_connection.assert_not_called()
        self.admin.upsert_credential.assert_not_called()
        self.admin.upsert_channel.assert_not_called()

    def test_redirect_uri_mismatch_fails_before_exchange(self):
        self.admin.consume_oauth_state.return_value["redirect_uri"] = "https://attacker.example/callback"
        with self.patches():
            with self.assertRaises(api_server.HTTPException) as raised:
                self.invoke()
        self.assertEqual(raised.exception.status_code, 400)
        self.config.exchange_code.assert_not_called()

    def test_membership_revoked_during_consent_stops_before_google_exchange(self):
        self.admin.list_account_user_memberships.return_value = [
            {"workspace_id": WORKSPACE_ID, "role": "viewer"}
        ]
        with self.patches():
            with self.assertRaises(api_server.HTTPException) as raised:
                self.invoke()

        self.assertEqual(raised.exception.status_code, 403)
        self.admin.consume_oauth_state.assert_called_once_with(
            hashlib.sha256(STATE.encode("utf-8")).hexdigest()
        )
        self.config.exchange_code.assert_not_called()
        self.admin.upsert_connection.assert_not_called()
        self.admin.upsert_credential.assert_not_called()

    def test_successful_callback_uses_stored_pkce_and_persists_verified_channel(self):
        with self.patches():
            response = self.invoke()

        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "https://app.example.test/signup?youtube=connected")
        self.config.exchange_code.assert_called_once_with(
            "authorization-code", "stored-pkce-verifier"
        )
        self.config.fetch_account.assert_called_once_with("access-token")
        self.config.fetch_channels.assert_called_once_with("access-token")
        self.admin.upsert_connection.assert_called_once()
        self.admin.upsert_credential.assert_called_once_with(
            CONNECTION_ID,
            WORKSPACE_ID,
            "encrypted-refresh-token",
            "test-key-v1",
            ["openid", "https://www.googleapis.com/auth/youtube.upload"],
            unittest.mock.ANY,
        )
        self.admin.upsert_channel.assert_called_once_with({
            "workspace_id": WORKSPACE_ID,
            "connection_id": CONNECTION_ID,
            "platform": "youtube",
            "provider_channel_id": "UC_NEXUS",
            "display_name": "NEXUS Channel",
            "created_by": USER_ID,
        })

    def test_partial_credential_persistence_requires_safe_reauth_status(self):
        self.admin.upsert_credential.side_effect = api_server.SupabaseAdminError("credential write failed")
        self.admin.update_connection.return_value = []
        with self.patches():
            with self.assertRaises(api_server.HTTPException) as raised:
                self.invoke()

        self.assertEqual(raised.exception.status_code, 503)
        self.admin.update_connection.assert_called_once()
        self.assertEqual(self.admin.update_connection.call_args.args[2]["status"], "reauth_required")

    def test_channel_persistence_failure_marks_connection_for_reauthorization(self):
        self.admin.upsert_channel.side_effect = api_server.SupabaseAdminError("channel write failed")
        self.admin.update_connection.return_value = [{"connection_id": CONNECTION_ID}]
        with self.patches():
            response = self.invoke()

        self.assertEqual(response.status_code, 303)
        self.assertIn("youtube=error", response.headers["location"])
        self.admin.update_connection.assert_called_once()
        self.assertEqual(self.admin.update_connection.call_args.args[2]["status"], "reauth_required")

    def test_membership_downgrade_before_persist_prevents_credential_write(self):
        self.admin.list_account_user_memberships.side_effect = [
            [{"workspace_id": WORKSPACE_ID, "role": "owner"}],
            [{"workspace_id": WORKSPACE_ID, "role": "editor"}],
        ]
        with self.patches():
            with self.assertRaises(api_server.HTTPException) as raised:
                self.invoke()

        self.assertEqual(raised.exception.status_code, 403)
        self.config.exchange_code.assert_called_once()
        self.admin.upsert_connection.assert_not_called()
        self.admin.upsert_credential.assert_not_called()


if __name__ == "__main__":
    unittest.main()
