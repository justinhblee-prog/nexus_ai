import importlib
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch
from uuid import UUID

from fastapi import HTTPException
from starlette.requests import Request


USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
JOB_ID = UUID("33333333-3333-4333-8333-333333333333")


class HostedReviewApiTests(unittest.TestCase):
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

    def request(self):
        return Request({
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "https",
            "path": f"/api/hosted/jobs/{JOB_ID}/reject",
            "raw_path": f"/api/hosted/jobs/{JOB_ID}/reject".encode(),
            "query_string": b"",
            "headers": [],
            "server": ("testserver", 443),
            "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def test_owner_can_reject_review_pending_job_with_conditional_state_update(self):
        client = Mock()
        original = {
            "job_id": str(JOB_ID),
            "workspace_id": WORKSPACE_ID,
            "stage": "review_pending",
            "approval_status": "pending",
        }
        rejected = {**original, "stage": "cancelled", "approval_status": "rejected"}
        client.select.side_effect = [
            [original],
            [{"role": "owner"}],
        ]
        client.update.return_value = [rejected]
        admin = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
            result = self.api.hosted_reject_job(JOB_ID, self.request())

        self.assertEqual(result, {"job": rejected, "variant_status_sync": "complete"})
        admin.update_job_platform_variants_status.assert_called_once_with(str(JOB_ID), WORKSPACE_ID, "review_pending", "rejected")
        client.update.assert_called_once_with("shorts_jobs", {
            "job_id": f"eq.{JOB_ID}",
            "stage": "eq.review_pending",
            "approval_status": "eq.pending",
        }, {
            "approval_status": "rejected",
            "approved_by": None,
            "approved_at": None,
        })

    def test_owner_approval_synchronizes_all_review_pending_platform_variants(self):
        client = Mock()
        original = {
            "job_id": str(JOB_ID),
            "workspace_id": WORKSPACE_ID,
            "stage": "review_pending",
            "approval_status": "pending",
        }
        approved = {**original, "approval_status": "approved"}
        client.select.side_effect = [[original], [{"role": "owner"}]]
        client.update.return_value = [approved]
        admin = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
            result = self.api.hosted_approve_job(JOB_ID, self.request())
        self.assertEqual(result["job"], approved)
        self.assertEqual(result["variant_status_sync"], "complete")
        admin.update_job_platform_variants_status.assert_called_once_with(
            str(JOB_ID), WORKSPACE_ID, "review_pending", "approved"
        )

    def test_editor_cannot_reject_and_job_is_not_mutated(self):
        client = Mock()
        client.select.side_effect = [
            [{
                "job_id": str(JOB_ID),
                "workspace_id": WORKSPACE_ID,
                "stage": "review_pending",
                "approval_status": "pending",
            }],
            [{"role": "editor"}],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_reject_job(JOB_ID, self.request())
        self.assertEqual(raised.exception.status_code, 403)
        client.update.assert_not_called()

    def test_missing_job_returns_not_found(self):
        client = Mock()
        client.select.return_value = []
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_reject_job(JOB_ID, self.request())
        self.assertEqual(raised.exception.status_code, 404)
        client.update.assert_not_called()

    def test_stale_job_state_returns_conflict_without_mutation(self):
        client = Mock()
        client.select.return_value = [{
            "job_id": str(JOB_ID),
            "workspace_id": WORKSPACE_ID,
            "stage": "approved",
            "approval_status": "approved",
        }]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_reject_job(JOB_ID, self.request())
        self.assertEqual(raised.exception.status_code, 409)
        client.update.assert_not_called()

    def test_concurrent_state_change_returns_conflict(self):
        client = Mock()
        client.select.side_effect = [
            [{
                "job_id": str(JOB_ID),
                "workspace_id": WORKSPACE_ID,
                "stage": "review_pending",
                "approval_status": "pending",
            }],
            [{"role": "admin"}],
        ]
        client.update.return_value = []
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_reject_job(JOB_ID, self.request())
        self.assertEqual(raised.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
