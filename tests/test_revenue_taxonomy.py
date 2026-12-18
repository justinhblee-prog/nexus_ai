"""Revenue-vertical classification, news exclusion and snapshot filtering."""
from __future__ import annotations

import unittest

from hosted_intelligence import build_intelligence_snapshot, normalize_trend
from revenue_taxonomy import (
    NEWS_CATEGORY_KEY,
    REVENUE_CATEGORIES,
    REVENUE_CATEGORY_KEYS,
    annotate_trend_item,
    classify_revenue_topic,
    filter_trend_items,
    revenue_summary,
)


class RevenueTaxonomyTests(unittest.TestCase):
    def test_five_confirmed_shorts_categories_are_declared(self):
        self.assertEqual(REVENUE_CATEGORY_KEYS, (
            "fashion_beauty", "living_appliance", "ai_tech",
            "comedy_meme", "kids_pet",
        ))
        labels = [item["label"] for item in REVENUE_CATEGORIES]
        for expected in ("AI·테크", "코미디·밈", "리빙·꿀템", "패션·뷰티", "펫·키즈"):
            self.assertIn(expected, labels)
        self.assertNotIn("푸드·라이프", labels)
        self.assertNotIn("리빙·가전", labels)
        for item in REVENUE_CATEGORIES:
            self.assertTrue(item["emoji"])
            self.assertTrue(item["description"])

    def test_representative_korean_keywords_map_to_the_right_vertical(self):
        cases = {
            "경량패딩 추천": "fashion_beauty",
            "가습기": "living_appliance",
            "로봇청소기 비교": "living_appliance",
            "비니": "fashion_beauty",
            "AI안경": "ai_tech",
            "아이폰 신기능": "ai_tech",
            "크리스마스 영화 추천": "comedy_meme",
            "연말 예능": "comedy_meme",
            "키즈 크리스마스 선물": "kids_pet",
            "강아지 옷": "kids_pet",
            "홈카페 디저트": "living_appliance",
            "크리스마스 케이크": "living_appliance",
            "고양이 장난감 추천": "kids_pet",
            "가나다라마바사": "other",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                result = classify_revenue_topic(topic)
                self.assertEqual(result["revenue_category"], expected)
                self.assertFalse(result["revenue_excluded"])

    def test_politics_crime_disaster_topics_are_excluded_by_default(self):
        for topic in (
            "대통령 탄핵 시위", "내년 총선 여론조사", "경찰 수사 착수",
            "화재 참사", "지진 피해", "Breaking news: election results",
            "President summit", "Earthquake in Japan", "選挙 速報",
        ):
            with self.subTest(topic=topic):
                result = classify_revenue_topic(topic)
                self.assertEqual(result["revenue_category"], NEWS_CATEGORY_KEY)
                self.assertTrue(result["revenue_excluded"])
                self.assertIn("비수익 시사 뉴스", result["revenue_exclusion_reason"])

    def test_common_figurative_wording_is_not_mistaken_for_news(self):
        for topic in ("사고력 키우는 퍼즐", "free trial ai tool", "사고 싶은 가습기"):
            with self.subTest(topic=topic):
                result = classify_revenue_topic(topic)
                self.assertFalse(result["revenue_excluded"])

    def test_filter_trend_items_and_summary(self):
        items = [
            {"topic": "경량패딩", "region": "KR"},
            {"topic": "가습기", "region": "KR"},
            {"topic": "대통령 선거", "region": "KR"},
            {"topic": "AI안경", "region": "US"},
        ]
        default_items = filter_trend_items(items)
        self.assertEqual([item["topic"] for item in default_items], ["경량패딩", "가습기", "AI안경"])
        with_news = filter_trend_items(items, include_news=True)
        self.assertEqual(len(with_news), 4)
        only_fashion = filter_trend_items(items, revenue_category="fashion_beauty")
        self.assertEqual([item["topic"] for item in only_fashion], ["경량패딩"])
        summary = revenue_summary(default_items)
        self.assertEqual(summary[0]["category"], "fashion_beauty")
        self.assertEqual(summary[0]["signal_count"], 1)
        self.assertEqual([row["category"] for row in summary], ["fashion_beauty", "living_appliance", "ai_tech"])

    def test_annotate_trend_item_does_not_mutate_input(self):
        source = {"topic": "가습기", "region": "KR"}
        annotated = annotate_trend_item(source)
        self.assertNotIn("revenue_category", source)
        self.assertEqual(annotated["revenue_category"], "living_appliance")


class IntelligenceSnapshotRevenueTests(unittest.TestCase):
    def rows(self):
        return [
            {"topic": "경량패딩", "region": "KR", "source_name": "Google Trends KR",
             "source_status": "success", "source_rank": 1, "observed_at": "2026-12-18T03:00:00+00:00"},
            {"topic": "대통령 탄핵 시위", "region": "KR", "source_name": "Google News KR",
             "source_status": "success", "source_rank": 1, "observed_at": "2026-12-18T03:00:00+00:00"},
            {"topic": "AI안경", "region": "US", "source_name": "Google Trends US",
             "source_status": "success", "source_rank": 2, "observed_at": "2026-12-18T03:00:00+00:00"},
        ]

    def test_default_snapshot_excludes_news_and_exposes_revenue_summary(self):
        snapshot = build_intelligence_snapshot(self.rows(), limit=50)
        self.assertEqual([t["topic"] for t in snapshot["trends"]], ["경량패딩", "AI안경"])
        self.assertEqual(snapshot["excluded_news_count"], 1)
        self.assertFalse(snapshot["include_news"])
        self.assertIsNone(snapshot["selected_revenue_category"])
        self.assertEqual(len(snapshot["revenue_categories"]), 5)
        summary = {row["category"]: row for row in snapshot["revenue_summary"]}
        self.assertEqual(summary["fashion_beauty"]["signal_count"], 1)
        self.assertEqual(summary["ai_tech"]["signal_count"], 1)
        self.assertEqual(snapshot["trends"][0]["revenue_category"], "fashion_beauty")
        self.assertEqual(snapshot["trends"][0]["revenue_category_label"], "패션·뷰티")
        self.assertFalse(snapshot["trends"][0]["revenue_excluded"])

    def test_include_news_restores_excluded_rows_with_flag(self):
        snapshot = build_intelligence_snapshot(self.rows(), limit=50, include_news=True)
        self.assertEqual(len(snapshot["trends"]), 3)
        self.assertTrue(snapshot["include_news"])
        news = next(t for t in snapshot["trends"] if t["topic"] == "대통령 탄핵 시위")
        self.assertTrue(news["revenue_excluded"])
        self.assertEqual(news["revenue_category"], "news")

    def test_revenue_category_filter_narrows_results(self):
        snapshot = build_intelligence_snapshot(
            self.rows(), limit=50, include_news=True, revenue_category="ai_tech",
        )
        self.assertEqual([t["topic"] for t in snapshot["trends"]], ["AI안경"])
        self.assertEqual(snapshot["selected_revenue_category"], "ai_tech")

    def test_normalize_trend_preserves_search_shopping_provenance(self):
        row = {
            "topic": "가습기", "region": "KR", "source_name": "KR 검색·쇼핑 큐레이션",
            "source_status": "fallback", "curated_fallback": True, "kr_search_shopping": True,
            "source_category": "검색·쇼핑", "blog_topic": True, "blog_angle": "겨울 가습기 추천",
        }
        normalized = normalize_trend(row)
        self.assertEqual(normalized["revenue_category"], "living_appliance")
        self.assertEqual(normalized["source_category"], "검색·쇼핑")
        self.assertTrue(normalized["kr_search_shopping"])
        self.assertTrue(normalized["curated_fallback"])
        self.assertTrue(normalized["blog_topic"])
        self.assertEqual(normalized["blog_angle"], "겨울 가습기 추천")
        self.assertEqual(normalized["source_status"], "fallback")


if __name__ == "__main__":
    unittest.main()
