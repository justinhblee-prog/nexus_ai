"""Regression tests: failures must never be reported as success.

Covers the render worker exit-code policy, the Naver poster launcher
contract, and explicit zero-collection / skipped-source reporting.
"""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import hosted_worker
import trend_radar
from hosted_worker import process_one_job

JOB = {
    "job_id": "22222222-2222-4222-8222-222222222222",
    "workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
    "lease_token": "lease-token",
    "topic": "AI creator workflow",
    "title": "",
    "script": "",
    "channel_name": "NEXUS Channel",
    "persona": "전문가 톤",
}
REPO_ROOT = Path(__file__).resolve().parents[1]


def _admin(variants=None):
    admin = Mock()
    admin.claim_next_shorts_job.return_value = dict(JOB)
    admin.list_job_platform_variants.return_value = variants or []
    admin.get_job_creator.return_value = "11111111-1111-4111-8111-111111111111"
    admin.create_asset.return_value = [{"asset_id": "asset-1"}]
    admin.finish_shorts_job.return_value = "review_pending"
    admin.get_job_studio_settings.return_value = None
    admin.get_job_studio_project.return_value = None
    return admin


def _render_file():
    handle = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4")
    handle.write(b"x" * 2048)
    handle.close()
    return handle.name


class RenderWorkerOutcomeTests(unittest.TestCase):
    def test_failed_render_returns_failed_not_truthy_success(self):
        admin = _admin()
        renderer = Mock(side_effect=RuntimeError("render boom"))
        outcome = process_one_job(
            admin, "worker-test", renderer=renderer,
            validator=Mock(return_value={"ok": True, "errors": []}),
        )
        self.assertEqual(outcome, "failed")

    def test_successful_render_returns_succeeded(self):
        admin = _admin()
        path = _render_file()
        try:
            outcome = process_one_job(
                admin, "worker-test",
                renderer=Mock(return_value=(path, "Title", "Script")),
                validator=Mock(return_value={"ok": True, "errors": []}),
            )
        finally:
            if os.path.exists(path):
                os.remove(path)
        self.assertEqual(outcome, "succeeded")

    def test_variant_failure_is_partial_not_succeeded(self):
        variant = {
            "variant_id": "variant-1", "platform_id": "tiktok",
            "locale": None, "metadata": {},
        }
        admin = _admin(variants=[variant])
        path = _render_file()
        try:
            outcome = process_one_job(
                admin, "worker-test",
                renderer=Mock(return_value=(path, "Title", "Script")),
                validator=Mock(return_value={"ok": True, "errors": []}),
            )
        finally:
            if os.path.exists(path):
                os.remove(path)
        self.assertEqual(outcome, "partial")

    def test_no_job_returns_false(self):
        admin = _admin()
        admin.claim_next_shorts_job.return_value = None
        self.assertFalse(process_one_job(admin, "worker-test", renderer=Mock()))


class RenderWorkerDrainExitCodeTests(unittest.TestCase):
    def _drain(self, side_effect, max_jobs=3):
        with patch.object(hosted_worker, "SupabaseAdminRestClient", return_value=Mock()), \
                patch.object(hosted_worker, "process_one_job", side_effect=side_effect), \
                patch.dict(os.environ, {"NEXUS_HOSTED_WORKER_ENABLED": "true"}):
            return hosted_worker.run_worker(drain=True, max_jobs=max_jobs)

    def test_all_jobs_failed_exits_nonzero(self):
        self.assertEqual(self._drain(["failed", "failed", False]), 1)

    def test_partial_failure_exits_nonzero(self):
        self.assertEqual(self._drain(["succeeded", "partial", False]), 1)

    def test_any_failure_among_successes_exits_nonzero(self):
        self.assertEqual(self._drain(["succeeded", "failed", False]), 1)

    def test_all_succeeded_exits_zero(self):
        self.assertEqual(self._drain(["succeeded", "succeeded", False]), 0)

    def test_empty_queue_exits_zero(self):
        self.assertEqual(self._drain([False]), 0)

    def test_drain_exception_exits_nonzero(self):
        self.assertEqual(self._drain([RuntimeError("claim failed")]), 1)

    def test_unknown_outcome_is_not_success(self):
        self.assertEqual(self._drain([True, False]), 1)

    def test_disabled_drain_exits_two(self):
        with patch.dict(os.environ, {"NEXUS_HOSTED_WORKER_ENABLED": "false"}):
            self.assertEqual(hosted_worker.run_worker(drain=True, max_jobs=2), 2)

    def test_invalid_configuration_exits_two(self):
        with patch.object(
                hosted_worker, "SupabaseAdminRestClient",
                side_effect=hosted_worker.SupabaseAdminError("bad config")), \
                patch.dict(os.environ, {"NEXUS_HOSTED_WORKER_ENABLED": "true"}):
            self.assertEqual(hosted_worker.run_worker(drain=True, max_jobs=2), 2)

    def test_main_entrypoint_propagates_exit_code(self):
        source = (REPO_ROOT / "hosted_worker.py").read_text(encoding="utf-8")
        self.assertIn("sys.exit(main(sys.argv[1:]))", source)


class NaverPosterLauncherContractTests(unittest.TestCase):
    def test_missing_poster_script_is_a_failure_not_ready(self):
        script = REPO_ROOT / "scripts" / "start_naver_poster.ps1"
        if not script.exists():
            self.skipTest("launcher is added by PR #282; this branch stacks on it")
        text = script.read_text(encoding="utf-8")
        self.assertIn("Poster script not found", text)
        self.assertIn("nothing was posted", text)
        missing_block = text.split("Poster script not found", 1)[1]
        self.assertIn("exit 1", missing_block.split("}", 1)[0] + missing_block[:400])
        self.assertNotIn("ready for manual run", text)


class CollectionReportingTests(unittest.TestCase):
    def test_disabled_social_collector_is_explicitly_skipped(self):
        with patch.object(trend_radar._social_viral, "social_viral_enabled", return_value=False):
            snapshot = trend_radar.fetch_social_viral_snapshot()
        self.assertEqual(snapshot["items"], [])
        self.assertTrue(snapshot["empty"])
        self.assertEqual(snapshot["item_count"], 0)
        source = snapshot["sources"]["Social viral sources"]
        self.assertEqual(source["status"], "skipped")
        self.assertIn("disabled", source["error"])

    def test_social_collector_exception_is_explicitly_failed(self):
        with patch.object(trend_radar._social_viral, "social_viral_enabled", return_value=True), \
                patch.object(trend_radar._social_viral, "fetch_social_viral_snapshot",
                             side_effect=RuntimeError("boom")):
            snapshot = trend_radar.fetch_social_viral_snapshot()
        self.assertTrue(snapshot["empty"])
        source = snapshot["sources"]["Social viral sources"]
        self.assertEqual(source["status"], "failed")
        self.assertEqual(source["error"], "RuntimeError")

    def test_zero_collection_snapshot_is_marked_empty(self):
        upstream = {"items": [], "enabled": True, "sources": {
            "Reddit r/popular": {"status": "skipped", "item_count": 0,
                                 "error": "skipped: Reddit probe failed (HTTP 403)"},
        }}
        with patch.object(trend_radar._social_viral, "social_viral_enabled", return_value=True), \
                patch.object(trend_radar._social_viral, "fetch_social_viral_snapshot",
                             return_value=upstream):
            snapshot = trend_radar.fetch_social_viral_snapshot()
        self.assertTrue(snapshot["empty"])
        self.assertEqual(snapshot["item_count"], 0)
        self.assertEqual(
            snapshot["sources"]["Reddit r/popular"]["status"], "skipped")

    def test_public_snapshot_marks_empty_and_counts_skipped_separately(self):
        trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()
        feeds = (("KR", "Google News KR", "https://example.test/kr"),)
        social = {"items": [], "empty": True, "item_count": 0, "sources": {
            "Reddit r/popular": {
                "status": "skipped", "region": "GLOBAL", "item_count": 0,
                "error": "skipped: Reddit probe failed (HTTP 403)",
                "source_url": "https://www.reddit.com/r/popular",
            },
        }}
        try:
            with patch.object(trend_radar, "RSS_FEEDS", feeds), \
                    patch.object(trend_radar, "_parse_rss_safe", return_value=([], None)), \
                    patch.object(trend_radar, "_fetch_hn", return_value=([], None)), \
                    patch.object(trend_radar, "fetch_social_viral_snapshot", return_value=social), \
                    patch.object(trend_radar, "fetch_kr_search_shopping_snapshot",
                                 return_value={"items": [], "sources": {}}):
                result = trend_radar.fetch_public_trend_snapshot("daily")
        finally:
            trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()
        scan = result["scan"]
        self.assertEqual(scan["item_count"], 0)
        self.assertTrue(scan["empty"])
        self.assertEqual(scan["skipped_sources"], 1)
        self.assertEqual(scan["failed_sources"], 0)
        self.assertEqual(
            scan["source_summary"]["Reddit r/popular"]["status"], "skipped")


if __name__ == "__main__":
    unittest.main()
