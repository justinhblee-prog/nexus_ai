import unittest
from contextlib import ExitStack
from unittest.mock import Mock, patch

import api_server


USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
CONNECTION_ID = "33333333-3333-4333-8333-333333333333"
STATE = "tiktok-one-time-state"


class HostedTikTokOAuthCallbackTests(unittest.TestCase):
    def setUp(self):
        self.admin = Mock()
        self.admin.consume_oauth_state.return_value = {
            "user_id": USER_ID,
            "workspace_id": WORKSPACE_ID,
            "provider": "tiktok",
            "redirect_uri": "https://api.example.test/api/hosted/tiktok/callback",
            "return_uri": "https://app.example.test/signup",
            "code_verifier": "stored-verifier",
        }
        self.admin.list_account_user_memberships.return_value = [
            {"workspace_id": WORKSPACE_ID, "role": "owner"}
        ]
        self.admin.upsert_connection.return_value = [{"connection_id": CONNECTION_ID}]
        self.config = Mock()
        self.config.redirect_uri = "https://api.example.test/api/hosted/tiktok/callback"
        self.config.app_url = "https://app.example.test"
        self.config.inbox_upload_enabled = False
        self.config.exchange_code.return_value = {
            "access_token": "tiktok-access",
            "refresh_token": "tiktok-refresh",
            "open_id": "tiktok-account-123",
            "scope": "user.info.basic",
            "refresh_expires_in": 15552000,
        }
        self.config.fetch_account.return_value = {
            "account_id": "tiktok-account-123",
            "display_name": "NEXUS TikTok",
        }

    def invoke(self, code="authorization-code", state=STATE, error=None):
        return api_server.hosted_tiktok_callback(code=code, state=state, error=error)

    def patches(self):
        stack = ExitStack()
        stack.enter_context(patch.object(api_server, "SupabaseAdminRestClient", return_value=self.admin))
        stack.enter_context(patch.object(api_server.TikTokOAuthConfig, "from_env", return_value=self.config))
        stack.enter_context(patch.object(api_server, "encrypt_refresh_token", return_value={
            "ciphertext_hex": "encrypted-tiktok-refresh",
            "key_version": "test-key-v1",
        }))
        return stack

    def test_missing_or_replayed_state_is_rejected_before_exchange(self):
        self.admin.consume_oauth_state.return_value = None
        with self.patches():
            with self.assertRaises(api_server.HTTPException) as raised:
                self.invoke()
        self.assertEqual(raised.exception.status_code, 400)
        self.config.exchange_code.assert_not_called()

    def test_provider_denial_consumes_state_without_exchange_or_persistence(self):
        with self.patches():
            response = self.invoke(code=None, error="access_denied")
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "https://app.example.test/signup?tiktok=denied")
        self.config.exchange_code.assert_not_called()
        self.admin.upsert_connection.assert_not_called()

    def test_missing_basic_scope_fails_before_account_lookup_or_persistence(self):
        self.config.exchange_code.return_value["scope"] = "video.upload"
        self.config.inbox_upload_enabled = True
        with self.patches():
            response = self.invoke()
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "https://app.example.test/signup?tiktok=error")
        self.config.fetch_account.assert_not_called()
        self.admin.upsert_connection.assert_not_called()
        self.admin.upsert_credential.assert_not_called()

    def test_enabled_inbox_upload_requires_video_upload_scope(self):
        self.config.inbox_upload_enabled = True
        self.config.exchange_code.return_value["scope"] = "user.info.basic"
        with self.patches():
            response = self.invoke()
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "https://app.example.test/signup?tiktok=error")
        self.config.fetch_account.assert_not_called()
        self.admin.upsert_connection.assert_not_called()

    def test_successful_callback_persists_verified_account_and_granted_scopes(self):
        self.config.inbox_upload_enabled = True
        self.config.exchange_code.return_value["scope"] = "user.info.basic,video.upload"
        with self.patches():
            response = self.invoke()
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "https://app.example.test/signup?tiktok=connected")
        self.config.fetch_account.assert_called_once_with("tiktok-access")
        self.admin.upsert_connection.assert_called_once()
        connection = self.admin.upsert_connection.call_args.args[0]
        self.assertEqual(connection["provider_account_id"], "tiktok-account-123")
        self.assertEqual(connection["scopes"], ["user.info.basic", "video.upload"])
        self.admin.upsert_credential.assert_called_once_with(
            CONNECTION_ID,
            WORKSPACE_ID,
            "encrypted-tiktok-refresh",
            "test-key-v1",
            ["user.info.basic", "video.upload"],
            unittest.mock.ANY,
            provider="tiktok",
        )
        self.admin.upsert_channel.assert_called_once_with({
            "workspace_id": WORKSPACE_ID,
            "connection_id": CONNECTION_ID,
            "platform": "tiktok",
            "provider_channel_id": "tiktok-account-123",
            "display_name": "NEXUS TikTok",
            "created_by": USER_ID,
        })

    def test_account_subject_mismatch_is_rejected_before_persistence(self):
        self.config.fetch_account.return_value["account_id"] = "different-account"
        with self.patches():
            response = self.invoke()
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "https://app.example.test/signup?tiktok=error")
        self.admin.upsert_connection.assert_not_called()
        self.admin.upsert_credential.assert_not_called()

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
        self.assertIn("tiktok=error", response.headers["location"])
        self.admin.update_connection.assert_called_once()
        self.assertEqual(self.admin.update_connection.call_args.args[2]["status"], "reauth_required")

    def test_membership_downgrade_during_consent_stops_before_persistence(self):
        self.admin.list_account_user_memberships.side_effect = [
            [{"workspace_id": WORKSPACE_ID, "role": "owner"}],
            [{"workspace_id": WORKSPACE_ID, "role": "editor"}],
        ]
        with self.patches():
            with self.assertRaises(api_server.HTTPException) as raised:
                self.invoke()
        self.assertEqual(raised.exception.status_code, 403)
        self.admin.upsert_connection.assert_not_called()
        self.admin.upsert_credential.assert_not_called()


if __name__ == "__main__":
    unittest.main()
