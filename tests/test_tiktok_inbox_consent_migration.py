import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase" / "migrations" / "20261130100000_nexus_tiktok_inbox_consent.sql"


class TikTokInboxConsentMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8").lower()

    def test_every_new_delivery_requires_a_complete_consent_tuple(self):
        self.assertIn("consented_by uuid", self.sql)
        self.assertIn("consented_at timestamptz", self.sql)
        self.assertIn("consent_version text", self.sql)
        self.assertIn("content_sha256 text", self.sql)
        self.assertIn("consent_version = 'tiktok-inbox-v1'", self.sql)
        self.assertIn("length(content_sha256) = 64", self.sql)
        self.assertIn("content_sha256 !~ '[^0-9a-f]'", self.sql)
        self.assertIn("consented_by uuid references auth.users(id) on delete set null", self.sql)
        self.assertIn("p_consent_user_id is null", self.sql)

    def test_reservation_checks_actor_membership_and_reviewed_content(self):
        self.assertIn("member.role in ('owner','admin')", self.sql)
        self.assertIn("member.user_id = p_consent_user_id", self.sql)
        self.assertIn("v_delivery.content_sha256 is distinct from p_content_sha256", self.sql)
        self.assertIn("p_consent_version is distinct from 'tiktok-inbox-v1'", self.sql)

    def test_legacy_reservation_rpc_is_revoked(self):
        self.assertIn("revoke all on function public.reserve_tiktok_inbox_init(uuid,text)", self.sql)
        self.assertIn("from public, anon, authenticated, service_role", self.sql)

    def test_new_rpc_is_service_role_only(self):
        self.assertIn("reserve_tiktok_inbox_init_with_consent", self.sql)
        self.assertIn("one_active_or_completed_variant_idx", self.sql)
        self.assertIn("'completed'", self.sql)
        self.assertIn("to service_role", self.sql)
        self.assertIn("from public, anon, authenticated", self.sql)


if __name__ == "__main__":
    unittest.main()
