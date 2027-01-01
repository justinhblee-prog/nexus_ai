"""2026-12-19 수익형(블로그 제휴 / 쇼츠 바이럴) 기회 분류·필터 단위 테스트."""
from __future__ import annotations

import unittest
from pathlib import Path

from revenue_taxonomy import (
    OPPORTUNITY_BADGES,
    OPPORTUNITY_FORMAT_LABELS,
    classify_revenue_opportunity,
    classify_revenue_topic,
    filter_trend_items,
)

ROOT = Path(__file__).resolve().parents[1]


class RevenueOpportunityTests(unittest.TestCase):
    def test_badge_metadata_matches_brief(self):
        self.assertEqual([b["key"] for b in OPPORTUNITY_BADGES], ["affiliate", "shorts"])
        self.assertEqual([b["emoji"] for b in OPPORTUNITY_BADGES], ["💰", "🎬"])
        self.assertEqual([b["label"] for b in OPPORTUNITY_BADGES], ["제휴 적합", "쇼츠 적합"])
        self.assertEqual(OPPORTUNITY_FORMAT_LABELS["both"], "블로그 제휴 + 쇼츠 바이럴")
        self.assertEqual(OPPORTUNITY_FORMAT_LABELS["blog_affiliate"], "블로그 제휴")
        self.assertEqual(OPPORTUNITY_FORMAT_LABELS["shorts_viral"], "쇼츠 바이럴")

    def test_news_and_plain_sports_never_receive_a_badge(self):
        for topic in (
            "대통령 탄핵 시위",
            "내년 총선 여론조사",
            "프리미어리그 토트넘 경기 결과",
            "손흥민 결승골",
            "Breaking news: election results",
        ):
            with self.subTest(topic=topic):
                result = classify_revenue_topic(topic)
                self.assertFalse(result["affiliate_fit"])
                self.assertFalse(result["shorts_fit"])
                self.assertEqual(result["recommended_format"], "none")
                self.assertEqual(result["opportunity_badges"], [])
                self.assertTrue(result["opportunity_reason"])
                if "탄핵" in topic or "총선" in topic or "election" in topic:
                    self.assertIn("비수익", result["opportunity_reason"])

    def test_purchase_intent_topics_get_affiliate_badge_and_format(self):
        for topic in ("경량패딩 추천", "가습기 비교", "로봇청소기 후기", "비니 스타일링"):
            with self.subTest(topic=topic):
                result = classify_revenue_topic(topic)
                self.assertTrue(result["affiliate_fit"], result)
                self.assertIn(result["recommended_format"], ("blog_affiliate", "both"))
                badges = [badge["key"] for badge in result["opportunity_badges"]]
                self.assertIn("affiliate", badges)
                self.assertIn("구매 의도", result["opportunity_reason"])
                self.assertIn("블로그 제휴", result["recommended_format_label"])

    def test_viral_shorts_only_topic_gets_shorts_badge(self):
        result = classify_revenue_topic("고양이 반전 챌린지")
        self.assertFalse(result["affiliate_fit"], result)
        self.assertTrue(result["shorts_fit"], result)
        self.assertEqual(result["recommended_format"], "shorts_viral")
        self.assertEqual([badge["key"] for badge in result["opportunity_badges"]], ["shorts"])
        self.assertEqual(result["opportunity_badges"][0]["emoji"], "🎬")
        self.assertIn("숏폼 신호", result["opportunity_reason"])

    def test_arrest_meme_topic_is_not_hidden_as_crime_news(self):
        # 2027-01-02 "체포하겠어" 실측: 밈·챌린지 제목에 든 "체포"를 범죄 뉴스로
        # 분류하면 대시보드 기본 응답에서 숨어 사용자가 찾을 수 없게 된다.
        for topic in ("체포하겠어", "체포하겠어 챌린지", "체포하겠어 챌린지 shorts"):
            with self.subTest(topic=topic):
                result = classify_revenue_topic(topic)
                self.assertFalse(result["revenue_excluded"], result)
                self.assertNotEqual(result["revenue_category"], "news")
        # A real arrest headline still stays excluded as news.
        self.assertTrue(classify_revenue_topic("경찰 체포 현장")["revenue_excluded"])

    def test_category_only_monetisable_topic_gets_both_badges(self):
        result = classify_revenue_topic("가습기")
        self.assertEqual(result["revenue_category"], "living_appliance")
        self.assertTrue(result["affiliate_fit"])
        self.assertTrue(result["shorts_fit"])
        self.assertEqual(result["recommended_format"], "both")
        self.assertEqual([badge["key"] for badge in result["opportunity_badges"]], ["affiliate", "shorts"])
        self.assertIn("모두 적합", result["opportunity_reason"])

    def test_opportunity_only_filter_drops_news_sports_and_plain_topics(self):
        items = [
            {"topic": "경량패딩 추천", "source": "X"},
            {"topic": "가습기", "source": "X"},
            {"topic": "고양이 반전 챌린지", "source": "X"},
            {"topic": "대통령 탄핵 시위", "source": "X"},
            {"topic": "프리미어리그 토트넘 경기 결과", "source": "X"},
            {"topic": "가나다라마바사", "source": "X"},
        ]
        filtered = filter_trend_items(items, include_news=False, opportunity_only=True)
        topics = [row["topic"] for row in filtered]
        self.assertEqual(topics, ["경량패딩 추천", "가습기", "고양이 반전 챌린지"])
        for row in filtered:
            self.assertTrue(row["affiliate_fit"] or row["shorts_fit"])
            self.assertTrue(row["opportunity_badges"])
        # Default (no opportunity filter) still keeps non-news rows; from 2026-12-19
        # plain sports fixtures/results are also excluded as non-revenue news.
        self.assertEqual(len(filter_trend_items(items, include_news=False)), 4)
        # News is still excluded by default even when opportunity_only is on.
        self.assertEqual(
            [row["topic"] for row in filter_trend_items(items, include_news=True, opportunity_only=True)],
            ["경량패딩 추천", "가습기", "고양이 반전 챌린지"],
        )

    def test_api_accepts_opportunity_only_and_marks_snapshot(self):
        api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        self.assertIn("opportunity_only: bool = False", api)
        self.assertIn("opportunity_only=True", api)
        self.assertIn('snapshot["opportunity_only"] = bool(opportunity_only)', api)
        js = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        for marker in (
            "data-revenue-opportunity-toggle",
            "opportunityOnly",
            "isMonetizableTrend",
            "opportunityBadgeMarkup",
            "window.NEXUS_REVENUE_OPPORTUNITY",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, js)
        html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn('id="trend-opportunity-filter"', html)
        self.assertIn("NEXUS_REVENUE_OPPORTUNITY", html)


if __name__ == "__main__":
    unittest.main()
