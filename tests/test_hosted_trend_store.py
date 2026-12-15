"""Tests for honest multi-market coverage aggregation."""
from unittest.mock import Mock

from hosted_trend_store import REGIONS, _cross_market_observation_metrics, merge_fallback_cross_market_topics, read_shared_trends
from trend_identity import normalize_topic_identity
from supabase_rest import SupabaseRestError


def test_reports_configured_and_observed_markets_without_fabricating_zero_trends():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "AI agents", "source_name": "Google Trends KR", "source_url": "https://trends.google.com/trends/trendingsearches/daily?geo=KR", "created_at": "2026-12-02T10:05:00+00:00", "rank_no": 1, "matched_channel": "Future Leak"},
            {"region": "US", "topic": "AI agents", "source_name": "Google Trends US", "source_url": "https://trends.google.com/trends/trendingsearches/daily?geo=US", "created_at": "2026-12-02T10:00:00+00:00", "rank_no": 1, "matched_channel": "Future Leak"},
        ],
        [{
            "status": "success",
            "completed_at": "2026-12-02T10:00:00+00:00",
            "source_summary": {
                "Google News DE": {"region": "DE", "status": "success", "item_count": 0},
                "Google Trends KR": {"region": " kr ", "status": " SUCCESS ", "item_count": 1},
                "Google News KR": {"region": "KR", "status": " FAILED ", "item_count": 0},
                "Google Trends US": {"region": "US", "status": "success", "item_count": 1},
                "Google Trends DE": {"region": "DE", "status": "success", "item_count": 0},
            },
        }],
        [
            {"observation_id": "obs-kr-ai-001", "region": "KR", "topic": "AI agents", "source_name": "Google Trends KR", "source_score": 120, "source_score_label": "traffic", "source_rank": 1, "observed_at": "2026-12-01T10:00:00+00:00", "timestamp_basis": "source_observed_at"},
            {"observation_id": "obs-us-ai-001", "region": "US", "topic": "AI agents", "source_name": "Google Trends US", "source_score": 90, "source_score_label": "traffic", "source_rank": 1, "observed_at": "2026-12-01T10:00:00+00:00", "timestamp_basis": "source_observed_at"},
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
    assert by_region["KR"]["configured_source_count"] == 2
    assert by_region["KR"]["successful_source_count"] == 1
    assert by_region["KR"]["failed_source_count"] == 1
    assert by_region["KR"]["unknown_source_count"] == 0
    assert by_region["KR"]["source_health_status"] == "degraded"
    assert by_region["KR"]["observation_count"] == 1
    assert by_region["KR"]["observation_topic_count"] == 1
    assert by_region["KR"]["observation_source_count"] == 1
    assert by_region["US"]["fresh_signal_count"] == 1
    assert by_region["US"]["observation_count"] == 1
    assert result["global_summary"]["history_observation_count"] == 2
    assert result["global_summary"]["history_market_count"] == 2
    assert by_region["US"]["coverage_status"] == "observed"
    assert by_region["JP"]["coverage_status"] == "not_observed"
    assert by_region["JP"]["signal_count"] == 0
    assert by_region["DE"]["coverage_status"] == "scanned_no_signals"
    assert by_region["DE"]["successful_source_count"] == 2
    assert by_region["DE"]["signal_count"] == 0
    assert result["global_summary"]["source_health_market_counts"] == {
        "healthy": 2, "degraded": 1, "unavailable": 0,
        "incomplete": 0, "unknown": len(REGIONS) - 3,
    }
    assert result["global_summary"]["source_health_observed_market_count"] == 3
    assert "미관측 시장은 트렌드가 없다는 뜻이 아니며" in result["global_summary"]["coverage_note"]
    assert result["cross_market_topics"][0]["topic"] == "AI agents"
    assert result["cross_market_topics"][0]["market_count"] == 2
    assert result["cross_market_topics"][0]["match_method"] == "normalized_exact_title"
    evidence = result["cross_market_topics"][0]["market_evidence"]
    assert {entry["region"] for entry in evidence} == {"KR", "US"}
    assert [entry["region"] for entry in evidence] == ["US", "KR"]
    assert {entry["source_name"] for entry in evidence} == {"Google Trends KR", "Google Trends US"}
    assert all(entry["source_url"].startswith("https://trends.google.com/") for entry in evidence)
    assert {entry["evidence_id"] for entry in evidence} == {"obs-kr-ai-001", "obs-us-ai-001"}
    assert {entry["recorded_at"] for entry in evidence} == {"2026-12-02T10:00:00+00:00", "2026-12-02T10:05:00+00:00"}
    assert all("recorded_at" in entry for entry in evidence)
    market_metrics = result["cross_market_topics"][0]["market_metrics"]
    assert set(market_metrics["by_market"]) == {"KR", "US"}
    assert market_metrics["by_market"]["KR"]["observation_count"] == 1
    assert market_metrics["by_market"]["US"]["observation_count"] == 1
    assert market_metrics["first_observation_gap"] == {
        "earlier_market": "KR",
        "later_market": "US",
        "elapsed_hours": 0.0,
        "basis": "source_observed_at",
        "interpretation": "descriptive_only_not_causal",
    }
    assert result["category_summary"][0]["category"] == "Future Leak"
    assert result["category_summary"][0]["signal_count"] == 2
    assert result["category_summary"][0]["market_count"] == 2
    assert result["global_timeseries"][0]["observation_count"] == 2
    assert result["global_timeseries"][0]["market_count"] == 2
    assert result["global_timeseries"][0]["source_count"] == 2
    assert len(result["market_timeseries"]) == 2
    assert {point["region"] for point in result["market_timeseries"]} == {"KR", "US"}
    assert len(result["market_comparison"]) == len(REGIONS)



def test_scan_completion_history_is_not_reported_as_source_observation_time():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "AI agents", "source_name": "KR Feed",
             "source_url": "https://kr.example/ai", "created_at": "2026-12-10T09:00:00Z",
             "source_status": "success", "stale": False},
            {"region": "US", "topic": "AI agents", "source_name": "US Feed",
             "source_url": "https://us.example/ai", "created_at": "2026-12-10T10:00:00Z",
             "source_status": "success", "stale": False},
        ],
        [],
        [
            {"observation_id": "scan-kr", "region": "KR", "topic": "AI agents",
             "source_name": "KR Feed", "observed_at": "2026-12-10T09:00:00Z",
             "timestamp_basis": "scan_completed_at"},
            {"observation_id": "scan-us", "region": "US", "topic": "AI agents",
             "source_name": "US Feed", "observed_at": "2026-12-10T10:00:00Z",
             "timestamp_basis": "scan_completed_at"},
        ],
    ]

    result = read_shared_trends(client)
    by_region = {item["region"]: item for item in result["country_coverage"]}

    assert by_region["KR"]["latest_observed_at"] is None
    assert by_region["KR"]["latest_recorded_at"] == "2026-12-10T09:00:00+00:00"
    assert by_region["KR"]["latest_timestamp_basis"] == "scan_completed_at"
    topic = result["cross_market_topics"][0]
    assert topic["market_metrics"]["first_observation_gap"] is None
    assert topic["market_metrics"]["first_observation_gap_status"] == "mixed_or_missing_timestamp_basis"


def test_market_timeseries_reports_adjacent_day_observation_velocity_only():
    client = Mock()
    client.select.side_effect = [
        [],
        [{"status": "success", "completed_at": "2026-12-10T12:00:00Z", "source_summary": {}}],
        [
            {"observation_id": "obs-1", "region": "KR", "topic": "AI agent",
             "source_name": "KR Feed", "observed_at": "2026-12-08T10:00:00Z", "timestamp_basis": "source_observed_at"},
            {"observation_id": "obs-2", "region": "KR", "topic": "AI agent",
             "source_name": "KR Feed", "observed_at": "2026-12-09T10:00:00Z", "timestamp_basis": "source_observed_at"},
            {"observation_id": "obs-3", "region": "KR", "topic": "robotics",
             "source_name": "KR Feed", "observed_at": "2026-12-09T11:00:00Z", "timestamp_basis": "source_observed_at"},
            {"observation_id": "obs-4", "region": "KR", "topic": "robotics",
             "source_name": "KR Feed", "observed_at": "2026-12-09T12:00:00Z", "timestamp_basis": "source_observed_at"},
        ],
    ]

    result = read_shared_trends(client)
    points = [point for point in result["market_timeseries"] if point["region"] == "KR"]

    assert points[0]["date"] == "2026-12-08"
    assert points[0]["observations_per_day"] == 1
    assert points[0]["previous_day_observation_count"] is None
    assert points[0]["day_over_day_change_pct"] is None
    assert points[0]["comparison_status"] == "no_adjacent_day_baseline"
    assert points[1]["date"] == "2026-12-09"
    assert points[1]["observations_per_day"] == 3
    assert points[1]["previous_day_observation_count"] == 1
    assert points[1]["day_over_day_change_pct"] == 200.0
    assert points[1]["comparison_status"] == "comparable_adjacent_day"


def test_market_timeseries_never_compares_different_timestamp_bases():
    client = Mock()
    client.select.side_effect = [
        [],
        [{"status": "success", "completed_at": "2026-12-10T12:00:00Z", "source_summary": {}}],
        [
            {"observation_id": "obs-record", "region": "KR", "topic": "AI agents",
             "source_name": "KR Feed", "observed_at": "2026-12-08T10:00:00Z",
             "timestamp_basis": "signal_record_created_at"},
            {"observation_id": "obs-source", "region": "KR", "topic": "Robotics",
             "source_name": "KR Feed", "observed_at": "2026-12-09T10:00:00Z",
             "timestamp_basis": "source_observed_at"},
        ],
    ]

    result = read_shared_trends(client)
    points = [point for point in result["market_timeseries"] if point["region"] == "KR"]

    assert points[0]["timestamp_basis"] == "signal_record_created_at"
    assert points[1]["timestamp_basis"] == "source_observed_at"
    assert points[1]["comparison_status"] == "incomparable_timestamp_basis"
    assert points[1]["previous_day_observation_count"] is None
    assert points[1]["day_over_day_change_pct"] is None


def test_market_timeseries_marks_same_day_mixed_timestamp_bases_unavailable():
    client = Mock()
    client.select.side_effect = [
        [],
        [{"status": "success", "completed_at": "2026-12-10T12:00:00Z", "source_summary": {}}],
        [
            {"observation_id": "obs-source", "region": "KR", "topic": "AI agents",
             "source_name": "KR Feed", "observed_at": "2026-12-09T10:00:00Z",
             "timestamp_basis": "source_observed_at"},
            {"observation_id": "obs-record", "region": "KR", "topic": "Robotics",
             "source_name": "KR Feed", "observed_at": "2026-12-09T11:00:00Z",
             "timestamp_basis": "signal_record_created_at"},
        ],
    ]

    result = read_shared_trends(client)
    point = next(item for item in result["market_timeseries"] if item["region"] == "KR")

    assert point["timestamp_basis"] == "mixed_or_missing_timestamp_basis"
    assert point["comparison_status"] == "mixed_or_missing_timestamp_basis"
    assert point["previous_day_observation_count"] is None
    assert point["day_over_day_change_pct"] is None



def test_market_timeseries_excludes_global_unknown_and_unrecognized_scopes():
    client = Mock()
    client.select.side_effect = [
        [],
        [{"status": "success", "completed_at": "2026-12-10T12:00:00Z", "source_summary": {}}],
        [
            {"observation_id": "obs-kr", "region": "KR", "topic": "AI agents",
             "source_name": "KR Feed", "observed_at": "2026-12-09T10:00:00Z",
             "timestamp_basis": "source_observed_at"},
            {"observation_id": "obs-global", "region": "GLOBAL", "topic": "AI agents",
             "source_name": "Global Feed", "observed_at": "2026-12-09T10:01:00Z",
             "timestamp_basis": "source_observed_at"},
            {"observation_id": "obs-un", "region": "UN", "topic": "AI agents",
             "source_name": "Unknown Feed", "observed_at": "2026-12-09T10:02:00Z",
             "timestamp_basis": "source_observed_at"},
            {"observation_id": "obs-zz", "region": "ZZ", "topic": "AI agents",
             "source_name": "Unmapped Feed", "observed_at": "2026-12-09T10:03:00Z",
             "timestamp_basis": "source_observed_at"},
        ],
    ]

    result = read_shared_trends(client)

    assert [(point["region"], point["observation_count"]) for point in result["market_timeseries"]] == [("KR", 1)]
    assert result["global_timeseries"] == [{
        "date": "2026-12-09",
        "observation_count": 1,
        "market_count": 1,
        "source_count": 1,
    }]



def test_reads_more_than_two_thousand_observations_for_complete_bounded_history():
    client = Mock()
    observations = [
        {
            "region": "KR",
            "topic": f"topic-{index}",
            "source_name": "KR Feed",
            "observed_at": f"2026-12-{(index % 5) + 1:02d}T10:00:00+00:00",
        }
        for index in range(2101)
    ]
    client.select.side_effect = [
        [],
        [{"status": "success", "completed_at": "2026-12-09T12:00:00Z", "source_summary": {}}],
        observations,
    ]

    result = read_shared_trends(client)

    assert sum(point["observation_count"] for point in result["global_timeseries"]) == 2101
    assert sum(point["observation_count"] for point in result["market_timeseries"]) == 2101
    kr = next(item for item in result["country_coverage"] if item["region"] == "KR")
    assert kr["observation_count"] == 2101
    assert kr["observation_topic_count"] == 2101
    assert result["global_summary"]["history_observation_count"] == 2101
    assert result["global_summary"]["history_market_count"] == 1
    history_request = client.select.call_args_list[2].args[1]
    assert history_request["limit"] == "5000"

def test_keyset_pagination_survives_insert_between_pages_without_skips_or_duplicates():
    observations = [
        {
            "observation_id": f"{index:04d}",
            "region": "KR",
            "topic": f"topic-{index}",
            "source_name": "KR Feed",
            "observed_at": "2026-12-09T10:00:00+00:00",
        }
        for index in range(2101)
    ]

    class CappedPostgrestClient:
        def __init__(self):
            self.page_requests = []
            self.inserted = False
            self.returned_ids = []

        def select(self, table, params):
            if table == "public_trend_signals":
                return []
            if table == "public_trend_scans":
                return [{"status": "success", "completed_at": "2026-12-09T12:00:00Z", "source_summary": {}}]
            if table != "public_trend_signal_observations":
                raise AssertionError(f"Unexpected table: {table}")
            cursor_filter = params.get("or")
            cursor = cursor_filter.rsplit("observation_id.gt.", 1)[1].rstrip(")") if cursor_filter else None
            self.page_requests.append(cursor)
            if self.page_requests and len(self.page_requests) == 2 and not self.inserted:
                observations.append({
                    "observation_id": "0000x",
                    "region": "KR",
                    "topic": "insert-before-current-cursor",
                    "source_name": "KR Feed",
                    "observed_at": "2026-12-09T10:00:00+00:00",
                })
                observations.sort(key=lambda row: row["observation_id"])
                self.inserted = True
            candidates = [row for row in observations if cursor is None or row["observation_id"] > cursor]
            page = candidates[:333]
            self.returned_ids.extend(row["observation_id"] for row in page)
            return page

    client = CappedPostgrestClient()
    result = read_shared_trends(client)

    assert sum(point["observation_count"] for point in result["global_timeseries"]) == 2101
    assert sum(point["observation_count"] for point in result["market_timeseries"]) == 2101
    assert len(client.returned_ids) == len(set(client.returned_ids)) == 2101
    assert set(client.returned_ids) == {f"{index:04d}" for index in range(2101)}
    # The late insert sorts before the cursor and is intentionally outside this scan;
    # all original rows remain present exactly once despite the shifting page boundary.
    assert client.page_requests[0] is None
    assert all(cursor is not None for cursor in client.page_requests[1:])


def test_preserves_historical_observations_when_current_scan_has_no_signals():
    client = Mock()
    client.select.side_effect = [
        [],
        [{
            "status": "success",
            "completed_at": "2026-12-02T10:00:00+00:00",
            "item_count": 0,
            "source_summary": {"Google Trends KR": {"region": "KR", "status": "success", "item_count": 0}},
        }],
        [{
            "region": "KR",
            "topic": "AI agents",
            "source_name": "Google Trends KR",
            "source_score": 120,
            "source_score_label": "traffic",
            "source_rank": 1,
            "observed_at": "2026-12-01T10:00:00+00:00",
        }],
    ]

    result = read_shared_trends(client, limit=30)

    assert result["items"] == []
    assert result["global_timeseries"] == [{
        "date": "2026-12-01",
        "observation_count": 1,
        "market_count": 1,
        "source_count": 1,
    }]
    assert result["market_timeseries"] == [{
        "date": "2026-12-01",
        "region": "KR",
        "observation_count": 1,
        "unique_topic_count": 1,
        "source_count": 1,
    }]
    assert client.select.call_count == 3


def test_missing_observation_table_keeps_trend_read_model_available_during_rollout():
    client = Mock()
    client.select.side_effect = [
        [{"region": "KR", "topic": "AI agents", "source_name": "Google Trends KR", "rank_no": 1}],
        [{"status": "success", "completed_at": "2026-12-02T10:00:00+00:00", "source_summary": {}}],
        SupabaseRestError(404, "public_trend_signal_observations relation does not exist"),
    ]

    result = read_shared_trends(client)

    assert result["available"] is True
    assert result["items"][0]["topic"] == "AI agents"
    assert result["observations_available"] is False
    assert result["observation_store_available"] is False
    assert result["global_timeseries"] == []


from trend_identity import normalize_topic_identity


def test_normalizes_only_explicit_evidence_backed_canonical_identity():
    identity = normalize_topic_identity({
        "canonical_topic_id": " Wikidata:Q42 ",
        "canonical_topic_label": "Douglas Adams",
        "canonical_topic_language": "EN",
        "canonical_topic_match_method": "curated_alias_registry",
        "canonical_topic_evidence": "Reviewed against the canonical entity record",
        "canonical_topic_evidence_url": "https://www.wikidata.org/wiki/Q42",
    })
    assert identity == {
        "canonical_topic_id": "wikidata:q42",
        "canonical_topic_label": "Douglas Adams",
        "canonical_topic_language": "en",
        "canonical_topic_match_method": "curated_alias_registry",
        "canonical_topic_evidence": "Reviewed against the canonical entity record",
        "canonical_topic_evidence_url": "https://www.wikidata.org/wiki/Q42",
    }


def test_rejects_identity_without_method_language_or_evidence():
    base = {
        "canonical_topic_id": "wikidata:q42",
        "canonical_topic_label": "Douglas Adams",
        "canonical_topic_language": "en",
        "canonical_topic_match_method": "curated_alias_registry",
        "canonical_topic_evidence": "reviewed",
    }
    assert normalize_topic_identity({**base, "canonical_topic_evidence": ""}) is None
    assert normalize_topic_identity({**base, "canonical_topic_match_method": "semantic_guess"}) is None
    assert normalize_topic_identity({**base, "canonical_topic_language": "not a language"}) is None
    assert normalize_topic_identity({**base, "canonical_topic_id": "bad id"}) is None
    assert normalize_topic_identity({**base, "canonical_topic_id": "x" * 129}) is None
    assert normalize_topic_identity({**base, "canonical_topic_match_method": "provider_entity_id", "canonical_topic_id": "bare-id"}) is None


def test_rejects_unsafe_identity_evidence_urls_without_other_evidence():
    base = {
        "canonical_topic_id": "entity:42",
        "canonical_topic_label": "Example entity",
        "canonical_topic_language": "ja",
        "canonical_topic_match_method": "human_verified",
        "canonical_topic_evidence_url": "javascript:alert(1)",
    }
    assert normalize_topic_identity(base) is None
    assert normalize_topic_identity({
        **base, "canonical_topic_evidence": "note",
        "canonical_topic_evidence_url": "http://example.org/evidence",
    })["canonical_topic_evidence_url"] is None


def test_cross_language_topic_requires_explicit_identity_and_distinct_markets():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "인공지능 에이전트", "source_name": "",
             "source_url": "https://example.kr/a", "created_at": "2026-12-09T00:00:00Z", "rank_no": 1,
             "canonical_topic_id": "nexus:ai-agent", "canonical_topic_label": "AI agent",
             "canonical_topic_language": "ko", "canonical_topic_match_method": "curated_alias_registry",
             "canonical_topic_evidence": "Curated multilingual alias record"},
            {"region": "US", "topic": "AI agent", "source_name": "US Feed",
             "source_url": "https://example.com/a", "created_at": "2026-12-09T00:01:00Z", "rank_no": 1,
             "canonical_topic_id": "nexus:ai-agent", "canonical_topic_label": "AI agent",
             "canonical_topic_language": "en", "canonical_topic_match_method": "curated_alias_registry",
             "canonical_topic_evidence": "Curated multilingual alias record"},
            {"region": "JP", "topic": "AIエージェント", "source_name": "JP Feed",
             "source_url": "https://example.jp/a", "created_at": "2026-12-09T00:02:00Z", "rank_no": 1,
             "canonical_topic_id": "nexus:ai-agent", "canonical_topic_label": "AI agent",
             "canonical_topic_language": "ja", "canonical_topic_match_method": "curated_alias_registry",
             "canonical_topic_evidence": "Curated multilingual alias record"},
            {"region": "GLOBAL", "topic": "AI agent", "source_name": "Global Feed",
             "source_url": "https://example.org/global", "created_at": "2026-12-09T00:03:30Z", "rank_no": 1,
             "canonical_topic_id": "nexus:ai-agent", "canonical_topic_label": "AI agent",
             "canonical_topic_language": "es", "canonical_topic_match_method": "curated_alias_registry",
             "canonical_topic_evidence": "Curated multilingual alias record"},
            {"region": "FR", "topic": "agent IA", "source_name": "FR Feed",
             "source_url": "https://example.fr/a", "created_at": "2026-12-09T00:03:00Z", "rank_no": 1},
        ],
        [{"status": "success", "completed_at": "2026-12-09T00:05:00Z", "source_summary": {}}],
        [
            {"observation_id": "obs-kr-entity-001", "region": "KR", "topic": "인공지능 에이전트",
             "source_name": "", "source_url": "https://example.kr/a", "observed_at": "2026-12-09T00:00:00Z"},
            {"observation_id": "obs-us-entity-001", "region": "US", "topic": "AI agent",
             "source_name": "US Feed", "source_url": "https://example.com/a", "observed_at": "2026-12-09T00:01:00Z"},
            {"observation_id": "obs-jp-entity-001", "region": "JP", "topic": "AIエージェント",
             "source_name": "JP Feed", "source_url": "https://example.jp/a", "observed_at": "2026-12-09T00:02:00Z"},
        ],
    ]
    result = read_shared_trends(client)
    groups = result["cross_language_topics"]
    assert len(groups) == 1
    group = groups[0]
    assert group["canonical_topic_id"] == "nexus:ai-agent"
    assert group["languages"] == ["en", "ja", "ko"]
    assert group["regions"] == ["JP", "KR", "US"]
    assert group["market_count"] == 3
    assert group["source_count"] == 3
    assert group["relationship_claim"] == "verified_entity_identity_only"
    assert [entry["region"] for entry in group["market_evidence"]] == ["KR", "US", "JP"]
    assert [entry["evidence_id"] for entry in group["market_evidence"]] == [
        "obs-kr-entity-001", "obs-us-entity-001", "obs-jp-entity-001",
    ]
    assert result["items"][-1].get("canonical_topic_id") is None


def test_conflicting_canonical_labels_are_withheld_from_cross_language_groups():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "토픽", "source_name": "KR",
             "canonical_topic_id": "entity:shared", "canonical_topic_label": "Label A",
             "canonical_topic_language": "ko", "canonical_topic_match_method": "human_verified",
             "canonical_topic_evidence": "review A"},
            {"region": "US", "topic": "Topic", "source_name": "US",
             "canonical_topic_id": "entity:shared", "canonical_topic_label": "Label B",
             "canonical_topic_language": "en", "canonical_topic_match_method": "human_verified",
             "canonical_topic_evidence": "review B"},
        ],
        [{"status": "success", "completed_at": "2026-12-09T00:05:00Z", "source_summary": {}}],
        [],
    ]
    assert read_shared_trends(client)["cross_language_topics"] == []


def test_same_display_name_in_multiple_markets_does_not_share_freshness():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "Market signal", "source_name": "Shared Feed",
             "source_url": "https://example.com/kr", "created_at": "2026-12-14T10:00:00Z"},
            {"region": "US", "topic": "Market signal", "source_name": "Shared Feed",
             "source_url": "https://example.com/us", "created_at": "2026-12-14T10:00:00Z"},
        ],
        [{
            "status": "success",
            "completed_at": "2026-12-14T10:05:00Z",
            "source_summary": {
                "Shared Feed": {"region": "KR", "status": "success", "item_count": 1},
            },
        }],
        [],
    ]

    result = read_shared_trends(client)
    by_region = {item["region"]: item for item in result["items"]}

    assert by_region["KR"]["source_status"] == "success"
    assert by_region["KR"]["stale"] is False
    assert by_region["US"]["source_status"] == "unknown"
    assert by_region["US"]["stale"] is True


def test_falls_back_to_legacy_select_when_identity_migration_is_not_applied():
    client = Mock()
    missing_column = lambda: SupabaseRestError(
        400, "Supabase rejected the workspace data request", provider_code="PGRST204"
    )
    client.select.side_effect = [
        missing_column(),
        [{"region": "KR", "topic": "Topic", "source_name": "KR"}],
        [{"status": "success", "source_summary": {}}],
        missing_column(),
        [],
    ]
    result = read_shared_trends(client)
    assert result["items"][0]["topic"] == "Topic"
    assert result["cross_language_topics"] == []
    assert result["canonical_identity_metadata_available"] is False
    assert client.select.call_count == 5


def test_does_not_retry_identity_projection_for_unrelated_bad_request():
    client = Mock()
    client.select.side_effect = SupabaseRestError(
        400, "Supabase rejected the workspace data request", provider_code="PGRST100"
    )
    try:
        read_shared_trends(client)
    except SupabaseRestError as exc:
        assert exc.provider_code == "PGRST100"
    else:
        raise AssertionError("unrelated PostgREST 400 must propagate")
    assert client.select.call_count == 1


def test_does_not_retry_observation_projection_for_unrelated_bad_request():
    client = Mock()
    client.select.side_effect = [
        [],
        [],
        SupabaseRestError(
            400, "Supabase rejected the workspace data request", provider_code="PGRST100"
        ),
    ]
    try:
        read_shared_trends(client)
    except SupabaseRestError as exc:
        assert exc.provider_code == "PGRST100"
    else:
        raise AssertionError("unrelated observation PostgREST 400 must propagate")
    assert client.select.call_count == 3



def test_cross_market_overlap_excludes_global_unknown_and_unrecognized_scopes():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "AI agents", "source_name": "KR Feed",
             "source_url": "https://example.kr/a", "created_at": "2026-12-09T00:00:00Z"},
            {"region": "US", "topic": "AI agents", "source_name": "US Feed",
             "source_url": "https://example.com/a", "created_at": "2026-12-09T00:01:00Z"},
            {"region": "GLOBAL", "topic": "AI agents", "source_name": "Global Feed",
             "source_url": "https://example.org/global", "created_at": "2026-12-09T00:02:00Z"},
            {"region": "UN", "topic": "AI agents", "source_name": "Unknown Feed",
             "source_url": "https://example.net/unknown", "created_at": "2026-12-09T00:03:00Z"},
            {"region": "ZZ", "topic": "AI agents", "source_name": "Unmapped Feed",
             "source_url": "https://example.zz/a", "created_at": "2026-12-09T00:04:00Z"},
            {"region": "GLOBAL", "topic": "single scope", "source_name": "Global Feed"},
        ],
        [{"status": "success", "completed_at": "2026-12-09T00:05:00Z", "source_summary": {}}],
        [],
    ]

    result = read_shared_trends(client)

    assert len(result["cross_market_topics"]) == 1
    group = result["cross_market_topics"][0]
    assert group["topic"] == "AI agents"
    assert group["regions"] == ["KR", "US"]
    assert group["market_count"] == 2
    assert [entry["region"] for entry in group["market_evidence"]] == ["KR", "US"]



def test_stale_only_market_is_not_mislabeled_as_freshly_observed():
    client = Mock()
    client.select.side_effect = [
        [{
            "region": "KR", "topic": "AI agents", "source_name": "Google Trends KR",
            "source_url": "https://trends.google.com/trends/trendingsearches/daily?geo=KR",
            "created_at": "2026-12-09T01:00:00Z", "rank_no": 1,
        }],
        [{
            "status": "partial", "completed_at": "2026-12-09T02:00:00Z",
            "source_summary": {
                "Google Trends KR": {"region": "KR", "status": "failed", "item_count": 0},
            },
        }],
        [],
    ]

    result = read_shared_trends(client, limit=30)

    kr = next(item for item in result["country_coverage"] if item["region"] == "KR")
    assert kr["coverage_status"] == "stale_only"
    assert kr["signal_count"] == 1
    assert kr["fresh_signal_count"] == 0
    assert kr["stale_signal_count"] == 1
    assert result["global_summary"]["observed_market_count"] == 1
    assert result["global_summary"]["fresh_observed_market_count"] == 0
    assert result["global_summary"]["stale_only_market_count"] == 1

def test_explicitly_stale_signal_is_not_fresh_even_when_source_status_is_success():
    client = Mock()
    client.select.side_effect = [
        [{
            "region": "KR", "topic": "AI agents", "source_name": "Google Trends KR",
            "source_url": "https://trends.google.com/trends/trendingsearches/daily?geo=KR",
            "created_at": "2026-12-09T01:00:00Z", "rank_no": 1,
            "source_status": "success", "stale": True,
        }],
        [{
            "status": "success", "completed_at": "2026-12-09T02:00:00Z",
            "source_summary": {
                "Google Trends KR": {"region": "KR", "status": "success", "item_count": 1},
            },
        }],
        [],
    ]

    result = read_shared_trends(client, limit=30)

    kr = next(item for item in result["country_coverage"] if item["region"] == "KR")
    assert kr["coverage_status"] == "stale_only"
    assert kr["signal_count"] == 1
    assert kr["fresh_signal_count"] == 0
    assert kr["stale_signal_count"] == 1
    assert result["global_summary"]["fresh_observed_market_count"] == 0
    assert result["global_summary"]["stale_only_market_count"] == 1


def test_same_title_from_same_source_keeps_distinct_article_urls_and_dedupes_exact_repeats():
    client = Mock()
    rows = [
        {"region": "KR", "topic": "AI agents", "source_name": "KR News",
         "source_url": "https://news.example.kr/story-a", "created_at": "2026-12-09T09:00:00Z", "rank_no": 1},
        {"region": "KR", "topic": "AI agents", "source_name": "KR News",
         "source_url": "https://news.example.kr/story-b", "created_at": "2026-12-09T09:01:00Z", "rank_no": 2},
        {"region": "KR", "topic": "AI agents", "source_name": "KR News",
         "source_url": "https://news.example.kr/story-a", "created_at": "2026-12-09T09:00:00Z", "rank_no": 1},
    ]
    client.select.side_effect = [
        rows,
        [{"status": "success", "completed_at": "2026-12-09T09:02:00Z",
          "source_summary": {"KR News": {"region": "KR", "status": "success", "item_count": 2}}}],
        [],
    ]

    result = read_shared_trends(client)

    assert len(result["items"]) == 2
    assert {item["source_url"] for item in result["items"]} == {
        "https://news.example.kr/story-a",
        "https://news.example.kr/story-b",
    }
    assert result["country_coverage"][0]["signal_count"] == 2

def test_same_title_articles_keep_separate_source_url_history():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "AI agents", "source_name": "KR News",
             "source_url": "https://news.example.kr/story-a", "rank_no": 1, "source_score": 130,
             "source_score_label": "mentions", "created_at": "2026-12-09T09:00:00Z"},
            {"region": "KR", "topic": "AI agents", "source_name": "KR News",
             "source_url": "https://news.example.kr/story-b", "rank_no": 2, "source_score": 80,
             "source_score_label": "mentions", "created_at": "2026-12-09T09:00:00Z"},
        ],
        [{"status": "success", "completed_at": "2026-12-09T09:02:00Z",
          "source_summary": {"KR News": {"region": "KR", "status": "success", "item_count": 2}}}],
        [
            {"region": "KR", "topic": "AI agents", "source_name": "KR News",
             "source_url": "https://news.example.kr/story-a", "source_score": 100,
             "source_score_label": "mentions", "observed_at": "2026-12-09T08:00:00Z", "timestamp_basis": "source_observed_at"},
            {"region": "KR", "topic": "AI agents", "source_name": "KR News",
             "source_url": "https://news.example.kr/story-b", "source_score": 60,
             "source_score_label": "mentions", "observed_at": "2026-12-09T08:01:00Z"},
        ],
    ]

    result = read_shared_trends(client)

    by_url = {item["source_url"]: item for item in result["items"]}
    assert by_url["https://news.example.kr/story-a"]["history"] == [{
        "observed_at": "2026-12-09T08:00:00Z",
        "source_score": 100,
        "source_score_label": "mentions",
        "source_rank": None,
    }]
    assert by_url["https://news.example.kr/story-b"]["history"] == [{
        "observed_at": "2026-12-09T08:01:00Z",
        "source_score": 60,
        "source_score_label": "mentions",
        "source_rank": None,
    }]



def test_growth_never_compares_provider_observation_clock_with_current_scan_clock():
    client = Mock()
    client.select.side_effect = [
        [{
            "region": "KR", "topic": "AI agents", "source_name": "KR Feed",
            "source_url": "https://example.kr/ai-agents", "rank_no": 1,
            "source_score": 120, "source_score_label": "traffic",
            "created_at": "2026-12-09T12:00:00Z",
        }],
        [{
            "status": "success", "completed_at": "2026-12-09T12:02:00Z",
            "source_summary": {"KR Feed": {"region": "KR", "status": "success", "item_count": 1}},
        }],
        [
            {"observation_id": "obs-1", "region": "KR", "topic": "AI agents",
             "source_name": "KR Feed", "source_url": "https://example.kr/ai-agents",
             "source_score": 80, "source_score_label": "traffic",
             "observed_at": "2026-12-09T08:00:00Z", "timestamp_basis": "source_observed_at"},
            {"observation_id": "obs-2", "region": "KR", "topic": "AI agents",
             "source_name": "KR Feed", "source_url": "https://example.kr/ai-agents",
             "source_score": 100, "source_score_label": "traffic",
             "observed_at": "2026-12-09T09:00:00Z", "timestamp_basis": "source_observed_at"},
        ],
    ]

    result = read_shared_trends(client)
    item = result["items"][0]

    assert item["growth_pct"] is None
    assert {entry["timestamp_basis"] for entry in item["history"]} == {"source_observed_at"}


def test_growth_uses_only_matching_nexus_record_time_history():
    client = Mock()
    client.select.side_effect = [
        [{
            "region": "KR", "topic": "AI agents", "source_name": "KR Feed",
            "source_url": "https://example.kr/ai-agents", "rank_no": 1,
            "source_score": 120, "source_score_label": "traffic",
            "created_at": "2026-12-09T12:00:00Z",
        }],
        [{
            "status": "success", "completed_at": "2026-12-09T12:02:00Z",
            "source_summary": {"KR Feed": {"region": "KR", "status": "success", "item_count": 1}},
        }],
        [
            {"observation_id": "obs-1", "region": "KR", "topic": "AI agents",
             "source_name": "KR Feed", "source_url": "https://example.kr/ai-agents",
             "source_score": 80, "source_score_label": "traffic",
             "observed_at": "2026-12-09T08:00:00Z", "timestamp_basis": "signal_record_created_at"},
            {"observation_id": "obs-2", "region": "KR", "topic": "AI agents",
             "source_name": "KR Feed", "source_url": "https://example.kr/ai-agents",
             "source_score": 100, "source_score_label": "traffic",
             "observed_at": "2026-12-09T09:00:00Z", "timestamp_basis": "signal_record_created_at"},
        ],
    ]

    result = read_shared_trends(client)
    item = result["items"][0]

    assert item["growth_pct"] == 20.0
    assert {entry["timestamp_basis"] for entry in item["history"]} == {"signal_record_created_at"}


def test_growth_uses_latest_matching_record_time_sample_from_descending_history():
    client = Mock()
    client.select.side_effect = [
        [{
            "region": "KR", "topic": "AI agents", "source_name": "KR Feed",
            "source_url": "https://example.kr/ai-agents", "rank_no": 1,
            "source_score": 120, "source_score_label": "traffic",
            "created_at": "2026-12-09T12:00:00Z",
        }],
        [{
            "status": "success", "completed_at": "2026-12-09T12:02:00Z",
            "source_summary": {"KR Feed": {"region": "KR", "status": "success", "item_count": 1}},
        }],
        [
            # Match the production PostgREST ordering: newest observation first.
            {"observation_id": "obs-source-newest", "region": "KR", "topic": "AI agents",
             "source_name": "KR Feed", "source_url": "https://example.kr/ai-agents",
             "source_score": 115, "source_score_label": "traffic",
             "observed_at": "2026-12-09T11:00:00Z", "timestamp_basis": "source_observed_at"},
            {"observation_id": "obs-record-latest", "region": "KR", "topic": "AI agents",
             "source_name": "KR Feed", "source_url": "https://example.kr/ai-agents",
             "source_score": 100, "source_score_label": "traffic",
             "observed_at": "2026-12-09T09:00:00Z", "timestamp_basis": "signal_record_created_at"},
            {"observation_id": "obs-record-oldest", "region": "KR", "topic": "AI agents",
             "source_name": "KR Feed", "source_url": "https://example.kr/ai-agents",
             "source_score": 80, "source_score_label": "traffic",
             "observed_at": "2026-12-09T08:00:00Z", "timestamp_basis": "signal_record_created_at"},
        ],
    ]

    result = read_shared_trends(client)
    item = result["items"][0]

    # Growth must compare against 100 (the latest comparable prior sample),
    # not 80 (the oldest sample encountered after reversing a DESC query).
    assert item["growth_pct"] == 20.0


def test_growth_uses_single_prior_matching_record_time_sample():
    client = Mock()
    client.select.side_effect = [
        [{
            "region": "KR", "topic": "AI agents", "source_name": "KR Feed",
            "source_url": "https://example.kr/ai-agents", "rank_no": 1,
            "source_score": 120, "source_score_label": "traffic",
            "created_at": "2026-12-09T12:00:00Z",
        }],
        [{
            "status": "success", "completed_at": "2026-12-09T12:02:00Z",
            "source_summary": {"KR Feed": {"region": "KR", "status": "success", "item_count": 1}},
        }],
        [{
            "observation_id": "obs-record-prior", "region": "KR", "topic": "AI agents",
            "source_name": "KR Feed", "source_url": "https://example.kr/ai-agents",
            "source_score": 100, "source_score_label": "traffic",
            "observed_at": "2026-12-09T09:00:00Z",
            "timestamp_basis": "signal_record_created_at",
        }],
    ]

    result = read_shared_trends(client)
    item = result["items"][0]

    assert item["growth_pct"] == 20.0


def test_legacy_observation_rows_are_never_mislabeled_as_source_observed_time():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "AI agents", "source_name": "KR Feed",
             "source_url": "https://example.kr/a", "created_at": "2026-12-09T12:00:00Z"},
            {"region": "US", "topic": "AI agents", "source_name": "US Feed",
             "source_url": "https://example.com/a", "created_at": "2026-12-09T12:01:00Z"},
        ],
        [{"status": "success", "completed_at": "2026-12-09T12:02:00Z", "source_summary": {}}],
        [
            {"region": "KR", "topic": "AI agents", "source_name": "KR Feed",
             "source_url": "https://example.kr/a", "observed_at": "2026-12-09T08:00:00Z"},
            {"region": "US", "topic": "AI agents", "source_name": "US Feed",
             "source_url": "https://example.com/a", "observed_at": "2026-12-09T09:00:00Z"},
        ],
    ]

    result = read_shared_trends(client)
    evidence = result["cross_market_topics"][0]["market_evidence"]

    assert {entry["timestamp_basis"] for entry in evidence} == {"signal_record_created_at"}
    gap = result["cross_market_topics"][0]["market_metrics"]["first_observation_gap"]
    assert gap["basis"] == "signal_record_created_at"
    assert result["cross_market_topics"][0]["market_metrics"]["first_observation_gap_status"] == "comparable_timestamp_basis"


def test_cross_market_evidence_uses_source_observation_time_not_signal_row_creation_time():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "AI agents", "source_name": "KR Feed",
             "source_url": "https://example.kr/a", "created_at": "2026-12-09T12:00:00Z"},
            {"region": "US", "topic": "AI agents", "source_name": "US Feed",
             "source_url": "https://example.com/a", "created_at": "2026-12-09T12:01:00Z"},
        ],
        [{"status": "success", "completed_at": "2026-12-09T12:02:00Z", "source_summary": {}}],
        [
            {"region": "KR", "topic": "AI agents", "source_name": "KR Feed",
             "source_url": "https://example.kr/a", "observed_at": "2026-12-09T08:00:00Z", "timestamp_basis": "source_observed_at"},
            {"region": "KR", "topic": "AI agents", "source_name": "KR Feed",
             "source_url": "https://example.kr/a", "observed_at": "2026-12-09T11:00:00Z", "timestamp_basis": "source_observed_at"},
            {"region": "US", "topic": "AI agents", "source_name": "US Feed",
             "source_url": "https://example.com/a", "observed_at": "2026-12-09T09:00:00Z", "timestamp_basis": "source_observed_at"},
            {"region": "US", "topic": "AI agents", "source_name": "US Feed",
             "source_url": "https://example.com/a", "observed_at": "2026-12-09T12:00:00Z", "timestamp_basis": "source_observed_at"},
        ],
    ]

    result = read_shared_trends(client)
    evidence = result["cross_market_topics"][0]["market_evidence"]

    assert [entry["recorded_at"] for entry in evidence] == [
        "2026-12-09T08:00:00Z", "2026-12-09T09:00:00Z",
    ]
    assert all(entry["timestamp_basis"] == "source_observed_at" for entry in evidence)


def test_falls_back_to_legacy_projection_for_postgres_undefined_column_sqlstate():
    client = Mock()
    missing_column = lambda: SupabaseRestError(
        400, "Supabase rejected the workspace data request", provider_code="42703"
    )
    client.select.side_effect = [
        missing_column(),
        [{"region": "KR", "topic": "Topic", "source_name": "KR"}],
        [{"status": "success", "source_summary": {}}],
        missing_column(),
        [],
    ]
    result = read_shared_trends(client)
    assert result["items"][0]["topic"] == "Topic"
    assert result["cross_language_topics"] == []
    assert result["canonical_identity_metadata_available"] is False
    assert client.select.call_count == 5



def test_fallback_market_signals_join_exact_title_overlap_without_claiming_source_observation_time():
    existing = [{
        "topic": "AI agents",
        "match_method": "normalized_exact_title",
        "regions": ["KR", "US"],
        "market_count": 2,
        "source_count": 2,
        "market_evidence": [{
            "region": "KR", "source_name": "KR Feed", "source_url": "https://kr.example/a",
            "recorded_at": "2026-12-10T09:00:00Z", "timestamp_basis": "source_observed_at",
        }],
    }]
    fallback = [
        {"region": "JP", "topic": "AI agents", "source_name": "JP Feed",
         "source_url": "https://jp.example/a", "created_at": "2026-12-10T10:00:00Z"},
        {"region": "GLOBAL", "topic": "AI agents", "source_name": "Global Feed",
         "created_at": "2026-12-10T10:01:00Z"},
        {"region": "DE", "topic": "New exact title", "source_name": "DE Feed",
         "source_url": "https://de.example/a", "created_at": "2026-12-10T10:02:00Z"},
        {"region": "FR", "topic": " New   Exact Title ", "source_name": "FR Feed",
         "source_url": "https://fr.example/a", "created_at": "2026-12-10T10:03:00Z"},
    ]

    merged = merge_fallback_cross_market_topics(existing, fallback)

    ai_agents = next(item for item in merged if item["topic"] == "AI agents")
    assert ai_agents["regions"] == ["JP", "KR", "US"]
    assert ai_agents["market_count"] == 3
    assert ai_agents["markets_without_source_evidence"] == ["US"]
    assert {item["region"] for item in ai_agents["market_evidence"]} == {"JP", "KR"}
    jp_evidence = next(item for item in ai_agents["market_evidence"] if item["region"] == "JP")
    assert jp_evidence["timestamp_basis"] == "signal_record_created_at"
    assert jp_evidence["recorded_at"] == "2026-12-10T10:00:00Z"

    normalized = next(item for item in merged if item["topic"] == "New exact title")
    assert normalized["regions"] == ["DE", "FR"]
    assert normalized["markets_without_source_evidence"] == []
    assert all(item["timestamp_basis"] == "signal_record_created_at" for item in normalized["market_evidence"])
    assert all("GLOBAL" not in item["regions"] for item in merged)
    assert existing[0]["regions"] == ["KR", "US"]


def test_url_only_source_counts_as_attributed_source_and_malformed_count_is_safe():
    existing = [{
        "topic": "URL only source",
        "regions": ["KR", "US"],
        "source_count": "not-a-number",
        "market_evidence": [{
            "region": "KR",
            "source_name": "",
            "source_url": "https://news.example/story",
            "recorded_at": "2026-12-10T09:00:00Z",
        }],
    }]

    merged = merge_fallback_cross_market_topics(existing, [])

    topic = next(item for item in merged if item["topic"] == "URL only source")
    assert topic["markets_without_source_evidence"] == ["US"]
    assert topic["source_count"] == 1


def test_market_without_source_attribution_is_not_counted_as_evidence():
    existing = [{
        "topic": "Sparse provenance",
        "regions": ["KR", "US"],
        "market_count": 2,
        "source_count": 1,
        "market_evidence": [{
            "region": "KR",
            "source_name": "",
            "source_url": "",
            "recorded_at": "2026-12-10T09:00:00Z",
        }],
    }]

    merged = merge_fallback_cross_market_topics(existing, [])

    topic = next(item for item in merged if item["topic"] == "Sparse provenance")
    assert topic["markets_without_source_evidence"] == ["KR", "US"]
    assert topic["market_count"] == 2

def test_url_only_sources_are_counted_in_market_and_cross_market_summaries():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "AI agents", "source_name": "",
             "source_url": "https://kr.example/feed", "created_at": "2026-12-10T09:00:00Z"},
            {"region": "US", "topic": "AI agents", "source_name": None,
             "source_url": "https://us.example/feed", "created_at": "2026-12-10T09:01:00Z"},
        ],
        [{"status": "success", "completed_at": "2026-12-10T09:02:00Z", "source_summary": {}}],
        [
            {"region": "KR", "topic": "AI agents", "source_name": "",
             "source_url": "https://kr.example/feed", "observed_at": "2026-12-10T08:00:00Z"},
            {"region": "US", "topic": "AI agents", "source_name": None,
             "source_url": "https://us.example/feed", "observed_at": "2026-12-10T08:01:00Z"},
        ],
    ]

    result = read_shared_trends(client)

    assert result["country_coverage"][0]["source_count"] == 1
    assert result["country_coverage"][1]["source_count"] == 1
    assert result["country_coverage"][0]["observation_source_count"] == 1
    assert result["country_coverage"][1]["observation_source_count"] == 1
    overlap = next(item for item in result["cross_market_topics"] if item["topic"] == "AI agents")
    assert overlap["source_count"] == 2
    assert result["global_summary"]["observed_source_count"] == 2
    assert result["category_summary"][0]["source_count"] == 2

def test_cross_market_source_count_dedupes_case_variants_of_same_provider_name():
    existing = [{
        "topic": "Case-insensitive source",
        "regions": ["KR", "US"],
        "source_count": 0,
        "market_evidence": [
            {"region": "KR", "source_name": "Google Trends", "source_url": "https://trends.google.com/a"},
            {"region": "US", "source_name": "google trends", "source_url": "https://trends.google.com/b"},
        ],
    }]

    merged = merge_fallback_cross_market_topics(existing, [])

    topic = next(item for item in merged if item["topic"] == "Case-insensitive source")
    assert topic["source_count"] == 1
    assert topic["markets_without_source_evidence"] == []

def test_url_only_same_market_signals_keep_distinct_articles_and_rank_cohorts():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "AI agents", "source_name": "",
             "source_url": "https://feed-one.example/ai-agents",
             "created_at": "2026-12-10T09:00:00Z", "rank_no": 1},
            {"region": "KR", "topic": "AI agents", "source_name": None,
             "source_url": "https://feed-two.example/ai-agents",
             "created_at": "2026-12-10T09:01:00Z", "rank_no": 2},
        ],
        [{"status": "success", "completed_at": "2026-12-10T09:02:00Z",
          "source_summary": {}}],
        [],
    ]

    result = read_shared_trends(client)

    assert len(result["items"]) == 2
    assert result["market_summary"]["KR"]["signal_count"] == 2
    assert result["market_summary"]["KR"]["source_count"] == 2
    assert [item["source_rank_percentile"] for item in result["items"]] == [None, None]

def test_url_only_observations_are_counted_in_timeseries_and_attached_to_signal_history():
    client = Mock()
    client.select.side_effect = [
        [{
            "region": "KR", "topic": "AI agents", "source_name": "",
            "source_url": "https://feed.example/ai-agents",
            "created_at": "2026-12-10T10:00:00Z", "rank_no": 1,
            "source_score": 80, "source_score_label": "index",
        }],
        [{
            "status": "success", "completed_at": "2026-12-10T12:00:00Z",
            "source_summary": {
                "Feed KR": {
                    "status": "success", "region": "KR",
                    "source_url": "https://feed.example/ai-agents",
                },
            },
        }],
        [
            {
                "region": "KR", "topic": "AI agents", "source_name": "",
                "source_url": "https://feed.example/ai-agents",
                "observed_at": "2026-12-09T10:00:00Z",
                "source_score": 60, "source_score_label": "index",
            },
            {
                "region": "KR", "topic": "AI agents", "source_name": "",
                "source_url": "https://feed.example/ai-agents",
                "observed_at": "2026-12-10T09:00:00Z",
                "source_score": 75, "source_score_label": "index",
            },
        ],
    ]

    result = read_shared_trends(client)

    assert result["market_timeseries"][0]["source_count"] == 1
    assert result["global_timeseries"][0]["source_count"] == 1
    assert result["country_coverage"][0]["observation_source_count"] == 1
    assert result["items"][0]["source_status"] == "success"
    assert result["items"][0]["stale"] is False
    assert len(result["items"][0]["history"]) == 2



def test_cross_language_evidence_uses_latest_matching_source_observation():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "인공지능 에이전트", "source_name": "",
             "source_url": "https://example.kr/a", "created_at": "2026-12-10T12:00:00Z",
             "canonical_topic_id": "nexus:ai-agent", "canonical_topic_label": "AI agent",
             "canonical_topic_language": "ko", "canonical_topic_match_method": "curated_alias_registry",
             "canonical_topic_evidence": "Curated multilingual alias record"},
            {"region": "US", "topic": "AI agent", "source_name": "",
             "source_url": "https://example.com/a", "created_at": "2026-12-10T12:01:00Z",
             "canonical_topic_id": "nexus:ai-agent", "canonical_topic_label": "AI agent",
             "canonical_topic_language": "en", "canonical_topic_match_method": "curated_alias_registry",
             "canonical_topic_evidence": "Curated multilingual alias record"},
        ],
        [{"status": "success", "completed_at": "2026-12-10T12:00:00Z", "source_summary": {}}],
        [
            {"region": "KR", "topic": "인공지능 에이전트", "source_name": "",
             "source_url": "https://example.kr/a", "observed_at": "2026-12-10T09:00:00Z", "timestamp_basis": "source_observed_at"},
            {"region": "KR", "topic": "인공지능 에이전트", "source_name": "",
             "source_url": "https://example.kr/a", "observed_at": "2026-12-10T11:30:00Z", "timestamp_basis": "source_observed_at"},
            {"region": "US", "topic": "AI agent", "source_name": "",
             "source_url": "https://example.com/a", "observed_at": "2026-12-10T10:30:00Z", "timestamp_basis": "source_observed_at"},
        ],
    ]

    result = read_shared_trends(client)
    evidence = result["cross_language_topics"][0]["market_evidence"]

    assert [(item["region"], item["recorded_at"], item["timestamp_basis"]) for item in evidence] == [
        ("US", "2026-12-10T10:30:00Z", "source_observed_at"),
        ("KR", "2026-12-10T11:30:00Z", "source_observed_at"),
    ]


def test_history_matches_same_article_when_provider_name_is_missing_or_changes():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "AI agent", "source_name": "",
             "source_url": "https://example.kr/article?id=7", "created_at": "2026-12-10T12:00:00Z",
             "rank_no": 1},
            # A renamed provider label must not duplicate the same article URL.
            {"region": "KR", "topic": "AI agent", "source_name": "KR News",
             "source_url": "https://example.kr/article?id=7", "created_at": "2026-12-10T12:00:00Z",
             "rank_no": 1},
        ],
        [{"status": "success", "completed_at": "2026-12-10T12:00:00Z", "source_summary": {}}],
        [
            {"region": "KR", "topic": "AI agent", "source_name": "KR News",
             "source_url": "https://example.kr/article?id=7", "observed_at": "2026-12-10T09:00:00Z",
             "source_score": 10, "source_rank": 2},
            {"region": "KR", "topic": "AI agent", "source_name": "",
             "source_url": "https://example.kr/article?id=7", "observed_at": "2026-12-10T11:00:00Z",
             "source_score": 15, "source_rank": 1},
            {"region": "KR", "topic": "AI agent", "source_name": "Other Feed",
             "source_url": "https://example.kr/other-article", "observed_at": "2026-12-10T11:30:00Z",
             "source_score": 99, "source_rank": 1},
        ],
    ]

    result = read_shared_trends(client)
    item = result["items"][0]

    assert len(result["items"]) == 1
    assert [entry["observed_at"] for entry in item["history"]] == [
        "2026-12-10T09:00:00Z", "2026-12-10T11:00:00Z"
    ]
    assert [entry["source_score"] for entry in item["history"]] == [10, 15]
    assert result["market_summary"]["KR"]["observation_count"] == 3



def test_same_provider_label_cannot_borrow_freshness_from_another_market():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "AI agents", "source_name": "Shared Feed",
             "source_url": "https://feed.example/kr", "created_at": "2026-12-09T01:00:00Z", "rank_no": 1},
            {"region": "US", "topic": "AI agents", "source_name": "Shared Feed",
             "source_url": "https://feed.example/us", "created_at": "2026-12-09T01:00:00Z", "rank_no": 1},
        ],
        [{
            "status": "partial", "completed_at": "2026-12-09T02:00:00Z",
            "source_summary": {
                "Shared Feed": {
                    "region": "US", "status": "success", "item_count": 1,
                    "source_url": "https://feed.example/us",
                },
                "KR feed record": {
                    "region": "KR", "status": "failed", "item_count": 0,
                    "source_url": "https://feed.example/kr",
                },
            },
        }],
        [],
    ]

    result = read_shared_trends(client)

    by_region = {item["region"]: item for item in result["items"]}
    assert by_region["KR"]["source_status"] == "failed"
    assert by_region["KR"]["stale"] is True
    assert by_region["US"]["source_status"] == "success"
    assert by_region["US"]["stale"] is False
    coverage = {item["region"]: item for item in result["country_coverage"]}
    assert coverage["KR"]["coverage_status"] == "stale_only"
    assert coverage["US"]["coverage_status"] == "observed"



def test_market_lead_lag_is_withheld_when_timestamp_bases_are_mixed():
    metrics = _cross_market_observation_metrics([
        {
            "region": "KR",
            "recorded_at": "2026-12-10T12:00:00Z",
            "timestamp_basis": "source_observed_at",
        },
        {
            "region": "KR",
            "recorded_at": "2026-12-10T09:00:00Z",
            "timestamp_basis": "signal_record_created_at",
        },
        {
            "region": "US",
            "recorded_at": "2026-12-10T10:00:00Z",
            "timestamp_basis": "source_observed_at",
        },
    ])

    assert metrics["by_market"]["KR"]["first_observed_at"] == "2026-12-10T09:00:00+00:00"
    assert metrics["by_market"]["KR"]["timestamp_basis"] == "signal_record_created_at"
    assert metrics["first_observation_gap"] is None
    assert metrics["first_observation_gap_status"] == "mixed_or_missing_timestamp_basis"


def test_market_lead_lag_rejects_equal_earliest_timestamps_with_mixed_clock_bases():
    metrics = _cross_market_observation_metrics([
        {
            "region": "KR",
            "recorded_at": "2026-12-10T09:00:00Z",
            "timestamp_basis": "source_observed_at",
        },
        {
            "region": "KR",
            "recorded_at": "2026-12-10T09:00:00Z",
            "timestamp_basis": "signal_record_created_at",
        },
        {
            "region": "US",
            "recorded_at": "2026-12-10T10:00:00Z",
            "timestamp_basis": "source_observed_at",
        },
    ])

    assert metrics["by_market"]["KR"]["timestamp_basis"] is None
    assert metrics["first_observation_gap"] is None
    assert metrics["first_observation_gap_status"] == "mixed_or_missing_timestamp_basis"


def test_market_lead_lag_checks_timestamp_basis_for_every_included_market():
    metrics = _cross_market_observation_metrics([
        {
            "region": "KR",
            "recorded_at": "2026-12-10T09:00:00Z",
            "timestamp_basis": "source_observed_at",
        },
        {
            "region": "US",
            "recorded_at": "2026-12-10T10:00:00Z",
            "timestamp_basis": "source_observed_at",
        },
        {
            "region": "JP",
            "recorded_at": "2026-12-10T08:00:00Z",
            "timestamp_basis": "signal_record_created_at",
        },
    ])

    # Even though the first two markets share a clock, the third market is
    # included in the global ordering and uses a different, incomparable clock.
    assert metrics["first_observation_gap"] is None
    assert metrics["first_observation_gap_status"] == "mixed_or_missing_timestamp_basis"


def test_market_lead_lag_rejects_scan_completion_as_source_observation_time():
    metrics = _cross_market_observation_metrics([
        {
            "region": "KR",
            "recorded_at": "2026-12-10T09:00:00Z",
            "timestamp_basis": "scan_completed_at",
        },
        {
            "region": "US",
            "recorded_at": "2026-12-10T10:00:00Z",
            "timestamp_basis": "scan_completed_at",
        },
    ])

    assert metrics["by_market"]["KR"]["timestamp_basis"] is None
    assert metrics["by_market"]["US"]["timestamp_basis"] is None
    assert metrics["first_observation_gap"] is None
    assert metrics["first_observation_gap_status"] == "mixed_or_missing_timestamp_basis"


def test_market_lead_lag_rejects_unknown_but_matching_timestamp_basis():
    metrics = _cross_market_observation_metrics([
        {
            "region": "KR",
            "recorded_at": "2026-12-10T09:00:00Z",
            "timestamp_basis": "provider_local_clock",
        },
        {
            "region": "US",
            "recorded_at": "2026-12-10T10:00:00Z",
            "timestamp_basis": "provider_local_clock",
        },
    ])

    assert metrics["first_observation_gap"] is None
    assert metrics["first_observation_gap_status"] == "mixed_or_missing_timestamp_basis"


def test_market_lead_lag_ignores_malformed_observation_rows_and_clock_basis_values():
    metrics = _cross_market_observation_metrics([
        None,
        "not-an-observation",
        {"region": ["KR"], "recorded_at": "2026-12-10T09:00:00Z",
         "timestamp_basis": "source_observed_at"},
        {"region": "KR", "recorded_at": "2026-12-10T09:00:00Z",
         "timestamp_basis": ["source_observed_at"]},
        {"region": "US", "recorded_at": "2026-12-10T10:00:00Z",
         "timestamp_basis": "source_observed_at"},
    ])

    assert set(metrics["by_market"]) == {"KR", "US"}
    assert metrics["by_market"]["KR"]["timestamp_basis"] is None
    assert metrics["by_market"]["US"]["timestamp_basis"] == "source_observed_at"
    assert metrics["first_observation_gap"] is None
    assert metrics["first_observation_gap_status"] == "mixed_or_missing_timestamp_basis"


def test_market_lead_lag_uses_basis_of_earliest_observation():
    metrics = _cross_market_observation_metrics([
        {
            "region": "KR",
            "recorded_at": "2026-12-10T12:00:00Z",
            "timestamp_basis": "source_observed_at",
        },
        {
            "region": "KR",
            "recorded_at": "2026-12-10T09:00:00Z",
            "timestamp_basis": "source_observed_at",
        },
        {
            "region": "US",
            "recorded_at": "2026-12-10T10:00:00Z",
            "timestamp_basis": "source_observed_at",
        },
    ])

    assert metrics["first_observation_gap"]["earlier_market"] == "KR"
    assert metrics["first_observation_gap"]["basis"] == "source_observed_at"
    assert metrics["first_observation_gap_status"] == "comparable_timestamp_basis"

def test_naive_market_evidence_timestamp_is_not_assumed_to_be_utc():
    metrics = _cross_market_observation_metrics([
        {"region": "KR", "recorded_at": "2026-12-10T10:00:00",
         "timestamp_basis": "source_observed_at"},
        {"region": "US", "recorded_at": "2026-12-10T11:00:00+00:00",
         "timestamp_basis": "source_observed_at"},
    ])

    assert "KR" not in metrics["by_market"]
    assert metrics["by_market"]["US"]["first_observed_at"] == "2026-12-10T11:00:00+00:00"
    assert metrics["first_observation_gap"] is None
    assert metrics["first_observation_gap_status"] == "insufficient_markets"


def test_market_lead_lag_rejects_later_observations_with_a_different_clock_basis():
    metrics = _cross_market_observation_metrics([
        {
            "region": "KR",
            "recorded_at": "2026-12-10T09:00:00Z",
            "timestamp_basis": "source_observed_at",
        },
        {
            "region": "KR",
            "recorded_at": "2026-12-10T12:00:00Z",
            "timestamp_basis": "signal_record_created_at",
        },
        {
            "region": "US",
            "recorded_at": "2026-12-10T10:00:00Z",
            "timestamp_basis": "source_observed_at",
        },
    ])

    assert metrics["by_market"]["KR"]["timestamp_basis"] is None
    assert metrics["first_observation_gap"] is None
    assert metrics["first_observation_gap_status"] == "mixed_or_missing_timestamp_basis"


def test_market_lead_lag_rejects_missing_basis_on_non_earliest_observation():
    metrics = _cross_market_observation_metrics([
        {
            "region": "KR",
            "recorded_at": "2026-12-10T09:00:00Z",
            "timestamp_basis": "source_observed_at",
        },
        {
            "region": "KR",
            "recorded_at": "2026-12-10T12:00:00Z",
        },
        {
            "region": "US",
            "recorded_at": "2026-12-10T10:00:00Z",
            "timestamp_basis": "source_observed_at",
        },
    ])

    assert metrics["by_market"]["KR"]["timestamp_basis"] is None
    assert metrics["first_observation_gap"] is None
    assert metrics["first_observation_gap_status"] == "mixed_or_missing_timestamp_basis"

def test_malformed_scan_rows_do_not_break_trend_read_model():
    client = Mock()
    client.select.side_effect = [
        [],
        [None, "malformed scan row", ["not", "an", "object"]],
        [],
    ]

    result = read_shared_trends(client)

    assert result["available"] is True
    assert result["scan"]["status"] == "not_scanned"
    assert result["scan"]["source_summary"] == {}



def test_equal_provider_ranks_receive_equal_source_local_percentiles():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "Alpha topic", "source_name": "Provider",
             "source_url": "https://provider.example/alpha", "rank_no": 1},
            {"region": "KR", "topic": "Beta topic", "source_name": "Provider",
             "source_url": "https://provider.example/beta", "rank_no": 1},
            {"region": "KR", "topic": "Gamma topic", "source_name": "Provider",
             "source_url": "https://provider.example/gamma", "rank_no": 2},
        ],
        [{
            "status": "success", "completed_at": "2026-12-15T00:00:00Z",
            "source_summary": {"Provider": {"status": "success", "region": "KR"}},
        }],
        [],
    ]

    result = read_shared_trends(client)
    percentiles = {
        item["topic"]: item["source_rank_percentile"]
        for item in result["items"]
    }

    assert percentiles == {
        "Alpha topic": 75.0,
        "Beta topic": 75.0,
        "Gamma topic": 0.0,
    }
    assert {item["rank_scope"] for item in result["items"]} == {
        "same_region_and_source"
    }


def test_market_source_health_distinguishes_unknown_and_unavailable_sources():
    client = Mock()
    client.select.side_effect = [
        [],
        [{
            "status": "partial",
            "completed_at": "2026-12-15T01:00:00Z",
            "source_summary": {
                "Unknown status KR": {"region": "KR", "status": "timeout"},
                "Failed source US": {"region": "US", "status": "failed"},
                "Unknown status US": {"region": "US", "status": "timeout"},
                "Failed source JP": {"region": "JP", "status": "failed"},
            },
        }],
        [],
    ]

    result = read_shared_trends(client)
    by_region = {item["region"]: item for item in result["country_coverage"]}

    assert by_region["KR"]["source_health_status"] == "incomplete"
    assert by_region["KR"]["unknown_source_count"] == 1
    assert by_region["KR"]["successful_source_count"] == 0
    assert by_region["KR"]["failed_source_count"] == 0
    assert by_region["US"]["source_health_status"] == "incomplete"
    assert by_region["US"]["unknown_source_count"] == 1
    assert by_region["US"]["failed_source_count"] == 1
    assert by_region["US"]["coverage_status"] == "not_observed"
    assert by_region["JP"]["source_health_status"] == "unavailable"
    assert by_region["JP"]["coverage_status"] == "source_failed"
    assert by_region["JP"]["configured_source_count"] == 1


def test_zero_provider_rank_is_used_for_source_local_percentile_ordering():
    client = Mock()
    client.select.side_effect = [
        [
            {"region": "KR", "topic": "Zero rank", "source_name": "Provider",
             "source_url": "https://provider.example/zero", "source_rank": 0, "rank_no": 5},
            {"region": "KR", "topic": "Rank one", "source_name": "Provider",
             "source_url": "https://provider.example/one", "source_rank": 1, "rank_no": 1},
        ],
        [{"status": "success", "completed_at": "2026-12-15T00:00:00Z",
          "source_summary": {"Provider": {"status": "success", "region": "KR"}}}],
        [],
    ]

    result = read_shared_trends(client)
    percentiles = {
        item["topic"]: item["source_rank_percentile"]
        for item in result["items"]
    }

    assert percentiles == {"Zero rank": 100.0, "Rank one": 0.0}
