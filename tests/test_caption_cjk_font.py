import re
import unittest
from pathlib import Path

import video_maker


class CaptionCjkFontTests(unittest.TestCase):
    def test_detects_kanji_and_kana_but_not_hangul_or_latin(self):
        self.assertTrue(video_maker.text_needs_cjk_font("医師が彼氏に隠れて"))
        self.assertTrue(video_maker.text_needs_cjk_font("おすすめドラマ"))
        self.assertTrue(video_maker.text_needs_cjk_font("한국어 문장 医 섞임"))
        self.assertFalse(video_maker.text_needs_cjk_font("한국어 문장만 있습니다"))
        self.assertFalse(video_maker.text_needs_cjk_font("English only"))
        self.assertFalse(video_maker.text_needs_cjk_font(None))

    def test_korean_caption_font_receives_sample_text(self):
        source = Path(video_maker.__file__).read_text(encoding="utf-8")
        self.assertIsNotNone(re.search(r"get_caption_font\(caption_language, 62\s*if|get_caption_font\(caption_language, 54 if caption_style == \"minimal\" else 62, caption_sample\)", source))
        self.assertIn("caption_sample", source)

    def test_no_cjk_text_keeps_previous_font_path(self):
        # Must not raise and must return a font object without a sample text.
        self.assertIsNotNone(video_maker.get_caption_font("ko-KR", 40))
        self.assertIsNotNone(video_maker.get_caption_font("ko-KR", 40, "한국어"))


if __name__ == "__main__":
    unittest.main()
