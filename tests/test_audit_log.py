import json
import os
import tempfile
import unittest
from datetime import datetime

from audit_log import get_ops_metrics, list_events, record_event


class AuditLogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp.name, "data", "test.db")

    def tearDown(self):
        self.temp.cleanup()

    def test_event_is_persisted_and_payload_round_trips(self):
        event_id = record_event(
            "queue.enqueued",
            entity_type="topic_queue",
            entity_id=17,
            payload={"source": "api", "count": 2},
            db_path=self.db_path,
            occurred_at="2026-11-26T12:00:00",
        )
        self.assertGreater(event_id, 0)
        events = list_events(self.db_path)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event_type"], "queue.enqueued")
        self.assertEqual(events[0]["entity_id"], "17")
        self.assertEqual(events[0]["payload"], {"count": 2, "source": "api"})

    def test_event_filter_and_limit_are_applied(self):
        record_event("render.started", db_path=self.db_path)
        record_event("render.completed", db_path=self.db_path)
        record_event("render.completed", db_path=self.db_path)
        self.assertEqual(len(list_events(self.db_path, limit=1)), 1)
        self.assertEqual(len(list_events(self.db_path, event_type="render.completed")), 2)

    def test_metrics_cover_existing_queue_scheduler_and_pipeline_tables(self):
        import sqlite3

        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.executescript("""
            CREATE TABLE topic_queue(status TEXT, created_at TEXT);
            INSERT INTO topic_queue VALUES
                ('pending', '2026-11-26T10:00:00'), ('running', '2026-11-26T11:00:00'),
                ('pending', '2026-11-26T12:00:00');
            CREATE TABLE scheduler_runs(status TEXT);
            INSERT INTO scheduler_runs VALUES ('completed');
            CREATE TABLE pipeline_jobs(stage TEXT);
            INSERT INTO pipeline_jobs VALUES ('최종컨펌 대기'), ('업로드 완료(비공개)');
            CREATE TABLE source_health(source_name TEXT, region TEXT, last_attempt_at TEXT,
                last_success_at TEXT, last_status TEXT, item_count INTEGER,
                consecutive_failures INTEGER, last_error TEXT);
            INSERT INTO source_health VALUES ('Google News KR', 'KR', '2026-11-26T12:00:00',
                '2026-11-26T12:00:00', 'success', 8, 0, NULL);
            INSERT INTO source_health VALUES ('BBC News', 'GB', '2026-11-26T12:00:00',
                NULL, 'failed', 0, 2,
                'request failed Authorization: Bearer source-health-secret and access_token=url-secret');
            CREATE TABLE radar_scans (
                id INTEGER PRIMARY KEY, period_type TEXT, started_at TEXT, completed_at TEXT,
                status TEXT, item_count INTEGER, successful_sources INTEGER, failed_sources INTEGER
            );
            INSERT INTO radar_scans VALUES
                (1, 'daily', '2026-11-26T12:00:00', '2026-11-26T12:01:00', 'partial', 18, 5, 1),
                (2, 'weekly', '2026-11-26T11:00:00', '2026-11-26T11:01:00', 'success', 30, 6, 0);
        """)
        conn.commit()
        conn.close()
        record_event("scheduler.completed", db_path=self.db_path)
        metrics = get_ops_metrics(self.db_path)
        self.assertEqual(metrics["queue_by_status"], {"pending": 2, "running": 1})
        self.assertEqual(metrics["scheduler_by_status"], {"completed": 1})
        self.assertEqual(metrics["pipeline_by_stage"], {"최종컨펌 대기": 1, "업로드 완료(비공개)": 1})
        self.assertEqual(metrics["events_last_24h"], 1)
        self.assertEqual(metrics["latest_event"]["event_type"], "scheduler.completed")
        self.assertEqual(metrics["source_health_summary"], {"success": 1, "failed": 1})
        self.assertEqual(len(metrics["sources"]), 2)
        failed_source = next(item for item in metrics["sources"] if item["source_name"] == "BBC News")
        self.assertNotIn("source-health-secret", failed_source["last_error"])
        self.assertNotIn("url-secret", failed_source["last_error"])
        self.assertTrue(any(marker in failed_source["last_error"] for marker in ("[REDACTED]", "***")))
        self.assertEqual(metrics["radar_scans"]["daily"]["status"], "partial")
        self.assertEqual(metrics["radar_scans"]["weekly"]["item_count"], 30)
        self.assertEqual(metrics["oldest_pending_queue_created_at"], "2026-11-26T10:00:00")

    def test_inline_credentials_in_free_form_strings_are_redacted(self):
        record_event(
            "worker.failed",
            payload={
                "error": "Authorization: Bearer inline-bearer-secret-value",
                "request": "GET /callback?access_token=query-secret-value&state=public-state",
                "details": [
                    "refresh_token=refresh-secret-value",
                    "api-key: api-secret-value",
                    "Authorization: Bearer tiny",
                    "Authorization: Basic dXNlcjpwYXNz",
                    "ordinary status=completed",
                ],
            },
            db_path=self.db_path,
        )
        payload = list_events(self.db_path)[0]["payload"]
        self.assertNotIn("inline-bearer-secret-value", json.dumps(payload))
        self.assertNotIn("query-secret-value", json.dumps(payload))
        self.assertNotIn("refresh-secret-value", json.dumps(payload))
        self.assertNotIn("api-secret-value", json.dumps(payload))
        self.assertIn("public-state", payload["request"])
        self.assertEqual(payload["details"][4], "ordinary status=completed")
        with open(self.db_path, "rb") as handle:
            raw_db = handle.read()
        for secret in (
            b"inline-bearer-secret-value",
            b"query-secret-value",
            b"refresh-secret-value",
            b"api-secret-value",
            b"tiny",
            b"dXNlcjpwYXNz",
        ):
            self.assertNotIn(secret, raw_db)

    def test_invalid_event_type_is_rejected(self):
        with self.assertRaises(ValueError):
            record_event("", db_path=self.db_path)

    def test_nested_credentials_are_redacted_before_persistence(self):
        record_event(
            "worker.completed",
            payload={
                "job_id": "job-1",
                "access_token": "access-secret",
                "nested": {
                    "refreshToken": "refresh-secret",
                    "authorization": "Bearer secret",
                    "safe_status": "ok",
                },
                "items": [
                    {"api_key": "api-secret", "count": 2},
                    {"x-api-key": "header-api-secret", "bearer_token": "bearer-secret"},
                    {"session_cookie": "session-secret", "private_key_pem": "private-secret"},
                    {"session_id": "session-id-secret", "oauth_refresh_token": "oauth-secret"},
                    {"supabase_service_role_key": "role-secret", "aws_access_key_id": "aws-secret"},
                    {"safe_token_count": 3, "safe_status": "ok", "secretary_name": "Mina"},
                ],
            },
            db_path=self.db_path,
        )
        payload = list_events(self.db_path)[0]["payload"]
        self.assertEqual(payload["job_id"], "job-1")
        self.assertEqual(payload["access_token"], "[REDACTED]")
        self.assertEqual(payload["nested"]["refreshToken"], "[REDACTED]")
        self.assertEqual(payload["nested"]["authorization"], "[REDACTED]")
        self.assertEqual(payload["nested"]["safe_status"], "ok")
        self.assertEqual(payload["items"][0]["api_key"], "[REDACTED]")
        self.assertEqual(payload["items"][1]["x-api-key"], "[REDACTED]")
        self.assertEqual(payload["items"][1]["bearer_token"], "[REDACTED]")
        self.assertEqual(payload["items"][2]["session_cookie"], "[REDACTED]")
        self.assertEqual(payload["items"][2]["private_key_pem"], "[REDACTED]")
        self.assertEqual(payload["items"][3]["session_id"], "[REDACTED]")
        self.assertEqual(payload["items"][3]["oauth_refresh_token"], "[REDACTED]")
        self.assertEqual(payload["items"][4]["supabase_service_role_key"], "[REDACTED]")
        self.assertEqual(payload["items"][4]["aws_access_key_id"], "[REDACTED]")
        self.assertEqual(payload["items"][5]["safe_token_count"], 3)
        self.assertEqual(payload["items"][5]["secretary_name"], "Mina")
        with open(self.db_path, "rb") as handle:
            raw_db = handle.read()
        self.assertNotIn(b"access-secret", raw_db)
        self.assertNotIn(b"refresh-secret", raw_db)
        for secret in (
            b"header-api-secret",
            b"bearer-secret",
            b"session-secret",
            b"private-secret",
            b"session-id-secret",
            b"oauth-secret",
            b"role-secret",
            b"aws-secret",
        ):
            self.assertNotIn(secret, raw_db)


if __name__ == "__main__":
    unittest.main()
