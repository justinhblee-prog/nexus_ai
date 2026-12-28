import unittest

from script_templates import split_manual_script, trend_grounded_script


class TrendGroundedScriptTests(unittest.TestCase):
    def test_uses_original_and_korean_title_with_market_and_rank(self):
        script = trend_grounded_script(
            "医師が彼氏に隠れて患者を連れ出した理由",
            {
                "region": "JP",
                "category": "드라마",
                "source_name": "Yahoo Japan",
                "source_rank": 2,
                "title_original": "医師が彼氏に隠れて患者を連れ出した理由",
                "title_ko": "의사가 남자친구 몰래 환자를 데리고 나간 이유",
            },
        )
        self.assertIsNotNone(script)
        self.assertIn("일본", script)
        self.assertIn("2위", script)
        self.assertIn("의사가 남자친구 몰래 환자를 데리고 나간 이유", script)
        self.assertIn("医師が彼氏に隠れて患者を連れ出した理由", script)
        self.assertIn("Yahoo Japan", script)
        self.assertEqual(len(split_manual_script(script)), len(script.splitlines()))

    def test_title_only_trend_does_not_invent_plot(self):
        script = trend_grounded_script("Some Show", {"region": "US", "title_original": "Some Show"})
        self.assertIsNotNone(script)
        self.assertNotIn("줄거리는", script)
        self.assertIn("원문 출처", script)
        self.assertTrue(4 <= len(script.splitlines()) <= 8)

    def test_no_title_returns_none(self):
        self.assertIsNone(trend_grounded_script("", {"region": "JP"}))

    def test_summary_sentences_are_included_and_bounded(self):
        script = trend_grounded_script(
            "Topic",
            {"region": "KR", "source_rank": 1, "summary": "첫 문장입니다. 둘째 문장입니다. 셋째 문장입니다.",
             "category": "음악", "source_name": "Melon", "title_ko": "주제"},
        )
        self.assertIn("첫 문장입니다.", script)
        self.assertNotIn("셋째 문장입니다.", script)
        self.assertLessEqual(len(script.splitlines()), 8)

    def test_unclassified_category_is_not_spoken(self):
        script = trend_grounded_script("Show", {"region": "JP", "category": "unclassified", "title_original": "Show"})
        self.assertNotIn("unclassified", script)


if __name__ == "__main__":
    unittest.main()
