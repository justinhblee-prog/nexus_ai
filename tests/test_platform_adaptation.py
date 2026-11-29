import os
import tempfile
import unittest
from unittest.mock import Mock, patch

from platform_adaptation import build_platform_metadata, render_platform_variant, render_platform_variants, validate_platform_variant


class PlatformAdaptationTests(unittest.TestCase):
    def test_metadata_is_platform_scoped_and_does_not_invent_claims(self):
        result = build_platform_metadata(
            "tiktok",
            title="  A factual title  ",
            description="Source-backed summary",
            hashtags=["#news", "news", "#AI"],
        )
        self.assertEqual(result["title"], "A factual title")
        self.assertEqual(result["description"], "Source-backed summary")
        self.assertEqual(result["hashtags"], ["news", "AI"])
        self.assertTrue(result["requires_human_review"])

    def test_metadata_rejects_unknown_platform_and_empty_title(self):
        with self.assertRaises(ValueError):
            build_platform_metadata("unknown", title="A title")
        with self.assertRaises(ValueError):
            build_platform_metadata("youtube", title="  ")

    def test_linkedin_qa_accepts_its_own_1080x1350_profile(self):
        validator = Mock(return_value={
            "ok": False,
            "errors": ["vertical_1080x1920"],
            "checks": {"vertical_1080x1920": False, "h264_video": True, "aac_audio": True},
            "metadata": {"width": 1080, "height": 1350},
        })
        result = validate_platform_variant("linkedin.mp4", "linkedin", validator)
        self.assertTrue(result["ok"])
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["checks"]["platform_dimensions"])
        self.assertNotIn("vertical_1080x1920", result["checks"])

    def test_platform_qa_rejects_dimensions_that_do_not_match_selected_profile(self):
        validator = Mock(return_value={
            "ok": True, "errors": [],
            "checks": {"h264_video": True},
            "metadata": {"width": 720, "height": 1280},
        })
        result = validate_platform_variant("wrong.mp4", "linkedin", validator)
        self.assertFalse(result["ok"])
        self.assertIn("platform_dimensions", result["errors"])

    def test_render_uses_vertical_profile_and_does_not_overwrite_master(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "master.mp4")
            output = os.path.join(folder, "linkedin.mp4")
            with open(source, "wb") as handle:
                handle.write(b"master")
            def fake_run(command, **kwargs):
                with open(output, "wb") as handle:
                    handle.write(b"x" * 2048)
                self.assertIn("scale=1080:1350:force_original_aspect_ratio=increase,crop=1080:1350,setsar=1", command)
                self.assertEqual(command[command.index("-i") + 1], source)
                return type("Completed", (), {"returncode": 0, "stdout": "", "stderr": ""})()
            with patch("platform_adaptation.shutil.which", return_value="ffmpeg"), \
                 patch("platform_adaptation.subprocess.run", side_effect=fake_run):
                result = render_platform_variant(source, output, "linkedin")
            self.assertEqual(result["width"], 1080)
            self.assertEqual(result["height"], 1350)
            self.assertEqual(result["upload_status"], "not_uploaded")
            self.assertTrue(os.path.exists(source))
            self.assertTrue(os.path.exists(output))

    def test_render_refuses_overwrite_and_same_path(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "master.mp4")
            with open(source, "wb") as handle:
                handle.write(b"master")
            with self.assertRaises(ValueError):
                render_platform_variant(source, source, "youtube")
            existing = source + ".mp4"
            with open(existing, "wb") as handle:
                handle.write(b"existing")
            with self.assertRaises(FileExistsError):
                render_platform_variant(source, existing, "youtube")

    def test_batch_isolates_platform_failures(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "master.mp4")
            with open(source, "wb") as handle:
                handle.write(b"master")
            def render(_source, _target, platform_id, **_kwargs):
                if platform_id == "tiktok":
                    raise RuntimeError("temporary render failure")
                return {"platform_id": platform_id, "upload_status": "not_uploaded"}
            with patch("platform_adaptation.render_platform_variant", side_effect=render):
                result = render_platform_variants(source, folder, ["youtube", "tiktok"])
            self.assertEqual(result["ready_count"], 1)
            self.assertEqual(result["failed_count"], 1)
            self.assertEqual(result["variants"]["youtube"]["status"], "ready")
            self.assertEqual(result["variants"]["tiktok"]["status"], "failed")
            self.assertEqual(result["upload_status"], "not_uploaded")

    def test_render_fails_closed_when_ffmpeg_is_unavailable(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "master.mp4")
            with open(source, "wb") as handle:
                handle.write(b"master")
            with patch("platform_adaptation.shutil.which", return_value=None):
                with self.assertRaisesRegex(RuntimeError, "ffmpeg_not_installed"):
                    render_platform_variant(source, os.path.join(folder, "out.mp4"), "youtube")


if __name__ == "__main__":
    unittest.main()
