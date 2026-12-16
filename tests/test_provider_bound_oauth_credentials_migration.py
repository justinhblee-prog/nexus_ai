import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase/migrations/20261130090000_nexus_provider_bound_oauth_credentials.sql"


class ProviderBoundOAuthCredentialMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8").lower()

    def test_existing_credentials_keep_historical_youtube_aad_context(self):
        self.assertIn("encryption_provider text not null default 'youtube'", self.sql)

    def test_provider_write_is_bound_to_the_connection_identity(self):
        self.assertIn("connection.provider = p_provider", self.sql)
        self.assertIn("connection.workspace_id = p_workspace_id", self.sql)
        self.assertIn("encryption_provider = excluded.encryption_provider", self.sql)

    def test_provider_metadata_is_returned_for_decryption(self):
        self.assertIn("c.encryption_provider", self.sql)
        self.assertIn("get_social_oauth_credential", self.sql)

    def test_provider_credential_rpcs_are_service_role_only(self):
        self.assertIn("service_role required", self.sql)
        self.assertIn("from public, anon, authenticated", self.sql)
        self.assertIn("to service_role", self.sql)


if __name__ == "__main__":
    unittest.main()
