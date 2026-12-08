import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "analyze-render-capacity.py"
SPEC = importlib.util.spec_from_file_location("nexus_render_capacity", SCRIPT)
capacity = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(capacity)


class RenderCapacityAnalysisTests(unittest.TestCase):
    def test_groups_job_events_and_reports_stage_percentiles(self):
        events = []
        for index in range(20):
            job_id = f"job-{index}"
            events.extend([
                {"job_id": job_id, "event_type": "render.phase", "details": {"phase": "quality_check", "previous_phase_elapsed_ms": 100 + index}},
                {"job_id": job_id, "event_type": "render.phase", "details": {"phase": "persisting_media", "previous_phase_elapsed_ms": 20 + index}},
                {"job_id": job_id, "event_type": "render.completed", "details": {"persisting_media_elapsed_ms": 30 + index, "total_elapsed_ms": 150 + index}},
            ])
        report = capacity.analyze_events({"items": events}, concurrency=2)
        self.assertEqual(report["completed_jobs"], 20)
        self.assertTrue(report["sufficient_samples_for_capacity_estimate"])
        self.assertEqual(report["stages"]["generation"]["sample_count"], 20)
        self.assertEqual(report["stages"]["generation"]["p50_ms"], 109)
        self.assertEqual(report["stages"]["quality_check"]["sample_count"], 20)
        self.assertEqual(report["stages"]["media_persistence"]["sample_count"], 20)
        self.assertGreater(report["theoretical_daily_ceiling_jobs"], 0)
        self.assertIsNone(report["theoretical_daily_ceiling_outputs"])
        self.assertFalse(report["output_count_available"])
        self.assertIn("multiple platform variants", report["output_count_note"])
        self.assertIn("Theoretical job upper bound only", report["capacity_estimate_note"])

    def test_insufficient_samples_never_produce_capacity_claim(self):
        events = [{"job_id": "one", "event_type": "render.completed", "details": {"total_elapsed_ms": 1000}}]
        report = capacity.analyze_events(events, concurrency=8, min_samples=20)
        self.assertFalse(report["sufficient_samples_for_capacity_estimate"])
        self.assertIsNone(report["theoretical_daily_ceiling_jobs"])
        self.assertIsNone(report["theoretical_daily_ceiling_outputs"])

    def test_failed_jobs_are_not_counted_as_completed_samples(self):
        events = [
            {"job_id": "failed", "event_type": "render.failed", "details": {"total_elapsed_ms": 500}},
            {"job_id": "ok", "event_type": "render.completed", "details": {"total_elapsed_ms": 700}},
        ]
        report = capacity.analyze_events(events, min_samples=1)
        self.assertEqual(report["completed_jobs"], 1)
        self.assertEqual(report["failed_attempt_events"], 1)
        self.assertEqual(report["total_duration_sample_count"], 1)

    def test_invalid_numeric_durations_are_excluded_from_all_statistics(self):
        events = [
            {"job_id": "job-bool", "event_type": "render.completed", "details": {"total_elapsed_ms": True, "persisting_media_elapsed_ms": False}},
            {"job_id": "job-nan", "event_type": "render.completed", "details": {"total_elapsed_ms": float("nan")}},
            {"job_id": "job-inf", "event_type": "render.completed", "details": {"total_elapsed_ms": float("inf")}},
            {"job_id": "job-negative", "event_type": "render.phase", "details": {"phase": "quality_check", "previous_phase_elapsed_ms": -1}},
            {"job_id": "job-too-large", "event_type": "render.phase", "details": {"phase": "persisting_media", "previous_phase_elapsed_ms": 2_592_000_001}},
            {"job_id": "job-valid", "event_type": "render.completed", "details": {"total_elapsed_ms": 700, "persisting_media_elapsed_ms": 200}},
        ]
        report = capacity.analyze_events(events, min_samples=1)
        self.assertEqual(report["total_duration_sample_count"], 1)
        self.assertEqual(report["total_duration_p50_ms"], 700)
        self.assertEqual(report["stages"]["media_persistence"]["sample_count"], 1)
        self.assertEqual(report["stages"]["generation"]["sample_count"], 0)
        self.assertEqual(report["stages"]["quality_check"]["sample_count"], 0)

    def test_rejects_out_of_range_configuration_and_bad_payload(self):
        with self.assertRaises(ValueError):
            capacity.analyze_events([], concurrency=9)
        with self.assertRaises(ValueError):
            capacity.analyze_events([], min_samples=0)
        with self.assertRaises(ValueError):
            capacity.analyze_events({"unexpected": []})

    def test_duplicate_export_pages_do_not_inflate_capacity_samples(self):
        completed = {
            "event_id": "event-completed-1",
            "job_id": "job-1",
            "event_type": "render.completed",
            "details": {"persisting_media_elapsed_ms": 200, "total_elapsed_ms": 700},
            "created_at": "2026-12-06T10:00:00Z",
        }
        phase = {
            "event_id": "event-phase-1",
            "job_id": "job-1",
            "event_type": "render.phase",
            "details": {"phase": "quality_check", "previous_phase_elapsed_ms": 100},
            "created_at": "2026-12-06T09:59:00Z",
        }
        report = capacity.analyze_events([phase, completed, dict(completed), dict(phase)], min_samples=1)
        self.assertEqual(report["completed_jobs"], 1)
        self.assertEqual(report["total_duration_sample_count"], 1)
        self.assertEqual(report["stages"]["generation"]["sample_count"], 1)
        self.assertEqual(report["stages"]["media_persistence"]["sample_count"], 1)

    def test_multiple_completion_records_for_one_job_count_once(self):
        events = [
            {"job_id": "job-1", "event_type": "render.completed", "details": {"total_elapsed_ms": 700}},
            {"job_id": "job-1", "event_type": "render.completed", "details": {"total_elapsed_ms": 900}},
        ]
        report = capacity.analyze_events(events, min_samples=1)
        self.assertEqual(report["completed_jobs"], 1)
        self.assertEqual(report["total_duration_sample_count"], 1)

    def test_measured_completion_after_terminal_rpc_event_is_not_masked(self):
        events = [
            {
                "event_id": "rpc-terminal",
                "job_id": "job-1",
                "event_type": "render.completed",
                "details": {"attempt": 1, "stage": "review_pending"},
                "created_at": "2026-12-06T10:00:00Z",
            },
            {
                "event_id": "worker-timing",
                "job_id": "job-1",
                "event_type": "render.completed",
                "details": {"persisting_media_elapsed_ms": 250, "total_elapsed_ms": 1250},
                "created_at": "2026-12-06T10:00:01Z",
            },
        ]
        report = capacity.analyze_events(events, min_samples=1)
        self.assertEqual(report["completed_jobs"], 1)
        self.assertEqual(report["total_duration_sample_count"], 1)
        self.assertEqual(report["total_duration_p50_ms"], 1250)
        self.assertEqual(report["stages"]["media_persistence"]["sample_count"], 1)
        self.assertEqual(report["stages"]["media_persistence"]["p50_ms"], 250)
        self.assertTrue(report["sufficient_samples_for_capacity_estimate"])


    def test_reports_input_data_quality_without_counting_bad_rows(self):
        events = [
            None,
            {"event_id": "missing-job", "event_type": "render.completed", "details": {"total_elapsed_ms": 100}},
            {"event_id": "duplicate", "job_id": "job-1", "event_type": "render.completed", "details": {"total_elapsed_ms": 100}},
            {"event_id": "duplicate", "job_id": "job-1", "event_type": "render.completed", "details": {"total_elapsed_ms": 100}},
            {"event_id": "bad-details", "job_id": "job-2", "event_type": "render.completed", "details": "not-an-object"},
            {"event_id": "bad-duration", "job_id": "job-3", "event_type": "render.completed", "details": {"total_elapsed_ms": True}},
            {"event_id": "unknown-type", "job_id": "job-4", "event_type": "job.created", "details": {}},
            {"event_id": "valid", "job_id": "job-5", "event_type": "render.completed", "details": {"total_elapsed_ms": 900}},
        ]
        report = capacity.analyze_events(events, min_samples=1)
        quality = report["data_quality"]
        self.assertEqual(quality["input_event_count"], 8)
        self.assertEqual(quality["accepted_event_count"], 5)
        self.assertEqual(quality["ignored_non_object_event_count"], 1)
        self.assertEqual(quality["ignored_missing_job_id_count"], 1)
        self.assertEqual(quality["duplicate_event_id_count"], 1)
        self.assertEqual(quality["non_object_details_count"], 1)
        self.assertEqual(quality["unrecognized_event_type_count"], 1)
        self.assertEqual(quality["invalid_duration_field_counts"]["total_elapsed_ms"], 1)
        # The first non-duplicate completion and the final valid completion
        # are both valid samples; malformed rows and the duplicate are excluded.
        self.assertEqual(report["total_duration_sample_count"], 2)
        self.assertEqual(report["total_duration_p50_ms"], 100.0)
        self.assertEqual(report["completed_jobs"], 4)


if __name__ == "__main__":
    unittest.main()
