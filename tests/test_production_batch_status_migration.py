from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ProductionBatchStatusMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = (ROOT / "supabase/migrations/20261202100000_nexus_production_batch_status_sync.sql").read_text(encoding="utf-8")

    def test_job_stage_updates_synchronize_batch_status(self):
        self.assertIn("CREATE OR REPLACE FUNCTION private.sync_shorts_production_batch_status()", self.sql)
        self.assertIn("SECURITY DEFINER", self.sql)
        self.assertIn("SET search_path = ''", self.sql)
        self.assertIn("AFTER UPDATE OF stage ON public.shorts_jobs", self.sql)
        self.assertIn("WHEN (OLD.stage IS DISTINCT FROM NEW.stage)", self.sql)
        self.assertIn("bool_or(j.stage IN ('queued', 'drafting', 'rendering', 'quality_review'))", self.sql)
        self.assertIn("bool_or(j.stage IN ('failed', 'cancelled'))", self.sql)
        self.assertIn("all_published_or_approved", self.sql)

    def test_batch_status_supports_completed_and_indexes_job_membership(self):
        self.assertIn("USING gin(job_ids)", self.sql)
        self.assertIn("'completed'", self.sql)
        self.assertIn("REVOKE ALL ON FUNCTION private.sync_shorts_production_batch_status() FROM PUBLIC, anon, authenticated", self.sql)


if __name__ == "__main__":
    unittest.main()
