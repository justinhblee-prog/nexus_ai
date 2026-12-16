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
            "Music video and song covers": "music_audio",
            "Unboxing product review": "products_shopping",
            "Funny dance challenge meme": "entertainment",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                result = classify_shorts_topic(topic)
                self.assertEqual(result["content_category"], expected)
                if expected == "music_audio":
                    self.assertEqual(result["content_category_label"], "Music & Audio")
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
            "人気アイドル音楽": "music_audio",
            "노래 커버와 뮤직비디오": "music_audio",
            "音楽制作とカラオケ": "music_audio",
            "商品レビューと開封": "products_shopping",
            "面白いダンスチャレンジ": "entertainment",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                self.assertEqual(classify_shorts_topic(topic)["content_category"], expected)

    def test_pet_project_phrase_is_not_misclassified_as_animal_interest(self):
        result = classify_shorts_topic("Pet project planning")
        self.assertNotEqual(result["content_category"], "animals_nature")

    def test_everyday_creator_interest_topics_are_classified(self):
        cases = {
            "ASMR relaxing sounds": "entertainment",
            "Pet care tips": "animals_nature",
            "반려동물 산책": "animals_nature",
            "ペットのお世話": "animals_nature",
            "Oddly satisfying cleaning": "entertainment",
            "Home organization and room makeover": "travel_lifestyle",
            "Desk setup and daily routine": "travel_lifestyle",
            "Study tips and productivity": "knowledge_discovery",
            "Programming tutorial": "knowledge_discovery",
            "Beginner crochet and handmade crafts": "knowledge_discovery",
            "DIY woodworking tutorial": "knowledge_discovery",
            "Beginner watercolor painting": "knowledge_discovery",
            "Photography tips and photo editing": "knowledge_discovery",
            "Guitar practice tutorial": "knowledge_discovery",
            "사진 촬영과 편집 팁": "knowledge_discovery",
            "피아노 연습 강좌": "knowledge_discovery",
            "水彩画とスケッチの描き方": "knowledge_discovery",
            "写真撮影と編集のコツ": "knowledge_discovery",
            "Pilates workout routine": "travel_lifestyle",
            "Indoor plant care and gardening": "travel_lifestyle",
            "정리정돈 청소 루틴": "travel_lifestyle",
            "홈트 필라테스 스트레칭": "travel_lifestyle",
            "뜨개질 수공예 만들기": "knowledge_discovery",
            "ガーデニングと植物の育て方": "travel_lifestyle",
            "ヨガと筋トレのルーティン": "travel_lifestyle",
            "編み物と手作り工作": "knowledge_discovery",
            "공부법과 생산성 팁": "knowledge_discovery",
            "ASMR 癒やし動画": "entertainment",
            "収納と部屋づくり": "travel_lifestyle",
            "プログラミング チュートリアル": "knowledge_discovery",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                result = classify_shorts_topic(topic)
                self.assertEqual(result["content_category"], expected)
                self.assertEqual(result["shorts_recommendation_status"], "candidate_requires_video_evidence")
                self.assertFalse(result["shorts_recommendation_eligible"])

    def test_sports_and_gameplay_interests_cover_more_viewer_topics(self):
        cases = {
            "Grand Slam tennis highlights": "sports_gaming",
            "Volleyball and badminton skills": "sports_gaming",
            "Golf swing tutorial": "sports_gaming",
            "Swimming and surfing clips": "sports_gaming",
            "Formula 1 race highlights": "sports_gaming",
            "Minecraft survival gameplay": "sports_gaming",
            "Roblox and Fortnite gameplay": "sports_gaming",
            "테니스 배드민턴 경기 하이라이트": "sports_gaming",
            "골프 스윙 레슨과 수영": "sports_gaming",
            "마인크래프트 게임 플레이": "sports_gaming",
            "バレーボールと卓球の試合": "sports_gaming",
            "マインクラフト実況プレイ": "sports_gaming",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                result = classify_shorts_topic(topic)
                self.assertEqual(result["content_category"], expected)
                self.assertEqual(result["shorts_recommendation_status"], "candidate_requires_video_evidence")
                self.assertFalse(result["shorts_recommendation_eligible"])

    def test_music_terms_cover_live_rap_vocal_and_instrument_interests(self):
        cases = {
            "Hip hop rap music": "music_audio",
            "Live music festival highlights": "music_audio",
            "Instrumental music performance": "music_audio",
            "Beatboxing and DJ set": "music_audio",
            "음원 발매와 보컬 라이브": "music_audio",
            "비트박스 공연과 악기 연주": "music_audio",
            "音源リリースとボーカルライブ": "music_audio",
            "ライブ音楽フェスと演奏": "music_audio",
            "ビートボックスとDJセット": "music_audio",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                result = classify_shorts_topic(topic)
                self.assertEqual(result["content_category"], expected)
                self.assertEqual(result["shorts_recommendation_status"], "candidate_requires_video_evidence")
                self.assertFalse(result["shorts_recommendation_eligible"])

    def test_music_terms_do_not_match_incidental_korean_or_japanese_substrings(self):
        for topic in ("랩탑 추천과 사용법", "曲線の描き方", "曲率の計算"):
            with self.subTest(topic=topic):
                result = classify_shorts_topic(topic)
                self.assertNotEqual(result["content_category"], "music_audio")
                self.assertFalse(result["shorts_recommendation_eligible"])

    def test_ai_acronym_is_recognized_at_topic_boundaries(self):
        for topic in ("AI tools for creators", "AI", "AI-powered camera review"):
            with self.subTest(topic=topic):
                result = classify_shorts_topic(topic)
                self.assertEqual(result["content_category"], "technology_ai")
                self.assertEqual(result["shorts_recommendation_status"], "candidate_requires_video_evidence")
                self.assertFalse(result["shorts_recommendation_eligible"])
        incidental = classify_shorts_topic("Chair repair tips")
        self.assertEqual(incidental["content_category"], "unclassified")
        self.assertEqual(incidental["shorts_recommendation_status"], "review_required")

    def test_additional_sports_and_recreational_games_are_classified(self):
        cases = {
            "Track and field running highlights": "sports_gaming",
            "Boxing and martial arts training": "sports_gaming",
            "Wrestling match highlights": "sports_gaming",
            "Weekend fishing tips": "sports_gaming",
            "Chess and board game strategy": "sports_gaming",
            "Board games and puzzle games": "sports_gaming",
            "Formula One race recap": "sports_gaming",
            "Speedruns and puzzle games": "sports_gaming",
            "달리기 육상 경기와 복싱": "sports_gaming",
            "낚시와 체스 보드게임": "sports_gaming",
            "퍼즐 게임 공략": "sports_gaming",
            "ランニングと陸上競技": "sports_gaming",
            "釣りとチェスのボードゲーム": "sports_gaming",
            "パズルゲーム攻略": "sports_gaming",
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

    def test_figurative_korean_salin_expression_is_not_a_crime_topic(self):
        result = classify_shorts_topic("살인적인 운동 루틴")
        self.assertEqual(result["content_category"], "travel_lifestyle")
        self.assertEqual(result["shorts_recommendation_status"], "candidate_requires_video_evidence")
        self.assertFalse(result["shorts_recommendation_eligible"])

    def test_movies_anime_and_tv_interests_are_classified_across_locales(self):
        cases = {
            "Movie review and cinema recommendations": "movies_anime_tv",
            "Anime episode discussion and manga": "movies_anime_tv",
            "K-drama and Netflix series review": "movies_anime_tv",
            "영화 리뷰와 애니메이션 추천": "movies_anime_tv",
            "웹툰과 한국 드라마 리뷰": "movies_anime_tv",
            "日本のアニメと漫画のレビュー": "movies_anime_tv",
            "韓国ドラマと映画鑑賞": "movies_anime_tv",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                result = classify_shorts_topic(topic)
                self.assertEqual(result["content_category"], expected)
                self.assertEqual(result["shorts_recommendation_status"], "candidate_requires_video_evidence")
                self.assertFalse(result["shorts_recommendation_eligible"])

    def test_family_finance_and_automotive_interests_are_classified(self):
        cases = {
            "Newborn baby care tips": "family_parenting",
            "Parenting and kids activities": "family_parenting",
            "신생아 육아 팁": "family_parenting",
            "子育てと赤ちゃんのお世話": "family_parenting",
            "Personal finance and budgeting": "business_finance",
            "Small business side hustle": "business_finance",
            "재테크와 가계부 절약": "business_finance",
            "副業と家計管理": "business_finance",
            "Electric vehicle car review": "automotive",
            "Car maintenance and detailing": "automotive",
            "전기차 차량 리뷰와 세차": "automotive",
            "電気自動車のレビューと洗車": "automotive",
        }
        for topic, expected in cases.items():
            with self.subTest(topic=topic):
                result = classify_shorts_topic(topic)
                self.assertEqual(result["content_category"], expected)
                self.assertEqual(result["shorts_recommendation_status"], "candidate_requires_video_evidence")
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
