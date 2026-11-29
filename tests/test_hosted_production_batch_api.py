import importlib
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
from starlette.requests import Request

USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
YOUTUBE_CHANNEL = "33333333-3333-4333-8333-333333333333"


class HostedProductionBatchApiTests(unittest.TestCase):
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
        path = f"/api/hosted/workspaces/{WORKSPACE_ID}/production-batches"
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "POST", "scheme": "https", "path": path,
            "raw_path": path.encode(), "query_string": b"", "headers": [],
            "server": ("testserver", 443), "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "owner"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def catalog(self):
        return [
            {"id": "youtube", "label": "YouTube", "adapter_ready": True, "connectable": True, "status": "ready"},
            {"id": "tiktok", "label": "TikTok", "adapter_ready": True, "connectable": True, "status": "ready"},
            {"id": "instagram", "label": "Instagram", "adapter_ready": False, "connectable": False, "status": "coming_soon"},
            {"id": "facebook", "label": "Facebook", "adapter_ready": False, "connectable": False, "status": "coming_soon"},
            {"id": "linkedin", "label": "LinkedIn", "adapter_ready": False, "connectable": False, "status": "coming_soon"},
        ]

    def build_request(self, **overrides):
        jobs = [
            self.api.HostedProductionBatchJobReq(
                channel_id=YOUTUBE_CHANNEL,
                topic=f"Unique production topic {index}",
                platform_ids=["youtube", "tiktok"],
            )
            for index in range(15)
        ]
        values = {
            "idempotency_key": "daily-batch-20261130",
            "platform_ids": ["youtube", "tiktok"],
            "jobs": jobs,
        }
        values.update(overrides)
        return self.api.HostedProductionBatchReq(**values)

    def channel_rows(self):
        return [
            {"channel_id": YOUTUBE_CHANNEL, "platform": "youtube", "is_active": True},
        ]

    def test_creates_exact_hybrid_batch_through_one_atomic_rpc(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], self.channel_rows()]
        expected = {
            "batch_id": "55555555-5555-4555-8555-555555555555",
            "job_ids": [f"{index:08d}-5555-4555-8555-555555555555" for index in range(15)],
            "job_count": 15,
            "variant_count": 30,
            "status": "queued_for_render",
            "idempotent_replay": False,
        }
        client.rpc.return_value = expected
        req = self.build_request()
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            result = self.api.hosted_create_production_batch(WORKSPACE_ID, req, self.request())

        self.assertEqual(result["batch"], expected)
        self.assertEqual(result["execution_status"], "queued_for_render")
        self.assertEqual(result["publishing_status"], "requires_human_approval")
        self.assertEqual(result["plan"]["daily_target"], 30)
        self.assertEqual(result["plan"]["original_content_count"], 15)
        self.assertEqual(result["plan"]["adapted_variant_count"], 15)
        self.assertEqual(result["plan"]["site_targets"], {"youtube": 15, "tiktok": 15})
        client.rpc.assert_called_once()
        name, payload = client.rpc.call_args.args
        self.assertEqual(name, "create_hosted_shorts_job_batch")
        self.assertEqual(payload["p_workspace_id"], WORKSPACE_ID)
        self.assertEqual(payload["p_idempotency_key"], "daily-batch-20261130")
        self.assertEqual(len(payload["p_jobs"]), 15)
        self.assertEqual(sum(len(item["platform_ids"]) for item in payload["p_jobs"]), 30)
        self.assertEqual(payload["p_plan"]["site_targets"], {"youtube": 15, "tiktok": 15})
        client.insert.assert_not_called()
        client.update.assert_not_called()

    def test_rejects_non_editor_before_channel_lookup_or_rpc(self):
        client = Mock()
        client.select.return_value = [{"role": "viewer"}]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_production_batch(WORKSPACE_ID, self.build_request(), self.request())
        self.assertEqual(raised.exception.status_code, 403)
        self.assertEqual(client.select.call_count, 1)
        client.rpc.assert_not_called()

    def test_rejects_single_platform_hybrid_execution(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        req = self.build_request(platform_ids=["youtube"])
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_production_batch(WORKSPACE_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

    def test_rejects_unready_platform_before_channel_lookup_or_rpc(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        req = self.build_request(platform_ids=["youtube", "instagram"])
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_production_batch(WORKSPACE_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

    def test_rejects_wrong_master_job_count(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        req = self.build_request(jobs=[
            self.api.HostedProductionBatchJobReq(
                channel_id=YOUTUBE_CHANNEL, topic="only one", platform_ids=["youtube", "tiktok"]
            )
        ])
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_production_batch(WORKSPACE_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

    def test_rejects_duplicate_topics_and_inexact_platform_allocation(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], self.channel_rows()]
        jobs = [
            self.api.HostedProductionBatchJobReq(
                channel_id=YOUTUBE_CHANNEL,
                topic="Duplicate topic" if index < 2 else f"Topic {index}",
                platform_ids=["youtube", "tiktok"],
            )
            for index in range(15)
        ]
        req = self.build_request(jobs=jobs)
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_production_batch(WORKSPACE_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

    def test_rejects_source_channel_not_in_job_target_set(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], self.channel_rows()]
        jobs = [
            self.api.HostedProductionBatchJobReq(
                channel_id=YOUTUBE_CHANNEL,
                topic=f"Topic {index}",
                platform_ids=["tiktok"],
            )
            for index in range(15)
        ]
        req = self.build_request(jobs=jobs)
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_production_batch(WORKSPACE_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()


if __name__ == "__main__":
    unittest.main()
