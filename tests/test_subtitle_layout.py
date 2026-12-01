import unittest

from subtitle_layout import contrast_ratio, subtitle_box_geometry, wrap_subtitle_lines


class FakeDraw:
    def textbbox(self, xy, text, font=None):
        return (0, 0, len(text) * 10, 20)


class SubtitleLayoutTests(unittest.TestCase):
    def test_wraps_by_pixel_width_and_reports_truncation(self):
        lines, truncated = wrap_subtitle_lines("가나다라마바사 아자차카타파하", None, FakeDraw(), max_width=60, max_lines=3)
        self.assertEqual(len(lines), 3)
        self.assertTrue(all(len(line.rstrip("…")) * 10 <= 60 for line in lines))
        self.assertTrue(truncated)
        self.assertTrue(lines[-1].endswith("…"))

    def test_long_unbroken_korean_token_is_split_without_overflow(self):
        lines, truncated = wrap_subtitle_lines("가나다라마바사아자차카타파하", None, FakeDraw(), max_width=50, max_lines=2)
        self.assertEqual(len(lines), 2)
        self.assertTrue(all(len(line.rstrip("…")) * 10 <= 50 for line in lines))
        self.assertTrue(truncated)

    def test_long_title_is_pixel_bounded_and_truncated(self):
        lines, truncated = wrap_subtitle_lines("이것은 화면 제목이 매우 길어서 한 줄에 들어가지 않는 경우입니다", None, FakeDraw(), max_width=100, max_lines=1)
        self.assertEqual(len(lines), 1)
        self.assertTrue(truncated)
        self.assertTrue(lines[0].endswith("…"))
        self.assertLessEqual(len(lines[0]) * 10, 100)

    def test_current_subtitle_palette_meets_wcag_aa_contrast_against_black_stroke(self):
        for color in ((250, 204, 21), (56, 189, 248), (255, 255, 255)):
            with self.subTest(color=color):
                self.assertGreaterEqual(contrast_ratio(color, (0, 0, 0)), 4.5)

    def test_contrast_ratio_rejects_invalid_rgb_values(self):
        with self.assertRaisesRegex(ValueError, "rgb_color_must_contain_three_8bit_integers"):
            contrast_ratio((256, 0, 0), (0, 0, 0))

    def test_subtitle_box_stays_inside_safe_area(self):
        box = subtitle_box_geometry(6)
        self.assertGreaterEqual(box["top"], box["safe_top"])
        self.assertLessEqual(box["bottom"], box["safe_bottom"])

    def test_rejects_subtitle_that_cannot_fit_safe_area(self):
        with self.assertRaisesRegex(ValueError, "subtitle_exceeds_vertical_safe_area"):
            subtitle_box_geometry(20)


if __name__ == "__main__":
    unittest.main()
