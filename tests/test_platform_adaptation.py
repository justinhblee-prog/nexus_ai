import os
import tempfile
import unittest
from unittest.mock import Mock, patch

from platform_adaptation import (
    build_platform_metadata,
    render_platform_variant,
    render_platform_variants,
    validate_platform_variant,
)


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

    def test_platform_editorial_limits_and_copy_fields_are_platform_specific(self):
        long_title = "A very long factual title " * 20
        long_description = "Source-backed detail " * 400
        tags = [f"tag{i}" for i in range(40)]
        youtube = build_platform_metadata("youtube", title=long_title, description=long_description, hashtags=tags)
        instagram = build_platform_metadata("instagram", title=long_title, description=long_description, hashtags=tags)
        self.assertLessEqual(len(youtube["title"]), 100)
        self.assertLessEqual(len(youtube["description"]), 5000)
        self.assertEqual(len(youtube["hashtags"]), 15)
        self.assertEqual(youtube["text_field"], "description")
        self.assertLessEqual(len(instagram["description"]), 2200)
        self.assertEqual(len(instagram["hashtags"]), 30)
        self.assertEqual(instagram["text_field"], "caption")
        self.assertTrue(youtube["editorial"]["title_truncated"])
        self.assertTrue(instagram["editorial"]["body_truncated"])

    def test_requested_localization_is_never_claimed_without_a_translator(self):
        result = build_platform_metadata("linkedin", title="원문 제목", description="원문 설명", locale="en-US")
        self.assertEqual(result["title"], "원문 제목")
        self.assertEqual(result["description"], "원문 설명")
        self.assertEqual(result["requested_locale"], "en-US")
        self.assertEqual(result["localization_status"], "translation_unavailable_source_preserved")

    def test_injected_local_translator_is_applied_and_still_requires_review(self):
        translator = Mock(
            return_value={
                "title": "Translated title",
                "description": "Translated description",
            }
        )
        result = build_platform_metadata(
            "youtube",
            title="원문 제목",
            description="원문 설명",
            locale="en-US",
            translator=translator,
        )
        self.assertEqual(result["title"], "Translated title")
        self.assertEqual(result["copy_text"], "Translated description")
        self.assertEqual(result["localization_status"], "translated_requires_review")
        self.assertTrue(result["requires_human_review"])
        translator.assert_called_once()

    def test_translator_failure_preserves_original_language_and_marks_pending(self):
        translator = Mock(side_effect=RuntimeError("local model unavailable"))
        result = build_platform_metadata(
            "tiktok",
            title="원문 제목",
            description="원문 설명",
            locale="ja-JP",
            translator=translator,
        )
        self.assertEqual(result["title"], "원문 제목")
        self.assertEqual(result["localization_status"], "translation_failed_source_preserved")

    def test_linkedin_qa_accepts_its_own_1080x1350_profile(self):
        validator = Mock(
            return_value={
                "ok": False,
                "errors": ["vertical_1080x1920"],
                "checks": {"vertical_1080x1920": False, "h264_video": True, "aac_audio": True},
                "metadata": {"width": 1080, "height": 1350},
            }
        )
        result = validate_platform_variant("linkedin.mp4", "linkedin", validator)
        self.assertTrue(result["ok"])
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["checks"]["platform_dimensions"])
        self.assertNotIn("vertical_1080x1920", result["checks"])

    def test_platform_qa_rejects_dimensions_that_do_not_match_selected_profile(self):
        validator = Mock(
            return_value={
                "ok": True,
                "errors": [],
                "checks": {"h264_video": True},
                "metadata": {"width": 720, "height": 1280},
            }
        )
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

            with (
                patch("platform_adaptation.resolve_ffmpeg_binary", return_value="ffmpeg"),
                patch("platform_adaptation.select_video_encoder", return_value="libx264"),
                patch("platform_adaptation.subprocess.run", side_effect=fake_run),
            ):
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
            with patch("platform_adaptation.resolve_ffmpeg_binary", return_value=None):
                with self.assertRaisesRegex(RuntimeError, "ffmpeg_not_installed"):
                    render_platform_variant(source, os.path.join(folder, "out.mp4"), "youtube")

    def test_auto_nvenc_transcode_failure_retries_cpu_and_reports_actual_codec(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "master.mp4")
            output = os.path.join(folder, "youtube.mp4")
            with open(source, "wb") as handle:
                handle.write(b"master")
            calls = []

            def fake_run(command, **kwargs):
                calls.append(command)
                with open(output, "wb") as handle:
                    handle.write((b"partial" if len(calls) == 1 else b"complete") * 400)
                return type(
                    "Completed",
                    (),
                    {
                        "returncode": 1 if len(calls) == 1 else 0,
                        "stdout": "",
                        "stderr": "no CUDA" if len(calls) == 1 else "",
                    },
                )()

            with (
                patch.dict(os.environ, {"NEXUS_VIDEO_ENCODER": "auto"}),
                patch("platform_adaptation.resolve_ffmpeg_binary", return_value="ffmpeg"),
                patch("platform_adaptation.select_video_encoder", return_value="h264_nvenc"),
                patch("platform_adaptation.subprocess.run", side_effect=fake_run),
            ):
                result = render_platform_variant(source, output, "youtube")
            self.assertEqual(len(calls), 2)
            self.assertIn("h264_nvenc", calls[0])
            self.assertIn("libx264", calls[1])
            self.assertEqual(result["video_codec"], "libx264")

    def test_explicit_nvenc_transcode_failure_does_not_silently_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "master.mp4")
            output = os.path.join(folder, "youtube.mp4")
            with open(source, "wb") as handle:
                handle.write(b"master")
            failed = type("Completed", (), {"returncode": 1, "stdout": "", "stderr": "no CUDA"})()
            with (
                patch.dict(os.environ, {"NEXUS_VIDEO_ENCODER": "h264_nvenc"}),
                patch("platform_adaptation.resolve_ffmpeg_binary", return_value="ffmpeg"),
                patch("platform_adaptation.select_video_encoder", return_value="h264_nvenc"),
                patch("platform_adaptation.subprocess.run", return_value=failed) as run,
            ):
                with self.assertRaisesRegex(RuntimeError, "ffmpeg_variant_failed"):
                    render_platform_variant(source, output, "youtube")
            run.assert_called_once()


if __name__ == "__main__":
    unittest.main()
