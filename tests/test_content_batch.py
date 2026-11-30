import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run-content-batch.py"
SPEC = importlib.util.spec_from_file_location("nexus_content_batch", SCRIPT)
batch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(batch)


class ContentBatchTests(unittest.TestCase):
    def test_default_command_is_dry_run(self):
        with patch.object(sys, "argv", ["run-content-batch.py"]):
            with patch.object(batch, "run_batch") as run:
                self.assertEqual(batch.main(), 0)
                run.assert_not_called()

    def test_executes_thirteen_originals_and_seventeen_platform_variants(self):
        fake_renderer = types.ModuleType("video_maker")
        calls = {"generated": 0, "rendered": 0}

        def generate(channel_name, persona, topic, strict=False):
            calls["generated"] += 1
            number = calls["generated"]
            return (
                f"Unique title {number}",
                [f"Unique sentence {number} part {part}." for part in range(1, 5)],
                "",
            )

        def render(*args, **kwargs):
            calls["rendered"] += 1
            if calls["rendered"] == 1:
                raise RuntimeError("simulated_transient_tts_failure")
            path = Path(tempfile.gettempdir()) / f"nexus-batch-test-{calls['rendered']}.mp4"
            return str(path), kwargs.get("title_override", "test"), kwargs.get("script_override", "")

        fake_renderer.render_pro_short = render
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(sys.modules, {"video_maker": fake_renderer}):
                with patch.object(batch, "generate_local_script", side_effect=generate):
                    with patch.object(batch, "validate_video", return_value={"ok": True, "errors": [], "checks": {"vertical_1080x1920": True, "h264_video": True}}):
                        result = batch.run_batch(output_dir=tmp)

            report = __import__("json").loads((Path(tmp) / "content-batch-report.json").read_text(encoding="utf-8"))

        self.assertEqual(result, 0)
        self.assertEqual(calls["generated"], 30)
        self.assertEqual(calls["rendered"], 31)
        self.assertEqual(report["target"]["originals"], 13)
        self.assertEqual(report["target"]["platform_variants"], 17)
        self.assertEqual(report["successful_outputs"], 30)
        self.assertEqual(report["failed_outputs"], 0)
        self.assertEqual(report["records"][0]["render_attempts"], 2)
        self.assertEqual(report["records"][0]["retry_errors"][0]["stage"], "render_and_tts")
        self.assertEqual(sum(report["platform_variant_counts"].values()), 17)
        self.assertEqual(report["quality_summary"]["by_kind"]["original"]["successful"], 13)
        self.assertEqual(report["quality_summary"]["by_kind"]["platform_variant"]["successful"], 17)
        self.assertEqual(sum(item["successful"] for item in report["quality_summary"]["by_platform"].values()), 17)
        self.assertEqual(report["quality_summary"]["successful_records_with_video_path"], 30)
        self.assertEqual(report["quality_summary"]["duplicate_video_paths"], 0)
        self.assertIn("render_and_tts", report["quality_summary"]["stage_timings"])
        self.assertEqual(report["quality_summary"]["qa_check_counts"]["vertical_1080x1920"]["passed"], 30)
        self.assertEqual(report["quality_summary"]["qa_check_counts"]["h264_video"]["passed"], 30)
        self.assertEqual(report["quality_summary"]["qa_error_counts"], {})
        self.assertFalse(report["safety"]["uploads_performed"])
        self.assertFalse(report["safety"]["public_posts_performed"])


if __name__ == "__main__":
    unittest.main()
