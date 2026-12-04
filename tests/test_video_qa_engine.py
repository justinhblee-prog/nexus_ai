import json
import os
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from video_qa import analyze_media_signals, validate_video


class VideoQATests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.temp.name, "sample.mp4")
        with open(self.path, "wb") as handle:
            handle.write(b"x" * 2048)

    def tearDown(self):
        self.temp.cleanup()

    def test_accepts_valid_vertical_h264_aac_short(self):
        payload = {
            "format": {"duration": "28.5"},
            "streams": [
                {"codec_type": "video", "codec_name": "h264", "width": 1080, "height": 1920, "pix_fmt": "yuv420p"},
                {"codec_type": "audio", "codec_name": "aac", "sample_rate": "44100", "channels": 2},
            ],
        }
        with patch(
            "video_qa.subprocess.run", return_value=SimpleNamespace(returncode=0, stdout=json.dumps(payload))
        ) as probe:
            result = validate_video(self.path, ffprobe_bin="ffprobe")
        self.assertTrue(result["ok"])
        self.assertEqual(result["path"], self.path)
        self.assertEqual(result["metadata"]["duration_seconds"], 28.5)
        self.assertEqual(result["metadata"]["sha256"], __import__("hashlib").sha256(b"x" * 2048).hexdigest())
        inspected_path = probe.call_args_list[0].args[0][-1]
        self.assertNotEqual(inspected_path, self.path)
        self.assertFalse(os.path.exists(inspected_path))
        self.assertEqual(result["metadata"]["verified_size_bytes"], 2048)
        self.assertEqual(result["metadata"]["pixel_format"], "yuv420p")
        self.assertEqual(result["metadata"]["audio_sample_rate"], 44100)
        self.assertTrue(result["checks"]["mobile_compatible_pixel_format"])

    def test_rejects_wrong_dimensions_missing_audio_and_long_duration(self):
        payload = {
            "format": {"duration": "240"},
            "streams": [
                {"codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080},
            ],
        }
        with patch("video_qa.subprocess.run", return_value=SimpleNamespace(returncode=0, stdout=json.dumps(payload))):
            result = validate_video(self.path, ffprobe_bin="ffprobe")
        self.assertFalse(result["ok"])
        self.assertIn("vertical_1080x1920", result["errors"])
        self.assertIn("audio_stream_present", result["errors"])
        self.assertIn("duration_in_shorts_range", result["errors"])
        self.assertIn("media_signal_analysis_skipped_structural_qa_failed", result["warnings"])

    def test_rejects_incompatible_pixel_format_and_low_audio_sample_rate(self):
        payload = {
            "format": {"duration": "28.5"},
            "streams": [
                {"codec_type": "video", "codec_name": "h264", "width": 1080, "height": 1920, "pix_fmt": "yuv444p"},
                {"codec_type": "audio", "codec_name": "aac", "sample_rate": "22050", "channels": 2},
            ],
        }
        with patch(
            "video_qa.subprocess.run", return_value=SimpleNamespace(returncode=0, stdout=json.dumps(payload))
        ) as probe:
            result = validate_video(self.path, ffprobe_bin="ffprobe")
        self.assertFalse(result["ok"])
        self.assertEqual(probe.call_count, 1)
        self.assertIn("mobile_compatible_pixel_format", result["errors"])
        self.assertIn("audio_sample_rate_compatible", result["errors"])

    def test_ffmpeg_integration_detects_black_static_and_silent_media(self):
        try:
            import imageio_ffmpeg

            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        except (ImportError, OSError, RuntimeError):
            self.skipTest("imageio-ffmpeg binary is unavailable")
        if not os.path.isfile(ffmpeg):
            self.skipTest("imageio-ffmpeg binary is unavailable")
        output = os.path.join(self.temp.name, "signal-fixture.mp4")
        command = [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=320x568:r=10:d=8",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=stereo",
            "-t",
            "8",
            "-shortest",
            "-c:v",
            "mpeg4",
            "-q:v",
            "5",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            output,
        ]
        subprocess.run(command, check=True, capture_output=True, timeout=30)
        result = analyze_media_signals(output, 8, ffmpeg_bin=ffmpeg, timeout=30)
        self.assertTrue(result["available"])
        self.assertIn("prolonged_black_frames_detected", result["warnings"])
        self.assertIn("prolonged_audio_silence_detected", result["warnings"])
        self.assertIn("long_single_audio_silence_review_pacing", result["warnings"])
        self.assertTrue({"audio_signal_is_silent", "audio_mean_volume_too_low"} & set(result["warnings"]))

    def test_signal_analysis_reports_black_freeze_silence_and_silent_audio(self):
        log = """black_duration:8.2
        freeze_duration:8.0
        silence_duration: 12.5
        mean_volume: -inf dB
        max_volume: -inf dB
        """
        with patch("video_qa.subprocess.run", return_value=SimpleNamespace(returncode=0, stderr=log)):
            result = analyze_media_signals(self.path, 20, ffmpeg_bin="ffmpeg")
        self.assertTrue(result["available"])
        self.assertEqual(result["metrics"]["longest_black_seconds"], 8.2)
        self.assertEqual(result["metrics"]["longest_silence_seconds"], 12.5)
        self.assertIn("prolonged_black_frames_detected", result["warnings"])
        self.assertIn("prolonged_frozen_frames_detected", result["warnings"])
        self.assertIn("prolonged_audio_silence_detected", result["warnings"])
        self.assertIn("audio_signal_is_silent", result["warnings"])

    def test_signal_analysis_warns_on_very_low_mean_level_and_clipping_risk(self):
        log = "mean_volume: -42.0 dB\\nmax_volume: -0.2 dB"
        with patch("video_qa.subprocess.run", return_value=SimpleNamespace(returncode=0, stderr=log)):
            result = analyze_media_signals(self.path, 20, ffmpeg_bin="ffmpeg")
        self.assertIn("audio_mean_volume_too_low", result["warnings"])
        self.assertIn("audio_peak_clipping_risk", result["warnings"])

    def test_signal_analysis_reports_luminance_and_flags_extreme_exposure(self):
        log = """lavfi.signalstats.YAVG=8.0
lavfi.signalstats.YAVG=10.0
lavfi.scd.score=12.5
lavfi.scd.score=4.0
lavfi.scd.score=18.0
mean_volume: -20.0 dB
max_volume: -3.0 dB
"""
        with patch("video_qa.subprocess.run", return_value=SimpleNamespace(returncode=0, stderr=log)) as probe:
            result = analyze_media_signals(self.path, 20, ffmpeg_bin="ffmpeg")
        self.assertIn(
            "fps=1,scdet=threshold=10,signalstats,metadata=print",
            probe.call_args.args[0][probe.call_args.args[0].index("-vf") + 1],
        )
        self.assertEqual(result["metrics"]["sampled_frame_count"], 2)
        self.assertEqual(result["metrics"]["mean_frame_luminance"], 9.0)
        self.assertEqual(result["metrics"]["frame_luminance_p10"], 8.0)
        self.assertEqual(result["metrics"]["frame_luminance_p50"], 8.0)
        self.assertEqual(result["metrics"]["frame_luminance_p90"], 10.0)
        self.assertEqual(result["metrics"]["dark_frame_sample_ratio"], 1.0)
        self.assertEqual(result["metrics"]["bright_frame_sample_ratio"], 0.0)
        self.assertIn("frequent_dark_frames_review_exposure", result["warnings"])
        self.assertEqual(result["metrics"]["scene_change_sample_count"], 3)
        self.assertEqual(result["metrics"]["scene_change_count"], 2)
        self.assertIn("overall_picture_very_dark_review_exposure", result["warnings"])

    def test_signal_analysis_flags_extreme_brightness(self):
        log = "lavfi.signalstats.YAVG=245.0\\nmean_volume: -20.0 dB\\nmax_volume: -3.0 dB"
        with patch("video_qa.subprocess.run", return_value=SimpleNamespace(returncode=0, stderr=log)):
            result = analyze_media_signals(self.path, 20, ffmpeg_bin="ffmpeg")
        self.assertIn("overall_picture_very_bright_review_exposure", result["warnings"])
        self.assertEqual(result["metrics"]["bright_frame_sample_ratio"], 1.0)
        self.assertIn("frequent_bright_frames_review_exposure", result["warnings"])

    def test_signal_analysis_is_advisory_when_ffmpeg_is_missing(self):
        with patch("video_qa.subprocess.run", side_effect=FileNotFoundError):
            result = analyze_media_signals(self.path, 20, ffmpeg_bin="missing-ffmpeg")
        self.assertFalse(result["available"])
        self.assertIn("media_signal_analysis_failed", result["warnings"])

    def test_rejects_file_replaced_while_qa_is_running(self):
        payload = {
            "format": {"duration": "28.5"},
            "streams": [
                {"codec_type": "video", "codec_name": "h264", "width": 1080, "height": 1920, "pix_fmt": "yuv420p"},
                {"codec_type": "audio", "codec_name": "aac", "sample_rate": "44100", "channels": 2},
            ],
        }
        original_stat = os.stat(self.path)
        changed_stat = SimpleNamespace(
            st_size=original_stat.st_size + 1,
            st_mtime_ns=original_stat.st_mtime_ns + 1,
            st_ino=original_stat.st_ino,
        )
        real_stat = os.stat
        source_stat_calls = {"count": 0}

        def stat_with_source_mutation(path):
            if path == self.path:
                source_stat_calls["count"] += 1
                return original_stat if source_stat_calls["count"] < 3 else changed_stat
            return real_stat(path)

        with patch("video_qa.subprocess.run", return_value=SimpleNamespace(returncode=0, stdout=json.dumps(payload))):
            with patch("video_qa.os.stat", side_effect=stat_with_source_mutation):
                result = validate_video(self.path, ffprobe_bin="ffprobe")
        self.assertFalse(result["ok"])
        self.assertIn("video_file_changed_during_qa", result["errors"])
        self.assertNotIn("sha256", result["metadata"])

    def test_missing_file_fails_without_running_ffprobe(self):
        with patch("video_qa.subprocess.run") as probe:
            result = validate_video(self.path + ".missing")
        self.assertFalse(result["ok"])
        self.assertIn("video_file_missing", result["errors"])
        probe.assert_not_called()

    def test_ffprobe_unavailable_fails_closed(self):
        with patch("video_qa.subprocess.run", side_effect=FileNotFoundError):
            result = validate_video(self.path, ffprobe_bin="ffprobe")
        self.assertFalse(result["ok"])
        self.assertIn("ffprobe_not_installed", result["errors"])


if __name__ == "__main__":
    unittest.main()
