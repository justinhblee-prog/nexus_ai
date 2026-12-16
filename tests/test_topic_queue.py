import importlib
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import types
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch


def _stub(name):
    module = types.ModuleType(name)
    return module


class DurableTopicQueueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The queue tests do not exercise rendering, YouTube, or external trend feeds.
        stubs = {
            "video_maker": _stub("video_maker"),
            "yt_uploader": _stub("yt_uploader"),
            "trend_radar": _stub("trend_radar"),
        }
        cls.module_patch = patch.dict(sys.modules, stubs)
        cls.module_patch.start()
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        sys.modules.pop("api_server", None)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.previous_cwd = os.getcwd()
        os.chdir(self.temp.name)
        self.api.init_app_db()

    def tearDown(self):
        os.chdir(self.previous_cwd)
        self.temp.cleanup()

    def _rows(self):
        db = self.api.get_db()
        try:
            return db.execute("SELECT * FROM topic_queue ORDER BY id").fetchall()
        finally:
            db.close()

    def test_daily_radar_auto_production_is_disabled_without_human_approval_binding(self):
        # Discovery may refresh radar data, but cannot enqueue renders without approval.
        self.assertFalse(self.api.AUTO_PRODUCE_ENABLED)

    def test_legacy_auto_produce_entry_points_cannot_reopen_approval_bypass(self):
        class BackgroundTasksSpy:
            def __init__(self):
                self.calls = []

            def add_task(self, *args, **kwargs):
                self.calls.append((args, kwargs))

        self.api.AUTO_PRODUCE_ENABLED = False
        self.assertEqual(self.api.auto_produce_top_trends(3), 0)

        bg = BackgroundTasksSpy()
        response = self.api.trigger_auto_produce(bg)
        self.assertFalse(response["ok"])
        self.assertFalse(response["enabled"])
        self.assertEqual(bg.calls, [])

        toggled = self.api.toggle_auto_produce(1)
        self.assertFalse(toggled["enabled"])
        self.assertFalse(self.api.AUTO_PRODUCE_ENABLED)

    def test_queue_worker_count_defaults_and_is_bounded(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(self.api.configured_queue_worker_count(), 1)
        with patch.dict(os.environ, {"NEXUS_QUEUE_WORKERS": "3"}, clear=True):
            self.assertEqual(self.api.configured_queue_worker_count(), 3)
        with patch.dict(os.environ, {"NEXUS_QUEUE_WORKERS": "99"}, clear=True):
            self.assertEqual(self.api.configured_queue_worker_count(), 4)
        with patch.dict(os.environ, {"NEXUS_QUEUE_WORKERS": "0"}, clear=True):
            self.assertEqual(self.api.configured_queue_worker_count(), 1)
        with patch.dict(os.environ, {"NEXUS_QUEUE_WORKERS": "invalid"}, clear=True):
            self.assertEqual(self.api.configured_queue_worker_count(), 1)

    def test_startup_starts_one_legacy_bridge_and_configured_render_workers(self):
        radar_db = types.SimpleNamespace(close=lambda: None)
        with patch.dict(os.environ, {"NEXUS_QUEUE_WORKERS": "2"}, clear=True), \
             patch.object(self.api, "init_app_db"), \
             patch.object(self.api.trend_radar, "init_radar_db", return_value=radar_db, create=True), \
             patch.object(self.api.threading, "Thread") as thread_factory:
            self.api.startup_event()
        names = [call.kwargs.get("name") for call in thread_factory.call_args_list]
        self.assertEqual(names.count("nexus-legacy-topics-bridge"), 1)
        self.assertEqual(names.count("nexus-queue-worker-1"), 1)
        self.assertEqual(names.count("nexus-queue-worker-2"), 1)
        self.assertEqual(names.count("nexus-radar-scheduler"), 1)
        self.assertEqual(thread_factory.call_count, 4)
        self.assertTrue(all(call.return_value.start.called for call in thread_factory.call_args_list))

    def test_plain_topic_expands_to_channel_scoped_jobs(self):
        added = self.api.enqueue_topic("A test topic", source="test")
        self.assertEqual(added, 10)
        rows = self._rows()
        self.assertEqual(len(rows), 10)
        self.assertEqual({row["status"] for row in rows}, {"pending"})
        self.assertIn("lease_token", rows[0].keys())
        self.assertEqual(len({row["channel_name"] for row in rows}), 10)

    def test_claim_lease_and_retry_limit(self):
        self.api.enqueue_topic("Future Leak | AI chip test", source="test")
        first = self.api.claim_next_topic(lease_seconds=60)
        self.assertIsNotNone(first)
        self.assertEqual(first["attempts"], 1)

        db = self.api.get_db()
        try:
            db.execute("UPDATE topic_queue SET lease_until=0 WHERE id=?", (first["id"],))
            db.commit()
        finally:
            db.close()

        second = self.api.claim_next_topic(lease_seconds=60)
        self.assertEqual(second["id"], first["id"])
        self.assertEqual(second["attempts"], 2)
        self.assertNotEqual(first["lease_token"], second["lease_token"])
        self.assertFalse(self.api.finish_topic(first["id"], first["lease_token"]))
        self.assertTrue(self.api.finish_topic(second["id"], second["lease_token"], "temporary failure"))

        db = self.api.get_db()
        try:
            db.execute("UPDATE topic_queue SET available_at=0 WHERE id=?", (second["id"],))
            db.commit()
        finally:
            db.close()

        third = self.api.claim_next_topic(lease_seconds=60)
        self.assertEqual(third["attempts"], 3)
        self.assertTrue(self.api.finish_topic(third["id"], third["lease_token"], "permanent failure"))
        self.assertIsNone(self.api.claim_next_topic())

        row = self._rows()[0]
        self.assertEqual(row["status"], "failed")
        self.assertEqual(row["attempts"], 3)


    def test_render_job_and_queue_completion_commit_atomically(self):
        self.api.enqueue_topic("Future Leak | atomic render", source="daily_radar")
        item = self.api.claim_next_topic(lease_seconds=60)
        with patch.object(self.api.video_maker, "render_pro_short",
                          return_value=("output/atomic.mp4", "Atomic title", "Atomic script"), create=True), \
             patch.object(self.api, "validate_video", return_value={"ok": True, "checks": {}, "errors": []}):
            job_id = self.api.run_make_video(
                "Future Leak", "persona", "atomic render",
                queue_id=item["id"], lease_token=item["lease_token"],
            )
        db = self.api.get_db()
        try:
            job = db.execute("SELECT id, stage FROM pipeline_jobs WHERE id=?", (job_id,)).fetchone()
            queue = db.execute("SELECT status, lease_token FROM topic_queue WHERE id=?", (item["id"],)).fetchone()
            produced = db.execute(
                "SELECT topic FROM auto_produced_topics WHERE topic='atomic render'"
            ).fetchone()
        finally:
            db.close()
        self.assertEqual(job["stage"], "최종컨펌 대기")
        self.assertEqual(queue["status"], "completed")
        self.assertIsNone(queue["lease_token"])
        self.assertIsNotNone(produced)

    def test_edited_job_regenerates_in_place_before_final_review(self):
        db = self.api.get_db()
        try:
            db.execute(
                "INSERT INTO pipeline_jobs (channel_name,title,script,video_path,stage,created_at) VALUES (?,?,?,?,?,?)",
                ("Future Leak", "Old title", "Old script", "output/old.mp4", "반려(수정 필요)", "now"),
            )
            db.commit()
        finally:
            db.close()
        revised_title = "Revised title"
        revised_script = "첫째 문장입니다. 둘째 문장입니다. 셋째 문장입니다. 넷째 문장입니다."
        queue_id = self.api.enqueue_job_regeneration(1, revised_title, revised_script)
        self.assertEqual(self._stage_for_test(1), "재제작 대기")
        item = self.api.claim_next_topic(lease_seconds=60)
        self.assertEqual(item["id"], queue_id)
        with patch.object(self.api.video_maker, "render_pro_short",
                          return_value=("output/revised.mp4", revised_title, revised_script), create=True) as render, \
             patch.object(self.api, "validate_video", return_value={"ok": True, "checks": {}, "errors": []}):
            job_id = self.api.run_make_video(
                "Future Leak", "persona", item["topic"],
                queue_id=item["id"], lease_token=item["lease_token"],
                script_override=item["script_override"], title_override=item["title_override"],
                target_job_id=item["target_job_id"],
            )
        self.assertEqual(job_id, 1)
        self.assertEqual(render.call_args.kwargs["script_override"], revised_script)
        self.assertEqual(render.call_args.kwargs["title_override"], revised_title)
        db = self.api.get_db()
        try:
            job = db.execute("SELECT title, script, video_path, stage FROM pipeline_jobs WHERE id=1").fetchone()
            queue = db.execute("SELECT status FROM topic_queue WHERE id=?", (queue_id,)).fetchone()
        finally:
            db.close()
        self.assertEqual(tuple(job), (revised_title, revised_script, "output/revised.mp4", "최종컨펌 대기"))
        self.assertEqual(queue["status"], "completed")

    def _stage_for_test(self, job_id):
        db = self.api.get_db()
        try:
            return db.execute("SELECT stage FROM pipeline_jobs WHERE id=?", (job_id,)).fetchone()[0]
        finally:
            db.close()

    def test_expired_max_attempt_regeneration_lease_marks_job_failed(self):
        db = self.api.get_db()
        try:
            db.execute(
                "INSERT INTO pipeline_jobs (channel_name,title,script,video_path,stage,created_at) VALUES (?,?,?,?,?,?)",
                ("Future Leak", "Old title", "Old script", "output/old.mp4", "반려(수정 필요)", "now"),
            )
            db.commit()
        finally:
            db.close()
        queue_id = self.api.enqueue_job_regeneration(
            1, "Revised title",
            "첫째 문장입니다. 둘째 문장입니다. 셋째 문장입니다. 넷째 문장입니다.",
        )
        item = self.api.claim_next_topic(lease_seconds=60)
        db = self.api.get_db()
        try:
            db.execute("UPDATE topic_queue SET lease_until=0, attempts=3 WHERE id=?", (queue_id,))
            db.commit()
        finally:
            db.close()
        self.assertIsNone(self.api.claim_next_topic())
        self.assertEqual(self._stage_for_test(1), "재제작 실패")

    def test_failed_regeneration_moves_job_to_retryable_failure_state(self):
        db = self.api.get_db()
        try:
            db.execute(
                "INSERT INTO pipeline_jobs (channel_name,title,script,video_path,stage,created_at) VALUES (?,?,?,?,?,?)",
                ("Future Leak", "Old title", "Old script", "output/old.mp4", "반려(수정 필요)", "now"),
            )
            db.commit()
        finally:
            db.close()
        queue_id = self.api.enqueue_job_regeneration(
            1, "Revised title",
            "첫째 문장입니다. 둘째 문장입니다. 셋째 문장입니다. 넷째 문장입니다.",
        )
        item = self.api.claim_next_topic(lease_seconds=60)
        db = self.api.get_db()
        try:
            db.execute("UPDATE topic_queue SET attempts=3 WHERE id=?", (queue_id,))
            db.commit()
        finally:
            db.close()
        self.assertTrue(self.api.finish_topic(queue_id, item["lease_token"], "render failed"))
        self.assertEqual(self._stage_for_test(1), "재제작 실패")

    def test_stale_render_cannot_commit_pipeline_job(self):
        self.api.enqueue_topic("Future Leak | stale render", source="test")
        item = self.api.claim_next_topic(lease_seconds=60)
        with patch.object(self.api.video_maker, "render_pro_short",
                          return_value=("output/stale.mp4", "Stale title", "Stale script"), create=True), \
             patch.object(self.api, "validate_video", return_value={"ok": True, "checks": {}, "errors": []}):
            with self.assertRaisesRegex(RuntimeError, "lease was lost"):
                self.api.run_make_video(
                    "Future Leak", "persona", "stale render",
                    queue_id=item["id"], lease_token="not-the-current-token",
                )
        db = self.api.get_db()
        try:
            count = db.execute("SELECT COUNT(*) FROM pipeline_jobs").fetchone()[0]
        finally:
            db.close()
        self.assertEqual(count, 0)

    def test_stale_worker_cannot_finish_or_renew_reclaimed_lease(self):
        self.api.enqueue_topic("Future Leak | fenced lease", source="test")
        first = self.api.claim_next_topic(lease_seconds=60)
        db = self.api.get_db()
        try:
            db.execute("UPDATE topic_queue SET lease_until=0 WHERE id=?", (first["id"],))
            db.commit()
        finally:
            db.close()
        second = self.api.claim_next_topic(lease_seconds=60)
        self.assertNotEqual(first["lease_token"], second["lease_token"])
        self.assertFalse(self.api.renew_topic_lease(first["id"], first["lease_token"]))
        self.assertFalse(self.api.finish_topic(first["id"], first["lease_token"], "late failure"))
        self.assertTrue(self.api.renew_topic_lease(second["id"], second["lease_token"], lease_seconds=120))
        self.assertTrue(self.api.finish_topic(second["id"], second["lease_token"]))

    def test_existing_queue_schema_is_migrated_with_lease_token(self):
        db = self.api.get_db()
        try:
            db.execute("DROP TABLE topic_queue")
            db.execute("""CREATE TABLE topic_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                idempotency_key TEXT NOT NULL UNIQUE,
                channel_name TEXT, topic TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'api',
                status TEXT NOT NULL DEFAULT 'pending', attempts INTEGER NOT NULL DEFAULT 0,
                available_at INTEGER NOT NULL, lease_until INTEGER, last_error TEXT,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            )""")
            db.commit()
        finally:
            db.close()
        self.api.init_app_db()
        db = self.api.get_db()
        try:
            columns = {row["name"] for row in db.execute("PRAGMA table_info(topic_queue)")}
        finally:
            db.close()
        self.assertIn("lease_token", columns)
        self.assertIn("title_override", columns)
        self.assertIn("script_override", columns)
        self.assertIn("target_job_id", columns)

    def test_existing_pipeline_schema_migrates_upload_metadata_columns(self):
        db = self.api.get_db()
        try:
            db.execute("DROP TABLE pipeline_jobs")
            db.execute("""CREATE TABLE pipeline_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channel_name TEXT NOT NULL, title TEXT NOT NULL, script TEXT NOT NULL DEFAULT '',
                video_path TEXT NOT NULL DEFAULT '', stage TEXT NOT NULL DEFAULT '최종컨펌 대기',
                created_at TEXT NOT NULL
            )""")
            db.commit()
        finally:
            db.close()
        self.api.init_app_db()
        db = self.api.get_db()
        try:
            columns = {row["name"] for row in db.execute("PRAGMA table_info(pipeline_jobs)")}
        finally:
            db.close()
        self.assertIn("youtube_video_id", columns)
        self.assertIn("privacy_status", columns)
        self.assertIn("upload_claimed_at", columns)

    def test_concurrent_connections_cannot_claim_the_same_queue_item(self):
        self.api.enqueue_topic("Future Leak | one shared queue item", source="test")
        with ThreadPoolExecutor(max_workers=8) as pool:
            claims = list(pool.map(lambda _: self.api.claim_next_topic(lease_seconds=60), range(8)))
        claimed = [item for item in claims if item is not None]
        self.assertEqual(len(claimed), 1)
        self.assertEqual(len({item["id"] for item in claimed}), 1)
        row = self._rows()[0]
        self.assertEqual(row["status"], "running")
        self.assertEqual(row["attempts"], 1)

    def test_concurrent_scheduler_claims_are_single_winner(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: self.api.claim_daily_schedule("parallel-day"), range(8)))
        self.assertEqual(sum(bool(result) for result in results), 1)

    def test_daily_scheduler_claim_is_idempotent_and_recovers_failed_run(self):
        first_token = self.api.claim_daily_schedule("2026-11-26", lease_seconds=60)
        self.assertTrue(first_token)
        self.assertFalse(self.api.claim_daily_schedule("2026-11-26"))
        self.assertTrue(self.api.finish_daily_schedule("2026-11-26", first_token, "temporary failure"))
        second_token = self.api.claim_daily_schedule("2026-11-26")
        self.assertTrue(second_token)
        self.assertTrue(self.api.finish_daily_schedule("2026-11-26", second_token))
        self.assertFalse(self.api.claim_daily_schedule("2026-11-26"))

    def test_stale_scheduler_owner_cannot_finish_reclaimed_run(self):
        first_token = self.api.claim_daily_schedule("fenced-day", lease_seconds=60)
        db = self.api.get_db()
        try:
            db.execute("UPDATE scheduler_runs SET lease_until=0 WHERE schedule_key='fenced-day'")
            db.commit()
        finally:
            db.close()
        second_token = self.api.claim_daily_schedule("fenced-day", lease_seconds=60)
        self.assertNotEqual(first_token, second_token)
        self.assertFalse(self.api.finish_daily_schedule("fenced-day", first_token))
        self.assertTrue(self.api.finish_daily_schedule("fenced-day", second_token))

    def test_existing_scheduler_schema_is_migrated_with_lease_token(self):
        db = self.api.get_db()
        try:
            db.execute("DROP TABLE scheduler_runs")
            db.execute("""CREATE TABLE scheduler_runs (
                schedule_key TEXT PRIMARY KEY, status TEXT NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0, lease_until INTEGER,
                last_error TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            )""")
            db.commit()
        finally:
            db.close()
        self.api.init_app_db()
        db = self.api.get_db()
        try:
            columns = {row["name"] for row in db.execute("PRAGMA table_info(scheduler_runs)")}
        finally:
            db.close()
        self.assertIn("lease_token", columns)

    def test_daily_radar_does_not_enqueue_without_human_approval(self):
        db = self.api.get_db()
        try:
            db.execute("""CREATE TABLE trend_recommendations (
                period_type TEXT, region TEXT, rank_no INTEGER, source_rank INTEGER,
                is_global_top10 INTEGER, topic TEXT, matched_channel TEXT, source_name TEXT,
                source_url TEXT, source_score INTEGER, source_score_label TEXT,
                est_views INTEGER, avg_cat_views INTEGER, growth_pct INTEGER, viral_score INTEGER,
                ai_reason TEXT, created_at TEXT
            )""")
            db.execute(
                """INSERT INTO trend_recommendations
                   (period_type, region, rank_no, source_rank, is_global_top10, topic, matched_channel, source_name)
                   VALUES ('daily', 'KR', 1, 1, 0, 'AI technology trend', 'Future Leak', 'Google News KR')"""
            )
            db.commit()
        finally:
            db.close()

        with patch.object(self.api.trend_radar, "init_radar_db", self.api.get_db, create=True), \
             patch.object(self.api.trend_radar, "get_scan_status", return_value={
                 "status": "partial",
                 "source_summary": {"Google News KR": {"status": "success"}},
             }, create=True), \
             patch.object(self.api, "run_make_video", side_effect=AssertionError("must not render")):
            self.assertEqual(self.api.auto_produce_top_trends(count=3), 0)
            self.assertEqual(self.api.auto_produce_top_trends(count=3), 0)

        self.assertEqual(self._rows(), [])

    def test_auto_produce_skips_stale_sources_after_partial_scan(self):
        db = self.api.get_db()
        try:
            db.execute("""CREATE TABLE trend_recommendations (
                period_type TEXT, region TEXT, rank_no INTEGER, source_rank INTEGER,
                is_global_top10 INTEGER, topic TEXT, matched_channel TEXT, source_name TEXT
            )""")
            db.execute(
                """INSERT INTO trend_recommendations
                   VALUES ('daily', 'US', 1, 1, 0, 'stale topic', 'Future Leak', 'Hacker News')"""
            )
            db.commit()
        finally:
            db.close()
        with patch.object(self.api.trend_radar, "get_scan_status", return_value={
            "status": "partial",
            "source_summary": {"Hacker News": {"status": "failed"}},
        }, create=True), patch.object(self.api.trend_radar, "init_radar_db", self.api.get_db, create=True):
            self.assertEqual(self.api.auto_produce_top_trends(count=3), 0)
        self.assertEqual(self._rows(), [])

    def test_duplicate_active_channel_topic_is_not_enqueued_twice(self):
        first = self.api.enqueue_topic("Future Leak | active topic", source="manual")
        second = self.api.enqueue_topic("Future Leak | active topic", source="manual")
        self.assertEqual(first, 1)
        self.assertEqual(second, 0)
        rows = self._rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "pending")

    def test_concurrent_duplicate_enqueue_has_single_winner(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(
                lambda _: self.api.enqueue_topic("Future Leak | concurrent topic", source="manual"),
                range(8),
            ))
        self.assertEqual(sum(results), 1)
        self.assertEqual(len(self._rows()), 1)

    def test_batch_queue_rejects_unknown_channels_and_malformed_lines(self):
        with self.assertRaises(Exception) as unknown:
            self.api.save_queue(self.api.QueueReq(topics_text="Missing Channel | topic"))
        self.assertEqual(getattr(unknown.exception, "status_code", None), 400)
        with self.assertRaises(Exception) as malformed:
            self.api.save_queue(self.api.QueueReq(topics_text="Future Leak | "))
        self.assertEqual(getattr(malformed.exception, "status_code", None), 400)
        self.assertEqual(len(self._rows()), 0)

    def test_batch_queue_enforces_payload_and_item_limits(self):
        with self.assertRaises(Exception) as oversized:
            self.api.save_queue(self.api.QueueReq(topics_text="x" * 20001))
        self.assertEqual(getattr(oversized.exception, "status_code", None), 413)
        with self.assertRaises(Exception) as too_many:
            self.api.save_queue(self.api.QueueReq(topics_text="\n".join(f"topic {i}" for i in range(101))))
        self.assertEqual(getattr(too_many.exception, "status_code", None), 400)
        self.assertEqual(len(self._rows()), 0)

    def test_radar_scan_endpoint_reports_actual_partial_results(self):
        scan_meta = {"status": "partial", "successful_sources": 4, "failed_sources": 2}
        with patch.object(self.api.trend_radar, "scan_global_trends",
                          return_value=[{"topic": "source item"}], create=True), \
             patch.object(self.api.trend_radar, "get_scan_status",
                          return_value=scan_meta, create=True):
            result = self.api.run_radar_scan("daily")
        self.assertTrue(result["ok"])
        self.assertEqual(result["fetched_count"], 1)
        self.assertEqual(result["scan"]["status"], "partial")

    def test_analytics_summary_never_invents_platform_performance(self):
        db = self.api.get_db()
        try:
            db.execute(
                "INSERT INTO pipeline_jobs (channel_name,title,script,video_path,stage,created_at,youtube_video_id,privacy_status) VALUES (?,?,?,?,?,?,?,?)",
                ("Future Leak", "Reviewed", "script", "", "업로드 완료(비공개)", "now", "abc123", "private"),
            )
            db.execute(
                "INSERT INTO pipeline_jobs (channel_name,title,script,video_path,stage,created_at) VALUES (?,?,?,?,?,?)",
                ("Money Glitch", "Pending", "script", "", "최종컨펌 대기", "now"),
            )
            db.commit()
        finally:
            db.close()
        with patch.object(self.api.trend_radar, "get_scan_status", return_value=None, create=True), \
             patch.object(self.api.trend_radar, "get_source_health", return_value=[], create=True):
            summary = self.api.analytics_summary()
        self.assertEqual(summary["production"]["jobs_total"], 2)
        self.assertEqual(summary["production"]["by_stage"]["업로드 완료(비공개)"], 1)
        self.assertEqual(summary["publishing"]["private_uploads"], 1)
        self.assertEqual(summary["production"]["by_channel"][0]["provider_video_ids"], 1)
        self.assertEqual(summary["platform_metrics"]["status"], "not_connected")
        for key in ("subscribers", "views", "engagement_rate", "revenue", "updated_at"):
            self.assertIsNone(summary["platform_metrics"][key])

    def test_radar_get_serves_cached_results_without_triggering_network_scan(self):
        db = self.api.get_db()
        try:
            db.execute("""CREATE TABLE trend_recommendations (
                period_type TEXT, region TEXT, source_name TEXT, source_rank INTEGER,
                viral_score INTEGER, is_global_top10 INTEGER, topic TEXT
            )""")
            db.execute(
                """INSERT INTO trend_recommendations VALUES
                   ('daily', 'KR', 'Google News KR', 1, NULL, 0, 'cached source topic')"""
            )
            db.commit()
        finally:
            db.close()
        scan_meta = {
            "status": "failed", "item_count": 0,
            "source_summary": {"Google News KR": {"status": "failed", "error": "timeout"}},
        }
        with patch.object(self.api.trend_radar, "init_radar_db", self.api.get_db, create=True), \
             patch.object(self.api.trend_radar, "get_scan_status", return_value=scan_meta, create=True), \
             patch.object(self.api.trend_radar, "get_source_health", return_value=[], create=True), \
             patch.object(self.api.trend_radar, "scan_global_trends",
                          side_effect=AssertionError("GET must not scan feeds"), create=True):
            result = self.api.get_radar("daily")
        self.assertEqual(result["data_status"], "stale")
        self.assertFalse(result["global_ranking_available"])
        self.assertEqual(result["items"][0]["topic"], "cached source topic")
        self.assertEqual(result["items"][0]["source_status"], "failed")
        self.assertTrue(result["items"][0]["source_is_stale"])

    def test_manual_api_create_routes_through_durable_queue(self):
        request = self.api.CreateReq(channel_name="Future Leak", topic="API queued topic")
        result = self.api.create_single(request)
        self.assertEqual(result["queued"], 1)
        rows = self._rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source"], "api_create")
        self.assertEqual(rows[0]["channel_name"], "Future Leak")
        self.assertEqual(rows[0]["topic"], "API queued topic")

    def test_legacy_create_all_cannot_bypass_first_human_approval(self):
        result = self.api.create_all()
        self.assertFalse(result["ok"])
        self.assertFalse(result["enabled"])
        self.assertEqual(result["queued"], 0)
        self.assertIn("첫 사람 승인", result["msg"])
        self.assertEqual(self._rows(), [])

    def test_streamlit_bulk_create_button_does_not_enqueue_without_trend_approval(self):
        app_source = (Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8")
        start = app_source.index('if st.button("⚡ 전 채널 제작 요청 (승인 게이트)"')
        end = app_source.index('st.markdown("")', start)
        button_block = app_source[start:end]
        self.assertIn("첫 사람 승인", button_block)
        self.assertNotIn("enqueue_topic(", button_block)
        self.assertNotIn("streamlit_create_all", app_source)

    def test_legacy_file_import_is_idempotent_and_clears_after_commit(self):
        with open("topics.txt", "w", encoding="utf-8") as handle:
            handle.write("Future Leak | imported topic\n")
        self.api.import_legacy_topics_file()
        self.api.import_legacy_topics_file()
        rows = self._rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["channel_name"], "Future Leak")
        self.assertEqual(rows[0]["topic"], "imported topic")
        with open("topics.txt", "r", encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "")


    def test_public_interest_topics_are_rejected_before_queue_persistence(self):
        with self.assertRaisesRegex(ValueError, "public_interest_topic_not_supported_for_shorts"):
            self.api.enqueue_topic("Future Leak | Murder investigation", source="test")
        self.assertEqual(self._rows(), [])

    def test_manual_create_endpoint_rejects_public_interest_topic(self):
        request = self.api.CreateReq(channel_name="Future Leak", topic="Murder investigation")
        with self.assertRaises(self.api.HTTPException) as raised:
            self.api.create_single(request)
        self.assertEqual(raised.exception.status_code, 400)
        self.assertEqual(raised.exception.detail, "public_interest_topic_not_supported_for_shorts")
        self.assertEqual(self._rows(), [])

    def test_bulk_queue_prevalidates_all_topics_before_writing_any(self):
        request = self.api.QueueReq(topics_text="Future Leak | safe creator topic\nFuture Leak | Murder investigation")
        with self.assertRaises(self.api.HTTPException) as raised:
            self.api.save_queue(request)
        self.assertEqual(raised.exception.status_code, 400)
        self.assertEqual(raised.exception.detail, "public_interest_topic_not_supported_for_shorts")
        self.assertEqual(self._rows(), [])

    def test_legacy_topics_import_skips_public_interest_without_blocking_safe_rows(self):
        with open("topics.txt", "w", encoding="utf-8") as handle:
            handle.write("Future Leak | safe creator topic\nFuture Leak | Murder investigation\n")
        self.api.import_legacy_topics_file()
        rows = self._rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["topic"], "safe creator topic")
        with open("topics.txt", "r", encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "")


    def test_daily_radar_skips_unclassified_and_public_interest_topics(self):
        radar_path = os.path.join(self.temp.name, "radar.db")
        radar = sqlite3.connect(radar_path)
        try:
            radar.execute("CREATE TABLE channels (name TEXT, persona TEXT)")
            radar.execute("INSERT INTO channels VALUES (?, ?)", ("Future Leak", "creator"))
            radar.execute(
                "CREATE TABLE trend_recommendations (topic TEXT, matched_channel TEXT, source_rank INTEGER, region TEXT, period_type TEXT, source_name TEXT)"
            )
            radar.executemany(
                "INSERT INTO trend_recommendations VALUES (?, ?, ?, ?, ?, ?)",
                [
                    ("Murder investigation", "Future Leak", 1, "KR", "daily", "google"),
                    ("Unclassified phrase xyz", "Future Leak", 2, "KR", "daily", "google"),
                    ("Cute cats", "Future Leak", 3, "KR", "daily", "google"),
                    ("Cute cats short candidate", "Future Leak", 4, "KR", "daily", "YouTube mostPopular KR"),
                ],
            )
            radar.commit()
        finally:
            radar.close()
        with patch.object(self.api.trend_radar, "get_scan_status", return_value={
            "status": "success", "source_summary": {
                "google": {"status": "success"},
                "YouTube mostPopular KR": {"status": "success"},
            }
        }, create=True), patch.object(
            self.api.trend_radar, "init_radar_db", side_effect=lambda: sqlite3.connect(radar_path), create=True
        ):
            queued = self.api.auto_produce_top_trends(count=10)
        # Daily radar remains discovery-only until a durable human approval is bound.
        self.assertEqual(queued, 0)
        self.assertEqual(self._rows(), [])

    def test_overview_topic_text_uses_real_newlines_for_pending_queue(self):
        self.api.enqueue_topic("Future Leak | first pending topic", source="manual")
        self.api.enqueue_topic("Money Glitch | second pending topic", source="manual")
        overview = self.api.overview()
        self.assertEqual(
            overview["topics_text"].splitlines(),
            ["Future Leak | first pending topic", "Money Glitch | second pending topic"],
        )
        # A literal backslash-n must not leak into the newline-delimited queue text.
        self.assertNotIn("\\n", overview["topics_text"])

    def test_pipeline_queue_routes_are_registered_under_their_contract_paths(self):
        registered = {
            (route.path, tuple(sorted(getattr(route, "methods", None) or [])))
            for route in self.api.app.routes
        }
        for path, method in (
            ("/api/radar/auto-produce-now", "POST"),
            ("/api/radar/toggle-auto/{enabled}", "POST"),
            ("/api/create-all", "POST"),
            ("/api/jobs/bulk-delete", "POST"),
            ("/api/radar/identity-candidates", "GET"),
        ):
            self.assertIn((path, (method,)), registered)

    def test_auto_produce_route_is_fail_closed_without_background_or_queue_work(self):
        class BackgroundTasksSpy:
            def __init__(self):
                self.calls = []

            def add_task(self, *args, **kwargs):
                self.calls.append((args, kwargs))

        background = BackgroundTasksSpy()
        response = self.api.trigger_auto_produce(background)
        self.assertFalse(response["ok"])
        self.assertFalse(response["enabled"])
        self.assertEqual(background.calls, [])
        self.assertFalse(self.api.AUTO_PRODUCE_ENABLED)
        self.assertEqual(self._rows(), [])
        for enabled in (0, 1, "1"):
            toggled = self.api.toggle_auto_produce(enabled)
            self.assertFalse(toggled["enabled"])
            self.assertFalse(self.api.AUTO_PRODUCE_ENABLED)
        self.assertEqual(self._rows(), [])

    def test_create_all_route_never_enqueues_or_creates_pipeline_jobs(self):
        result = self.api.create_all()
        self.assertFalse(result["ok"])
        self.assertFalse(result["enabled"])
        self.assertEqual(result["queued"], 0)
        self.assertEqual(self._rows(), [])
        db = self.api.get_db()
        try:
            jobs = db.execute("SELECT COUNT(*) FROM pipeline_jobs").fetchone()[0]
        finally:
            db.close()
        self.assertEqual(jobs, 0)

    def test_bulk_delete_route_skips_in_progress_and_regeneration_jobs(self):
        db = self.api.get_db()
        try:
            for title, stage in (
                ("eligible review job", "최종컨펌 대기"),
                ("eligible failed regeneration", "재제작 실패"),
                ("uploading job", "업로드 진행 중"),
                ("regenerating job", "재제작 대기"),
            ):
                db.execute(
                    "INSERT INTO pipeline_jobs (channel_name,title,script,video_path,stage,created_at) VALUES (?,?,?,?,?,?)",
                    ("Future Leak", title, "script", f"output/{title}.mp4", stage, "now"),
                )
            db.commit()
            ids = [row["id"] for row in db.execute("SELECT id FROM pipeline_jobs ORDER BY id")]
        finally:
            db.close()
        self.api.enqueue_topic("Future Leak | queued topic", source="manual")

        result = self.api.bulk_delete_jobs(self.api.BulkDelReq(job_ids=ids + [999999]))
        self.assertTrue(result["ok"])
        self.assertEqual(result["deleted"], 2)
        self.assertEqual(result["skipped"], 3)
        db = self.api.get_db()
        try:
            remaining = sorted(
                row["title"] for row in db.execute("SELECT title FROM pipeline_jobs")
            )
        finally:
            db.close()
        self.assertEqual(remaining, ["regenerating job", "uploading job"])
        # Queue rows are outside the pipeline_jobs delete contract.
        self.assertEqual(len(self._rows()), 1)

        self.assertEqual(
            self.api.bulk_delete_jobs(self.api.BulkDelReq(job_ids=[])),
            {"ok": False, "deleted": 0, "skipped": 0, "msg": "선택된 항목이 없습니다."},
        )
        with self.assertRaises(self.api.HTTPException) as invalid_ids:
            self.api.bulk_delete_jobs(self.api.BulkDelReq(job_ids=[0, 1]))
        self.assertEqual(invalid_ids.exception.status_code, 400)
        with self.assertRaises(self.api.HTTPException) as too_many:
            self.api.bulk_delete_jobs(self.api.BulkDelReq(job_ids=list(range(1, 102))))
        self.assertEqual(too_many.exception.status_code, 400)

    def test_radar_identity_candidates_route_is_loopback_only_and_validates_status(self):
        remote = types.SimpleNamespace(client=types.SimpleNamespace(host="203.0.113.10"))
        with self.assertRaises(self.api.HTTPException) as forbidden:
            self.api.get_radar_identity_candidates(remote)
        self.assertEqual(forbidden.exception.status_code, 403)

        local = types.SimpleNamespace(client=types.SimpleNamespace(host="127.0.0.1"))
        with self.assertRaises(self.api.HTTPException) as invalid:
            self.api.get_radar_identity_candidates(local, status="bogus")
        self.assertEqual(invalid.exception.status_code, 400)

        with patch.object(
            self.api.trend_radar, "get_identity_candidates",
            return_value=[{"candidate_id": "c1"}], create=True,
        ) as lookup:
            result = self.api.get_radar_identity_candidates(local, status="pending_human_review")
        self.assertEqual(result["count"], 1)
        self.assertTrue(result["review_required"])
        lookup.assert_called_once_with(status="pending_human_review", limit=100)

if __name__ == "__main__":
    unittest.main()
