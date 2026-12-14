import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase" / "migrations" / "20261204141851_nexus_oauth_pkce_verifier_cleanup.sql"


class OAuthPKCEVerifierCleanupMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8").lower()

    def test_store_rpc_clears_expired_and_consumed_verifiers_before_new_state(self):
        self.assertIn("create or replace function public.store_youtube_oauth_state", self.sql)
        store_rpc = self.sql.split("create or replace function public.store_youtube_oauth_state", 1)[1]
        store_rpc = store_rpc.split("create or replace function public.consume_youtube_oauth_state", 1)[0]
        self.assertIn("update private.youtube_oauth_states", store_rpc)
        self.assertIn("set code_verifier = null", store_rpc)
        self.assertIn("consumed_at is not null or expires_at <= now()", store_rpc)
        self.assertLess(store_rpc.index("set code_verifier = null"), store_rpc.index("insert into private.youtube_oauth_states"))

    def test_store_rpc_rejects_null_required_pkce_state_fields(self):
        store_rpc = self.sql.split("create or replace function public.store_youtube_oauth_state", 1)[1]
        store_rpc = store_rpc.split("create or replace function public.consume_youtube_oauth_state", 1)[0]
        for required_check in (
            "p_state_hash is null",
            "p_user_id is null",
            "p_workspace_id is null",
            "p_provider is distinct from 'youtube'",
            "p_redirect_uri is null",
            "p_return_uri is null",
            "p_code_verifier is null",
            "p_expires_at is null",
        ):
            with self.subTest(required_check=required_check):
                self.assertIn(required_check, store_rpc)

    def test_consume_rpc_returns_verifier_once_and_clears_persisted_copy(self):
        self.assertIn("create or replace function public.consume_youtube_oauth_state", self.sql)
        self.assertIn("for update", self.sql)
        self.assertIn("into v_state", self.sql)
        self.assertIn("set consumed_at = now(),", self.sql)
        self.assertIn("code_verifier = null", self.sql)
        self.assertIn("v_state.code_verifier", self.sql)
        self.assertIn("s.consumed_at is null", self.sql)
        self.assertIn("s.expires_at > now()", self.sql)

    def test_rpc_remains_service_role_only_and_cleans_legacy_rows(self):
        self.assertIn("auth.jwt() ->> 'role'", self.sql)
        self.assertIn("service_role required", self.sql)
        self.assertIn("from public, anon, authenticated", self.sql)
        self.assertIn("to service_role", self.sql)
        self.assertIn("where code_verifier is not null", self.sql)
        self.assertIn("consumed_at is not null or expires_at <= now()", self.sql)


if __name__ == "__main__":
    unittest.main()
