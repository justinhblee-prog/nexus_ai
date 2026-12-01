import importlib
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch
from uuid import UUID

from fastapi import HTTPException
from pydantic import ValidationError
from starlette.requests import Request


USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
CHANNEL_ID = UUID("33333333-3333-4333-8333-333333333333")
IDEMPOTENCY_KEY = "job-create-20261201-0001"


class HostedJobCreateIdempotencyApiTests(unittest.TestCase):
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
        path = f"/api/hosted/workspaces/{WORKSPACE_ID}/jobs"
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "POST", "scheme": "https", "path": path,
            "raw_path": path.encode(), "query_string": b"",
            "headers": [], "server": ("testserver", 443),
            "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def request_body(self, key=IDEMPOTENCY_KEY):
        return self.api.HostedJobCreateReq(
            channel_id=CHANNEL_ID,
            idempotency_key=key,
            topic="NEXUS idempotency test",
        )

    def call_with_rpc_result(self, rpc_result):
        client = Mock()
        client.rpc.return_value = rpc_result
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "_require_workspace_member", return_value="owner"):
            result = self.api.hosted_create_job(WORKSPACE_ID, self.request_body(), self.request())
        return result, client

    def test_create_passes_stable_idempotency_key_to_atomic_rpc(self):
        result, client = self.call_with_rpc_result({"job_id": "job-1", "idempotent_replay": False})
        self.assertEqual(result["job"]["job_id"], "job-1")
        self.assertFalse(result["idempotent_replay"])
        self.assertEqual(client.rpc.call_args.args[0], "create_hosted_shorts_job")
        self.assertEqual(client.rpc.call_args.args[1]["p_idempotency_key"], IDEMPOTENCY_KEY)
        self.assertEqual(client.rpc.call_args.args[1]["p_workspace_id"], WORKSPACE_ID)

    def test_exact_retry_returns_existing_job_without_duplicate_creation(self):
        result, client = self.call_with_rpc_result({"job_id": "job-existing", "idempotent_replay": True})
        self.assertEqual(result["job"]["job_id"], "job-existing")
        self.assertTrue(result["idempotent_replay"])
        client.rpc.assert_called_once()

    def test_reusing_key_for_different_payload_returns_conflict(self):
        client = Mock()
        client.rpc.return_value = {"error": "idempotency_conflict"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "_require_workspace_member", return_value="owner"):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_job(WORKSPACE_ID, self.request_body(), self.request())
        self.assertEqual(raised.exception.status_code, 409)

    def test_short_or_malformed_idempotency_keys_are_rejected_by_request_schema(self):
        for value in ("short", "bad key with spaces", "bad/key/value"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                self.request_body(value)


if __name__ == "__main__":
    unittest.main()
