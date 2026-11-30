import unittest
from datetime import datetime, timezone
from unittest.mock import Mock

from tiktok_hosted_credentials import (
    TikTokHostedCredentialError,
    resolve_tiktok_inbox_access_token,
)


CONNECTION = "8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22"
WORKSPACE = "wsp_11111111-1111-4111-8111-111111111111"


class TikTokHostedCredentialTests(unittest.TestCase):
    def setUp(self):
        self.admin = Mock()
        self.admin.get_credential.return_value = {
            "workspace_id": WORKSPACE,
            "encrypted_refresh_token_hex": "ciphertext",
            "encryption_key_version": "v1",
            "encryption_provider": "tiktok",
            "scopes": ["user.info.basic", "video.upload"],
        }
        self.oauth = Mock()
        self.oauth.refresh_access_token.return_value = {
            "access_token": "ephemeral-access",
            "refresh_token": "rotated-refresh",
            "scope": "user.info.basic,video.upload",
            "expires_in": 86400,
            "refresh_expires_in": 15552000,
        }
        self.decrypt = Mock(return_value="old-refresh")
        self.encrypt = Mock(return_value={
            "ciphertext_hex": "new-ciphertext",
            "key_version": "v2",
        })

    def resolve(self, **kwargs):
        return resolve_tiktok_inbox_access_token(
            self.admin,
            CONNECTION,
            WORKSPACE,
            self.oauth,
            decrypt_token=self.decrypt,
            encrypt_token=self.encrypt,
            now=datetime(2026, 11, 30, tzinfo=timezone.utc),
            **kwargs,
        )

    def test_refresh_persists_rotation_before_returning_ephemeral_access_token(self):
        result = self.resolve()
        self.decrypt.assert_called_once_with("ciphertext", "v1", provider="tiktok")
        self.oauth.refresh_access_token.assert_called_once_with("old-refresh")
        self.encrypt.assert_called_once_with("rotated-refresh", provider="tiktok")
        self.admin.upsert_credential.assert_called_once()
        args, kwargs = self.admin.upsert_credential.call_args
        self.assertEqual(args[:4], (CONNECTION, WORKSPACE, "new-ciphertext", "v2"))
        self.assertEqual(args[4], ["user.info.basic", "video.upload"])
        self.assertEqual(kwargs, {"provider": "tiktok"})
        self.assertEqual(result["access_token"], "ephemeral-access")
        self.assertEqual(result["credential_provider"], "tiktok")
        self.assertNotIn("access_token", self.admin.upsert_credential.call_args.kwargs)

    def test_legacy_youtube_aad_token_is_migrated_to_tiktok_context(self):
        self.admin.get_credential.return_value["encryption_provider"] = "youtube"
        self.resolve()
        self.decrypt.assert_called_once_with("ciphertext", "v1", provider="youtube")
        self.encrypt.assert_called_once_with("rotated-refresh", provider="tiktok")

    def test_missing_upload_scope_fails_before_refresh(self):
        self.admin.get_credential.return_value["scopes"] = ["user.info.basic"]
        with self.assertRaisesRegex(TikTokHostedCredentialError, "video.upload"):
            self.resolve()
        self.oauth.refresh_access_token.assert_not_called()
        self.admin.upsert_credential.assert_not_called()

    def test_workspace_mismatch_fails_before_refresh(self):
        self.admin.get_credential.return_value["workspace_id"] = "another-workspace"
        with self.assertRaisesRegex(TikTokHostedCredentialError, "workspace"):
            self.resolve()
        self.oauth.refresh_access_token.assert_not_called()

    def test_missing_credential_fails_closed(self):
        self.admin.get_credential.return_value = None
        with self.assertRaises(TikTokHostedCredentialError):
            self.resolve()
        self.oauth.refresh_access_token.assert_not_called()

    def test_rotated_token_is_persisted_even_when_scope_was_revoked(self):
        self.oauth.refresh_access_token.return_value["scope"] = "user.info.basic"
        with self.assertRaisesRegex(TikTokHostedCredentialError, "no longer available"):
            self.resolve()
        self.admin.upsert_credential.assert_called_once()
        self.assertEqual(
            self.admin.upsert_credential.call_args.args[4],
            ["user.info.basic"],
        )

    def test_persistence_failure_never_returns_access_token(self):
        self.admin.upsert_credential.return_value = False
        with self.assertRaisesRegex(TikTokHostedCredentialError, "not persisted"):
            self.resolve()
        self.admin.update_connection.assert_called_once_with(
            CONNECTION, WORKSPACE, {"status": "reauth_required"}
        )

    def test_refresh_token_persistence_exception_marks_reauthorization_required(self):
        self.admin.upsert_credential.side_effect = RuntimeError("network timeout")
        with self.assertRaisesRegex(TikTokHostedCredentialError, "reauthorization is required"):
            self.resolve()
        self.admin.update_connection.assert_called_once_with(
            CONNECTION, WORKSPACE, {"status": "reauth_required"}
        )

    def test_refresh_failure_is_sanitized(self):
        self.oauth.refresh_access_token.side_effect = RuntimeError("secret token leaked")
        with self.assertRaisesRegex(TikTokHostedCredentialError, "refresh outcome is uncertain") as caught:
            self.resolve()
        self.assertNotIn("secret token leaked", str(caught.exception))
        self.admin.update_connection.assert_called_once_with(
            CONNECTION, WORKSPACE, {"status": "reauth_required"}
        )

    def test_malformed_refresh_response_marks_connection_for_reauthorization(self):
        self.oauth.refresh_access_token.return_value = {
            "refresh_token": "rotated-without-access-token",
            "scope": "user.info.basic,video.upload",
        }
        with self.assertRaisesRegex(TikTokHostedCredentialError, "reauthorization is required"):
            self.resolve()
        self.admin.update_connection.assert_called_once_with(
            CONNECTION, WORKSPACE, {"status": "reauth_required"}
        )
        self.admin.upsert_credential.assert_not_called()

    def test_unsupported_encryption_context_fails_closed(self):
        self.admin.get_credential.return_value["encryption_provider"] = "instagram"
        with self.assertRaisesRegex(TikTokHostedCredentialError, "context"):
            self.resolve()
        self.oauth.refresh_access_token.assert_not_called()


if __name__ == "__main__":
    unittest.main()
