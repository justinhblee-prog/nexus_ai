import importlib.util
import unittest

from studio_timeline_renderer import _caption_overlay


def _alpha_bounds(mask_frame):
    pixels = mask_frame.tolist()
    points = [
        (x, y)
        for y, row in enumerate(pixels)
        for x, alpha in enumerate(row)
        if (alpha[0] if isinstance(alpha, list) else alpha) > 0
    ]
    if not points:
        return None
    return (
        min(point[0] for point in points),
        min(point[1] for point in points),
        max(point[0] for point in points),
        max(point[1] for point in points),
    )


@unittest.skipUnless(
    importlib.util.find_spec("moviepy") and importlib.util.find_spec("numpy"),
    "optional production rendering dependencies are installed in the render runtime",
)
class StudioCaptionOverlayTests(unittest.TestCase):
    def test_long_cjk_caption_stays_inside_scaled_shorts_safe_area(self):
        text = "これは長い日本語字幕です。単語の間に空白がない文章でも文字単位で折り返して画面からはみ出さないことを確認します。"
        overlay = _caption_overlay(text, "ja", 360, 640, 1.25, 0.2)
        self.assertIsNotNone(overlay)
        try:
            bounds = _alpha_bounds(overlay.mask.get_frame(0))
            self.assertIsNotNone(bounds)
            left, top, right, bottom = bounds
            self.assertGreaterEqual(left, 20)
            self.assertLessEqual(right, 340)
            self.assertGreaterEqual(top, 115)
            self.assertLessEqual(bottom, 525)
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
                    bounds = _alpha_bounds(overlay.img)
                    self.assertIsNotNone(bounds)
                    left, top, right, bottom = bounds
                    self.assertGreaterEqual(left, 64)
                    self.assertLessEqual(right, 1016)
                    self.assertGreaterEqual(top, 346)
                    self.assertLessEqual(bottom, 1574)
                finally:
                    overlay.close()

    def test_empty_caption_does_not_create_overlay(self):
        self.assertIsNone(_caption_overlay("   ", "ko", 360, 640, 1.0, 0.0))


if __name__ == "__main__":
    unittest.main()
