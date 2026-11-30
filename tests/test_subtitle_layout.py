import unittest

from subtitle_layout import subtitle_box_geometry, wrap_subtitle_lines


class FakeDraw:
    def textbbox(self, xy, text, font=None):
        return (0, 0, len(text) * 10, 20)


class SubtitleLayoutTests(unittest.TestCase):
    def test_wraps_by_pixel_width_not_character_count(self):
        lines, truncated = wrap_subtitle_lines("가나다라마바사 아자차카타파하", None, FakeDraw(), max_width=60, max_lines=4)
        self.assertEqual(lines, ["가나다라", "마바사", "아자차", "카타…"])
        self.assertTrue(truncated)

    def test_long_unbroken_korean_token_is_split(self):
        lines, truncated = wrap_subtitle_lines("가나다라마바사아자차카타파하", None, FakeDraw(), max_width=50, max_lines=4)
        self.assertEqual(lines, ["가나다", "라마바사", "아자차", "카타…"])
        self.assertTrue(truncated)

    def test_subtitle_box_stays_inside_safe_area(self):
        box = subtitle_box_geometry(4)
        self.assertGreaterEqual(box["top"], box["safe_top"])
        self.assertLessEqual(box["bottom"], box["safe_bottom"])

    def test_rejects_subtitle_that_cannot_fit_safe_area(self):
        with self.assertRaisesRegex(ValueError, "subtitle_exceeds_vertical_safe_area"):
            subtitle_box_geometry(20)


if __name__ == "__main__":
    unittest.main()
