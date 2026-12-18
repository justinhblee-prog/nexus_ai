import importlib
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
from starlette.requests import Request


USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"


class HostedGlobalIntelligenceApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env_patch = patch.dict(os.environ, {
            "NEXUS_API_PASSWORD": "unit-test-password-12",
            "NEXUS_SESSION_SECRET": "s" * 48,
            "NEXUS_HOSTED_AUTH_ENABLED": "true",
            "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
            "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key",
        })
        cls.env_patch.start()
        cls.stubs = {
            "video_maker": types.ModuleType("video_maker"),
            "yt_uploader": types.ModuleType("yt_uploader"),
            "trend_radar": types.ModuleType("trend_radar"),
        }
        cls.stubs["trend_radar"].MARKET_REGIONS = tuple((code,) for code in ("KR", "US", "JP", "GB"))
        cls.module_patch = patch.dict(sys.modules, cls.stubs)
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def setUp(self):
        self.api._HOSTED_TREND_SNAPSHOT_CACHE.clear()


    def request(self):
        path = f"/api/hosted/workspaces/{WORKSPACE_ID}/intelligence"
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "GET", "scheme": "https", "path": path,
            "raw_path": path.encode(), "query_string": b"", "headers": [],
            "server": ("testserver", 443), "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def test_naver_datalab_endpoint_is_disabled_by_default(self):
        from api_server import NaverDataLabTrendRequest
        with patch.dict(os.environ, {"NEXUS_NAVER_DATALAB_ENABLED": "false"}), patch.object(
            self.api, "_hosted_rest_client", return_value=Mock()
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_naver_datalab_trends(
                    WORKSPACE_ID, self.request(),
                    NaverDataLabTrendRequest(
                        keyword_groups=[{"groupName": "AI", "keywords": ["인공지능", "AI"]}],
                        start_date="2026-12-01", end_date="2026-12-07",
                    ),
                )
        self.assertEqual(raised.exception.status_code, 404)

    def test_naver_datalab_endpoint_requires_workspace_membership_and_returns_ephemeral_ratios(self):
        from api_server import NaverDataLabTrendRequest
        client = Mock()
        result_payload = {
            "source": "NAVER DataLab Search Trend",
            "results": [{"title": "AI", "data": [{"period": "2026-12-01", "ratio": 100.0}]}],
            "storage_policy": "ephemeral_only_no_persistence_or_cache",
        }
        payload = NaverDataLabTrendRequest(
            keyword_groups=[{"groupName": "AI", "keywords": ["인공지능", "AI"]}],
            start_date="2026-12-01", end_date="2026-12-07", time_unit="date",
        )
        with patch.dict(os.environ, {"NEXUS_NAVER_DATALAB_ENABLED": "true"}), patch.object(
            self.api, "_hosted_rest_client", return_value=client
        ), patch.object(self.api, "_require_workspace_member", return_value="viewer") as member_check, patch(
            "naver_datalab.fetch_naver_datalab_trends_with_supabase_budget",
            return_value=result_payload,
        ) as fetch:
            result = self.api.hosted_workspace_naver_datalab_trends(
                WORKSPACE_ID, self.request(), payload
            )
        member_check.assert_called_once_with(client, WORKSPACE_ID, USER_ID)
        fetch.assert_called_once_with(
            payload.keyword_groups,
            start_date="2026-12-01", end_date="2026-12-07", time_unit="date",
        )
        self.assertEqual(result, result_payload)
        self.assertEqual(result["storage_policy"], "ephemeral_only_no_persistence_or_cache")

    def test_naver_datalab_budget_failure_is_closed_before_provider_access(self):
        from api_server import NaverDataLabTrendRequest
        payload = NaverDataLabTrendRequest(
            keyword_groups=[{"groupName": "AI", "keywords": ["AI"]}],
            start_date="2026-12-01", end_date="2026-12-07",
        )
        with patch.dict(os.environ, {"NEXUS_NAVER_DATALAB_ENABLED": "true"}), patch.object(
            self.api, "_hosted_rest_client", return_value=Mock()
        ), patch.object(self.api, "_require_workspace_member", return_value="viewer"), patch(
            "naver_datalab.fetch_naver_datalab_trends_with_supabase_budget",
            side_effect=RuntimeError("budget RPC unavailable"),
        ) as fetch:
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_naver_datalab_trends(
                    WORKSPACE_ID, self.request(), payload
                )
        self.assertEqual(raised.exception.status_code, 503)
        self.assertEqual(raised.exception.detail, "NAVER monthly request budget is unavailable")
        fetch.assert_called_once()

    def test_intelligence_snapshot_exposes_cross_language_identity_metadata(self):
        client = Mock()
        trend_data = {
            "items": [], "scope": "shared_public_signals",
            "cross_language_topics": [{"canonical_topic_id": "nexus:topic", "languages": ["en", "ko"]}],
            "canonical_identity_metadata_available": True,
            "identity_candidates": [{"candidate_id": "candidate:abc", "candidate_status": "pending_human_review"}],
            "identity_candidate_count": 1,
        }
        with patch.dict(os.environ, {"NEXUS_GDELT_EVIDENCE_ENABLED": "false"}), patch.object(
            self.api, "_hosted_rest_client", return_value=client
        ), patch.object(self.api, "_require_workspace_member", return_value="viewer"), patch.object(
            self.api, "hosted_workspace_trends", return_value=trend_data
        ):
            result = self.api.hosted_workspace_global_intelligence(
                WORKSPACE_ID, self.request(), limit=20
            )
        self.assertEqual(result["cross_language_topics"], trend_data["cross_language_topics"])
        self.assertTrue(result["canonical_identity_metadata_available"])
        self.assertEqual(result["identity_candidates"], trend_data["identity_candidates"])
        self.assertEqual(result["identity_candidate_count"], 1)

    def test_intelligence_snapshot_exposes_naver_feature_gate_without_claiming_provider_readiness(self):
        client = Mock()
        trend_data = {"items": [], "scope": "shared_public_signals"}
        for enabled, expected in (("false", False), ("true", True)):
            with self.subTest(enabled=enabled), patch.dict(os.environ, {
                "NEXUS_NAVER_DATALAB_ENABLED": enabled,
                "NEXUS_GDELT_EVIDENCE_ENABLED": "false",
            }), patch.object(
                self.api, "_hosted_rest_client", return_value=client
            ), patch.object(self.api, "_require_workspace_member", return_value="viewer"), patch.object(
                self.api, "hosted_workspace_trends", return_value=trend_data
            ):
                result = self.api.hosted_workspace_global_intelligence(
                    WORKSPACE_ID, self.request(), limit=20
                )
            self.assertIs(result["naver_datalab_enabled"], expected)

    def test_intelligence_snapshot_exposes_gdelt_feature_flag_as_disabled_by_default(self):
        client = Mock()
        trend_data = {"items": [], "scope": "shared_public_signals"}
        with patch.dict(os.environ, {"NEXUS_GDELT_EVIDENCE_ENABLED": "false"}), patch.object(
            self.api, "_hosted_rest_client", return_value=client
        ), patch.object(self.api, "_require_workspace_member", return_value="viewer"), patch.object(
            self.api, "hosted_workspace_trends", return_value=trend_data
        ):
            result = self.api.hosted_workspace_global_intelligence(
                WORKSPACE_ID, self.request(), limit=20
            )
        self.assertFalse(result["gdelt_evidence_enabled"])

    def test_intelligence_snapshot_exposes_gdelt_feature_flag_when_enabled(self):
        client = Mock()
        trend_data = {"items": [], "scope": "shared_public_signals"}
        with patch.dict(os.environ, {"NEXUS_GDELT_EVIDENCE_ENABLED": "true"}), patch.object(
            self.api, "_hosted_rest_client", return_value=client
        ), patch.object(self.api, "_require_workspace_member", return_value="viewer"), patch.object(
            self.api, "hosted_workspace_trends", return_value=trend_data
        ):
            result = self.api.hosted_workspace_global_intelligence(
                WORKSPACE_ID, self.request(), limit=20
            )
        self.assertTrue(result["gdelt_evidence_enabled"])

    def test_gdelt_news_evidence_is_disabled_by_default(self):
        with patch.dict(os.environ, {"NEXUS_GDELT_EVIDENCE_ENABLED": "false"}), patch.object(
            self.api, "_hosted_rest_client", return_value=Mock()
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_gdelt_news_evidence(
                    WORKSPACE_ID, self.request(), query="AI agents"
                )
        self.assertEqual(raised.exception.status_code, 404)

    def test_gdelt_news_evidence_requires_membership_and_returns_non_persisted_items(self):
        client = Mock()
        evidence = [{
            "evidence_type": "news_article_mention", "source_id": "gdelt_doc",
            "source_name": "GDELT DOC 2.0", "title": "AI agents expand",
            "source_url": "https://example.test/story", "source_country": "United States",
            "seen_at": "20261209T120000Z",
        }]
        fake_client = Mock()
        fake_client.search_articles.return_value = evidence
        with patch.dict(os.environ, {"NEXUS_GDELT_EVIDENCE_ENABLED": "true"}), patch.object(
            self.api, "_hosted_rest_client", return_value=client
        ), patch.object(self.api, "_require_workspace_member", return_value="viewer") as member_check, patch.object(
            self.api, "_get_gdelt_doc_client", return_value=fake_client
        ):
            result = self.api.hosted_workspace_gdelt_news_evidence(
                WORKSPACE_ID, self.request(), query="AI agents", timespan="7d", limit=10
            )
        member_check.assert_called_once_with(client, WORKSPACE_ID, USER_ID)
        fake_client.search_articles.assert_called_once_with("AI agents", timespan="7d", max_records=10)
        self.assertEqual(result["items"], evidence)
        self.assertFalse(result["persisted"])
        self.assertFalse(result["causal_propagation_claimed"])
        self.assertEqual(result["scope"], "selected_topic_external_news_evidence")

    def test_gdelt_news_evidence_rejects_invalid_query_and_limit_before_provider_call(self):
        with patch.dict(os.environ, {"NEXUS_GDELT_EVIDENCE_ENABLED": "true"}), patch.object(
            self.api, "_hosted_rest_client", return_value=Mock()
        ), patch.object(self.api, "_get_gdelt_doc_client") as provider:
            for query, limit in (("", 20), ("x" * 501, 20), ("AI", 0), ("AI", 51)):
                with self.subTest(query_length=len(query), limit=limit), self.assertRaises(HTTPException) as raised:
                    self.api.hosted_workspace_gdelt_news_evidence(
                        WORKSPACE_ID, self.request(), query=query, limit=limit
                    )
                self.assertEqual(raised.exception.status_code, 422)
            provider.assert_not_called()

    def test_gdelt_news_evidence_rejects_unsupported_timespan_as_client_error(self):
        with patch.dict(os.environ, {"NEXUS_GDELT_EVIDENCE_ENABLED": "true"}), patch.object(
            self.api, "_hosted_rest_client", return_value=Mock()
        ), patch.object(self.api, "_require_workspace_member", return_value="viewer"), patch.object(
            self.api, "_get_gdelt_doc_client"
        ) as provider:
            provider.return_value.search_articles.side_effect = ValueError(
                "timespan must use a supported value such as 24h, 7d, or 2w"
            )
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_gdelt_news_evidence(
                    WORKSPACE_ID, self.request(), query="AI agents", timespan="invalid"
                )
        self.assertEqual(raised.exception.status_code, 422)
        provider.return_value.search_articles.assert_called_once_with(
            "AI agents", timespan="invalid", max_records=20
        )

    def test_gdelt_provider_errors_are_mapped_without_leaking_provider_details(self):
        from gdelt_doc import GDELTDocError
        with patch.dict(os.environ, {"NEXUS_GDELT_EVIDENCE_ENABLED": "true"}), patch.object(
            self.api, "_hosted_rest_client", return_value=Mock()
        ), patch.object(self.api, "_require_workspace_member", return_value="viewer"), patch.object(
            self.api, "_get_gdelt_doc_client"
        ) as provider:
            provider.return_value.search_articles.side_effect = GDELTDocError("provider payload detail")
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_gdelt_news_evidence(
                    WORKSPACE_ID, self.request(), query="AI agents"
                )
        self.assertEqual(raised.exception.status_code, 502)
        self.assertEqual(raised.exception.detail, "GDELT returned an unusable response")
        self.assertNotIn("provider payload detail", raised.exception.detail)

    def test_gdelt_network_errors_are_mapped_to_temporary_provider_unavailable(self):
        import requests
        with patch.dict(os.environ, {"NEXUS_GDELT_EVIDENCE_ENABLED": "true"}), patch.object(
            self.api, "_hosted_rest_client", return_value=Mock()
        ), patch.object(self.api, "_require_workspace_member", return_value="viewer"), patch.object(
            self.api, "_get_gdelt_doc_client"
        ) as provider:
            provider.return_value.search_articles.side_effect = requests.Timeout("private network detail")
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_gdelt_news_evidence(
                    WORKSPACE_ID, self.request(), query="AI agents"
                )
        self.assertEqual(raised.exception.status_code, 502)
        self.assertEqual(raised.exception.detail, "GDELT evidence provider is temporarily unavailable")
        self.assertNotIn("private network detail", raised.exception.detail)

    def test_endpoint_requires_workspace_membership_and_returns_source_metrics(self):
        client = Mock()
        trend_data = {
            "items": [
                None,
                "malformed provider row",
                {
                    "topic": "AI agents", "region": "KR", "matched_channel": "Technology",
                    "source_name": "Google News", "source_url": "https://example.test/story",
                    "source_score": 0, "source_score_label": "Google Trends index",
                    "source_rank": 2, "created_at": "2026-12-03T00:00:00Z",
                },
            ],
            "scan": {"status": "success", "item_count": 1},
            "fallback_scan": {"status": "partial", "successful_sources": 7, "failed_sources": 2},
            "fallback_scanned_regions": ["KR", "US"],
            "fallback_regions": ["US"],
            "global_timeseries": [{"date": "2026-12-03", "observation_count": 9, "market_count": 2, "source_count": 4}],
            "market_timeseries": [{"date": "2026-12-03", "region": "KR", "observation_count": 5}],
            "scope": "on_demand_public_feeds",
        }
        request = self.request()
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ) as member_check, patch.object(
            self.api, "hosted_workspace_trends", return_value=trend_data
        ) as read_trends:
            result = self.api.hosted_workspace_global_intelligence(
                WORKSPACE_ID, request, limit=20
            )
        member_check.assert_called_once_with(client, WORKSPACE_ID, USER_ID)
        read_trends.assert_called_once_with(WORKSPACE_ID, request, period="daily")
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["trends"][0]["country_code"], "KR")
        self.assertEqual(result["trends"][0]["category"], "Technology")
        self.assertEqual(result["trends"][0]["source_score"], 0)
        self.assertEqual(result["trends"][0]["source_rank"], 2)
        self.assertIsNone(result["trends"][0]["velocity_pct"])
        self.assertEqual(result["scope"], "on_demand_public_feeds")
        self.assertEqual(result["fallback_scan"]["status"], "partial")
        self.assertEqual(result["fallback_scanned_regions"], ["KR", "US"])
        self.assertEqual(result["fallback_regions"], ["US"])
        self.assertEqual(result["global_timeseries"], trend_data["global_timeseries"])
        self.assertEqual(result["market_timeseries"], trend_data["market_timeseries"])

    def test_display_summary_includes_fallback_markets_without_overwriting_persisted_totals(self):
        result = {
            "global_summary": {
                "configured_market_count": 46,
                "observed_signal_count": 3,
                "observed_market_count": 1,
                "observed_source_count": 1,
                "coverage_pct": 2.2,
            },
            "market_summary": {
                "KR": {"signal_count": 3, "sources": ["Google News KR"]},
                "US": {"signal_count": 2, "sources": ["Google Trends US", "Reddit US"]},
                "JP": {"signal_count": 0, "sources": []},
            },
        }
        self.api._hosted_refresh_display_summary(result)
        summary = result["global_summary"]
        self.assertEqual(summary["observed_signal_count"], 3)
        self.assertEqual(summary["observed_market_count"], 1)
        self.assertEqual(summary["display_signal_count"], 5)
        self.assertEqual(summary["display_market_count"], 2)
        self.assertEqual(summary["display_source_count"], 3)
        self.assertEqual(summary["display_coverage_pct"], 4.3)

    def test_endpoint_does_not_use_scan_completion_as_missing_observation_time(self):
        client = Mock()
        trend_data = {
            "items": [{
                "topic": "Unstamped source row", "region": "KR",
                "source_name": "Example feed", "created_at": None,
            }],
            "scan": {"status": "success", "completed_at": "2026-12-03T10:00:00Z"},
            "scope": "shared_public_signals",
        }
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ), patch.object(self.api, "hosted_workspace_trends", return_value=trend_data):
            result = self.api.hosted_workspace_global_intelligence(
                WORKSPACE_ID, self.request(), limit=20
            )
        self.assertIsNone(result["as_of"])
        self.assertEqual(result["trends"][0]["observed_at"], "")

    def test_endpoint_does_not_present_signal_record_creation_as_source_observation_time(self):
        client = Mock()
        trend_data = {
            "items": [{
                "topic": "Stored signal without provider timestamp",
                "region": "KR",
                "source_name": "Example feed",
                "created_at": "2026-12-03T10:00:00Z",
            }],
            "scope": "shared_public_signals",
        }
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ), patch.object(self.api, "hosted_workspace_trends", return_value=trend_data):
            result = self.api.hosted_workspace_global_intelligence(
                WORKSPACE_ID, self.request(), limit=20
            )
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["trends"][0]["observed_at"], "")
        self.assertIsNone(result["as_of"])

    def test_endpoint_preserves_explicit_provider_observation_timestamp(self):
        client = Mock()
        provider_timestamp = "2026-12-03T09:30:00Z"
        trend_data = {
            "items": [{
                "topic": "Provider-stamped signal",
                "region": "KR",
                "source_name": "Example feed",
                "created_at": "2026-12-03T10:00:00Z",
                "observed_at": provider_timestamp,
            }],
            "scope": "shared_public_signals",
        }
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ), patch.object(self.api, "hosted_workspace_trends", return_value=trend_data):
            result = self.api.hosted_workspace_global_intelligence(
                WORKSPACE_ID, self.request(), limit=20
            )
        self.assertEqual(result["trends"][0]["observed_at"], provider_timestamp)
        self.assertEqual(result["as_of"], provider_timestamp)

    def test_region_filter_limits_trends_but_preserves_global_market_aggregates(self):
        client = Mock()
        trend_data = {
            "items": [
                {"topic": "KR topic", "region": "KR", "source_name": "Google News KR"},
                {"topic": "US topic", "region": "US", "source_name": "Google Trends US"},
            ],
            "country_coverage": [{"region": "KR"}, {"region": "US"}],
            "global_summary": {"configured_market_count": 4},
            "global_timeseries": [{"date": "2026-12-03", "observation_count": 2}],
            "scope": "shared_public_signals",
        }
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ), patch.object(self.api, "hosted_workspace_trends", return_value=trend_data):
            result = self.api.hosted_workspace_global_intelligence(
                WORKSPACE_ID, self.request(), limit=20, region="kr"
            )
        self.assertEqual([item["topic"] for item in result["trends"]], ["KR topic"])
        self.assertEqual(result["selected_region"], "KR")
        self.assertEqual(result["country_coverage"], trend_data["country_coverage"])
        self.assertEqual(result["global_timeseries"], trend_data["global_timeseries"])
        self.assertEqual(result["global_summary"], trend_data["global_summary"])

    def test_global_scope_filter_returns_global_source_signals(self):
        client = Mock()
        trend_data = {
            "items": [
                {"topic": "Worldwide AI story", "region": "GLOBAL", "source_name": "Hacker News"},
                {"topic": "Korea topic", "region": "KR", "source_name": "Google News KR"},
            ],
            "country_coverage": [{"region": "KR"}, {"region": "US"}],
            "global_summary": {"configured_market_count": 4, "observed_market_count": 1},
            "scope": "shared_public_signals",
        }
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="viewer"
        ), patch.object(self.api, "hosted_workspace_trends", return_value=trend_data):
            result = self.api.hosted_workspace_global_intelligence(
                WORKSPACE_ID, self.request(), limit=20, region="global"
            )
        self.assertEqual([item["topic"] for item in result["trends"]], ["Worldwide AI story"])
        self.assertEqual(result["selected_region"], "GLOBAL")
        self.assertEqual(result["country_coverage"], trend_data["country_coverage"])
        self.assertEqual(result["global_summary"], trend_data["global_summary"])

    def test_region_filter_rejects_unknown_market_after_workspace_authorization(self):
        client = Mock()
        request = self.request()
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="viewer"
        ) as require_member, patch.object(self.api, "hosted_workspace_trends") as read_trends:
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_global_intelligence(
                    WORKSPACE_ID, request, region="ZZ"
                )
        self.assertEqual(raised.exception.status_code, 422)
        require_member.assert_called_once_with(client, WORKSPACE_ID, USER_ID)
        read_trends.assert_not_called()

    def test_endpoint_rejects_out_of_range_limit_before_database_access(self):
        for limit in (0, 501):
            with self.subTest(limit=limit), patch.object(self.api, "_hosted_rest_client") as make_client:
                with self.assertRaises(HTTPException) as raised:
                    self.api.hosted_workspace_global_intelligence(
                        WORKSPACE_ID, self.request(), limit=limit
                    )
            self.assertEqual(raised.exception.status_code, 422)
            make_client.assert_not_called()


    def test_endpoint_preserves_cross_market_source_evidence_disclosures(self):
        client = Mock()
        cross_market_topics = [{
            "topic": "AI agents",
            "regions": ["JP", "KR", "US"],
            "market_count": 3,
            "source_count": 2,
            "markets_without_source_evidence": ["US"],
            "market_evidence": [
                {"region": "KR", "source_name": "KR Feed", "timestamp_basis": "source_observed_at"},
                {"region": "JP", "source_name": "JP Feed", "timestamp_basis": "signal_record_created_at"},
            ],
        }]
        trend_data = {
            "items": [],
            "cross_market_topics": cross_market_topics,
            "scope": "shared_public_signals",
        }

        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="viewer"
        ), patch.object(self.api, "_cached_hosted_workspace_trends", return_value=trend_data):
            result = self.api.hosted_workspace_global_intelligence(
                WORKSPACE_ID, self.request(), limit=20
            )

        self.assertEqual(result["cross_market_topics"], cross_market_topics)
        self.assertEqual(
            result["cross_market_topics"][0]["markets_without_source_evidence"],
            ["US"],
        )
        self.assertEqual(
            {item["timestamp_basis"] for item in result["cross_market_topics"][0]["market_evidence"]},
            {"source_observed_at", "signal_record_created_at"},
        )


    def test_endpoint_exposes_only_explicit_two_market_evidence_relationships(self):
        client = Mock()
        client.select.return_value = [
            {
                "from_region": "KR", "to_region": "US",
                "relationship_kind": "source_link",
                "relationship_status": "observed_relationship",
                "evidence_observation_ids": ["123e4567-e89b-12d3-a456-426614174000", "123e4567-e89b-12d3-a456-426614174001"],
                "evidence_url": "https://example.com/report",
            },
            {
                "from_region": "KR", "to_region": "JP",
                "relationship_kind": "source_link",
                "relationship_status": "observed_relationship",
                "evidence_observation_ids": ["not-a-uuid", "123e4567-e89b-12d3-a456-426614174003"],
                "evidence_url": "https://example.com/report",
            },
            {
                "from_region": "KR", "to_region": "KR",
                "relationship_kind": "source_link",
                "relationship_status": "observed_relationship",
                "evidence_observation_ids": ["123e4567-e89b-12d3-a456-426614174004", "123e4567-e89b-12d3-a456-426614174004"],
                "evidence_url": "https://example.com/report",
            },
            {
                "from_region": "JP", "to_region": "US",
                "relationship_kind": "normalized_exact_title",
                "relationship_status": "observed_relationship",
                "evidence_observation_ids": ["123e4567-e89b-12d3-a456-426614174006", "123e4567-e89b-12d3-a456-426614174001"],
                "evidence_url": "https://example.com/report",
            },
            {
                "from_region": "JP", "to_region": "US",
                "relationship_kind": "documented_association",
                "relationship_status": "hypothesis",
                "evidence_observation_ids": ["123e4567-e89b-12d3-a456-426614174006", "123e4567-e89b-12d3-a456-426614174001"],
                "evidence_url": "https://example.com/report",
            },
            {
                "from_region": "JP", "to_region": "US",
                "relationship_kind": "documented_association",
                "relationship_status": "observed_relationship",
                "evidence_observation_ids": ["123e4567-e89b-12d3-a456-426614174006"],
                "evidence_url": "https://example.com/report",
            },
            {
                "from_region": "JP", "to_region": "US",
                "relationship_kind": "source_link",
                "relationship_status": "observed_relationship",
                "evidence_observation_ids": ["123e4567-e89b-12d3-a456-426614174006", "123e4567-e89b-12d3-a456-426614174001"],
                "evidence_url": "https:///missing-host",
            },
            {
                "from_region": "JP", "to_region": "US",
                "relationship_kind": "source_link",
                "relationship_status": "observed_relationship",
                "evidence_observation_ids": ["123e4567-e89b-12d3-a456-426614174006", "123e4567-e89b-12d3-a456-426614174001"],
                "evidence_url": "https://user:pass@example.com/report",
            },
            {
                "from_region": "JP", "to_region": "US",
                "relationship_kind": "source_link",
                "relationship_status": "observed_relationship",
                "evidence_observation_ids": ["123e4567-e89b-12d3-a456-426614174006", "123e4567-e89b-12d3-a456-426614174001"],
                "evidence_url": "https://example.com/\x00hidden-control",
            },
            {
                "from_region": "JP", "to_region": "US",
                "relationship_kind": "source_link",
                "relationship_status": "observed_relationship",
                "evidence_observation_ids": ["123e4567-e89b-12d3-a456-426614174006", "123e4567-e89b-12d3-a456-426614174001"],
                "evidence_url": "https://example.com\\\\path",
            },
            {
                "from_region": "JP", "to_region": "US",
                "relationship_kind": "source_link",
                "relationship_status": "observed_relationship",
                "evidence_observation_ids": ["123e4567-e89b-12d3-a456-426614174006", "123e4567-e89b-12d3-a456-426614174001"],
                "evidence_url": "https://example.com/" + ("x" * 2049),
            },
        ]
        trend_data = {"items": [], "scope": "shared_public_signals"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="viewer"
        ), patch.object(self.api, "_cached_hosted_workspace_trends", return_value=trend_data):
            result = self.api.hosted_workspace_global_intelligence(
                WORKSPACE_ID, self.request(), limit=20
            )
        self.assertEqual(result["relationships"], [{
            "from_market": "KR",
            "to_market": "US",
            "kind": "source_link",
            "status": "observed_relationship",
            "evidence_ids": ["123e4567-e89b-12d3-a456-426614174000", "123e4567-e89b-12d3-a456-426614174001"],
            "evidence_url": "https://example.com/report",
        }])

    def test_selected_region_filters_relationships_to_incident_markets(self):
        client = Mock()
        client.select.return_value = [
            {
                "from_region": "KR", "to_region": "JP",
                "relationship_kind": "source_link",
                "relationship_status": "observed_relationship",
                "evidence_observation_ids": [
                    "123e4567-e89b-12d3-a456-426614174000",
                    "123e4567-e89b-12d3-a456-426614174001",
                ],
                "evidence_url": "https://example.com/kr-jp",
            },
            {
                "from_region": "US", "to_region": "GB",
                "relationship_kind": "source_link",
                "relationship_status": "observed_relationship",
                "evidence_observation_ids": [
                    "123e4567-e89b-12d3-a456-426614174002",
                    "123e4567-e89b-12d3-a456-426614174003",
                ],
                "evidence_url": "https://example.com/us-gb",
            },
        ]
        trend_data = {"items": [], "scope": "shared_public_signals"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="viewer"
        ), patch.object(self.api, "_cached_hosted_workspace_trends", return_value=trend_data):
            result = self.api.hosted_workspace_global_intelligence(
                WORKSPACE_ID, self.request(), limit=20, region="JP"
            )
        self.assertEqual(
            [(row["from_market"], row["to_market"]) for row in result["relationships"]],
            [("KR", "JP")],
        )
        query = client.select.call_args.args[1]
        self.assertEqual(
            query["or"],
            "(from_region.eq.JP,to_region.eq.JP)",
        )

    def test_selected_region_reads_its_own_signals_instead_of_global_slice(self):
        self.api._HOSTED_TREND_SNAPSHOT_CACHE.clear()
        client = Mock()
        trend_data = {
            "items": [
                {"topic": "KR topic", "region": "KR", "source_name": "Google News KR"},
                {"topic": "GB topic 1", "region": "GB", "source_name": "Google News GB"},
                {"topic": "GB topic 2", "region": "GB", "source_name": "Google Trends GB"},
            ],
            "country_coverage": [{"region": "GB", "fresh_signal_count": 10}],
            "scope": "shared_public_signals",
        }
        region_items = [
            {
                "topic": f"GB topic {index}", "region": "GB", "source_name": "Google Trends GB" if index % 2 else "Google News GB",
                "source_status": "success", "stale": False, "source_score": 100 - index, "rank_no": index,
            }
            for index in range(1, 11)
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ), patch.object(self.api, "hosted_workspace_trends", return_value=trend_data), patch.object(
            self.api, "_cached_hosted_region_trends", return_value=region_items
        ) as region_read:
            result = self.api.hosted_workspace_global_intelligence(
                WORKSPACE_ID, self.request(), limit=100, region="gb"
            )
        region_read.assert_called_once()
        self.assertEqual(region_read.call_args.args[0], WORKSPACE_ID)
        self.assertEqual(region_read.call_args.args[2], "GB")
        self.assertEqual(region_read.call_args.kwargs, {"period": "daily", "limit": 100})
        self.assertEqual(result["selected_region"], "GB")
        self.assertEqual(len(result["trends"]), 10)
        self.assertEqual({item["country_code"] for item in result["trends"]}, {"GB"})
        self.assertEqual(result["trends"][0]["topic"], "GB topic 1")
        self.assertEqual(result["country_coverage"], trend_data["country_coverage"])

    def test_selected_region_falls_back_to_global_slice_when_region_read_fails(self):
        self.api._HOSTED_TREND_SNAPSHOT_CACHE.clear()
        client = Mock()
        trend_data = {
            "items": [
                {"topic": "KR topic", "region": "KR", "source_name": "Google News KR"},
                {"topic": "GB topic 1", "region": "GB", "source_name": "Google News GB"},
                {"topic": "GB topic 2", "region": "GB", "source_name": "Google Trends GB"},
            ],
            "scope": "shared_public_signals",
        }
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ), patch.object(self.api, "hosted_workspace_trends", return_value=trend_data), patch.object(
            self.api, "_cached_hosted_region_trends", side_effect=RuntimeError("profile read failed")
        ):
            result = self.api.hosted_workspace_global_intelligence(
                WORKSPACE_ID, self.request(), limit=20, region="GB"
            )
        self.assertEqual([item["topic"] for item in result["trends"]], ["GB topic 1", "GB topic 2"])

    def test_region_reader_returns_market_top_ten_from_own_rows(self):
        from hosted_trend_store import read_region_shared_trends
        client = Mock()
        vn_rows = [
            {
                "region": "VN", "rank_no": index, "topic": f"Chu de {index}", "source_name": "Google Trends VN" if index % 2 else "Google News VN",
                "source_url": f"https://example.com/vn/{index}", "source_score": 100 - index, "source_score_label": "" ,
                "growth_pct": None, "viral_score": None, "ai_reason": None, "created_at": "2026-12-18T12:00:00Z",
            }
            for index in range(1, 11)
        ] + [{
            "region": "US", "rank_no": 1, "topic": "US story", "source_name": "Google Trends US",
            "source_url": "https://example.com/us/1", "source_score": 100, "source_score_label": "",
            "growth_pct": None, "viral_score": None, "ai_reason": None, "created_at": "2026-12-18T12:00:00Z",
        }]
        client.select.return_value = vn_rows
        items = read_region_shared_trends(client, "vn", limit=10)
        query = client.select.call_args.args[1]
        self.assertEqual(query["region"], "eq.VN")
        self.assertEqual(query["table"] if isinstance(query, dict) and "table" in query else "public_trend_signals", "public_trend_signals")
        self.assertEqual(client.select.call_args.args[0], "public_trend_signals")
        self.assertEqual(len(items), 10)
        self.assertTrue(all(item["region"] == "VN" for item in items))
        self.assertEqual(items[0]["topic"], "Chu de 1")
        self.assertIn("revenue_excluded", items[0])
        self.assertIn("source_rank_percentile", items[0])

    def test_endpoint_fails_closed_when_relationship_migration_is_not_installed(self):
        client = Mock()
        client.select.side_effect = self.api.SupabaseRestError(
            404, "public_trend_market_relationships relation does not exist"
        )
        trend_data = {"items": [], "scope": "shared_public_signals"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="viewer"
        ), patch.object(self.api, "_cached_hosted_workspace_trends", return_value=trend_data):
            result = self.api.hosted_workspace_global_intelligence(
                WORKSPACE_ID, self.request(), limit=20
            )
        self.assertEqual(result["relationships"], [])


    def test_endpoint_fails_closed_on_confirmed_missing_relationship_column(self):
        client = Mock()
        client.select.side_effect = self.api.SupabaseRestError(
            400,
            "Supabase rejected the query",
            provider_code="PGRST204",
            table="public_trend_market_relationships",
            operation="GET",
        )
        trend_data = {"items": [], "scope": "shared_public_signals"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="viewer"
        ), patch.object(self.api, "_cached_hosted_workspace_trends", return_value=trend_data):
            result = self.api.hosted_workspace_global_intelligence(
                WORKSPACE_ID, self.request(), limit=20
            )
        self.assertEqual(result["relationships"], [])

    def test_endpoint_does_not_hide_unrelated_postgrest_bad_request(self):
        client = Mock()
        client.select.side_effect = self.api.SupabaseRestError(
            400,
            "Supabase rejected the query",
            provider_code="PGRST100",
            table="public_trend_market_relationships",
            operation="GET",
        )
        trend_data = {"items": [], "scope": "shared_public_signals"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="viewer"
        ), patch.object(self.api, "_cached_hosted_workspace_trends", return_value=trend_data):
            with self.assertRaises(self.api.HTTPException) as raised:
                self.api.hosted_workspace_global_intelligence(
                    WORKSPACE_ID, self.request(), limit=20
                )
        self.assertEqual(raised.exception.status_code, 400)

    def test_endpoint_does_not_hide_relationship_storage_errors_other_than_missing_migration(self):
        client = Mock()
        client.select.side_effect = self.api.SupabaseRestError(
            503, "relationship storage temporarily unavailable"
        )
        trend_data = {"items": [], "scope": "shared_public_signals"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="viewer"
        ), patch.object(self.api, "_cached_hosted_workspace_trends", return_value=trend_data):
            with self.assertRaises(self.api.HTTPException) as raised:
                self.api.hosted_workspace_global_intelligence(
                    WORKSPACE_ID, self.request(), limit=20
                )
        # Supabase 5xx failures are deliberately normalized to a gateway error by _hosted_rest_error.
        self.assertEqual(raised.exception.status_code, 502)


if __name__ == "__main__":
    unittest.main()
