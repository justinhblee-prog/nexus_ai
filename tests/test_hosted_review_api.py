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
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "POST", "scheme": "https",
            "path": f"/api/hosted/jobs/{JOB_ID}/reject",
            "raw_path": f"/api/hosted/jobs/{JOB_ID}/reject".encode(),
            "query_string": b"", "headers": [],
            "server": ("testserver", 443), "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def test_owner_can_reject_job_and_all_variants_atomically(self):
        client = Mock()
        rejected = {"job_id": str(JOB_ID), "approval_status": "rejected"}
        client.rpc.return_value = {
            "job": rejected, "decision": "reject",
            "variant_count": 2, "variant_status_sync": "complete",
        }
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_reject_job(JOB_ID, self.request())
        self.assertEqual(result, {
            "job": rejected, "variant_status_sync": "complete", "variant_count": 2,
        })
        client.rpc.assert_called_once_with("review_hosted_shorts_job", {
            "p_job_id": str(JOB_ID), "p_decision": "reject",
        })
        client.select.assert_not_called()
        client.update.assert_not_called()

    def test_owner_can_approve_job_and_all_variants_atomically(self):
        client = Mock()
        approved = {"job_id": str(JOB_ID), "approval_status": "approved"}
        client.rpc.return_value = {
            "job": approved, "decision": "approve",
            "variant_count": 2, "variant_status_sync": "complete",
        }
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_approve_job(JOB_ID, self.request())
        self.assertEqual(result["job"], approved)
        self.assertEqual(result["variant_count"], 2)
        client.rpc.assert_called_once_with("review_hosted_shorts_job", {
            "p_job_id": str(JOB_ID), "p_decision": "approve",
        })
        client.update.assert_not_called()

    def test_non_admin_is_denied_by_database_rpc(self):
        from supabase_rest import SupabaseRestError
        client = Mock()
        client.rpc.side_effect = SupabaseRestError(403, "Workspace access denied by Supabase RLS")
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_reject_job(JOB_ID, self.request())
        self.assertEqual(raised.exception.status_code, 403)
        client.update.assert_not_called()

    def test_missing_job_returns_not_found(self):
        client = Mock()
        client.rpc.return_value = {"error": "not_found"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_reject_job(JOB_ID, self.request())
        self.assertEqual(raised.exception.status_code, 404)

    def test_stale_job_state_returns_conflict_without_mutation(self):
        client = Mock()
        client.rpc.return_value = {"error": "not_reviewable"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_reject_job(JOB_ID, self.request())
        self.assertEqual(raised.exception.status_code, 409)
        client.update.assert_not_called()


if __name__ == "__main__":
    unittest.main()
