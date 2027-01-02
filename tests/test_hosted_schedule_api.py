import importlib
import os
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch
from uuid import UUID

from fastapi import HTTPException
from starlette.requests import Request


USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
JOB_ID = UUID("33333333-3333-4333-8333-333333333333")
SCHEDULE_ID = UUID("44444444-4444-4444-8444-444444444444")


class HostedScheduleApiTests(unittest.TestCase):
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
        cls.stubs = {
            "video_maker": types.ModuleType("video_maker"),
            "yt_uploader": types.ModuleType("yt_uploader"),
            "trend_radar": types.ModuleType("trend_radar"),
        }
        cls.module_patch = patch.dict(sys.modules, cls.stubs)
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def request(self, method="POST", path=None):
        path = path or f"/api/hosted/workspaces/{WORKSPACE_ID}/jobs/{JOB_ID}/schedule"
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": method, "scheme": "https", "path": path,
            "raw_path": path.encode(), "query_string": b"", "headers": [],
            "server": ("testserver", 443), "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def test_owner_can_schedule_only_approved_private_job(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [{
                "job_id": str(JOB_ID), "workspace_id": WORKSPACE_ID,
                "stage": "approved", "approval_status": "approved",
                "privacy_status": "private",
            }],
            [{"role": "owner"}],
        ]
        scheduled = {"schedule_id": str(SCHEDULE_ID), "status": "scheduled"}
        client.insert.return_value = [scheduled]
        requested_time = datetime.now(timezone.utc) + timedelta(days=2)
        req = self.api.HostedScheduleCreateReq(scheduled_at=requested_time)
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_schedule_approved_job(
                WORKSPACE_ID, JOB_ID, req, self.request()
            )
        self.assertEqual(result, {"schedule": scheduled, "execution_enabled": False})
        client.insert.assert_called_once()
        self.assertEqual(client.insert.call_args.args[0], "shorts_job_schedules")
        self.assertEqual(client.insert.call_args.args[1]["created_by"], USER_ID)

    def test_unapproved_job_cannot_be_scheduled(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [{
                "job_id": str(JOB_ID), "workspace_id": WORKSPACE_ID,
                "stage": "review_pending", "approval_status": "pending",
                "privacy_status": "private",
            }],
        ]
        req = self.api.HostedScheduleCreateReq(
            scheduled_at=datetime.now(timezone.utc) + timedelta(days=1)
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_schedule_approved_job(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 409)
        client.insert.assert_not_called()

    def test_explicit_public_visibility_job_can_be_scheduled(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [{
                "job_id": str(JOB_ID), "workspace_id": WORKSPACE_ID,
                "stage": "approved", "approval_status": "approved",
                "privacy_status": "public",
            }],
            [{"role": "owner"}],
        ]
        scheduled = {"schedule_id": str(SCHEDULE_ID), "status": "scheduled"}
        client.insert.return_value = [scheduled]
        req = self.api.HostedScheduleCreateReq(
            scheduled_at=datetime.now(timezone.utc) + timedelta(days=1)
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_schedule_approved_job(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(result, {"schedule": scheduled, "execution_enabled": False})
        client.insert.assert_called_once()

    def test_unknown_visibility_job_cannot_be_scheduled(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [{
                "job_id": str(JOB_ID), "workspace_id": WORKSPACE_ID,
                "stage": "approved", "approval_status": "approved",
                "privacy_status": "everyone",
            }],
        ]
        req = self.api.HostedScheduleCreateReq(
            scheduled_at=datetime.now(timezone.utc) + timedelta(days=1)
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_schedule_approved_job(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 409)
        client.insert.assert_not_called()

    def test_naive_datetime_is_rejected(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        req = self.api.HostedScheduleCreateReq(scheduled_at=datetime.now() + timedelta(days=1))
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_schedule_approved_job(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.insert.assert_not_called()

    def test_editor_cannot_schedule(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "editor"}],
            [{
                "job_id": str(JOB_ID), "workspace_id": WORKSPACE_ID,
                "stage": "approved", "approval_status": "approved",
                "privacy_status": "private",
            }],
            [{"role": "editor"}],
        ]
        req = self.api.HostedScheduleCreateReq(
            scheduled_at=datetime.now(timezone.utc) + timedelta(days=1)
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_schedule_approved_job(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 403)
        client.insert.assert_not_called()

    def test_owner_can_reschedule_only_active_schedule(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        updated = {"schedule_id": str(SCHEDULE_ID), "status": "scheduled"}
        client.update.return_value = [updated]
        req = self.api.HostedScheduleUpdateReq(
            scheduled_at=datetime.now(timezone.utc) + timedelta(days=3)
        )
        path = f"/api/hosted/workspaces/{WORKSPACE_ID}/schedules/{SCHEDULE_ID}"
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_reschedule_job(WORKSPACE_ID, SCHEDULE_ID, req, self.request("PATCH", path))
        self.assertEqual(result, {"schedule": updated, "execution_enabled": False})
        self.assertEqual(client.update.call_args.args[0], "shorts_job_schedules")
        self.assertEqual(client.update.call_args.args[1]["status"], "eq.scheduled")

    def test_owner_can_cancel_only_active_schedule(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        cancelled = {"schedule_id": str(SCHEDULE_ID), "status": "cancelled"}
        client.update.return_value = [cancelled]
        path = f"/api/hosted/workspaces/{WORKSPACE_ID}/schedules/{SCHEDULE_ID}"
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_cancel_job_schedule(WORKSPACE_ID, SCHEDULE_ID, self.request("DELETE", path))
        self.assertEqual(result, {"schedule": cancelled, "execution_enabled": False})
        self.assertEqual(client.update.call_args.args[0], "shorts_job_schedules")
        self.assertEqual(client.update.call_args.args[1]["status"], "eq.scheduled")

    def test_cancelled_schedule_cannot_be_changed_again(self):
        client = Mock()
        client.select.return_value = [{"role": "admin"}]
        client.update.return_value = []
        path = f"/api/hosted/workspaces/{WORKSPACE_ID}/schedules/{SCHEDULE_ID}"
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_cancel_job_schedule(WORKSPACE_ID, SCHEDULE_ID, self.request("DELETE", path))
        self.assertEqual(raised.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
