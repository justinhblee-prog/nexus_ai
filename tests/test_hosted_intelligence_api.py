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
            "items": [{
                "topic": "AI agents", "region": "KR", "matched_channel": "Technology",
                "source_name": "Google News", "source_url": "https://example.test/story",
                "source_score": 0, "source_score_label": "Google Trends index",
                "source_rank": 2, "created_at": "2026-12-03T00:00:00Z",
            }],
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
        read_trends.assert_called_once_with(WORKSPACE_ID, request, period="daily", region="", limit=20)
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


    def test_workspace_trends_passes_region_to_shared_reader_and_keeps_global_summary(self):
        client = Mock()
        client.select.return_value = [{"role": "editor"}]
        request = self.request()
        expected = {"items": [{"topic": "Korea trend", "region": "KR"}], "market_summary": {"KR": {"signal_count": 1}, "KE": {"signal_count": 1}}}
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "read_shared_trends", return_value=expected) as read_trends, patch.dict(os.environ, {"NEXUS_TREND_ON_DEMAND_ENABLED": "false"}):
            result = self.api.hosted_workspace_trends(WORKSPACE_ID, request, period="daily", region="kr")
        read_trends.assert_called_once_with(client, limit=100, period_type="daily", region="KR")
        self.assertEqual(result["market_summary"], expected["market_summary"])
        self.assertEqual(result["items"], expected["items"])


    def test_workspace_trend_items_expose_category_and_source_freshness_from_scan_provenance(self):
        client = Mock()
        client.select.return_value = [{"role": "editor"}]
        expected = {
            "items": [
                {"topic": "Fresh topic", "region": "KR", "matched_channel": "Technology", "source_name": "Google Trends KR"},
                {"topic": "Stale topic", "region": "US", "matched_channel": "News", "source_name": "Google News US"},
                {"topic": "Unknown topic", "region": "JP", "matched_channel": None, "source_name": "Unregistered feed"},
            ],
            "scan": {"source_summary": {
                "Google Trends KR": {"status": "success"},
                "Google News US": {"status": "failed"},
            }},
        }
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "read_shared_trends", return_value=expected), patch.dict(os.environ, {"NEXUS_TREND_ON_DEMAND_ENABLED": "false"}):
            result = self.api.hosted_workspace_trends(WORKSPACE_ID, self.request())
        fresh, stale, unknown = result["items"]
        self.assertEqual((fresh["category"], fresh["source_status"], fresh["stale"]), ("Technology", "success", False))
        self.assertEqual((stale["category"], stale["source_status"], stale["stale"]), ("News", "failed", True))
        self.assertEqual((unknown["category"], unknown["source_status"], unknown["stale"]), ("other", "unknown", False))


    def test_global_intelligence_passes_requested_limit_to_shared_trend_reader(self):
        client = Mock()
        trend_data = {"items": [{"topic": f"Trend {index}", "region": "KR", "source_name": "Feed"} for index in range(250)]}
        request = self.request()
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "_require_workspace_member", return_value="editor"), patch.object(self.api, "hosted_workspace_trends", return_value=trend_data) as read_trends:
            result = self.api.hosted_workspace_global_intelligence(WORKSPACE_ID, request, limit=250)
        read_trends.assert_called_once_with(WORKSPACE_ID, request, period="daily", region="", limit=250)
        self.assertEqual(result["total"], 250)


    def test_display_summary_counts_successful_empty_scans_but_not_failed_stale_markets(self):
        result = {
            "global_summary": {"configured_market_count": 4, "observed_market_count": 1},
            "market_summary": {
                "KR": {"signal_count": 2, "sources": ["Google News"], "coverage_status": "observed"},
                "JP": {"signal_count": 0, "sources": [], "coverage_status": "scanned_no_signals"},
                "US": {"signal_count": 3, "sources": ["Cached feed"], "coverage_status": "source_failed"},
                "GB": {"signal_count": 0, "sources": [], "coverage_status": "not_observed"},
            },
        }
        self.api._hosted_refresh_display_summary(result)
        summary = result["global_summary"]
        self.assertEqual(summary["observed_market_count"], 1)
        self.assertEqual(summary["display_signal_count"], 5)
        self.assertEqual(summary["display_market_count"], 2)
        self.assertEqual(summary["display_source_count"], 2)
        self.assertEqual(summary["display_coverage_pct"], 50.0)


if __name__ == "__main__":
    unittest.main()
