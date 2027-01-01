"""Keyword search + multi-select filters on the shared trend list (2027-01-02).

User request: type a word like "체포하겠어" and choose several regions / sources /
categories at once, instead of one option each.  Old single-value calls
(?region=KR) must keep working.
"""
from __future__ import annotations

import importlib
import os
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import HTTPException
from starlette.requests import Request

from hosted_trend_store import (
    normalize_multi_values,
    normalize_search_keyword,
    read_shared_trends,
    signal_matches_filters,
)

ROOT = Path(__file__).resolve().parents[1]
USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"


def _now_iso(hours_ago: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat()


def _signal(**overrides):
    base = {
        "region": "KR", "rank_no": 1, "topic": "체포하겠어", "source_name": "YouTube shortsSearch KR",
        "source_url": "https://www.youtube.com/watch?v=aaaaaaaaaaa", "source_score": 1000,
        "source_score_label": "YouTube public video views", "growth_pct": None, "viral_score": None,
        "ai_reason": "실시간 공개 피드 신호", "created_at": _now_iso(1),
        "published_at": _now_iso(5), "views": 100000, "velocity_score": 20000,
        "duration_seconds": 30, "format": "short_duration_candidate",
    }
    base.update(overrides)
    return base


class FakeClient:
    """Answers the three reads read_shared_trends performs (signals, scan, observations)."""

    def __init__(self, signals, keyword_signals=None, scan=None):
        self.signals = list(signals)
        self.keyword_signals = None if keyword_signals is None else list(keyword_signals)
        self.scan = scan
        self.calls = []
        self._observations_read = False

    def select(self, table, params):
        self.calls.append((table, dict(params)))
        if table == "public_trend_signals":
            if "or" in params:
                return list(self.keyword_signals or [])
            return list(self.signals)
        if table == "public_trend_scans":
            return list(self.scan or [])
        if table == "public_trend_signal_observations":
            if self._observations_read:
                return []
            self._observations_read = True
            return []
        return []


SIGNALS = [
    _signal(topic="체포하겠어", region="KR", source_name="YouTube shortsSearch KR", rank_no=4,
            canonical_topic_label="체포하겠어"),
    _signal(topic="체포하겠어 챌린지", region="KR", source_name="YouTube mostPopular KR", rank_no=2,
            views=900000, published_at=_now_iso(30)),
    _signal(topic="Infant Arrest Meme", region="US", source_name="YouTube mostPopular US", rank_no=3,
            canonical_topic_id="topic:arrest-meme", canonical_topic_label="체포하겠어",
            canonical_topic_language="ko", canonical_topic_match_method="human_verified",
            canonical_topic_evidence="fixture", ai_reason="AI note: viral challenge",
            views=50000, published_at=_now_iso(40)),
    _signal(topic="경량패딩 추천", region="KR", source_name="Google Trends KR", rank_no=1,
            views=None, published_at=None, source_url="https://trends.google.com/trends/trendingsearches/daily?geo=KR"),
    _signal(topic="고양이 반전 챌린지", region="JP", source_name="YouTube mostPopular JP", rank_no=5,
            views=20000, published_at=_now_iso(10)),
    _signal(topic="가습기", region="US", source_name="Google Trends US", rank_no=1,
            views=None, published_at=None),
]


class MultiValueParsingTests(unittest.TestCase):
    def test_single_value_and_comma_and_repeated_and_list_all_work(self):
        self.assertEqual(normalize_multi_values("KR"), ["KR"])
        self.assertEqual(normalize_multi_values("KR,US"), ["KR", "US"])
        self.assertEqual(normalize_multi_values("kr, us ,KR", uppercase=True), ["KR", "US"])
        self.assertEqual(normalize_multi_values(["kr", "US"], uppercase=True), ["KR", "US"])
        self.assertEqual(normalize_multi_values(None), [])
        self.assertEqual(normalize_multi_values(""), [])
        self.assertEqual(normalize_multi_values("ALL"), [])
        self.assertEqual(normalize_multi_values(["ALL", "전체", "*"]), [])
        self.assertEqual(normalize_multi_values(["YouTube mostPopular KR", "Google Trends KR"]),
                         ["YouTube mostPopular KR", "Google Trends KR"])

    def test_keyword_is_bounded_and_postgrest_syntax_is_removed(self):
        self.assertEqual(normalize_search_keyword("  체포하겠어 "), "체포하겠어")
        self.assertEqual(normalize_search_keyword("a,b*(c)%\\d"), "abcd")
        self.assertEqual(normalize_search_keyword(None), "")
        self.assertEqual(len(normalize_search_keyword("가" * 500)), 80)


class SignalFilterTests(unittest.TestCase):
    def test_keyword_is_case_insensitive_over_topic_reason_and_canonical_label(self):
        rows = [{
            "topic": "체포하겠어", "ai_reason": "x", "canonical_topic_label": "체포하겠어",
            "source_name": "YouTube shortsSearch KR", "region": "KR",
        }, {
            "topic": "Infant Arrest Meme", "ai_reason": "AI note: viral challenge",
            "canonical_topic_label": "체포하겠어", "source_name": "YouTube mostPopular US", "region": "US",
        }]
        self.assertTrue(signal_matches_filters(rows[0], keyword="체포하겠어"))
        self.assertTrue(signal_matches_filters(rows[1], keyword="ARREST"))
        self.assertTrue(signal_matches_filters(rows[1], keyword="체포하겠어"))
        self.assertTrue(signal_matches_filters(rows[1], keyword="viral challenge"))
        self.assertFalse(signal_matches_filters(rows[0], keyword="가습기"))

    def test_multi_values_inside_one_filter_are_or_and_filters_are_and(self):
        kr = {"region": "KR", "source_name": "YouTube mostPopular KR", "revenue_category": "comedy_meme",
              "affiliate_fit": False, "shorts_fit": True}
        us = {"region": "US", "source_name": "YouTube shortsSearch US", "revenue_category": "ai_tech",
              "affiliate_fit": True, "shorts_fit": True}
        self.assertTrue(signal_matches_filters(kr, regions=["KR", "US"]))
        self.assertTrue(signal_matches_filters(us, regions=["KR", "US"]))
        self.assertFalse(signal_matches_filters(us, regions=["KR", "JP"]))
        self.assertTrue(signal_matches_filters(us, sources=["YouTube mostPopular KR", "YouTube shortsSearch US"]))
        self.assertTrue(signal_matches_filters(us, categories=["comedy_meme", "ai_tech"]))
        self.assertFalse(signal_matches_filters(us, categories=["comedy_meme"]))
        # regions AND categories: both must hold
        self.assertFalse(signal_matches_filters(kr, regions=["US"], categories=["comedy_meme"]))
        self.assertTrue(signal_matches_filters(kr, regions=["KR"], categories=["comedy_meme"]))

    def test_measured_conditions_never_match_missing_values(self):
        no_time = {"topic": "t", "published_at": None, "views": None}
        self.assertFalse(signal_matches_filters(no_time, freshness="24h"))
        self.assertFalse(signal_matches_filters(no_time, min_views=1000))
        fresh = {"topic": "t", "published_at": _now_iso(3), "views": 12000}
        self.assertTrue(signal_matches_filters(fresh, freshness="24h"))
        self.assertTrue(signal_matches_filters(fresh, min_views=5000))
        self.assertFalse(signal_matches_filters(fresh, min_views=50000))
        old = {"topic": "t", "published_at": _now_iso(100), "views": 12000}
        self.assertFalse(signal_matches_filters(old, freshness="48h"))
        self.assertTrue(signal_matches_filters(old, freshness="7d"))


class ReadSharedTrendsSearchTests(unittest.TestCase):
    def test_without_filters_the_previous_behaviour_is_unchanged(self):
        client = FakeClient(SIGNALS)
        result = read_shared_trends(client, limit=100)
        self.assertFalse(result["filtered"])
        self.assertFalse(result["filters"]["active"])
        self.assertIsNone(result["filters"]["q"])
        self.assertEqual(result["matched_count"], len(SIGNALS))
        self.assertEqual(len(result["items"]), len(SIGNALS))
        signal_calls = [params for table, params in client.calls if table == "public_trend_signals"]
        self.assertEqual(len(signal_calls), 1)
        self.assertNotIn("or", signal_calls[0])

    def test_keyword_queries_postgrest_over_the_whole_period_and_keeps_all_matches(self):
        client = FakeClient(SIGNALS, keyword_signals=SIGNALS[:3])
        result = read_shared_trends(client, limit=2, keyword="체포하겠어")
        self.assertTrue(result["filtered"])
        self.assertEqual(result["filters"]["q"], "체포하겠어")
        keyword_call = [params for table, params in client.calls
                        if table == "public_trend_signals" and "or" in params][0]
        self.assertIn("topic.ilike.*체포하겠어*", keyword_call["or"])
        self.assertIn("ai_reason.ilike.*체포하겠어*", keyword_call["or"])
        self.assertIn("canonical_topic_label.ilike.*체포하겠어*", keyword_call["or"])
        self.assertIn("source_name.ilike.*체포하겠어*", keyword_call["or"])
        self.assertEqual(keyword_call["limit"], "1000")
        # limit=2 still caps the returned slice, but matched_count reports every match
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(result["matched_count"], 3)

    def test_keyword_hits_are_also_text_checked_before_returning(self):
        # Even if an adapter ignored the `or` filter, a non-matching row must not leak in.
        client = FakeClient(SIGNALS, keyword_signals=SIGNALS)
        result = read_shared_trends(client, limit=100, keyword="체포하겠어")
        topics = [item["topic"] for item in result["items"]]
        self.assertEqual(topics, ["체포하겠어", "체포하겠어 챌린지", "Infant Arrest Meme"])
        self.assertEqual(result["matched_count"], 3)

    def test_multi_region_source_and_category_filters_combine(self):
        client = FakeClient(SIGNALS)
        result = read_shared_trends(client, limit=100, regions=["KR", "US"],
                                    sources=["YouTube shortsSearch KR", "YouTube mostPopular US"])
        topics = sorted(item["topic"] for item in result["items"])
        self.assertEqual(topics, sorted(["체포하겠어", "Infant Arrest Meme"]))
        result = read_shared_trends(client, limit=100, regions="KR,JP", categories=["comedy_meme"])
        topics = sorted(item["topic"] for item in result["items"])
        self.assertEqual(topics, ["고양이 반전 챌린지", "체포하겠어 챌린지"])
        result = read_shared_trends(client, limit=100, regions="KR")
        self.assertEqual(result["filters"]["regions"], ["KR"])
        self.assertEqual(len(result["items"]), 3)

    def test_condition_filters_and_aggregates_stay_whole_snapshot(self):
        client = FakeClient(SIGNALS)
        result = read_shared_trends(client, limit=100, freshness="24h")
        self.assertEqual([item["topic"] for item in result["items"]], ["체포하겠어", "고양이 반전 챌린지"])
        result = read_shared_trends(client, limit=100, min_views=60000)
        self.assertEqual([item["topic"] for item in result["items"]], ["체포하겠어", "체포하겠어 챌린지"])
        result = read_shared_trends(client, limit=100, opportunity_only=True)
        self.assertTrue(all(item.get("affiliate_fit") or item.get("shorts_fit") for item in result["items"]))
        self.assertEqual(result["unfiltered_count"], len(SIGNALS))


def _request():
    path = f"/api/hosted/workspaces/{WORKSPACE_ID}/trends"
    return Request({
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": "GET", "scheme": "https", "path": path, "raw_path": path.encode(),
        "query_string": b"", "headers": [], "server": ("testserver", 443),
        "client": ("127.0.0.1", 12345),
        "state": {"hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                  "hosted_access_token": "verified.user.jwt"},
    })


class TrendSearchApiTests(unittest.TestCase):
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
        stubs = {name: types.ModuleType(name) for name in ("video_maker", "yt_uploader", "trend_radar")}
        stubs["trend_radar"].MARKET_REGIONS = tuple((code,) for code in ("KR", "US", "JP"))
        cls.module_patch = patch.dict(sys.modules, stubs)
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def _client(self, memberships=None):
        client = Mock()
        client.select.return_value = memberships if memberships is not None else [{"role": "owner"}]
        return client

    def test_old_single_value_call_is_still_supported(self):
        client = self._client()
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "read_shared_trends",
            return_value={"items": [], "filtered": False, "filters": {"active": False}},
        ) as reader:
            self.api.hosted_workspace_trends(WORKSPACE_ID, _request(), period="daily", q="",
                                             region=["KR"], source=None, category=None,
                                             opportunity="", freshness="", min_views="")
        self.assertEqual(reader.call_args.kwargs["regions"], ["KR"])
        self.assertEqual(reader.call_args.kwargs["period_type"], "daily")
        self.assertFalse(reader.call_args.kwargs["opportunity_only"])

    def test_keyword_and_multi_values_are_forwarded(self):
        client = self._client()
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "read_shared_trends",
            return_value={"items": [], "filtered": True, "filters": {"active": True}},
        ) as reader:
            self.api.hosted_workspace_trends(
                WORKSPACE_ID, _request(), period="daily", q="체포하겠어",
                region=["KR", "US"], source=["YouTube shortsSearch KR"], category=["comedy_meme", "ai_tech"],
                opportunity="monetizable", freshness="48h", min_views="5000",
            )
        kwargs = reader.call_args.kwargs
        self.assertEqual(kwargs["keyword"], "체포하겠어")
        self.assertEqual(kwargs["regions"], ["KR", "US"])
        self.assertEqual(kwargs["sources"], ["YouTube shortsSearch KR"])
        self.assertEqual(kwargs["categories"], ["comedy_meme", "ai_tech"])
        self.assertTrue(kwargs["opportunity_only"])
        self.assertEqual(kwargs["freshness"], "48h")
        self.assertEqual(kwargs["min_views"], 5000)

    def test_invalid_inputs_are_rejected_and_membership_is_required(self):
        client = self._client()
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_trends(WORKSPACE_ID, _request(), period="daily", freshness="1y")
            self.assertEqual(raised.exception.status_code, 422)
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_trends(WORKSPACE_ID, _request(), period="daily", min_views="abc")
            self.assertEqual(raised.exception.status_code, 422)
        with patch.object(self.api, "_hosted_rest_client", return_value=self._client([])):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_trends(WORKSPACE_ID, _request(), period="daily")
            self.assertEqual(raised.exception.status_code, 404)

    def test_filtered_query_does_not_mix_in_the_on_demand_fallback(self):
        client = self._client()
        filtered = {"items": [], "filtered": True, "filters": {"active": True}}
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "read_shared_trends", return_value=filtered,
        ), patch.dict(os.environ, {"NEXUS_TREND_ON_DEMAND_ENABLED": "true"}):
            result = self.api.hosted_workspace_trends(WORKSPACE_ID, _request(), period="daily", q="체포하겠어")
        self.assertIs(result, filtered)
        self.assertEqual(client.select.call_count, 1)


if __name__ == "__main__":
    unittest.main()
