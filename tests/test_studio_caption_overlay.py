import unittest

import numpy as np

from studio_timeline_renderer import _caption_overlay


class StudioCaptionOverlayTests(unittest.TestCase):
    def test_long_cjk_caption_stays_inside_scaled_shorts_safe_area(self):
        text = "これは長い日本語字幕です。単語の間に空白がない文章でも文字単位で折り返して画面からはみ出さないことを確認します。"
        overlay = _caption_overlay(text, "ja", 360, 640, 1.25, 0.2)
        self.assertIsNotNone(overlay)
        try:
            alpha = np.asarray(overlay.img)[:, :, 3]
            ys, xs = np.where(alpha > 0)
            self.assertGreater(len(xs), 0)
            self.assertGreaterEqual(int(xs.min()), 20)
            self.assertLessEqual(int(xs.max()), 340)
            self.assertGreaterEqual(int(ys.min()), 115)
            self.assertLessEqual(int(ys.max()), 525)
            self.assertAlmostEqual(overlay.duration, 1.25)
            self.assertAlmostEqual(overlay.start, 0.2)
        finally:
            overlay.close()

    def test_korean_and_english_captions_render_with_frame_scaled_geometry(self):
        for language, text in (
            ("ko", "긴 한국어 자막도 픽셀 너비 기준으로 안전 영역 안에 배치합니다"),
            ("en", "A long English caption is wrapped to measured glyph width and kept inside the safe area"),
        ):
            with self.subTest(language=language):
                overlay = _caption_overlay(text, language, 1080, 1920, 2.0, 0.0)
                self.assertIsNotNone(overlay)
                try:
                    alpha = np.asarray(overlay.img)[:, :, 3]
                    ys, xs = np.where(alpha > 0)
                    self.assertGreater(len(xs), 0)
                    self.assertGreaterEqual(int(xs.min()), 64)
                    self.assertLessEqual(int(xs.max()), 1016)
                    self.assertGreaterEqual(int(ys.min()), 346)
                    self.assertLessEqual(int(ys.max()), 1574)
                finally:
                    overlay.close()

    def test_empty_caption_does_not_create_overlay(self):
        self.assertIsNone(_caption_overlay("   ", "ko", 360, 640, 1.0, 0.0))


if __name__ == "__main__":
    unittest.main()
