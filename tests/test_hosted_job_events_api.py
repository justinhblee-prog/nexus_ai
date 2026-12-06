import importlib
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException
from starlette.requests import Request

USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
JOB_ID = UUID("33333333-3333-4333-8333-333333333333")


class HostedJobEventsApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env_patch = patch.dict(os.environ, {"NEXUS_API_PASSWORD": "unit-test-password-12", "NEXUS_SESSION_SECRET": "s" * 48, "NEXUS_HOSTED_AUTH_ENABLED": "true", "NEXUS_SUPABASE_URL": "https://example-project.supabase.co", "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key"})
        cls.env_patch.start()
        cls.stubs = {"video_maker": types.ModuleType("video_maker"), "yt_uploader": types.ModuleType("yt_uploader"), "trend_radar": types.ModuleType("trend_radar")}
        cls.module_patch = patch.dict(sys.modules, cls.stubs)
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def request(self):
        path = f"/api/hosted/workspaces/{WORKSPACE_ID}/jobs/{JOB_ID}/events"
        return Request(
            {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": "GET",
                "scheme": "https",
                "path": path,
                "raw_path": path.encode(),
                "query_string": b"",
                "headers": [],
                "server": ("testserver", 443),
                "client": ("127.0.0.1", 12345),
                "state": {"hosted_user": {"user_id": USER_ID, "role": "authenticated"}, "hosted_access_token": "verified.user.jwt"},
            }
        )

    def client_with_job_and_events(self, events):
        client = Mock()
        client.select.side_effect = [[{"role": "editor"}], [{"job_id": str(JOB_ID)}], events]
        return client

    def test_member_receives_job_events_with_only_safe_detail_fields(self):
        client = self.client_with_job_and_events(
            [
                {
                    "event_id": "event-1",
                    "event_type": "render.failed",
                    "details": {
                        "stage": "queued",
                        "attempt": 2,
                        "error_type": "RenderQualityError",
                        "progress": 35,
                        "qa_status": "failed",
                        "qa_passed_count": 4,
                        "qa_failed_count": 2,
                        "qa_error_codes": ["h264_video", "audio_missing", "Bearer secret"],
                        "previous_phase_elapsed_ms": 1234,
                        "persisting_media_elapsed_ms": 456,
                        "total_elapsed_ms": 2345,
                        "failure_code": "h264_video,audio_missing",
                        "access_token": "must-not-leak",
                        "authorization": "Bearer must-not-leak",
                        "raw_error": "secret details",
                    },
                    "created_at": "2026-12-01T10:00:00Z",
                }
            ]
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_job_events(WORKSPACE_ID, JOB_ID, self.request(), limit=50, offset=0)
        self.assertEqual(result["items"][0]["details"], {"stage": "queued", "attempt": 2, "error_type": "RenderQualityError", "progress": 35, "qa_status": "failed", "qa_passed_count": 4, "qa_failed_count": 2, "qa_error_codes": ["h264_video", "audio_missing"], "previous_phase_elapsed_ms": 1234, "persisting_media_elapsed_ms": 456, "total_elapsed_ms": 2345, "failure_code": "h264_video,audio_missing"})
        self.assertNotIn("access_token", str(result))
        self.assertNotIn("raw_error", str(result))
        self.assertFalse(result["has_more"])
        self.assertIsNone(result["next_offset"])
        self.assertEqual(client.select.call_args_list[1].args[0], "shorts_jobs")
        event_query = client.select.call_args_list[2]
        self.assertEqual(event_query.args[0], "shorts_job_events")
        self.assertEqual(event_query.args[1]["workspace_id"], f"eq.{WORKSPACE_ID}")
        self.assertEqual(event_query.args[1]["job_id"], f"eq.{JOB_ID}")

    def test_render_duration_details_reject_invalid_values(self):
        client = self.client_with_job_and_events([{
            "event_id": "event-duration",
            "event_type": "render.completed",
            "details": {
                "previous_phase_elapsed_ms": -1,
                "persisting_media_elapsed_ms": 2592000001,
                "total_elapsed_ms": True,
                "failure_code": "Bearer secret\\n",
            },
            "created_at": "2026-12-01T10:00:00Z",
        }])
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_job_events(WORKSPACE_ID, JOB_ID, self.request(), limit=50, offset=0)
        self.assertEqual(result["items"][0]["details"], {})

    def test_event_history_uses_bounded_pagination(self):
        events = [{"event_id": f"event-{i}", "event_type": "render.progress", "details": {"progress": i}, "created_at": "2026-12-01T10:00:00Z"} for i in range(3)]
        client = self.client_with_job_and_events(events)
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_job_events(WORKSPACE_ID, JOB_ID, self.request(), limit=2, offset=4)
        query = client.select.call_args_list[2].args[1]
        self.assertEqual(query["limit"], "3")
        self.assertEqual(query["offset"], "4")
        self.assertTrue(result["has_more"])
        self.assertEqual(result["next_offset"], 6)
        self.assertEqual(len(result["items"]), 2)

    def test_missing_job_does_not_read_events(self):
        client = Mock()
        client.select.side_effect = [[{"role": "editor"}], []]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_job_events(WORKSPACE_ID, JOB_ID, self.request())
        self.assertEqual(raised.exception.status_code, 404)
        self.assertEqual(client.select.call_count, 2)

    def test_nonmember_cannot_read_job_events(self):
        client = Mock()
        client.select.return_value = []
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_job_events(WORKSPACE_ID, JOB_ID, self.request())
        self.assertEqual(raised.exception.status_code, 404)
        self.assertEqual(client.select.call_count, 1)

    def test_workspace_renders_job_event_history_control_only_for_real_jobs(self):
        html = (Path(__file__).resolve().parents[1] / "workspace.html").read_text(encoding="utf-8")
        self.assertIn("data-job-events=", html)
        self.assertIn("data-job-events-list", html)
        self.assertIn('<div data-job-events-list class="list"></div>', html)
        self.assertNotIn("data-job-events-list'+esc(j.job_id)", html)
        self.assertIn("b.closest('.item-main')?.querySelector('[data-job-events-list]')", html)
        self.assertNotIn('id="job-events-', html)
        self.assertIn("'/events?limit=50&offset=0'", html)
        self.assertIn("history=j.job_id?", html)
        self.assertIn("item.event_type", html)
        self.assertIn("phaseLabels={drafting:'작업 준비',generating:'영상 생성',quality_check:'품질 검사',persisting_media:'미디어 저장'}", html)
        self.assertIn("phaseLabel,d.stage", html)

    def test_invalid_pagination_is_rejected_before_database_access(self):
        client = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_job_events(WORKSPACE_ID, JOB_ID, self.request(), limit=101)
        self.assertEqual(raised.exception.status_code, 422)
        client.select.assert_not_called()


    def test_capacity_event_export_is_workspace_scoped_and_credential_safe(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "editor"}],
            [{
                "job_id": str(JOB_ID),
                "event_id": "event-capacity",
                "event_type": "render.completed",
                "details": {
                    "phase": "generating",
                    "total_elapsed_ms": 1200,
                    "persisting_media_elapsed_ms": 200,
                    "failure_code": "safe_code",
                    "access_token": "must-not-leak",
                    "raw_error": "private details",
                },
                "created_at": "2026-12-06T10:00:00Z",
            }],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_render_capacity_events(WORKSPACE_ID, self.request(), limit=100, offset=0)
        self.assertEqual(result["items"][0], {
            "job_id": str(JOB_ID),
            "event_id": "event-capacity",
            "event_type": "render.completed",
            "details": {"phase": "generating", "total_elapsed_ms": 1200, "persisting_media_elapsed_ms": 200, "failure_code": "safe_code"},
            "created_at": "2026-12-06T10:00:00Z",
        })
        self.assertNotIn("access_token", str(result))
        query = client.select.call_args_list[1]
        self.assertEqual(query.args[0], "shorts_job_events")
        self.assertEqual(query.args[1]["workspace_id"], f"eq.{WORKSPACE_ID}")
        self.assertEqual(query.args[1]["event_type"], "in.(render.phase,render.completed,render.failed)")

    def test_capacity_event_export_paginates_and_rejects_invalid_limits(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "editor"}],
            [{"job_id": str(JOB_ID), "event_type": "render.phase", "details": {"phase": "quality_check", "previous_phase_elapsed_ms": 250}, "created_at": "2026-12-06T10:00:00Z"}] * 3,
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_render_capacity_events(WORKSPACE_ID, self.request(), limit=2, offset=4)
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(result["items"][0]["details"], {"phase": "quality_check", "previous_phase_elapsed_ms": 250})
        self.assertTrue(result["has_more"])
        self.assertEqual(result["next_offset"], 6)
        self.assertEqual(client.select.call_args_list[1].args[1]["limit"], "3")
        invalid_client = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=invalid_client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_render_capacity_events(WORKSPACE_ID, self.request(), limit=501)
        self.assertEqual(raised.exception.status_code, 422)
        invalid_client.select.assert_not_called()

    def test_nonmember_cannot_export_capacity_events(self):
        client = Mock()
        client.select.return_value = []
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_render_capacity_events(WORKSPACE_ID, self.request())
        self.assertEqual(raised.exception.status_code, 404)
        client.select.assert_called_once()


if __name__ == "__main__":
    unittest.main()
