from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = (
    ROOT / "supabase" / "migrations"
    / "20261214210000_nexus_relationship_complete_timestamp_guard.sql"
)


def test_directed_relationship_requires_one_recognized_timestamp_basis():
    sql = MIGRATION.read_text(encoding="utf-8")

    assert "count(DISTINCT timestamp_basis)" in sql
    assert "count(timestamp_basis)" in sql
    assert "count(observed_at)" in sql
    assert "evidence_timestamp_basis_present_count <> cardinality(NEW.evidence_observation_ids)" in sql
    assert "evidence_observed_at_present_count <> cardinality(NEW.evidence_observation_ids)" in sql
    assert "evidence_timestamp_basis_count <> 1" in sql
    assert "evidence_timestamp_basis NOT IN ('source_observed_at', 'signal_record_created_at')" in sql
    assert "directed source relationships require complete evidence timestamps with one comparable basis" in sql


def test_directed_relationship_chronology_is_checked_only_after_basis_validation():
    sql = MIGRATION.read_text(encoding="utf-8")

    basis_guard = sql.index("directed source relationships require complete evidence timestamps with one comparable basis")
    chronology_guard = sql.index("earliest_from_observed_at >= earliest_to_observed_at")
    assert basis_guard < chronology_guard
    assert "NEW.relationship_kind = 'source_link'" in sql


def test_documented_association_does_not_require_or_infer_chronology():
    sql = MIGRATION.read_text(encoding="utf-8")

    source_link_guard = sql.index("IF NEW.relationship_kind = 'source_link' THEN")
    chronology_guard = sql.index("earliest_from_observed_at >= earliest_to_observed_at")
    assert source_link_guard < chronology_guard
    assert "NEW.relationship_kind = 'documented_association'" not in sql
    assert "FOR SHARE" in sql


def test_evidence_validation_still_requires_distinct_rows_from_both_markets():
    sql = MIGRATION.read_text(encoding="utf-8")

    assert "count(DISTINCT observation_id)" in sql
    assert "distinct_evidence_count <> cardinality(NEW.evidence_observation_ids)" in sql
    assert "from_evidence_count = 0 OR to_evidence_count = 0" in sql


def test_directed_relationship_rejects_null_timestamp_even_when_other_basis_is_valid():
    sql = MIGRATION.read_text(encoding="utf-8")

    assert "evidence_timestamp_basis_present_count <> cardinality(NEW.evidence_observation_ids)" in sql
    assert "evidence_observed_at_present_count <> cardinality(NEW.evidence_observation_ids)" in sql
    assert "earliest_from_observed_at IS NULL OR earliest_to_observed_at IS NULL" in sql

try:
    from unittest_compat import load_tests_for
except ImportError:  # imported as tests.<module> from the repository root
    from tests.unittest_compat import load_tests_for
load_tests = load_tests_for(globals())
