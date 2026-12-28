"""2026-12-19 NEXUS collector upgrade: SNS·쇼츠·쇼핑 바이럴 우선 수집·선별."""
from __future__ import annotations

import os
import tempfile
import unittest
from unittest.mock import Mock, patch

from hosted_intelligence import build_intelligence_snapshot, select_intelligence_rows
from hosted_trend_store import read_region_shared_trends
from revenue_taxonomy import classify_revenue_topic, creator_priority_score
import kr_search_shopping
import trend_radar
import youtube_shorts_discovery as ysd


def _row(topic, region="KR", source_name="Google Trends KR", source_url="https://trends.google.com/", rank=1, **extra):
    return {
        "region": region,
        "rank_no": rank,
        "source_rank": rank,
        "topic": topic,
        "source_name": source_name,
        "source_url": source_url,
        "source_status": "success",
        "stale": False,
        **extra,
    }


def _video(topic, region="KR", rank=1, source_name="YouTube shortsSearch KR"):
    return _row(
        topic, region=region, source_name=source_name, rank=rank,
        source_url=f"https://www.youtube.com/watch?v=vid{rank:04d}",
        video_format="short_duration_candidate", video_performance_evidence=True, views=120000,
    )


def _social(topic, region="GLOBAL", source_name="Reddit r/popular", rank=1):
    return _row(topic, region=region, source_name=source_name, rank=rank,
                source_url=f"https://www.reddit.com/r/popular/comments/{rank}/")


class TaxonomySportsNewsTests(unittest.TestCase):
    def test_sports_fixtures_and_scores_are_excluded_as_non_revenue_news(self):
        for topic in (
            "brentford - newcastle", "브렌트포드 대 뉴캐슬", "birmingham vs west ham",
            "india women's national cricket team vs south africa match scorecard",
            "프리미어리그 토트넘 경기 결과", "손흥민 결승골", "frank lampard", "테니스",
        ):
            with self.subTest(topic=topic):
                result = classify_revenue_topic(topic)
                self.assertTrue(result["revenue_excluded"], result)
                self.assertEqual(result["revenue_category"], "news")
                self.assertFalse(result["affiliate_fit"])
                self.assertFalse(result["shorts_fit"])
                self.assertIn("비수익", result["revenue_exclusion_reason"])

    def test_purchase_and_viral_topics_stay_revenue_eligible(self):
        for topic in ("경량패딩 추천", "가성비 추천 리뷰", "아이폰 vs 갤럭시 비교", "고양이 반전 챌린지"):
            with self.subTest(topic=topic):
                result = classify_revenue_topic(topic)
                self.assertFalse(result["revenue_excluded"], result)

    def test_creator_priority_puts_social_and_shorts_above_news(self):
        news = _row("대통령 탄핵 시위", source_name="Google News KR", source_url="https://news.google.com/rss")
        youtube = _video("가성비 추천 리뷰")
        reddit = _social("New viral skincare gadget review")
        trends = _row("리사")
        self.assertGreater(creator_priority_score(youtube), creator_priority_score(trends))
        self.assertGreater(creator_priority_score(reddit), creator_priority_score(trends))
        self.assertGreater(creator_priority_score(trends), creator_priority_score(news))


class SlotAllocationTests(unittest.TestCase):
    def test_news_cap_and_video_social_minimum_shares(self):
        rows = []
        for index in range(1, 61):
            rows.append(_row(f"대통령 탄핵 시위 속보 {index}", source_name="Google News KR",
                             source_url=f"https://news.google.com/rss?q={index}", rank=index))
        for index in range(1, 61):
            rows.append(_video(f"가성비 추천 리뷰 {index}", rank=index))
        for index in range(1, 31):
            rows.append(_social(f"viral gadget deal {index}", rank=index))
        for index in range(1, 61):
            rows.append(_row(f"리빙 아이템 {index}", rank=index))
        selected = select_intelligence_rows(rows, 100)
        self.assertEqual(len(selected), 100)
        news = [item for item in selected if classify_revenue_topic(item["topic"])["revenue_excluded"]]
        videos = [item for item in selected if "youtube" in item["source_name"].lower()]
        socials = [item for item in selected if "reddit" in item["source_name"].lower()]
        self.assertLessEqual(len(news), round(100 * 0.15))
        self.assertGreaterEqual(len(videos), 38)
        self.assertGreaterEqual(len(socials), 12)
        # Original input order is preserved for the rows that stay.
        self.assertEqual(selected[0]["topic"], "대통령 탄핵 시위 속보 1")

    def test_news_cap_never_refills_from_news_when_other_rows_run_out(self):
        rows = [_row(f"대통령 탄핵 시위 속보 {index}", source_name="Google News KR", rank=index)
                for index in range(1, 101)]
        rows += [_row(f"리빙 아이템 {index}", rank=index) for index in range(1, 11)]
        selected = select_intelligence_rows(rows, 100)
        news = [item for item in selected if classify_revenue_topic(item["topic"])["revenue_excluded"]]
        self.assertLessEqual(len(news), 15)
        self.assertEqual(len(selected), 25)

    def test_video_share_default_is_at_least_35_percent(self):
        rows = [_row(f"리빙 아이템 {index}", rank=index) for index in range(1, 81)]
        rows += [_video(f"쇼츠 리뷰 {index}", rank=index) for index in range(1, 41)]
        selected = select_intelligence_rows(rows, 100)
        videos = [item for item in selected if "youtube" in item["source_name"].lower()]
        self.assertGreaterEqual(len(videos), 38)

    def test_small_lists_are_returned_unchanged(self):
        rows = [_row(f"topic {index}", rank=index) for index in range(1, 6)]
        self.assertEqual(select_intelligence_rows(rows, 10), rows)

    def test_build_intelligence_snapshot_keeps_sns_and_shorts_rows(self):
        rows = []
        for index in range(1, 81):
            rows.append({**_row(f"리빙 아이템 {index}", rank=index), "country_code": "KR"})
        for index in range(1, 61):
            rows.append({**_video(f"쇼츠 리뷰 {index}", rank=index), "country_code": "KR"})
        for index in range(1, 21):
            rows.append({**_social(f"viral meme {index}", rank=index), "country_code": "KR"})
        snapshot = build_intelligence_snapshot(rows, limit=100)
        youtube = [item for item in snapshot["trends"] if "youtube" in item["source"].lower()]
        community = [item for item in snapshot["trends"] if "reddit" in item["source"].lower()]
        self.assertGreaterEqual(len(youtube), 38)
        self.assertGreaterEqual(len(community), 12)


class RegionSharedStoreSelectionTests(unittest.TestCase):
    def test_region_slice_reserves_shorts_and_caps_news(self):
        rows = []
        for index in range(1, 51):
            rows.append(_row(f"대통령 탄핵 시위 속보 {index}", source_name="Google News KR",
                             source_url=f"https://news.google.com/rss?q={index}", rank=index))
        for index in range(1, 51):
            rows.append(_video(f"가성비 추천 리뷰 {index}", rank=index))
        for index in range(1, 16):
            rows.append(_social(f"korea viral item {index}", region="KR", source_name="Reddit KR", rank=index))
        for index in range(1, 61):
            rows.append(_row(f"리빙 아이템 {index}", rank=index))
        client = Mock()
        client.select.return_value = rows
        items = read_region_shared_trends(client, "KR", limit=100, period_type="daily")
        self.assertEqual(len(items), 100)
        news = [item for item in items if classify_revenue_topic(item["topic"])["revenue_excluded"]]
        videos = [item for item in items if "youtube" in (item.get("source_name") or "").lower()]
        socials = [item for item in items if "reddit" in (item.get("source_name") or "").lower()]
        self.assertLessEqual(len(news), 15)
        self.assertGreaterEqual(len(videos), 38)
        self.assertGreaterEqual(len(socials), 12)


class KrSearchShoppingExpansionTests(unittest.TestCase):
    def test_curated_pool_rotates_beyond_core_and_keeps_core_four(self):
        first = [row["topic"] for row in kr_search_shopping._curated_items("2026-12-19T00:00:00+00:00")]
        second = [row["topic"] for row in kr_search_shopping._curated_items("2026-12-25T00:00:00+00:00")]
        for core in ("경량패딩", "가습기", "비니", "AI안경"):
            self.assertIn(core, first)
            self.assertIn(core, second)
        self.assertNotEqual(first, second)
        self.assertGreater(len(kr_search_shopping.CURATED_KEYWORDS), 24)

    def test_google_news_shopping_rss_parser_strips_publisher_suffix(self):
        fixture = (
            "<rss><channel>"
            "<item><title>CJ올리브영 연말 세일 인기 상품 - 한국경제</title><link>https://news.google.com/articles/1</link></item>"
            "<item><title>신상품 리뷰 추천 구글 쇼핑 트렌드 - 연합뉴스</title><link>https://news.google.com/articles/2</link></item>"
            "</channel></rss>"
        ).encode("utf-8")
        rows = kr_search_shopping.parse_google_news_rss_titles(fixture)
        self.assertEqual([row["topic"] for row in rows], [
            "CJ올리브영 연말 세일 인기 상품", "신상품 리뷰 추천 구글 쇼핑 트렌드",
        ])

    def test_shopping_news_rows_join_the_kr_snapshot_as_live_items(self):
        news_rows = [
            {"topic": "올리브영 연말 세일 인기 상품", "source_url": "https://news.google.com/articles/1"},
            {"topic": "가성비 가전 추천 신제품", "source_url": "https://news.google.com/articles/2"},
        ]
        with patch.object(kr_search_shopping, "fetch_live_google_trends_kr", return_value=([], "timeout")), \
             patch.object(kr_search_shopping, "fetch_live_kr_shopping_news", return_value=(news_rows, None)):
            snapshot = kr_search_shopping.get_kr_search_shopping_snapshot("daily", force_refresh=True)
        live = [item for item in snapshot["items"] if item["source_name"] == kr_search_shopping.KR_SHOPPING_NEWS_SOURCE]
        self.assertEqual([item["topic"] for item in live], [
            "올리브영 연말 세일 인기 상품", "가성비 가전 추천 신제품",
        ])
        self.assertFalse(live[0]["curated_fallback"])
        self.assertEqual(live[0]["source_category"], "검색·쇼핑")
        self.assertEqual(snapshot["sources"][kr_search_shopping.KR_SHOPPING_NEWS_SOURCE]["status"], "success")
        kr_search_shopping.reset_kr_search_shopping_cache()


class YouTubeViralSearchTests(unittest.TestCase):
    def _search_payload(self):
        return {"items": [
            {"id": {"kind": "youtube#video", "videoId": "abc12345"}, "snippet": {
                "title": "가성비 추천 리뷰 신상품 언박싱", "publishedAt": "2026-12-15T00:00:00Z", "liveBroadcastContent": "none"}},
            {"id": {"kind": "youtube#video", "videoId": "longvid1"}, "snippet": {
                "title": "긴 영상", "publishedAt": "2026-12-15T00:00:00Z", "liveBroadcastContent": "none"}},
        ]}

    def _detail_payload(self):
        return {"items": [
            {"id": "abc12345", "snippet": {"title": "가성비 추천 리뷰 신상품 언박싱", "publishedAt": "2026-12-15T00:00:00Z"},
             "contentDetails": {"duration": "PT45S"}, "statistics": {"viewCount": "120000", "likeCount": "5000", "commentCount": "120"}},
            {"id": "longvid1", "snippet": {"title": "긴 영상", "publishedAt": "2026-12-15T00:00:00Z"},
             "contentDetails": {"duration": "PT5M"}, "statistics": {"viewCount": "999999"}},
        ]}

    def test_viral_search_filters_out_over_three_minutes_and_reads_views(self):
        class Resp:
            def __init__(self, payload):
                self._payload = payload
            def raise_for_status(self):
                return None
            def json(self):
                return self._payload

        calls = []
        def fake_get(url, params=None, timeout=None):
            calls.append((url, params))
            if "search" in url:
                return Resp(self._search_payload())
            return Resp(self._detail_payload())

        with patch.object(ysd.requests, "get", side_effect=fake_get):
            rows, error = ysd.fetch_market_viral_search("KR", api_key="test-key", query="가성비 추천 리뷰")
        self.assertIsNone(error)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["topic"], "가성비 추천 리뷰 신상품 언박싱")
        self.assertEqual(rows[0]["views"], 120000)
        self.assertEqual(rows[0]["duration_seconds"], 45)
        self.assertEqual(rows[0]["source_name"], "YouTube shortsSearch")
        self.assertEqual(rows[0]["region"], "KR")
        params = calls[0][1]
        self.assertEqual(params["videoDuration"], "short")
        self.assertEqual(params["regionCode"], "KR")
        self.assertEqual(params["order"], "viewCount")
        self.assertEqual(params["q"], "가성비 추천 리뷰")

    def test_viral_search_provider_failure_returns_error_not_exception(self):
        import requests
        with patch.object(ysd.requests, "get", side_effect=requests.RequestException("boom")):
            rows, error = ysd.fetch_market_viral_search("KR", api_key="test-key", query="리뷰")
        self.assertEqual(rows, [])
        self.assertEqual(error, "RequestException")


class TrendRadarIntegrationTests(unittest.TestCase):
    def setUp(self):
        trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()
        kr_search_shopping.reset_kr_search_shopping_cache()
        self.kr_patch = patch.object(
            trend_radar, "fetch_kr_search_shopping_snapshot", return_value={"items": [], "sources": {}},
        )
        self.kr_patch.start()
        self.addCleanup(self.kr_patch.stop)
        self.addCleanup(trend_radar._PUBLIC_SNAPSHOT_CACHE.clear)
        self.addCleanup(kr_search_shopping.reset_kr_search_shopping_cache)

    def test_on_demand_snapshot_includes_social_viral_items_and_caps_news(self):
        social_snapshot = {
            "items": [
                {"region": "GLOBAL", "rank_no": 1, "source_rank": 1, "topic": "viral gadget haul",
                 "source_name": "Reddit r/popular", "source_url": "https://www.reddit.com/r/popular/comments/a/",
                 "source_score": 900, "source_score_label": "Reddit upvotes", "platform": "reddit",
                 "source_category": "SNS·커뮤니티", "source_status": "success", "stale": False, "history": []},
                {"region": "GLOBAL", "rank_no": 2, "source_rank": 2, "topic": "skincare finds",
                 "source_name": "Bluesky 트렌드", "source_url": "https://bsky.app/profile/x",
                 "source_score": None, "source_score_label": None, "platform": "bluesky",
                 "source_category": "SNS·커뮤니티", "source_status": "success", "stale": False, "history": []},
            ],
            "sources": {
                "Reddit r/popular": {"region": "GLOBAL", "status": "success", "item_count": 1,
                                     "source_url": "https://www.reddit.com/r/popular/hot.json"},
                "Bluesky 트렌드": {"region": "GLOBAL", "status": "success", "item_count": 1,
                                  "source_url": "https://public.api.bsky.app/xrpc/app.unspecced.getTrendingTopics"},
            },
        }
        feeds = (("KR", "Google News KR", "https://example.test/news-kr"),)
        news_rows = [(region, f"대통령 탄핵 속보 {index}", "Google News KR", f"https://example.test/{index}", None)
                     for region in ("KR",) for index in range(1, 6)]
        viral_rows = [("KR", "가성비 추천 리뷰 쇼츠", "Google Trends KR", "https://example.test/viral", None)]
        with patch.object(trend_radar, "RSS_FEEDS", feeds), \
             patch.object(trend_radar, "_parse_rss_safe", side_effect=[(news_rows, None)]), \
             patch.object(trend_radar, "_fetch_hn", return_value=([], None)), \
             patch.object(trend_radar, "fetch_social_viral_snapshot", return_value=social_snapshot):
            result = trend_radar.fetch_public_trend_snapshot("daily")
        topics = [item["topic"] for item in result["items"]]
        self.assertIn("viral gadget haul", topics)
        self.assertIn("skincare finds", topics)
        kr_news = [item for item in result["items"] if item["topic"].startswith("대통령 탄핵 속보")]
        self.assertEqual(len(kr_news), 2)
        self.assertEqual(result["scan"]["source_summary"]["Reddit r/popular"]["status"], "success")
        self.assertTrue(result["scan"]["source_summary"]["Bluesky 트렌드"]["item_count"] == 1)

    def test_scan_persists_social_and_shorts_search_rows(self):
        social_snapshot = {
            "items": [{"region": "KR", "rank_no": 1, "source_rank": 1, "topic": "한국 커뮤니티 바이럴",
                        "source_name": "Reddit KR", "source_url": "https://www.reddit.com/r/korea/comments/a/",
                        "source_score": 300, "source_score_label": "Reddit upvotes", "platform": "reddit",
                        "source_category": "SNS·커뮤니티", "source_status": "success", "stale": False}],
            "sources": {"Reddit KR": {"region": "KR", "status": "success", "item_count": 1,
                                      "source_url": "https://www.reddit.com/r/korea/hot.json"}},
        }
        viral_rows = [{
            "region": "KR", "topic": "가성비 추천 리뷰 신상품", "source_name": "YouTube shortsSearch",
            "source_url": "https://www.youtube.com/watch?v=abc12345", "source_rank": 1,
            "source_score": 120000, "source_score_label": "YouTube public video views",
            "video_performance_evidence": True, "video_format_verified": False,
            "video_format": "short_duration_candidate", "views": 120000, "duration_seconds": 45,
        }]
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            try:
                with patch.object(trend_radar, "RSS_FEEDS", (("US", "Google News US", "https://example.test/rss"),)), \
                     patch.object(trend_radar, "_parse_rss_safe", return_value=([], None)), \
                     patch.object(trend_radar, "_fetch_hn", return_value=([], None)), \
                     patch.object(trend_radar, "fetch_social_viral_snapshot", return_value=social_snapshot), \
                     patch.object(trend_radar, "_youtube_viral_search_plan", return_value=[("KR", 0)]), \
                     patch.object(trend_radar, "fetch_market_viral_search", return_value=(viral_rows, None)) as search, \
                     patch.dict(os.environ, {
                         "NEXUS_YOUTUBE_SHORTS_DISCOVERY_ENABLED": "true",
                         "NEXUS_YOUTUBE_DATA_API_KEY": "test-key",
                         "NEXUS_YOUTUBE_SHORTS_DISCOVERY_MARKETS": "KR",
                         "NEXUS_YOUTUBE_SHORTS_MARKETS_PER_SCAN": "1",
                     }), \
                     patch.object(trend_radar, "fetch_market_shorts", return_value=([], None)), \
                     patch.object(trend_radar, "fetch_market_category_chart", return_value=([], None)):
                    items = trend_radar.scan_global_trends("daily")
                connection = trend_radar.init_radar_db()
                try:
                    stored = connection.execute(
                        "SELECT topic, source_name FROM trend_recommendations ORDER BY source_name"
                    ).fetchall()
                    health = connection.execute(
                        "SELECT source_name, last_status, item_count FROM source_health ORDER BY source_name"
                    ).fetchall()
                finally:
                    connection.close()
            finally:
                trend_radar.DB_PATH = previous_path
        self.assertIn(("한국 커뮤니티 바이럴", "Reddit KR"), stored)
        self.assertIn(("가성비 추천 리뷰 신상품", "YouTube shortsSearch KR"), stored)
        health_map = {name: (status, count) for name, status, count in health}
        self.assertEqual(health_map["Reddit KR"], ("success", 1))
        self.assertEqual(health_map["YouTube shortsSearch KR"], ("success", 1))
        search.assert_called_once_with("KR", rotation=0)
        self.assertTrue(any(item["source_name"] == "YouTube shortsSearch KR" for item in items))


if __name__ == "__main__":
    unittest.main()
