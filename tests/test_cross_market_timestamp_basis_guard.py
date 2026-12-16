"""Regression coverage for comparable cross-market observation clocks."""
from pathlib import Path

import hosted_trend_store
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


def test_market_metrics_keep_per_market_observation_counts_and_insufficient_status():
    metrics = _cross_market_observation_metrics([
        {"region":"KR","recorded_at":"2026-12-01T08:00:00Z","timestamp_basis":"source_observed_at"},
        {"region":"KR","recorded_at":"2026-12-01T09:30:00Z","timestamp_basis":"source_observed_at"},
        {"region":"US","recorded_at":"2026-12-01T10:00:00Z","timestamp_basis":"source_observed_at"},
    ])
    assert metrics["by_market"]["KR"] == {
        "first_observed_at": "2026-12-01T08:00:00+00:00",
        "last_observed_at": "2026-12-01T09:30:00+00:00",
        "observation_count": 2,
        "timestamp_basis": "source_observed_at",
    }
    assert metrics["by_market"]["US"]["observation_count"] == 1
    single = _cross_market_observation_metrics([
        {"region":"KR","recorded_at":"2026-12-01T08:00:00Z","timestamp_basis":"source_observed_at"},
    ])
    assert single["first_observation_gap"] is None
    assert single["first_observation_gap_status"] == "insufficient_markets"
    assert single["by_market"]["KR"]["observation_count"] == 1


def test_only_one_cross_market_observation_metrics_definition_is_imported():
    # A stale duplicate defined later in the module used to silently shadow the
    # per-market implementation consumed by the Global Intelligence UI.
    source = (Path(__file__).resolve().parents[1] / "hosted_trend_store.py").read_text(encoding="utf-8")
    assert source.count("def _cross_market_observation_metrics(") == 1
    assert hosted_trend_store._cross_market_observation_metrics is _cross_market_observation_metrics

try:
    from unittest_compat import load_tests_for
except ImportError:  # imported as tests.<module> from the repository root
    from tests.unittest_compat import load_tests_for
load_tests = load_tests_for(globals())
