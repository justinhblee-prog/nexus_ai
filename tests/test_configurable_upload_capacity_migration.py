import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase" / "migrations" / "20261130060000_nexus_configurable_upload_capacity.sql"


class ConfigurableUploadCapacityMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8").lower()

    def test_both_claim_queues_use_configurable_capacity_above_legacy_cap(self):
        self.assertEqual(self.sql.count("p_daily_limit integer default 30"), 2)
        self.assertEqual(self.sql.count("p_daily_limit not between 1 and 10000"), 2)
        self.assertIn("claim_next_approved_shorts_job", self.sql)
        self.assertIn("claim_next_due_scheduled_shorts_job", self.sql)

    def test_capacity_change_preserves_atomic_reservation_and_private_only_guards(self):
        self.assertEqual(self.sql.count("pg_advisory_xact_lock"), 2)
        self.assertIn("auth.jwt()->>'role','') <> 'service_role'", self.sql)
        self.assertEqual(self.sql.count("j.approval_status='approved'"), 2)
        self.assertEqual(self.sql.count("j.privacy_status='private'"), 2)
        self.assertIn("upload_outcome_unknown_manual_reconciliation_required", self.sql)
        self.assertEqual(self.sql.count("for update of j skip locked"), 1)
        self.assertIn("for update of s,j skip locked", self.sql)


if __name__ == "__main__":
    unittest.main()
