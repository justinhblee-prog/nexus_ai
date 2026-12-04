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
        cls.env_patch = patch.dict(
            os.environ,
            {
                "NEXUS_API_PASSWORD": "unit-test-password-12",
                "NEXUS_SESSION_SECRET": "s" * 48,
                "NEXUS_HOSTED_AUTH_ENABLED": "true",
                "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
                "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key",
            },
        )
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
        return Request(
            {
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
            }
        )

    def test_owner_can_reject_job_and_all_variants_atomically(self):
        client = Mock()
        rejected = {"job_id": str(JOB_ID), "approval_status": "rejected"}
        client.rpc.return_value = {
            "job": rejected,
            "decision": "reject",
            "variant_count": 2,
            "variant_status_sync": "complete",
        }
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_reject_job(JOB_ID, self.request())
        self.assertEqual(
            result,
            {
                "job": rejected,
                "variant_status_sync": "complete",
                "variant_count": 2,
            },
        )
        client.rpc.assert_called_once_with(
            "review_hosted_shorts_job",
            {
                "p_job_id": str(JOB_ID),
                "p_decision": "reject",
            },
        )
        client.select.assert_not_called()
        client.update.assert_not_called()

    def test_owner_can_approve_job_and_all_variants_atomically(self):
        client = Mock()
        approved = {"job_id": str(JOB_ID), "approval_status": "approved"}
        client.rpc.return_value = {
            "job": approved,
            "decision": "approve",
            "variant_count": 2,
            "variant_status_sync": "complete",
        }
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_approve_job(JOB_ID, self.request())
        self.assertEqual(result["job"], approved)
        self.assertEqual(result["variant_count"], 2)
        client.rpc.assert_called_once_with(
            "review_hosted_shorts_job",
            {
                "p_job_id": str(JOB_ID),
                "p_decision": "approve",
            },
        )
        client.update.assert_not_called()

    def revision_request(self):
        return self.request()

    def test_rejected_job_revision_creates_a_new_qa_cycle_with_idempotency(self):
        client = Mock()
        created = {
            "job": {"job_id": str(UUID("44444444-4444-4444-8444-444444444444")), "stage": "queued"},
            "revision_of_job_id": str(JOB_ID),
            "idempotent_replay": False,
        }
        client.rpc.return_value = created
        req = self.api.HostedJobRevisionReq(
            idempotency_key="revision-request-0001",
            topic="Revised topic",
            title="Revised title",
            script="Revised script",
        )
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "_require_workspace_member"),
        ):
            result = self.api.hosted_create_job_revision(
                "wsp_11111111-1111-4111-8111-111111111111", JOB_ID, req, self.revision_request()
            )
        self.assertEqual(result, created)
        client.rpc.assert_called_once_with(
            "create_hosted_shorts_job_revision",
            {
                "p_workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
                "p_parent_job_id": str(JOB_ID),
                "p_idempotency_key": "revision-request-0001",
                "p_topic": "Revised topic",
                "p_title": "Revised title",
                "p_script": "Revised script",
                "p_platform_ids": None,
                "p_platform_locales": {},
            },
        )

    def test_revision_refuses_non_rejected_jobs(self):
        client = Mock()
        client.rpc.return_value = {"error": "not_revisable"}
        req = self.api.HostedJobRevisionReq(
            idempotency_key="revision-request-0002",
            topic="Revised topic",
        )
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "_require_workspace_member"),
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_job_revision(
                    "wsp_11111111-1111-4111-8111-111111111111", JOB_ID, req, self.revision_request()
                )
        self.assertEqual(raised.exception.status_code, 409)

    def test_revision_idempotency_conflict_is_reported_as_conflict(self):
        client = Mock()
        client.rpc.return_value = {"error": "revision_idempotency_conflict"}
        req = self.api.HostedJobRevisionReq(
            idempotency_key="revision-request-0003",
            topic="Revised topic",
        )
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "_require_workspace_member"),
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_job_revision(
                    "wsp_11111111-1111-4111-8111-111111111111", JOB_ID, req, self.revision_request()
                )
        self.assertEqual(raised.exception.status_code, 409)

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
