from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_observation_timestamp_basis_migration_marks_existing_rows_as_record_time():
    migration = (
        ROOT / "supabase" / "migrations"
        / "20261214190000_nexus_observation_timestamp_basis.sql"
    ).read_text(encoding="utf-8")

    assert "ADD COLUMN IF NOT EXISTS timestamp_basis text NOT NULL" in migration
    assert "DEFAULT 'signal_record_created_at'" in migration
    assert "SET timestamp_basis = 'signal_record_created_at'" in migration
    assert "timestamp_basis IN ('source_observed_at', 'signal_record_created_at')" in migration

try:
    from unittest_compat import load_tests_for
except ImportError:  # imported as tests.<module> from the repository root
    from tests.unittest_compat import load_tests_for
load_tests = load_tests_for(globals())
