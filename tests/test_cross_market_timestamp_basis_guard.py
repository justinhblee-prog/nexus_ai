"""Regression coverage for comparable cross-market observation clocks."""
from hosted_trend_store import _cross_market_observation_metrics


def test_cross_market_gap_is_withheld_when_a_later_market_uses_another_clock():
    metrics = _cross_market_observation_metrics([
        {"region":"KR","recorded_at":"2026-12-01T08:00:00Z","timestamp_basis":"source_observed_at"},
        {"region":"US","recorded_at":"2026-12-01T09:00:00Z","timestamp_basis":"source_observed_at"},
        {"region":"JP","recorded_at":"2026-12-01T10:00:00Z","timestamp_basis":"signal_record_created_at"},
    ])
    assert metrics["first_observation_gap"] is None
    assert metrics["first_observation_gap_status"] == "mixed_or_missing_timestamp_basis"


def test_cross_market_gap_is_withheld_when_one_market_has_unknown_clock():
    metrics = _cross_market_observation_metrics([
        {"region":"KR","recorded_at":"2026-12-01T08:00:00Z","timestamp_basis":"source_observed_at"},
        {"region":"US","recorded_at":"2026-12-01T09:00:00Z","timestamp_basis":"source_observed_at"},
        {"region":"JP","recorded_at":"2026-12-01T10:00:00Z","timestamp_basis":["unexpected"]},
    ])
    assert metrics["first_observation_gap"] is None
    assert metrics["first_observation_gap_status"] == "mixed_or_missing_timestamp_basis"


def test_cross_market_gap_remains_available_when_all_markets_share_one_clock():
    metrics = _cross_market_observation_metrics([
        {"region":"KR","recorded_at":"2026-12-01T08:00:00Z","timestamp_basis":"source_observed_at"},
        {"region":"US","recorded_at":"2026-12-01T09:00:00Z","timestamp_basis":"source_observed_at"},
        {"region":"JP","recorded_at":"2026-12-01T10:00:00Z","timestamp_basis":"source_observed_at"},
    ])
    assert metrics["first_observation_gap"] == {
        "earlier_market":"KR",
        "later_market":"US",
        "elapsed_hours":1.0,
        "basis":"source_observed_at",
        "interpretation":"descriptive_only_not_causal",
    }
    assert metrics["first_observation_gap_status"] == "comparable_timestamp_basis"
