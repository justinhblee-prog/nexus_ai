from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase" / "migrations" / "20261213160000_nexus_public_trend_market_relationships.sql"


def test_market_relationships_require_explicit_two_market_observation_evidence():
    sql = MIGRATION.read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS public.public_trend_market_relationships" in sql
    assert "relationship_kind IN ('source_link','documented_association')" in sql
    assert "relationship_status = 'observed_relationship'" in sql
    assert "cardinality(evidence_observation_ids) BETWEEN 2 AND 20" in sql
    assert "^https://[A-Za-z0-9.-]+(:[0-9]{1,5})?([/?#][^[:space:]]*)?$" in sql
    assert "CHECK (evidence_url !~ '^https://[^/]*@')" in sql
    assert "public.validate_trend_market_relationship_evidence" in sql
    assert "count(*) FILTER (WHERE region = NEW.from_region)" in sql
    assert "count(*) FILTER (WHERE region = NEW.to_region)" in sql
    assert "distinct persisted observations from both markets" in sql


def test_market_relationship_table_is_readable_but_writable_only_by_service_role():
    sql = MIGRATION.read_text(encoding="utf-8")
    assert "ENABLE ROW LEVEL SECURITY" in sql
    assert "REVOKE ALL ON TABLE public.public_trend_market_relationships FROM PUBLIC, anon, authenticated" in sql
    assert "GRANT SELECT ON TABLE public.public_trend_market_relationships TO authenticated" in sql
    assert "GRANT INSERT, UPDATE, DELETE ON TABLE public.public_trend_market_relationships TO service_role" in sql
    assert "USING (true)" in sql


def test_relationship_rows_preserve_human_review_audit_fields():
    sql = MIGRATION.read_text(encoding="utf-8")
    assert "reviewed_by text NOT NULL CHECK (length(btrim(reviewed_by)) >= 3)" in sql
    assert "review_note text NOT NULL CHECK (length(btrim(review_note)) >= 20)" in sql

def test_directed_source_relationships_require_temporal_order_and_evidence_timestamps_are_immutable():
    sql = (ROOT / "supabase" / "migrations" / "20261213180000_nexus_preserve_relationship_evidence.sql").read_text(encoding="utf-8")
    assert "earliest_from_observed_at timestamptz" in sql
    assert "earliest_to_observed_at timestamptz" in sql
    assert "min(observed_at) FILTER (WHERE region = NEW.from_region)" in sql
    assert "min(observed_at) FILTER (WHERE region = NEW.to_region)" in sql
    assert "NEW.relationship_kind = 'source_link'" in sql
    assert "BEFORE INSERT OR UPDATE OF from_region, to_region, relationship_kind, evidence_observation_ids" in sql
    assert "earliest_from_observed_at >= earliest_to_observed_at" in sql
    assert "directed source relationships require earlier source-market evidence" in sql
    assert "BEFORE UPDATE OF observation_id, region, observed_at ON public.public_trend_signal_observations" in sql


def test_documented_associations_do_not_claim_direction_or_chronology():
    sql = (ROOT / "supabase" / "migrations" / "20261213180000_nexus_preserve_relationship_evidence.sql").read_text(encoding="utf-8")
    chronology_guard = sql.split("IF NEW.relationship_kind = 'source_link'", 1)[1].split("END IF;", 1)[0]
    assert "earliest_from_observed_at >= earliest_to_observed_at" in chronology_guard
    assert "documented_association" not in chronology_guard
    assert "directed source relationships require earlier source-market evidence" in chronology_guard


def test_equal_observation_timestamps_are_not_accepted_as_directed_source_order():
    sql = (ROOT / "supabase" / "migrations" / "20261213180000_nexus_preserve_relationship_evidence.sql").read_text(encoding="utf-8")
    assert "earliest_from_observed_at >= earliest_to_observed_at" in sql
    assert "earliest_from_observed_at > earliest_to_observed_at" not in sql

try:
    from unittest_compat import load_tests_for
except ImportError:  # imported as tests.<module> from the repository root
    from tests.unittest_compat import load_tests_for
load_tests = load_tests_for(globals())
