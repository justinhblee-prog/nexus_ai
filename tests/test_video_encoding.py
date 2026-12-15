import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from video_encoding import select_video_encoder, write_video_with_fallback


def runner_for(output, returncode=0):
    return lambda *args, **kwargs: SimpleNamespace(stdout=output, returncode=returncode)


class VideoEncodingTests(unittest.TestCase):
    def test_auto_selects_nvenc_when_ffmpeg_exposes_and_can_run_encoder(self):
        output = " V..... h264_nvenc NVIDIA NVENC H.264 encoder\\n V..... libx264 libx264 H.264 encoder"
        self.assertEqual(
            select_video_encoder("auto", ffmpeg_binary="ffmpeg", runner=runner_for(output)),
            "h264_nvenc",
        )

    def test_auto_falls_back_to_cpu_when_nvenc_is_not_exposed(self):
        self.assertEqual(
            select_video_encoder("auto", ffmpeg_binary="ffmpeg", runner=runner_for(" V..... libx264 encoder")),
            "libx264",
        )

    def test_auto_falls_back_when_nvenc_is_compiled_but_runtime_unavailable(self):
        calls = []
        def runner(command, **kwargs):
            calls.append(command)
            if "-encoders" in command:
                return SimpleNamespace(stdout=" V..... h264_nvenc NVIDIA NVENC encoder", returncode=0)
            return SimpleNamespace(stdout="", stderr="No capable devices found", returncode=1)

        self.assertEqual(
            select_video_encoder("auto", ffmpeg_binary="ffmpeg", runner=runner),
            "libx264",
        )
        self.assertEqual(len(calls), 2)
        self.assertIn("h264_nvenc", calls[1])

    def test_explicit_nvenc_fails_closed_when_encoder_is_missing(self):
        with self.assertRaisesRegex(RuntimeError, "does not expose h264_nvenc"):
            select_video_encoder("h264_nvenc", ffmpeg_binary="ffmpeg", runner=runner_for(""))

    def test_invalid_encoder_setting_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "NEXUS_VIDEO_ENCODER"):
            select_video_encoder("magic")

    def test_auto_retries_cpu_if_nvenc_runtime_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            output = str(Path(folder) / "render.mp4")
            video = Mock()
            video.write_videofile.side_effect = [RuntimeError("NVENC device unavailable"), None]
            with patch("video_encoding.select_video_encoder", return_value="h264_nvenc"):
                self.assertEqual(write_video_with_fallback(video, output, mode="auto"), "libx264")
            codecs = [call.kwargs["codec"] for call in video.write_videofile.call_args_list]
            self.assertEqual(codecs, ["h264_nvenc", "libx264"])

    def test_explicit_nvenc_does_not_silently_fallback(self):
        video = Mock()
        video.write_videofile.side_effect = RuntimeError("NVENC device unavailable")
        with patch("video_encoding.select_video_encoder", return_value="h264_nvenc"):
            with self.assertRaisesRegex(RuntimeError, "NVENC device unavailable"):
                write_video_with_fallback(video, "unused.mp4", mode="h264_nvenc")
        self.assertEqual(video.write_videofile.call_count, 1)

    def test_missing_ffmpeg_binary_falls_back_to_cpu(self):
        def missing(*args, **kwargs):
            raise FileNotFoundError("ffmpeg missing")
        self.assertEqual(
            select_video_encoder("auto", ffmpeg_binary="missing-ffmpeg", runner=missing),
            "libx264",
        )

    def test_uses_moviepy_bundled_ffmpeg_when_system_ffmpeg_is_not_on_path(self):
        fake_ffmpeg = Mock(return_value="bundled-ffmpeg")
        fake_module = SimpleNamespace(get_ffmpeg_exe=fake_ffmpeg)
        with (
            patch("video_encoding.shutil.which", return_value=None),
            patch.dict(sys.modules, {"imageio_ffmpeg": fake_module}),
        ):
            result = select_video_encoder(
                "auto", runner=runner_for(" V..... h264_nvenc NVIDIA NVENC encoder")
            )
        self.assertEqual(result, "h264_nvenc")
        fake_ffmpeg.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
