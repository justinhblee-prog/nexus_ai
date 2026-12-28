import ast
import re
import unittest
from pathlib import Path

SOURCE = (Path(__file__).resolve().parents[1] / "video_maker.py").read_text(encoding="utf-8")


def _load_detector():
    """video_maker needs PIL/openai/moviepy, which the lightweight CI job does not install,
    so execute only the pure detector (regex + function) pulled out of the source."""
    tree = ast.parse(SOURCE)
    wanted = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "_CJK_IDEOGRAPH_OR_KANA" for t in node.targets):
            wanted.append(node)
        if isinstance(node, ast.FunctionDef) and node.name == "text_needs_cjk_font":
            wanted.append(node)
    namespace = {"re": re}
    exec(compile(ast.Module(body=wanted, type_ignores=[]), "video_maker_detector", "exec"), namespace)
    return namespace["text_needs_cjk_font"]


class CaptionCjkFontTests(unittest.TestCase):
    def test_detects_kanji_and_kana_but_not_hangul_or_latin(self):
        detect = _load_detector()
        self.assertTrue(detect("医師が彼氏に隠れて"))
        self.assertTrue(detect("おすすめドラマ"))
        self.assertTrue(detect("한국어 문장 医 섞임"))
        self.assertFalse(detect("한국어 문장만 있습니다"))
        self.assertFalse(detect("English only"))
        self.assertFalse(detect(None))

    def test_renderer_passes_all_caption_text_to_font_selection(self):
        self.assertIn("caption_sample", SOURCE)
        self.assertIn("get_caption_font(caption_language, 34, caption_sample)", SOURCE)
        self.assertIn("get_caption_font(caption_language, 42, caption_sample)", SOURCE)

    def test_korean_with_cjk_text_prefers_noto_cjk_korean_face(self):
        self.assertIn('language == "ko" and text_needs_cjk_font(sample_text)', SOURCE)
        self.assertIn("NotoSansCJK*.ttc", SOURCE)


if __name__ == "__main__":
    unittest.main()
