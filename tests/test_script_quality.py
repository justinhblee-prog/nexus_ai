import unittest

from script_quality import analyze_script_editorial, compare_script_similarity


class ScriptEditorialDiagnosticsTests(unittest.TestCase):
    def test_detects_hook_cta_and_sentence_pacing_without_claiming_fact_check(self):
        result = analyze_script_editorial(
            "왜 이런 일이 생길까요?",
            [
                "왜 이런 일이 생길까요?",
                "핵심 배경을 짧게 살펴보겠습니다.",
                "하지만 알려진 내용과 추측은 구분해야 합니다.",
                "더 자세한 내용은 공식 자료를 확인해 보세요.",
            ],
        )
        self.assertIn("question", result["hook_types_detected"])
        self.assertTrue(result["closing_action_detected"])
        self.assertEqual(result["review_flags"], [])
        self.assertFalse(result["factuality_verified"])
        self.assertFalse(result["semantic_originality_verified"])
        self.assertTrue(result["human_review_required"])

    def test_flags_long_and_very_short_sentences_for_human_review(self):
        result = analyze_script_editorial(
            "정보",
            [
                "왜 이런 일이 생길까요?",
                "네.",
                "이 문장은 시청자가 한 번에 이해하기에는 지나치게 길고 복잡한 설명을 여러 개 포함하고 있어서 편집 과정에서 호흡을 나누어 검토하는 편이 좋습니다.",
            ],
        )
        self.assertEqual(result["long_sentence_indices"], [3])
        self.assertEqual(result["very_short_sentence_indices"], [2])
        self.assertIn("long_sentences_review_pacing", result["review_flags"])
        self.assertIn("very_short_sentences_review_context", result["review_flags"])

    def test_detects_repeated_sentences_after_punctuation_and_spacing_normalization(self):
        result = analyze_script_editorial(
            "반복 검토",
            [
                "왜 이런 일이 생길까요?",
                "핵심 원리를 확인해 보세요.",
                "왜 이런 일이 생길까요 !",
                "다음 내용도 살펴보세요.",
            ],
        )
        self.assertEqual(result["repeated_sentence_indices"], [3])
        self.assertIn("repeated_sentences_review_redundancy", result["review_flags"])
        self.assertTrue(result["human_review_required"])
        self.assertFalse(result["semantic_originality_verified"])

    def test_cross_script_overlap_flags_non_parent_pairs_but_excludes_expected_adaptation(self):
        records = [
            {
                "id": "original-01",
                "ok": True,
                "script_text": "인공지능 기술은 우리 일상을 크게 바꾸고 있습니다. 오늘 핵심 원리를 살펴보겠습니다.",
            },
            {
                "id": "variant-01",
                "parent_id": "original-01",
                "ok": True,
                "script_text": "인공지능 기술은 우리 일상을 크게 바꾸고 있습니다. 오늘 핵심 원리를 살펴보겠습니다.",
            },
            {
                "id": "original-02",
                "ok": True,
                "script_text": "인공지능 기술은 우리 일상을 크게 바꾸고 있습니다. 오늘 핵심 원리를 살펴보겠습니다.",
            },
            {
                "id": "original-03",
                "ok": True,
                "script_text": "바다 생태계의 변화는 해양 생물과 기후에 복합적인 영향을 줍니다.",
            },
        ]
        result = compare_script_similarity(records, threshold=0.7)
        self.assertEqual(result["candidate_scripts"], 4)
        self.assertEqual(result["compared_pairs"], 5)
        pairs = {(item["left_id"], item["right_id"]) for item in result["high_overlap_pairs"]}
        self.assertNotIn(("original-01", "variant-01"), pairs)
        self.assertIn(("original-01", "original-02"), pairs)
        self.assertFalse(result["semantic_similarity_verified"])
        self.assertTrue(result["human_review_required"])

    def test_cross_script_overlap_handles_empty_and_short_scripts(self):
        result = compare_script_similarity(
            [
                {"id": "a", "ok": True, "script_text": "가"},
                {"id": "b", "ok": False, "script_text": "동일한 실패 대본"},
            ]
        )
        self.assertEqual(result["candidate_scripts"], 0)
        self.assertEqual(result["high_overlap_pair_count"], 0)

    def test_empty_input_returns_explicit_review_flags(self):
        result = analyze_script_editorial("", [])
        self.assertEqual(result["sentence_count"], 0)
        self.assertEqual(result["average_sentence_characters"], 0)
        self.assertIn("missing_title", result["review_flags"])
        self.assertIn("hook_not_detected_review_opening", result["review_flags"])


if __name__ == "__main__":
    unittest.main()
