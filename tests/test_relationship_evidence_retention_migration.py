from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase" / "migrations" / "20261213180000_nexus_preserve_relationship_evidence.sql"


class RelationshipEvidenceRetentionMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8")

    def test_relationship_validation_locks_observations_until_transaction_finishes(self):
        self.assertIn("FOR SHARE", self.sql)
        self.assertNotIn("FOR KEY SHARE", self.sql)
        self.assertIn("WHERE observation_id = ANY(NEW.evidence_observation_ids)", self.sql)

    def test_referenced_observations_cannot_be_deleted_or_reidentified(self):
        self.assertIn("BEFORE DELETE ON public.public_trend_signal_observations", self.sql)
        self.assertIn(
            "BEFORE UPDATE OF observation_id, region, observed_at ON public.public_trend_signal_observations",
            self.sql,
        )
        self.assertIn("OLD.observation_id = ANY(relationship.evidence_observation_ids)", self.sql)
        self.assertIn("observation is retained as evidence for a market relationship", self.sql)
        self.assertIn("IF TG_OP = 'DELETE' THEN", self.sql)
        self.assertIn("RETURN NEW;", self.sql)

    def test_guard_function_is_not_executable_by_browser_roles(self):
        self.assertIn(
            "REVOKE ALL ON FUNCTION public.prevent_delete_of_referenced_trend_observation() FROM PUBLIC, anon, authenticated",
            self.sql,
        )


if __name__ == "__main__":
    unittest.main()
