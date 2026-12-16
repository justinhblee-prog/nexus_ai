from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase" / "migrations" / "20261209010000_nexus_multilingual_topic_identity.sql"


class MultilingualIdentityMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = " ".join(MIGRATION.read_text(encoding="utf-8").lower().split())

    def test_identity_columns_are_additive_on_current_and_history_tables(self):
        self.assertIn("alter table public.public_trend_signals", self.sql)
        self.assertIn("alter table public.public_trend_signal_observations", self.sql)
        self.assertEqual(self.sql.count("add column if not exists canonical_topic_id text"), 2)
        self.assertEqual(self.sql.count("add column if not exists canonical_topic_evidence_url text"), 2)

    def test_both_tables_require_complete_evidence_backed_identity_metadata(self):
        self.assertIn("public_trend_signals_canonical_identity_check", self.sql)
        self.assertIn("public_trend_observations_canonical_identity_check", self.sql)
        self.assertEqual(self.sql.count("canonical_topic_match_method in ('curated_alias_registry', 'human_verified', 'provider_entity_id')"), 2)
        self.assertEqual(self.sql.count("position(':' in canonical_topic_id) > 1"), 2)
        self.assertEqual(self.sql.count("canonical_topic_evidence_url ~ '^https://'"), 2)

    def test_migration_adds_lookup_indexes_without_backfilling_or_assigning_guessed_ids(self):
        self.assertIn("idx_public_trend_signals_canonical_identity", self.sql)
        self.assertIn("idx_public_trend_observations_canonical_identity", self.sql)
        self.assertNotIn("update public.public_trend_signals", self.sql)
        self.assertNotIn("update public.public_trend_signal_observations", self.sql)
        self.assertNotIn("insert into public.public_trend_signals", self.sql)


if __name__ == "__main__":
    unittest.main()
