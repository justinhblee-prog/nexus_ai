import unittest

from subtitle_formats import (
    SubtitleFormatError,
    export_subtitles,
    import_subtitles,
)


class SubtitleFormatTests(unittest.TestCase):
    def test_srt_import_and_export_round_trip(self):
        source = "1\n00:00:01,250 --> 00:00:02,500\n첫 번째 자막\n\n2\n00:00:03,000 --> 00:00:04,000\nSecond caption\n"
        cues = import_subtitles(source, language="ko")
        self.assertEqual(cues[0]["start_ms"], 1250)
        self.assertEqual(cues[0]["end_ms"], 2500)
        self.assertEqual(cues[1]["text"], "Second caption")
        output = export_subtitles(cues, format="srt")
        self.assertIn("00:00:01,250 --> 00:00:02,500", output)
        self.assertEqual(len(import_subtitles(output)), 2)

    def test_vtt_import_and_export(self):
        source = "WEBVTT\n\n00:00:00.000 --> 00:00:01.750\nHello\n"
        cues = import_subtitles(source)
        self.assertEqual(cues[0]["end_ms"], 1750)
        output = export_subtitles(cues, format="vtt")
        self.assertTrue(output.startswith("WEBVTT\n"))
        self.assertIn("00:00:00.000 --> 00:00:01.750", output)
        self.assertEqual(import_subtitles(output)[0]["text"], "Hello")

    def test_vtt_accepts_short_timestamps_and_cue_settings(self):
        source = "WEBVTT - sample\\n\\nintro\\n01:02.345 --> 01:04.500 align:start position:10%\\nHello\\n"
        cues = import_subtitles(source)
        self.assertEqual(cues[0]["start_ms"], 62_345)
        self.assertEqual(cues[0]["end_ms"], 64_500)
        self.assertEqual(cues[0]["text"], "Hello")

    def test_srt_rejects_vtt_short_timestamps(self):
        with self.assertRaisesRegex(SubtitleFormatError, "invalid_subtitle_timestamp"):
            import_subtitles("1\\n01:02.345 --> 01:04.500\\nHello", format="srt")

    def test_rejects_invalid_time_range(self):
        with self.assertRaisesRegex(SubtitleFormatError, "subtitle_end_must_follow_start"):
            import_subtitles("1\n00:00:02,000 --> 00:00:01,000\nBad")

    def test_rejects_empty_cue_text(self):
        with self.assertRaisesRegex(SubtitleFormatError, "subtitle_cue_text_required"):
            import_subtitles("1\n00:00:00,000 --> 00:00:01,000")

    def test_export_sorts_by_start_time(self):
        cues = [
            {"id": "b", "start_ms": 2000, "end_ms": 3000, "text": "B"},
            {"id": "a", "start_ms": 0, "end_ms": 1000, "text": "A"},
        ]
        output = export_subtitles(cues)
        self.assertLess(output.index("A"), output.index("B"))


if __name__ == "__main__":
    unittest.main()
