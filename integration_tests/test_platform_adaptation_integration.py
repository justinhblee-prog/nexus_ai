import json
import os
import shutil
import subprocess
import tempfile
import unittest

from platform_adaptation import render_platform_variant, validate_platform_variant
from video_qa import validate_video


class PlatformAdaptationIntegrationTests(unittest.TestCase):
    def test_real_ffmpeg_derivative_has_linkedin_profile_and_h264_aac(self):
        ffmpeg = shutil.which("ffmpeg")
        ffprobe = shutil.which("ffprobe")
        if not ffmpeg or not ffprobe:
            self.skipTest("ffmpeg and ffprobe are required for the media integration test")
        with tempfile.TemporaryDirectory(prefix="nexus-platform-adaptation-") as folder:
            source = os.path.join(folder, "master.mp4")
            output = os.path.join(folder, "linkedin.mp4")
            subprocess.run(
                [
                    ffmpeg,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "testsrc=size=720x1280:rate=25",
                    "-f",
                    "lavfi",
                    "-i",
                    "sine=frequency=880:sample_rate=44100",
                    "-t",
                    "1",
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-shortest",
                    source,
                ],
                check=True,
                capture_output=True,
                timeout=60,
            )

            result = render_platform_variant(source, output, "linkedin", timeout=120)
            qa = validate_platform_variant(output, "linkedin", validate_video)
            self.assertTrue(qa["ok"], qa["errors"])
            probe = subprocess.run(
                [
                    ffprobe,
                    "-v",
                    "error",
                    "-show_streams",
                    "-of",
                    "json",
                    output,
                ],
                check=True,
                capture_output=True,
                text=True,
                timeout=30,
            )
            streams = json.loads(probe.stdout)["streams"]
            video = next(stream for stream in streams if stream["codec_type"] == "video")
            audio = next(stream for stream in streams if stream["codec_type"] == "audio")

            self.assertEqual((video["width"], video["height"]), (1080, 1350))
            self.assertEqual(video["codec_name"], "h264")
            self.assertEqual(audio["codec_name"], "aac")
            self.assertEqual(result["upload_status"], "not_uploaded")
            self.assertTrue(result["requires_human_review"])
            self.assertTrue(os.path.isfile(source))
            self.assertGreater(os.path.getsize(output), 1024)


if __name__ == "__main__":
    unittest.main()
