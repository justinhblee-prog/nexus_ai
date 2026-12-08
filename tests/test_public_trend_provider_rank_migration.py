from pathlib import Path


def test_public_trend_signals_keep_provider_rank_distinct_from_display_rank():
    migration = Path(
        "supabase/migrations/20261208130000_nexus_public_trend_provider_rank.sql"
    ).read_text(encoding="utf-8")
    assert "ADD COLUMN IF NOT EXISTS source_rank integer" in migration
    assert "source_rank IS NULL OR source_rank > 0" in migration
    assert "public_trend_signals_source_rank_positive" in migration
    assert "(period_type, region, source_name, source_rank)" in migration
