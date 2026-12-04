import unittest

from script_templates import fallback_script, normalize_script_payload, split_manual_script


class ScriptTemplateTests(unittest.TestCase):
    def test_fallback_is_six_nonempty_korean_sentences(self):
        title, sentences, image_prompt = fallback_script("Future Leak", "AI 반도체")
        self.assertIn("AI 반도체", title)
        self.assertEqual(len(sentences), 6)
        self.assertTrue(all(sentence.strip() for sentence in sentences))
        self.assertEqual(image_prompt, "")
        self.assertTrue(any("확인" in sentence for sentence in sentences))

    def test_invalid_model_payload_uses_safe_fallback(self):
        self.assertEqual(
            normalize_script_payload({"title": "", "sentences": []}, "Future Leak", "양자 컴퓨팅"),
            fallback_script("Future Leak", "양자 컴퓨팅"),
        )

    def test_manual_script_is_split_into_four_to_eight_sentences(self):
        script = "첫째 문장입니다. 둘째 문장입니다. 셋째 문장입니다. 넷째 문장입니다."
        self.assertEqual(len(split_manual_script(script)), 4)

    def test_manual_script_rejects_too_few_sentences_and_oversized_text(self):
        with self.assertRaises(ValueError):
            split_manual_script("한 문장입니다.")
        with self.assertRaises(ValueError):
            split_manual_script("가" * 20001)

    def test_valid_model_payload_is_bounded_and_normalized(self):
        data = {
            "title": "  Topic title  ",
            "sentences": [" one  line ", "two", "three", "four"],
            "image_prompt": " scene ",
        }
        self.assertEqual(
            normalize_script_payload(data, "Future Leak", "topic"),
            ("Topic title", ["one line。", "two。", "three。", "four。"], "scene"),
        )

    def test_repeated_sentences_are_rejected_even_with_spacing_or_punctuation_changes(self):
        repeated = {
            "title": "Repeated topic",
            "sentences": ["같은 핵심 문장입니다.", "다른 문장입니다.", "같은 핵심 문장입니다", "마지막 문장입니다."],
        }
        self.assertEqual(
            normalize_script_payload(repeated, "Future Leak", "독창성 검사"),
            fallback_script("Future Leak", "독창성 검사"),
        )

    def test_non_string_sentence_values_are_rejected_instead_of_stringified(self):
        malformed = {
            "title": "Malformed",
            "sentences": ["정상 문장입니다.", None, "세 번째 문장입니다.", "네 번째 문장입니다."],
        }
        self.assertEqual(
            normalize_script_payload(malformed, "Future Leak", "형식 검사"),
            fallback_script("Future Leak", "형식 검사"),
        )

    def test_strict_mode_raises_instead_of_returning_fallback(self):
        with self.assertRaisesRegex(ValueError, "invalid_ollama_script"):
            normalize_script_payload({"title": "", "sentences": []}, "Future Leak", "strict", strict=True)

    def test_non_string_image_prompt_is_ignored_without_breaking_script(self):
        payload = {
            "title": "Valid",
            "sentences": ["첫 문장입니다.", "둘 문장입니다.", "셋 문장입니다.", "넷 문장입니다."],
            "image_prompt": {"bad": "type"},
        }
        title, sentences, image_prompt = normalize_script_payload(payload, "Future Leak", "타입 검사")
        self.assertEqual(title, "Valid")
        self.assertEqual(len(sentences), 4)
        self.assertEqual(image_prompt, "")


if __name__ == "__main__":
    unittest.main()
