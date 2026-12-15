import unittest

from shorts_trend_taxonomy import classify_shorts_topic


class ShortsTrendTaxonomyTests(unittest.TestCase):
    def test_interest_categories_cover_common_shorts_topics(self):
        cases = {
            "Funny cat compilation": "animals_nature",
            "Easy Korean recipe": "food_cooking",
            "Skincare routine": "beauty_fashion",
            "New AI robot": "technology_ai",
            "Tokyo travel vlog": "travel_lifestyle",
            "World Cup football highlights": "sports_gaming",
            "Amazing space science fact": "knowledge_discovery",
            "K-pop singer concert": "people_culture",
            "Unboxing product review": "products_shopping",
            "Funny dance challenge meme": "entertainment",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                result = classify_shorts_topic(topic)
                self.assertEqual(result["content_category"], expected)
                self.assertEqual(result["shorts_recommendation_status"], "candidate_requires_video_evidence")
                self.assertFalse(result["shorts_recommendation_eligible"])

    def test_korean_and_japanese_topics_are_classified(self):
        cases = {
            "귀여운 고양이 영상": "animals_nature",
            "간단한 요리 레시피": "food_cooking",
            "봄 메이크업 추천": "beauty_fashion",
            "生成AI 로봇 신기술": "technology_ai",
            "東京旅行おすすめカフェ": "travel_lifestyle",
            "プロ野球ハイライト": "sports_gaming",
            "宇宙の科学雑学": "knowledge_discovery",
            "人気アイドル音楽": "people_culture",
            "商品レビューと開封": "products_shopping",
            "面白いダンスチャレンジ": "entertainment",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                self.assertEqual(classify_shorts_topic(topic)["content_category"], expected)

    def test_everyday_creator_interest_topics_are_classified(self):
        cases = {
            "ASMR relaxing sounds": "entertainment",
            "Oddly satisfying cleaning": "entertainment",
            "Home organization and room makeover": "travel_lifestyle",
            "Desk setup and daily routine": "travel_lifestyle",
            "DIY home improvement life hacks": "travel_lifestyle",
            "Study tips and productivity": "knowledge_discovery",
            "Programming tutorial": "knowledge_discovery",
            "정리정돈 청소 루틴": "travel_lifestyle",
            "셀프 인테리어 생활 꿀팁": "travel_lifestyle",
            "공부법과 생산성 팁": "knowledge_discovery",
            "ASMR 癒やし動画": "entertainment",
            "収納と部屋づくり": "travel_lifestyle",
            "暮らしの知恵とライフハック": "travel_lifestyle",
            "プログラミング チュートリアル": "knowledge_discovery",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                result = classify_shorts_topic(topic)
                self.assertEqual(result["content_category"], expected)
                self.assertEqual(result["shorts_recommendation_status"], "candidate_requires_video_evidence")
                self.assertFalse(result["shorts_recommendation_eligible"])

    def test_fitness_parenting_and_pet_topics_are_classified(self):
        cases = {
            "Home workout and yoga routine": "sports_gaming",
            "Pilates fitness tips": "sports_gaming",
            "운동 루틴과 필라테스": "sports_gaming",
            "筋トレとヨガのルーティン": "sports_gaming",
            "Parenting tips and baby care": "travel_lifestyle",
            "육아 브이로그와 아기 돌보기": "travel_lifestyle",
            "子育てと赤ちゃんのお世話": "travel_lifestyle",
            "Pet care for puppies": "animals_nature",
            "반려동물 케어와 강아지": "animals_nature",
            "ペットケアと子犬": "animals_nature",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                result = classify_shorts_topic(topic)
                self.assertEqual(result["content_category"], expected)
                self.assertEqual(result["shorts_recommendation_status"], "candidate_requires_video_evidence")
                self.assertFalse(result["shorts_recommendation_eligible"])

    def test_public_interest_violence_and_disaster_are_excluded(self):
        for topic in (
            "Murder investigation", "Mass shooting update", "Crime report",
            "살인 사건", "범죄 뉴스", "지진 재난 속보", "殺人事件", "地震速報",
        ):
            with self.subTest(topic=topic):
                result = classify_shorts_topic(topic)
                self.assertEqual(result["content_category"], "public_interest")
                self.assertEqual(result["shorts_recommendation_status"], "excluded_public_interest")
                self.assertFalse(result["shorts_recommendation_eligible"])

    def test_unknown_topics_require_review_instead_of_guessing(self):
        result = classify_shorts_topic("Unfamiliar emerging phrase")
        self.assertEqual(result["content_category"], "unclassified")
        self.assertEqual(result["shorts_recommendation_status"], "review_required")
        self.assertFalse(result["shorts_recommendation_eligible"])

    def test_video_performance_evidence_is_required_for_recommendation_gate(self):
        candidate = classify_shorts_topic("K-pop dance challenge", has_video_performance_evidence=True)
        self.assertEqual(candidate["shorts_recommendation_status"], "short_form_candidate_format_unverified")
        self.assertFalse(candidate["shorts_recommendation_eligible"])
        verified = classify_shorts_topic(
            "K-pop dance challenge", has_video_performance_evidence=True, video_format_verified=True,
        )
        self.assertEqual(verified["shorts_recommendation_status"], "performance_evidence_available")
        self.assertTrue(verified["shorts_recommendation_eligible"])


if __name__ == "__main__":
    unittest.main()
