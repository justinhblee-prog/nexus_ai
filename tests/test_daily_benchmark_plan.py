import json
import tempfile
import unittest
from pathlib import Path

from scripts.benchmark_nexus_daily_batch import (
    _completion_status,
    _create_artifact_directory,
    _mark_reserved_report_failed,
    _reserve_report_file,
    _write_reserved_report,
    build_benchmark_plan,
)


class DailyBenchmarkPlanTests(unittest.TestCase):
    def test_five_platform_plan_allocates_thirty_outputs_and_five_minimum_each(self):
        bundle = build_benchmark_plan()
        self.assertEqual(bundle["output_count"], 30)
        self.assertEqual(bundle["per_platform"], {
            "youtube": 6, "tiktok": 6, "instagram": 6, "facebook": 6, "linkedin": 6,
        })
        self.assertEqual(bundle["plan"]["original_content_count"] + bundle["plan"]["adapted_variant_count"], 30)
        self.assertTrue(bundle["plan"]["site_minimums_satisfied"])

    def test_more_platforms_expand_daily_target_to_preserve_minimum(self):
        platforms = ("youtube", "tiktok", "instagram", "facebook", "linkedin", "x")
        bundle = build_benchmark_plan(platforms, total_target=30, minimum_per_platform=5)
        self.assertEqual(bundle["output_count"], 30)
        self.assertEqual(set(bundle["per_platform"].values()), {5})

    def test_duplicate_platforms_are_rejected_by_planner(self):
        with self.assertRaises(ValueError):
            build_benchmark_plan(("youtube", "youtube"))


    def test_cli_defaults_to_dry_run_without_calling_renderer(self):
        from unittest.mock import patch
        from scripts.benchmark_nexus_daily_batch import main
        with patch("scripts.benchmark_nexus_daily_batch.run_benchmark") as execute:
            self.assertEqual(main([]), 0)
        execute.assert_not_called()

    def test_run_benchmark_rejects_missing_tts_consent_before_starting_work(self):
        from scripts.benchmark_nexus_daily_batch import run_benchmark
        with self.assertRaisesRegex(ValueError, "cloud_tts_acknowledgement_required"):
            run_benchmark(build_benchmark_plan())

    def test_execute_requires_explicit_external_tts_acknowledgement(self):
        from unittest.mock import patch
        from scripts.benchmark_nexus_daily_batch import main
        with patch("scripts.benchmark_nexus_daily_batch.run_benchmark") as execute:
            with self.assertRaises(SystemExit):
                main(["--execute"])
        execute.assert_not_called()

    def test_execute_passes_external_tts_acknowledgement(self):
        from unittest.mock import patch
        from scripts.benchmark_nexus_daily_batch import main
        result = {
            "planned_outputs": 30, "completed_outputs": 30, "failed_outputs": 0,
            "per_platform_completed": {}, "elapsed_seconds": 1,
            "outputs_per_hour_observed": 108000, "render_seconds_median": 1,
            "render_seconds_p95": 1, "publishing_performed": False,
        }
        with patch("scripts.benchmark_nexus_daily_batch.run_benchmark", return_value=result) as execute:
            self.assertEqual(main(["--execute", "--allow-cloud-tts"]), 0)
        self.assertTrue(execute.call_args.kwargs["cloud_tts_acknowledged"])

    def test_artifact_directory_must_be_new_and_never_reuses_existing_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            existing = Path(tmp) / "previous-run"
            existing.mkdir()
            sentinel = existing / "master-01-youtube.mp4"
            sentinel.write_bytes(b"previous evidence")
            with self.assertRaises(FileExistsError):
                _create_artifact_directory(existing)
            self.assertEqual(sentinel.read_bytes(), b"previous evidence")

            fresh = _create_artifact_directory(Path(tmp) / "new-run")
            self.assertTrue(fresh.is_dir())

    def test_report_path_is_exclusively_reserved_and_existing_report_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "nested" / "reports" / "benchmark.json"
            handle = _reserve_report_file(report)
            self.assertTrue(report.parent.is_dir())
            with self.assertRaises(FileExistsError):
                _reserve_report_file(report)
            _write_reserved_report(handle, {"completed_outputs": 30})
            self.assertEqual(json.loads(report.read_text(encoding="utf-8")), {"completed_outputs": 30})

    def test_failed_setup_finalizes_reserved_report_with_safe_error_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "benchmark.json"
            handle = _reserve_report_file(report)
            _mark_reserved_report_failed(handle, RuntimeError("ollama unavailable"))
            payload = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(payload["status"], "failed")
            self.assertEqual(payload["error"], "RuntimeError")
            self.assertEqual(payload["detail"], "ollama unavailable")
            self.assertFalse(payload["publishing_performed"])
            self.assertFalse(payload["queue_mutations_performed"])
            self.assertTrue(handle.closed)

    def test_benchmark_completion_status_distinguishes_success_partial_and_failure(self):
        self.assertEqual(_completion_status(30, 30), "success")
        self.assertEqual(_completion_status(12, 30), "partial")
        self.assertEqual(_completion_status(0, 30), "failed")


if __name__ == "__main__":
    unittest.main()
