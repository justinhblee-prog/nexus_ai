"""Render queue diagnostics endpoint and bounded drain mode of the hosted worker."""
from __future__ import annotations

import importlib
import os
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import HTTPException
from starlette.requests import Request

ROOT = Path(__file__).resolve().parents[1]
USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"


def _stubs():
    return {name: types.ModuleType(name) for name in ("video_maker", "yt_uploader", "trend_radar")}


def _request(path="/api/hosted/workspaces/" + WORKSPACE_ID + "/render-queue"):
    return Request({
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": "GET", "scheme": "https", "path": path, "raw_path": path.encode(),
        "query_string": b"", "headers": [], "server": ("testserver", 443),
        "client": ("127.0.0.1", 12345),
        "state": {"hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                  "hosted_access_token": "verified.user.jwt"},
    })


class HostedRenderQueueStatusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env_patch = patch.dict(os.environ, {
            "NEXUS_API_PASSWORD": "unit-test-password-12",
            "NEXUS_SESSION_SECRET": "s" * 48,
            "NEXUS_HOSTED_AUTH_ENABLED": "true",
            "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
            "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key",
        })
        cls.env_patch.start()
        cls.module_patch = patch.dict(sys.modules, _stubs())
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def _stalled_client(self, created_minutes_ago=40, event_minutes_ago=None):
        now = datetime.now(timezone.utc)
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [{"job_id": "job-old", "topic": "AI안경", "title": "AI안경 정리",
              "created_at": (now - timedelta(minutes=created_minutes_ago)).isoformat(timespec="seconds")}],
            [] if event_minutes_ago is None else [{
                "event_type": "render.started",
                "created_at": (now - timedelta(minutes=event_minutes_ago)).isoformat(timespec="seconds"),
            }],
        ]
        client.count.return_value = 2
        return client

    def test_queue_without_worker_events_is_reported_stalled(self):
        client = self._stalled_client(created_minutes_ago=40)
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_render_queue(WORKSPACE_ID, _request())
        self.assertEqual(result["queued_count"], 2)
        self.assertTrue(result["stalled"])
        self.assertEqual(result["state"], "stalled")
        self.assertGreaterEqual(result["oldest_waiting_minutes"], 39)
        self.assertIsNone(result["last_render_event_at"])
        self.assertFalse(result["worker_seen_recently"])
        self.assertIn("hosted_worker.py --drain", result["action_hint"])
        self.assertEqual(result["oldest_queued_job_id"], "job-old")
        job_query = client.select.call_args_list[1].args[1]
        self.assertEqual(job_query["stage"], "eq.queued")
        self.assertEqual(job_query["workspace_id"], f"eq.{WORKSPACE_ID}")
        self.assertIn("render.started", client.select.call_args_list[2].args[1]["event_type"])

    def test_recent_render_event_keeps_queue_out_of_stalled_state(self):
        client = self._stalled_client(created_minutes_ago=40, event_minutes_ago=3)
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_render_queue(WORKSPACE_ID, _request())
        self.assertFalse(result["stalled"])
        self.assertEqual(result["state"], "queued")
        self.assertTrue(result["worker_seen_recently"])
        self.assertEqual(result["last_render_event_type"], "render.started")
        self.assertEqual(result["action_hint"], "")

    def test_recently_queued_job_is_not_yet_stalled_and_empty_queue_is_idle(self):
        recent = self._stalled_client(created_minutes_ago=2)
        with patch.object(self.api, "_hosted_rest_client", return_value=recent):
            result = self.api.hosted_workspace_render_queue(WORKSPACE_ID, _request())
        self.assertFalse(result["stalled"])
        self.assertEqual(result["state"], "queued")

        empty = Mock()
        empty.select.side_effect = [[{"role": "owner"}], [], []]
        empty.count.return_value = 0
        with patch.object(self.api, "_hosted_rest_client", return_value=empty):
            result = self.api.hosted_workspace_render_queue(WORKSPACE_ID, _request())
        self.assertEqual(result["state"], "empty")
        self.assertFalse(result["stalled"])
        self.assertIsNone(result["oldest_queued_at"])
        self.assertEqual(self.api.RENDER_QUEUE_STALL_MINUTES, 15)

    def test_non_member_is_rejected_before_queue_queries(self):
        client = Mock()
        client.select.return_value = []
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_render_queue(WORKSPACE_ID, _request())
        self.assertEqual(raised.exception.status_code, 404)
        client.count.assert_not_called()


class HostedWorkerDrainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # hosted_worker imports supabase_admin (requests) and video_qa lazily.
        sys.modules.pop("hosted_worker", None)
        cls.worker = importlib.import_module("hosted_worker")

    def test_parse_args_defaults_and_drain_options(self):
        args = self.worker._parse_args([])
        self.assertFalse(args.drain)
        self.assertEqual(args.max_jobs, 1)
        self.assertEqual(args.workspace_id, "")
        args = self.worker._parse_args(["--drain", "--max-jobs", "3", "--workspace-id", WORKSPACE_ID])
        self.assertTrue(args.drain)
        self.assertEqual(args.max_jobs, 3)
        self.assertEqual(args.workspace_id, WORKSPACE_ID)

    def test_drain_mode_processes_bounded_jobs_and_exits(self):
        admin = Mock()
        with patch.object(self.worker, "SupabaseAdminRestClient", return_value=admin), \
                patch.object(self.worker, "process_one_job", side_effect=["succeeded", "succeeded", False]) as process, \
                patch.dict(os.environ, {"NEXUS_HOSTED_WORKER_ENABLED": "true",
                                        "NEXUS_HOSTED_WORKER_WORKSPACE_ID": WORKSPACE_ID}):
            exit_code = self.worker.run_worker(drain=True, max_jobs=2)
        self.assertEqual(exit_code, 0)
        self.assertEqual(process.call_count, 2)
        self.assertTrue(all(call.kwargs.get("workspace_id") == WORKSPACE_ID for call in process.call_args_list))

    def test_drain_mode_stops_at_max_jobs_even_with_more_queued(self):
        admin = Mock()
        with patch.object(self.worker, "SupabaseAdminRestClient", return_value=admin), \
                patch.object(self.worker, "process_one_job", return_value="succeeded") as process, \
                patch.dict(os.environ, {"NEXUS_HOSTED_WORKER_ENABLED": "true"}):
            exit_code = self.worker.run_worker(drain=True, max_jobs=2)
        self.assertEqual(exit_code, 0)
        self.assertEqual(process.call_count, 2)
        self.assertIsNone(process.call_args.kwargs.get("workspace_id"))

    def test_drain_mode_respects_disabled_worker_switch(self):
        # A requested drain that cannot run is not a successful drain.
        with patch.dict(os.environ, {"NEXUS_HOSTED_WORKER_ENABLED": "false"}):
            self.assertEqual(self.worker.run_worker(drain=True, max_jobs=2), 2)

    def test_process_one_job_passes_optional_workspace_scope_to_claim(self):
        admin = Mock()
        admin.claim_next_shorts_job.return_value = None
        self.assertFalse(self.worker.process_one_job(admin, "worker-test", renderer=Mock(), workspace_id=WORKSPACE_ID))
        admin.claim_next_shorts_job.assert_called_once_with("worker-test", 600, 3, workspace_id=WORKSPACE_ID)
        admin2 = Mock()
        admin2.claim_next_shorts_job.return_value = None
        self.worker.process_one_job(admin2, "worker-test", renderer=Mock())
        admin2.claim_next_shorts_job.assert_called_once_with("worker-test", 600, 3)

    def test_admin_client_uses_workspace_claim_rpc_only_when_scoped(self):
        sys.path.insert(0, str(ROOT))
        from supabase_admin import SupabaseAdminRestClient
        calls = []

        def fake_call(method, path, params=None, payload=None, prefer=None):
            calls.append((method, path, payload))
            return [{"job_id": "job-1"}]

        client = SupabaseAdminRestClient(env={"NEXUS_SUPABASE_URL": "https://example.supabase.co",
                                              "NEXUS_SUPABASE_SECRET_KEY": "sb_secret_test"})
        client._call = fake_call
        job = client.claim_next_shorts_job("worker", 600, 3, workspace_id=WORKSPACE_ID)
        self.assertEqual(job["job_id"], "job-1")
        self.assertEqual(calls[-1][1], "rpc/claim_next_shorts_job_for_workspace")
        self.assertEqual(calls[-1][2]["p_workspace_id"], WORKSPACE_ID)
        client.claim_next_shorts_job("worker", 600, 3)
        self.assertEqual(calls[-1][1], "rpc/claim_next_shorts_job")
        self.assertNotIn("p_workspace_id", calls[-1][2])


if __name__ == "__main__":
    unittest.main()
