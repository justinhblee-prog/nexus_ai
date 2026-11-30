import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase" / "migrations" / "20261130080000_nexus_tiktok_inbox_delivery_budget.sql"


class TikTokInboxDeliveryMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8").lower()

    def test_delivery_ledger_is_private_and_service_role_only(self):
        self.assertIn("create table private.tiktok_inbox_deliveries", self.sql)
        self.assertIn("create table private.tiktok_inbox_api_budget_events", self.sql)
        self.assertIn("from public, anon, authenticated", self.sql)
        self.assertIn("to service_role", self.sql)

    def test_init_reservation_requires_approved_variant_and_explicit_scope(self):
        self.assertIn("variant.status = 'approved'", self.sql)
        self.assertIn("job.approval_status = 'approved'", self.sql)
        self.assertIn("connection.provider = 'tiktok'", self.sql)
        self.assertIn("connection.scopes @> array['video.upload']::text[]", self.sql)

    def test_provider_budgets_are_atomic_and_per_connection(self):
        self.assertIn("pg_advisory_xact_lock(hashtextextended(v_connection_id::text, 0))", self.sql)
        self.assertIn("v_recent >= 6", self.sql)
        self.assertIn("v_recent >= 30", self.sql)
        self.assertIn("v_pending >= 5", self.sql)
        self.assertIn("interval '1 minute'", self.sql)
        self.assertIn("interval '24 hours'", self.sql)

    def test_idempotency_and_ambiguous_outcomes_are_preserved(self):
        self.assertIn("unique (connection_id, idempotency_key)", self.sql)
        self.assertIn("one_active_variant_idx", self.sql)
        self.assertIn("p_idempotency_key !~ '^[a-za-z0-9._:-]{16,128}$' then", self.sql)
        self.assertIn("'outcome_unknown'", self.sql)
        self.assertIn("mark_tiktok_inbox_init_unknown", self.sql)
        self.assertIn("record_tiktok_inbox_init_result", self.sql)

    def test_status_reconciliation_never_invokes_direct_post(self):
        self.assertIn("record_tiktok_inbox_status", self.sql)
        self.assertNotIn("video.publish", self.sql)
        self.assertNotIn("publish/video/init", self.sql)


if __name__ == "__main__":
    unittest.main()
 then", self.sql)
        self.assertIn("'outcome_unknown'", self.sql)
        self.assertIn("mark_tiktok_inbox_init_unknown", self.sql)
        self.assertIn("record_tiktok_inbox_init_result", self.sql)

    def test_status_reconciliation_never_invokes_direct_post(self):
        self.assertIn("record_tiktok_inbox_status", self.sql)
        self.assertNotIn("video.publish", self.sql)
        self.assertNotIn("publish/video/init", self.sql)


if __name__ == "__main__":
    unittest.main()
