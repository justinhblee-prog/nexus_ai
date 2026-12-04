import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from visual_review import _analyze_frame_continuity, generate_contact_sheet


class VisualReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_rejects_invalid_sample_configuration_before_ffmpeg(self):
        video = self.root / "small.mp4"
        video.write_bytes(b"x" * 2048)
        with self.assertRaisesRegex(ValueError, "sample_count_must_be_1_to_25"):
            generate_contact_sheet(video, self.root / "sheet.png", sample_count=0)

    def test_creates_contact_sheet_and_source_manifest_with_real_ffmpeg(self):
        try:
            import imageio_ffmpeg
            from PIL import Image

            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        except (ImportError, OSError, RuntimeError):
            self.skipTest("imageio-ffmpeg or Pillow is unavailable")
        if not os.path.isfile(ffmpeg):
            self.skipTest("imageio-ffmpeg binary is unavailable")
        video = self.root / "fixture.mp4"
        command = [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=360x640:rate=12:duration=8",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=stereo",
            "-t",
            "8",
            "-c:v",
            "mpeg4",
            "-q:v",
            "5",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(video),
        ]
        subprocess.run(command, check=True, capture_output=True, timeout=30)
        output = self.root / "review" / "fixture.png"
        with patch("visual_review._probe_duration", return_value=8.0):
            result = generate_contact_sheet(
                video,
                output,
                sample_count=9,
                columns=3,
                ffmpeg_bin=ffmpeg,
                ffprobe_bin="ffprobe",
                timeout=30,
            )
        self.assertTrue(result["ok"])
        self.assertTrue(output.is_file())
        self.assertTrue(output.with_suffix(".json").is_file())
        with Image.open(output) as sheet:
            self.assertEqual(sheet.size, (1112, 1952))
        manifest = json.loads(output.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["sample_count"], 9)
        self.assertEqual(len(manifest["sample_timestamps_seconds"]), 9)
        self.assertEqual(manifest["source_sha256"], result["source_sha256"])
        self.assertEqual(manifest["columns"], 3)
        self.assertIn("Human visual review aid only", manifest["review_scope"])
        self.assertEqual(manifest["visual_continuity_diagnostics"]["sample_count"], 9)
        self.assertEqual(len(manifest["visual_continuity_diagnostics"]["transitions"]), 8)
        self.assertIn("64-bit_difference_hash", manifest["visual_continuity_diagnostics"]["method"])

    def test_continuity_diagnostics_flag_near_identical_adjacent_samples(self):
        from PIL import Image

        first = self.root / "first.png"
        second = self.root / "second.png"
        Image.new("RGB", (64, 64), (30, 80, 140)).save(first)
        Image.new("RGB", (64, 64), (30, 80, 140)).save(second)
        result = _analyze_frame_continuity([first, second])
        self.assertEqual(result["sample_count"], 2)
        self.assertEqual(result["transitions"][0]["dhash_distance"], 0)
        self.assertIn(
            "adjacent_samples_visually_near_identical_review_freeze",
            result["warnings"],
        )

    def test_continuity_diagnostics_flag_large_luminance_transition(self):
        from PIL import Image

        dark = self.root / "dark.png"
        bright = self.root / "bright.png"
        Image.new("RGB", (64, 64), (0, 0, 0)).save(dark)
        Image.new("RGB", (64, 64), (255, 255, 255)).save(bright)
        result = _analyze_frame_continuity([dark, bright])
        self.assertEqual(result["transitions"][0]["mean_luminance_delta"], 255.0)
        self.assertIn(
            "large_adjacent_visual_change_review_transition",
            result["warnings"],
        )

    def test_missing_input_fails_without_generating_files(self):
        output = self.root / "missing.png"
        with self.assertRaisesRegex(ValueError, "video_file_missing_or_too_small"):
            generate_contact_sheet(self.root / "missing.mp4", output)
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
