"""Tests for honest multi-market coverage aggregation."""

from unittest.mock import Mock

from hosted_trend_store import REGIONS, read_shared_trends
from supabase_rest import SupabaseRestError


def test_reports_configured_and_observed_markets_without_fabricating_zero_trends():
    client = Mock()
    client.select.side_effect = [
        [{"region": "KR", "topic": "AI agents", "source_name": "Google Trends KR", "rank_no": 1, "matched_channel": "Future Leak"}, {"region": "US", "topic": "AI agents", "source_name": "Google Trends US", "rank_no": 1, "matched_channel": "Future Leak"}],
        [
            {
                "status": "success",
                "completed_at": "2026-12-02T10:00:00+00:00",
                "source_summary": {
                    "Google News DE": {"region": "DE", "status": "success", "item_count": 0},
                    "Google Trends KR": {"region": "KR", "status": "success", "item_count": 1},
                    "Google Trends US": {"region": "US", "status": "success", "item_count": 1},
                    "Google Trends DE": {"region": "DE", "status": "success", "item_count": 0},
                },
            }
        ],
        [
            {"region": "KR", "topic": "AI agents", "source_name": "Google Trends KR", "source_score": 120, "source_score_label": "traffic", "source_rank": 1, "observed_at": "2026-12-01T10:00:00+00:00"},
            {"region": "US", "topic": "AI agents", "source_name": "Google Trends US", "source_score": 90, "source_score_label": "traffic", "source_rank": 1, "observed_at": "2026-12-01T10:00:00+00:00"},
        ],
    ]

    result = read_shared_trends(client, limit=30)

    assert result["global_summary"]["configured_market_count"] == len(REGIONS)
    assert result["global_summary"]["observed_market_count"] == 2
    assert set(result["global_summary"]["observed_region_codes"]) == {"KR", "US"}
    assert len(result["country_coverage"]) == len(REGIONS)
    by_region = {item["region"]: item for item in result["country_coverage"]}
    assert by_region["KR"]["coverage_status"] == "observed"
    assert by_region["KR"]["fresh_signal_count"] == 1
    assert by_region["US"]["fresh_signal_count"] == 1
    assert by_region["US"]["coverage_status"] == "observed"
    assert by_region["JP"]["coverage_status"] == "not_observed"
    assert by_region["JP"]["signal_count"] == 0
    assert by_region["DE"]["coverage_status"] == "scanned_no_signals"
    assert by_region["DE"]["successful_source_count"] == 2
    assert by_region["DE"]["signal_count"] == 0
    assert "미관측 시장은 트렌드가 없다는 뜻이 아니며" in result["global_summary"]["coverage_note"]
    assert result["cross_market_topics"][0]["topic"] == "AI agents"
    assert result["cross_market_topics"][0]["market_count"] == 2
    assert result["category_summary"][0]["category"] == "Future Leak"
    assert result["category_summary"][0]["signal_count"] == 2
    assert result["category_summary"][0]["market_count"] == 2
    assert result["global_timeseries"][0]["observation_count"] == 2
    assert result["global_timeseries"][0]["market_count"] == 2
    assert result["global_timeseries"][0]["source_count"] == 2
    assert len(result["market_timeseries"]) == 2
    assert {point["region"] for point in result["market_timeseries"]} == {"KR", "US"}
    assert len(result["market_comparison"]) == len(REGIONS)



def test_uses_provider_source_rank_for_percentiles_movement_and_market_summary():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "Topic A", "source_name": "Google Trends KR", "rank_no": 1, "source_rank": 2, "source_score": 70, "source_score_label": "traffic"},
            {"region": "KR", "topic": "Topic B", "source_name": "Google Trends KR", "rank_no": 2, "source_rank": 1, "source_score": 90, "source_score_label": "traffic"},
        ],
        [{
            "status": "success",
            "completed_at": "2026-12-02T10:00:00+00:00",
            "source_summary": {"Google Trends KR": {"region": "KR", "status": "success", "item_count": 2}},
        }],
        [
            {"region": "KR", "topic": "Topic A", "source_name": "Google Trends KR", "source_rank": 3, "source_score": 60, "source_score_label": "traffic", "observed_at": "2026-12-01T10:00:00+00:00"},
            {"region": "KR", "topic": "Topic A", "source_name": "Google Trends KR", "source_rank": 2, "source_score": 70, "source_score_label": "traffic", "observed_at": "2026-12-02T10:00:00+00:00"},
            {"region": "KR", "topic": "Topic B", "source_name": "Google Trends KR", "source_rank": 1, "source_score": 85, "source_score_label": "traffic", "observed_at": "2026-12-01T10:00:00+00:00"},
            {"region": "KR", "topic": "Topic B", "source_name": "Google Trends KR", "source_rank": 1, "source_score": 90, "source_score_label": "traffic", "observed_at": "2026-12-02T10:00:00+00:00"},
        ],
    ]

    result = read_shared_trends(client, limit=30)
    by_topic = {item["topic"]: item for item in result["items"]}

    assert by_topic["Topic A"]["source_rank"] == 2
    assert by_topic["Topic A"]["source_rank_percentile"] == 0
    assert by_topic["Topic A"]["rank_change"] == 1
    assert by_topic["Topic B"]["source_rank"] == 1
    assert by_topic["Topic B"]["source_rank_percentile"] == 100
    assert by_topic["Topic B"]["rank_change"] == 0
    assert result["market_summary"]["KR"]["best_source_rank"] == 1
    signal_query = client.select.call_args_list[0].args[0]
    signal_params = client.select.call_args_list[0].args[1]
    assert signal_query == "public_trend_signals"
    assert "source_rank" in signal_params["select"].split(",")


def test_reader_falls_back_when_provider_rank_migration_is_not_yet_applied():
    client = Mock()
    client.select.side_effect = [
        SupabaseRestError(400, "Supabase rejected the workspace data request", error_code="PGRST204"),
        [{"region": "KR", "topic": "AI agents", "source_name": "Google Trends KR", "rank_no": 1}],
        [{"status": "success", "completed_at": "2026-12-08T10:00:00+00:00", "source_summary": {}}],
        [],
    ]

    result = read_shared_trends(client)
    item = result["items"][0]

    assert item["topic"] == "AI agents"
    assert item.get("source_rank") is None
    assert item["source_rank_percentile"] is None
    assert result["market_summary"]["KR"]["best_source_rank"] is None
    fallback_select = client.select.call_args_list[1].args[1]["select"]
    assert "source_rank" not in fallback_select.split(",")


def test_preserves_historical_observations_when_current_scan_has_no_signals():
    client = Mock()
    client.select.side_effect = [
        [],
        [{"status": "success", "completed_at": "2026-12-02T10:00:00+00:00", "item_count": 0, "source_summary": {"Google Trends KR": {"region": "KR", "status": "success", "item_count": 0}}}],
        [{"region": "KR", "topic": "AI agents", "source_name": "Google Trends KR", "source_score": 120, "source_score_label": "traffic", "source_rank": 1, "observed_at": "2026-12-01T10:00:00+00:00"}],
    ]

    result = read_shared_trends(client, limit=30)

    assert result["items"] == []
    assert result["global_timeseries"] == [{"date": "2026-12-01", "observation_count": 1, "market_count": 1, "source_count": 1}]
    assert result["market_timeseries"] == [{"date": "2026-12-01", "region": "KR", "observation_count": 1, "unique_topic_count": 1, "source_count": 1}]
    assert client.select.call_count == 3


def test_missing_observation_table_keeps_trend_read_model_available_during_rollout():
    client = Mock()
    client.select.side_effect = [[{"region": "KR", "topic": "AI agents", "source_name": "Google Trends KR", "rank_no": 1}], [{"status": "success", "completed_at": "2026-12-02T10:00:00+00:00", "source_summary": {}}], SupabaseRestError(404, "public_trend_signal_observations relation does not exist")]

    result = read_shared_trends(client)

    assert result["available"] is True
    assert result["items"][0]["topic"] == "AI agents"
    assert result["observations_available"] is False
    assert result["observation_store_available"] is False
    assert result["global_timeseries"] == []
