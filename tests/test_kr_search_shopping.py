"""KR 검색·쇼핑 trend source: live Google Trends KR + safe curated fallback."""
from __future__ import annotations

import importlib
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch

from starlette.requests import Request

import kr_search_shopping
import trend_radar

RSS_FIXTURE = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:ht="https://trends.google.com/trending/rss"><channel>
<item><title>\xea\xb2\xbd\xeb\x9f\x89\xed\x8c\xa8\xeb\x94\xa9</title>
<link>https://trends.google.com/trending/rss?geo=KR&amp;id=1</link>
<ht:approx_traffic>20K+</ht:approx_traffic></item>
<item><title>AI glasses</title>
<link>https://trends.google.com/trending/rss?geo=KR&amp;id=2</link>
<ht:approx_traffic>5,000+</ht:approx_traffic></item>
</channel></rss>"""

USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"


class KrSearchShoppingUnitTests(unittest.TestCase):
    def setUp(self):
        kr_search_shopping.reset_kr_search_shopping_cache()
        # Keep the unit tests offline from the public Google News shopping feed.
        self.news_patch = patch.object(
            kr_search_shopping, "fetch_live_kr_shopping_news", return_value=([], "disabled"),
        )
        self.news_patch.start()
        self.addCleanup(self.news_patch.stop)

    def tearDown(self):
        kr_search_shopping.reset_kr_search_shopping_cache()

    def test_rss_parser_reads_title_link_and_traffic(self):
        rows = kr_search_shopping.parse_google_trends_kr_rss(RSS_FIXTURE)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["topic"], "경량패딩")
        self.assertEqual(rows[0]["source_score"], 20_000)
        self.assertEqual(rows[1]["topic"], "AI glasses")
        self.assertEqual(rows[1]["source_score"], 5_000)
        self.assertTrue(rows[0]["source_url"].startswith("https://trends.google.com/"))

    def test_curated_fallback_covers_examples_and_flags_itself(self):
        with patch.object(kr_search_shopping, "fetch_live_google_trends_kr", return_value=([], "timeout")):
            snapshot = kr_search_shopping.get_kr_search_shopping_snapshot("daily", force_refresh=True)
        self.assertFalse(snapshot["live_available"])
        self.assertTrue(snapshot["fallback_active"])
        topics = [item["topic"] for item in snapshot["items"]]
        for expected in ("경량패딩", "가습기", "비니", "AI안경"):
            self.assertIn(expected, topics)
        self.assertTrue(all(item["kr_search_shopping"] for item in snapshot["items"]))
        self.assertTrue(all(item["curated_fallback"] for item in snapshot["items"]))
        self.assertTrue(all(item["source_status"] == "fallback" for item in snapshot["items"]))
        self.assertEqual(snapshot["sources"]["KR 검색·쇼핑 큐레이션"]["status"], "fallback")
        self.assertEqual(snapshot["sources"]["Google Trends KR · 검색"]["status"], "failed")
        self.assertEqual(snapshot["collection_policy"], "public_rss_plus_nexus_curated_fallback_no_scraping")

    def test_live_google_trends_kr_items_join_the_curated_fallback(self):
        live = [
            {"topic": "경량패딩", "source_url": "https://trends.google.com/trending/rss?geo=KR", "source_score": 1000},
            {"topic": "AI glasses", "source_url": "https://trends.google.com/trending/rss?geo=KR", "source_score": 500},
        ]
        with patch.object(kr_search_shopping, "fetch_live_google_trends_kr", return_value=(live, None)):
            snapshot = kr_search_shopping.get_kr_search_shopping_snapshot("daily", force_refresh=True)
        self.assertTrue(snapshot["live_available"])
        self.assertFalse(snapshot["fallback_active"])
        live_items = [item for item in snapshot["items"] if not item["curated_fallback"]]
        curated_items = [item for item in snapshot["items"] if item["curated_fallback"]]
        self.assertEqual([item["topic"] for item in live_items], ["경량패딩", "AI glasses"])
        self.assertTrue(curated_items)
        self.assertEqual(live_items[0]["source_status"], "success")
        self.assertEqual(live_items[0]["source_category"], "검색·쇼핑")
        self.assertEqual(snapshot["sources"]["Google Trends KR · 검색"]["status"], "success")

    def test_snapshot_is_cached_until_reset(self):
        with patch.object(kr_search_shopping, "fetch_live_google_trends_kr", return_value=([], "x")) as fetch:
            kr_search_shopping.get_kr_search_shopping_snapshot("daily")
            kr_search_shopping.get_kr_search_shopping_snapshot("daily")
            self.assertEqual(fetch.call_count, 1)
            kr_search_shopping.get_kr_search_shopping_snapshot("daily", force_refresh=True)
            self.assertEqual(fetch.call_count, 2)

    def test_nonblocking_snapshot_returns_curated_without_waiting_for_network(self):
        with patch.object(kr_search_shopping, "_refresh_in_background") as refresh:
            snapshot = kr_search_shopping.get_kr_search_shopping_snapshot_nonblocking("daily")
        refresh.assert_called_once_with("daily")
        self.assertTrue(snapshot["items"])
        self.assertTrue(snapshot["fallback_active"])


class KrSearchShoppingTrendRadarIntegrationTests(unittest.TestCase):
    def setUp(self):
        trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()
        kr_search_shopping.reset_kr_search_shopping_cache()
        social_patch = patch.object(
            trend_radar, "fetch_social_viral_snapshot", return_value={"items": [], "sources": {}},
        )
        social_patch.start()
        self.addCleanup(social_patch.stop)
        viral_patch = patch.object(
            trend_radar, "fetch_market_viral_search", return_value=([], None),
        )
        viral_patch.start()
        self.addCleanup(viral_patch.stop)

    def tearDown(self):
        trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()
        kr_search_shopping.reset_kr_search_shopping_cache()

    def test_on_demand_snapshot_attaches_kr_search_shopping_items_and_sources(self):
        feeds = (
            ("KR", "Google News KR", "https://example.test/news-kr"),
            ("US", "Google News US", "https://example.test/news-us"),
        )
        kr_snapshot = {
            "items": [
                {"region": "KR", "rank_no": 1, "source_rank": 1, "topic": "가습기",
                 "source_name": "Google Trends KR · 검색", "source_url": "https://trends.google.com/",
                 "source_score": 1000, "source_score_label": "Google Trends approximate search traffic",
                 "source_status": "success", "source_category": "검색·쇼핑", "platform": "검색·쇼핑",
                 "kr_search_shopping": True, "curated_fallback": False, "blog_topic": True,
                 "stale": False, "history": [], "created_at": "2026-12-18T03:00:00+00:00"},
                {"region": "KR", "rank_no": 1, "source_rank": 1, "topic": "경량패딩",
                 "source_name": "KR 검색·쇼핑 큐레이션", "source_url": "https://trends.google.com/trending?geo=KR",
                 "source_score": 18, "source_score_label": "NEXUS KR 검색·쇼핑 큐레이션 순위",
                 "source_status": "fallback", "source_category": "검색·쇼핑", "platform": "검색·쇼핑",
                 "kr_search_shopping": True, "curated_fallback": True, "blog_topic": True,
                 "stale": False, "history": [], "created_at": "2026-12-18T03:00:00+00:00"},
            ],
            "sources": {
                "Google Trends KR · 검색": {"name": "Google Trends KR · 검색", "region": "KR", "status": "success",
                                         "item_count": 1, "source_url": "https://trends.google.com/", "error": None,
                                         "fallback": False, "category": "검색·쇼핑"},
                "KR 검색·쇼핑 큐레이션": {"name": "KR 검색·쇼핑 큐레이션", "region": "KR", "status": "fallback",
                                      "item_count": 1, "source_url": "https://trends.google.com/trending?geo=KR",
                                      "error": None, "fallback": True, "category": "검색·쇼핑"},
            },
            "live_available": True,
            "fallback_active": False,
            "updated_at": "2026-12-18T03:00:00+00:00",
            "note": "note",
        }
        with patch.object(trend_radar, "RSS_FEEDS", feeds), \
             patch.object(trend_radar, "_parse_rss_safe", return_value=([], None)), \
             patch.object(trend_radar, "_fetch_hn", return_value=([], None)), \
             patch.object(trend_radar, "fetch_kr_search_shopping_snapshot", return_value=kr_snapshot):
            result = trend_radar.fetch_public_trend_snapshot("daily")
        kr_items = [item for item in result["items"] if item.get("kr_search_shopping")]
        self.assertEqual([item["topic"] for item in kr_items], ["가습기", "경량패딩"])
        self.assertEqual(kr_items[0]["revenue_category"], "living_appliance")
        self.assertEqual(kr_items[1]["revenue_category"], "fashion_beauty")
        self.assertEqual(result["scan"]["source_summary"]["KR 검색·쇼핑 큐레이션"]["status"], "fallback")
        self.assertEqual(result["scan"]["status"], "success")
        self.assertEqual(result["scan"]["failed_sources"], 0)
        self.assertEqual(result["market_summary"]["KR"]["fresh_signal_count"], 2)
        # Google News KR (empty success) + live KR search + curated fallback.
        self.assertEqual(result["market_summary"]["KR"]["successful_source_count"], 3)
        self.assertTrue(result["kr_search_shopping"]["enabled"])
        self.assertTrue(result["kr_search_shopping"]["live_available"])


class HostedIntelligenceKrMergeTests(unittest.TestCase):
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
            "method": "GET", "scheme": "https", "path": path, "raw_path": path.encode(),
            "query_string": b"", "headers": [], "server": ("testserver", 443),
            "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def test_intelligence_merges_kr_search_shopping_and_exposes_filters(self):
        client = Mock()
        trend_data = {
            "items": [{
                "topic": "국회 본회의", "region": "KR", "matched_channel": "News",
                "source_name": "Google News KR", "source_status": "success", "source_rank": 1,
            }],
            "scan": {"status": "success", "item_count": 1},
        }
        kr_snapshot = {
            "enabled": True,
            "items": [
                {"topic": "가습기", "source_name": "KR 검색·쇼핑 큐레이션", "source_url": "https://trends.google.com/trending?geo=KR",
                 "source_score": 18, "source_score_label": "NEXUS KR 검색·쇼핑 큐레이션 순위",
                 "source_status": "fallback", "source_category": "검색·쇼핑", "kr_search_shopping": True,
                 "curated_fallback": True, "blog_topic": True, "rank_no": 1, "source_rank": 1,
                 "updated_at": "2026-12-18T03:00:00+00:00"},
            ],
            "sources": {"KR 검색·쇼핑 큐레이션": {"name": "KR 검색·쇼핑 큐레이션", "status": "fallback",
                                            "item_count": 1, "fallback": True, "category": "검색·쇼핑"}},
            "live_available": False, "fallback_active": True,
            "updated_at": "2026-12-18T03:00:00+00:00", "note": "fallback note",
        }
        setattr(self.stubs["trend_radar"], "get_kr_search_shopping_snapshot_nonblocking",
                lambda period="daily": kr_snapshot)
        try:
            with patch.object(self.api, "_hosted_rest_client", return_value=client), \
                 patch.object(self.api, "_require_workspace_member", return_value="viewer"), \
                 patch.object(self.api, "hosted_workspace_trends", return_value=trend_data):
                result = self.api.hosted_workspace_global_intelligence(
                    WORKSPACE_ID, self.request(), limit=20, region="KR",
                )
                default_snapshot = self.api.hosted_workspace_global_intelligence(
                    WORKSPACE_ID, self.request(), limit=20, region="KR",
                )
                with_news = self.api.hosted_workspace_global_intelligence(
                    WORKSPACE_ID, self.request(), limit=20, region="KR", include_news=True,
                )
                ai_only = self.api.hosted_workspace_global_intelligence(
                    WORKSPACE_ID, self.request(), limit=20, region="KR", revenue_category="ai_tech",
                )
        finally:
            delattr(self.stubs["trend_radar"], "get_kr_search_shopping_snapshot_nonblocking")
        topics = [trend["topic"] for trend in default_snapshot["trends"]]
        self.assertEqual(topics, ["가습기"])
        self.assertEqual(default_snapshot["trends"][0]["source_category"], "검색·쇼핑")
        self.assertTrue(default_snapshot["trends"][0]["curated_fallback"])
        self.assertEqual(default_snapshot["kr_search_shopping"]["item_count"], 1)
        self.assertTrue(default_snapshot["kr_search_shopping"]["fallback_active"])
        self.assertEqual(default_snapshot["excluded_news_count"], 1)
        self.assertEqual([t["topic"] for t in with_news["trends"]], ["가습기", "국회 본회의"])
        self.assertTrue(with_news["include_news"])
        self.assertEqual([t["topic"] for t in ai_only["trends"]], [])
        self.assertEqual(ai_only["selected_revenue_category"], "ai_tech")
        self.assertIn("revenue_categories", result)
        self.assertEqual(len(result["revenue_categories"]), 5)

    def test_invalid_revenue_category_is_rejected_before_database_access(self):
        from fastapi import HTTPException
        with patch.object(self.api, "_hosted_rest_client") as make_client:
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_global_intelligence(
                    WORKSPACE_ID, self.request(), limit=20, revenue_category="not-a-vertical",
                )
        self.assertEqual(raised.exception.status_code, 422)
        make_client.assert_not_called()


if __name__ == "__main__":
    unittest.main()
