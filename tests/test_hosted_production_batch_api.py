import importlib
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
from pydantic import ValidationError
from starlette.requests import Request

from production_plan import allocate_platform_targets, build_daily_production_plan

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
            "NEXUS_HOSTED_APP_URL": "https://nexus.example.com",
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
        plan = build_daily_production_plan(["youtube", "tiktok"])
        allocations = allocate_platform_targets(plan["site_targets"], plan["original_content_count"])
        jobs = [
            self.api.HostedProductionBatchJobReq(
                channel_id=YOUTUBE_CHANNEL,
                topic=f"Unique production topic {index}",
                platform_ids=allocations[index],
            )
            for index in range(plan["original_content_count"])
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
            {"channel_id": "44444444-4444-4444-8444-444444444444", "platform": "tiktok", "is_active": True},
        ]

    def test_batch_request_schemas_accept_small_targets_with_one_per_platform(self):
        plan = build_daily_production_plan(
            ["youtube", "tiktok"], total_target=1, minimum_per_site=1,
        )
        allocations = allocate_platform_targets(plan["site_targets"], plan["original_content_count"])
        jobs = [
            self.api.HostedProductionBatchJobReq(
                channel_id=YOUTUBE_CHANNEL,
                topic="Small target schema test",
                platform_ids=allocations[index],
            )
            for index in range(plan["original_content_count"])
        ]
        batch = self.api.HostedProductionBatchReq(
            idempotency_key="small-target-batch",
            platform_ids=["youtube", "tiktok"],
            total_target=1,
            minimum_per_platform=1,
            jobs=jobs,
        )
        automatic = self.api.HostedProductionAutoBatchReq(
            idempotency_key="small-target-auto",
            platform_ids=["youtube", "tiktok"],
            total_target=1,
            minimum_per_platform=1,
        )
        self.assertEqual(batch.total_target, 1)
        self.assertEqual(batch.minimum_per_platform, 1)
        self.assertEqual(automatic.total_target, 1)
        self.assertEqual(automatic.minimum_per_platform, 1)

    def test_creates_exact_hybrid_batch_through_one_atomic_rpc(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], self.channel_rows()]
        expected = {
            "batch_id": "55555555-5555-4555-8555-555555555555",
            "job_ids": [f"{index:08d}-5555-4555-8555-555555555555" for index in range(21)],
            "job_count": 21,
            "variant_count": 30,
            "status": "queued_for_render",
            "idempotent_replay": False,
        }
        client.rpc.return_value = expected
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            result = self.api.hosted_create_production_batch(WORKSPACE_ID, self.build_request(), self.request())
        self.assertEqual(result["batch"], expected)
        self.assertEqual(result["execution_status"], "queued_for_render")
        self.assertEqual(result["publishing_status"], "requires_human_approval")
        self.assertEqual(result["plan"]["daily_target"], 30)
        self.assertEqual(result["plan"]["original_content_count"], 21)
        self.assertEqual(result["plan"]["adapted_variant_count"], 9)
        self.assertEqual(result["plan"]["site_targets"], {"youtube": 15, "tiktok": 15})
        client.rpc.assert_called_once()
        name, payload = client.rpc.call_args.args
        self.assertEqual(name, "create_hosted_shorts_job_batch")
        self.assertEqual(payload["p_workspace_id"], WORKSPACE_ID)
        self.assertEqual(payload["p_idempotency_key"], "daily-batch-20261130")
        self.assertEqual(len(payload["p_jobs"]), 21)
        self.assertEqual(sum(len(item["platform_ids"]) for item in payload["p_jobs"]), 30)
        self.assertEqual(payload["p_plan"]["site_targets"], {"youtube": 15, "tiktok": 15})
        client.insert.assert_not_called()
        client.update.assert_not_called()

    def test_batch_schema_rejects_zero_targets_and_invalid_platform_minimums(self):
        with self.assertRaises(ValidationError):
            self.build_request(total_target=0)
        with self.assertRaises(ValidationError):
            self.build_request(minimum_per_platform=0)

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

    def test_rejects_duplicate_topics(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], self.channel_rows()]
        plan = build_daily_production_plan(["youtube", "tiktok"])
        allocations = allocate_platform_targets(plan["site_targets"], plan["original_content_count"])
        jobs = [
            self.api.HostedProductionBatchJobReq(
                channel_id=YOUTUBE_CHANNEL,
                topic="Duplicate topic" if index < 2 else f"Topic {index}",
                platform_ids=allocations[index],
            )
            for index in range(plan["original_content_count"])
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_production_batch(
                    WORKSPACE_ID, self.build_request(jobs=jobs), self.request()
                )
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

    def test_allows_multiple_source_platform_channels_when_the_source_is_explicit(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [
            {"channel_id": YOUTUBE_CHANNEL, "platform": "youtube", "is_active": True},
            {"channel_id": "88888888-8888-4888-8888-888888888888", "platform": "youtube", "is_active": True},
            {"channel_id": "44444444-4444-4444-8444-444444444444", "platform": "tiktok", "is_active": True},
        ]]
        client.rpc.return_value = {
            "batch_id": "88888888-8888-4888-8888-888888888889",
            "job_ids": [],
            "job_count": 21,
            "variant_count": 30,
            "status": "queued_for_render",
            "idempotent_replay": False,
        }
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            result = self.api.hosted_create_production_batch(
                WORKSPACE_ID, self.build_request(), self.request()
            )
        self.assertEqual(result["batch"]["job_count"], 21)
        client.rpc.assert_called_once()

    def test_rejects_multiple_active_channels_for_a_non_source_target(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [
            {"channel_id": YOUTUBE_CHANNEL, "platform": "youtube", "is_active": True},
            {"channel_id": "44444444-4444-4444-8444-444444444444", "platform": "tiktok", "is_active": True},
            {"channel_id": "99999999-9999-4999-8999-999999999999", "platform": "tiktok", "is_active": True},
        ]]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_production_batch(
                    WORKSPACE_ID, self.build_request(), self.request()
                )
        self.assertEqual(raised.exception.status_code, 422)
        self.assertIn("Exactly one active target channel", raised.exception.detail)
        client.rpc.assert_not_called()

    def test_rejects_missing_active_target_channel(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [{"channel_id": YOUTUBE_CHANNEL, "platform": "youtube", "is_active": True}],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_production_batch(WORKSPACE_ID, self.build_request(), self.request())
        self.assertEqual(raised.exception.status_code, 422)
        self.assertIn("active target channel", raised.exception.detail)
        client.rpc.assert_not_called()

    def test_auto_batch_generates_trend_based_scripts_and_enqueues_one_hybrid_batch(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [],
            self.channel_rows(),
            [{
                "topic": "Previously published topic",
                "script": "A previous workspace script with distinct content " * 5,
            }],
            [],
        ]
        generated = [
            {"topic": f"Original generated angle {index}", "title": f"Unique title {index}", "script": "S" * 220}
            for index in range(21)
        ]
        expected = {
            "batch": {"batch_id": "66666666-6666-4666-8666-666666666666", "job_count": 21, "variant_count": 30},
            "plan": {"daily_target": 30},
            "execution_status": "queued_for_render",
            "publishing_status": "requires_human_approval",
        }
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()), \
             patch("hosted_trend_store.read_shared_trends", return_value={"items": [{"topic": "current trend", "region": "KR"}]}), \
             patch("local_ollama.generate_short_content_batch", return_value=generated) as generator, \
             patch.object(self.api, "hosted_create_production_batch", return_value=expected) as enqueue:
            req = self.api.HostedProductionAutoBatchReq(
                idempotency_key="auto-batch-20261130",
                platform_ids=["youtube", "tiktok"],
            )
            result = self.api.hosted_generate_production_batch(WORKSPACE_ID, req, self.request())

        self.assertEqual(result["batch"]["job_count"], 21)
        self.assertEqual(result["generation"]["provider"], "local_ollama")
        self.assertEqual(result["generation"]["source"], "public_trend_signals")
        self.assertEqual(result["generation"]["master_items"], 21)
        generator.assert_called_once()
        self.assertEqual(generator.call_args.kwargs["count"], 21)
        self.assertEqual(generator.call_args.kwargs["language"], "ko-KR")
        self.assertEqual(generator.call_args.kwargs["exclude_topics"], ["Previously published topic"])
        self.assertEqual(
            generator.call_args.kwargs["exclude_scripts"],
            ["A previous workspace script with distinct content " * 5],
        )
        enqueue.assert_called_once()
        batch_req = enqueue.call_args.args[1]
        self.assertEqual(len(batch_req.jobs), 21)
        self.assertEqual(sum(len(job.platform_ids) for job in batch_req.jobs), 30)
        self.assertTrue(all(str(job.channel_id) == YOUTUBE_CHANNEL for job in batch_req.jobs))
        self.assertIn("https://nexus.example.com", self.api.ALLOWED_UI_ORIGINS)

    def test_auto_batch_idempotent_replay_skips_local_generation(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [{
                "batch_id": "77777777-7777-4777-8777-777777777777",
                "job_ids": [YOUTUBE_CHANNEL],
                "job_count": 1,
                "variant_count": 2,
                "status": "queued_for_render",
                "plan": {"daily_target": 2},
            }],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()), \
             patch("local_ollama.generate_short_content_batch") as generator:
            req = self.api.HostedProductionAutoBatchReq(
                idempotency_key="auto-batch-replay",
                platform_ids=["youtube", "tiktok"],
            )
            result = self.api.hosted_generate_production_batch(WORKSPACE_ID, req, self.request())
        self.assertTrue(result["batch"]["idempotent_replay"])
        self.assertEqual(result["generation"]["provider"], "existing_batch")
        generator.assert_not_called()
        self.assertEqual(client.select.call_count, 2)

    def test_auto_batch_fails_closed_when_local_ollama_is_unavailable(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [],
            self.channel_rows(),
            [],
            [],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()), \
             patch("hosted_trend_store.read_shared_trends", return_value={"items": [{"topic": "current trend"}]}), \
             patch("local_ollama.generate_short_content_batch", side_effect=RuntimeError("local_ollama_not_configured")):
            req = self.api.HostedProductionAutoBatchReq(
                idempotency_key="auto-batch-no-ollama",
                platform_ids=["youtube", "tiktok"],
            )
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_generate_production_batch(WORKSPACE_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 503)



    def test_batch_parent_chunk_metadata_is_validated_and_persisted_in_plan(self):
        req = self.build_request(
            parent_request_id="a" * 24,
            parent_chunk_index=2,
            parent_chunk_count=4,
            parent_total_target=120,
        )
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], self.channel_rows()]
        client.rpc.return_value = {
            "batch_id": "99999999-9999-4999-8999-999999999999",
            "job_ids": ["1"] * 21, "job_count": 21, "variant_count": 30,
            "status": "queued_for_render", "idempotent_replay": False,
        }
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            self.api.hosted_create_production_batch(WORKSPACE_ID, req, self.request())
        plan = client.rpc.call_args.args[1]["p_plan"]
        self.assertEqual(plan["parent_request"], {
            "request_id": "a" * 24, "chunk_index": 2, "chunk_count": 4, "total_target": 120,
        })

    def test_batch_parent_chunk_metadata_rejects_incomplete_values(self):
        req = self.build_request(parent_request_id="a" * 24)
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_production_batch(WORKSPACE_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

    def test_auto_batch_accepts_large_volume_and_enqueues_resumable_chunks(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}], [], self.channel_rows(), [],
            [], [], [],
        ]
        generated_counts = []
        def generate(*, trend_seeds, exclude_topics, exclude_scripts, count, language):
            generated_counts.append(count)
            offset = sum(generated_counts[:-1])
            return [
                {"topic": f"Large request topic {offset + index}", "title": f"Large title {offset + index}", "script": "S" * 220}
                for index in range(count)
            ]
        def enqueue(workspace_id, batch_req, request):
            return {"batch": {
                "batch_id": f"batch-{len(enqueued) + 1}",
                "job_count": len(batch_req.jobs),
                "variant_count": batch_req.total_target,
                "status": "queued_for_render",
                "idempotent_replay": False,
            }, "plan": {}, "execution_status": "queued_for_render", "publishing_status": "requires_human_approval"}
        enqueued = []
        def record_enqueue(workspace_id, batch_req, request):
            enqueued.append(batch_req)
            return enqueue(workspace_id, batch_req, request)
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()), \
             patch("hosted_trend_store.read_shared_trends", return_value={"items": [{"topic": "current trend"}]}), \
             patch("local_ollama.generate_short_content_batch", side_effect=generate), \
             patch.object(self.api, "hosted_create_production_batch", side_effect=record_enqueue):
            req = self.api.HostedProductionAutoBatchReq(
                idempotency_key="auto-large-volume-request",
                platform_ids=["youtube", "tiktok"],
                total_target=300,
            )
            result = self.api.hosted_generate_production_batch(WORKSPACE_ID, req, self.request())

        self.assertEqual(result["batch"]["chunk_count"], 3)
        self.assertEqual(result["batch"]["variant_count"], 300)
        self.assertEqual(result["batch"]["job_count"], 212)
        self.assertEqual(sum(generated_counts), 212)
        self.assertTrue(all(1 <= count <= 100 for count in generated_counts))
        self.assertEqual([len(item.jobs) for item in enqueued], generated_counts)
        self.assertEqual(len({item.idempotency_key for item in enqueued}), 3)
        self.assertEqual(sum(item.total_target for item in enqueued), 300)
        self.assertEqual(result["publishing_status"], "requires_human_approval")


    def test_auto_batch_applies_platform_minimum_to_parent_not_each_atomic_chunk(self):
        client = Mock()
        plan = build_daily_production_plan(
            ["youtube", "tiktok"], total_target=300, minimum_per_site=100
        )
        chunk_count = (plan["original_content_count"] + 99) // 100
        client.select.side_effect = [
            [{"role": "owner"}], [], self.channel_rows(), [], [],
            *([[]] * chunk_count),
        ]
        generated_counts, enqueued = [], []

        def generate(*, trend_seeds, exclude_topics, exclude_scripts, count, language):
            generated_counts.append(count)
            offset = sum(generated_counts[:-1])
            return [
                {"topic": f"Platform minimum topic {offset + index}",
                 "title": f"Platform minimum title {offset + index}", "script": "S" * 220}
                for index in range(count)
            ]

        def enqueue(workspace_id, batch_req, request):
            enqueued.append(batch_req)
            return {"batch": {
                "batch_id": f"minimum-{len(enqueued)}", "job_count": len(batch_req.jobs),
                "variant_count": batch_req.total_target, "status": "queued_for_render",
                "idempotent_replay": False,
            }, "plan": {}, "execution_status": "queued_for_render",
                "publishing_status": "requires_human_approval"}

        with patch.object(self.api, "_hosted_rest_client", return_value=client), \\
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()), \\
             patch("hosted_trend_store.read_shared_trends", return_value={"items": [{"topic": "current trend"}]}), \\
             patch("local_ollama.generate_short_content_batch", side_effect=generate), \\
             patch.object(self.api, "hosted_create_production_batch", side_effect=enqueue):
            req = self.api.HostedProductionAutoBatchReq(
                idempotency_key="auto-parent-platform-minimum",
                platform_ids=["youtube", "tiktok"], total_target=300,
                minimum_per_platform=100,
            )
            result = self.api.hosted_generate_production_batch(WORKSPACE_ID, req, self.request())

        self.assertEqual(result["plan"]["daily_target"], 300)
        self.assertEqual(result["batch"]["variant_count"], 300)
        self.assertEqual(result["batch"]["chunk_count"], chunk_count)
        self.assertEqual(sum(generated_counts), plan["original_content_count"])
        self.assertEqual(sum(batch.total_target for batch in enqueued), 300)
        self.assertTrue(all(1 <= len(batch.jobs) <= 100 for batch in enqueued))
        self.assertTrue(all(batch.minimum_per_platform == 1 for batch in enqueued))
        self.assertEqual(result["publishing_status"], "requires_human_approval")

    def test_auto_batch_partitions_five_thousand_outputs_without_product_ceiling(self):
        client = Mock()
        plan = build_daily_production_plan(["youtube", "tiktok"], total_target=5000)
        chunk_count = (plan["original_content_count"] + 99) // 100
        client.select.side_effect = [
            [{"role": "owner"}], [], self.channel_rows(), [], [],
            *([[]] * chunk_count),
        ]
        generated_counts, enqueued = [], []

        def generate(*, trend_seeds, exclude_topics, exclude_scripts, count, language):
            generated_counts.append(count)
            offset = sum(generated_counts[:-1])
            return [
                {"topic": f"Five-thousand request topic {offset + index}",
                 "title": f"Five-thousand title {offset + index}", "script": "S" * 220}
                for index in range(count)
            ]

        def enqueue(workspace_id, batch_req, request):
            enqueued.append(batch_req)
            return {"batch": {
                "batch_id": f"large-{len(enqueued)}", "job_count": len(batch_req.jobs),
                "variant_count": batch_req.total_target, "status": "queued_for_render",
                "idempotent_replay": False,
            }, "plan": {}, "execution_status": "queued_for_render",
                "publishing_status": "requires_human_approval"}

        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()), \
             patch("hosted_trend_store.read_shared_trends", return_value={"items": [{"topic": "current trend"}]}), \
             patch("local_ollama.generate_short_content_batch", side_effect=generate), \
             patch.object(self.api, "hosted_create_production_batch", side_effect=enqueue):
            req = self.api.HostedProductionAutoBatchReq(
                idempotency_key="auto-five-thousand-outputs",
                platform_ids=["youtube", "tiktok"], total_target=5000,
            )
            result = self.api.hosted_generate_production_batch(WORKSPACE_ID, req, self.request())

        self.assertEqual(result["batch"]["variant_count"], 5000)
        self.assertEqual(result["batch"]["chunk_count"], chunk_count)
        self.assertEqual(sum(generated_counts), plan["original_content_count"])
        self.assertTrue(all(1 <= count <= 100 for count in generated_counts))
        self.assertEqual(sum(batch.total_target for batch in enqueued), 5000)
        self.assertTrue(all(len(batch.jobs) <= 100 for batch in enqueued))
        self.assertEqual(result["publishing_status"], "requires_human_approval")

    def test_auto_batch_resume_reuses_existing_chunks_and_excludes_saved_topics(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}], [], self.channel_rows(), [],
            [{
                "batch_id": "existing-chunk",
                "job_ids": ["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"],
                "job_count": 71, "variant_count": 101, "status": "queued_for_render",
            }],
            [{"topic": "Already queued chunk topic", "script": "Previously queued script " * 8}],
            [], [],
        ]
        generation_exclusions = []
        def generate(*, trend_seeds, exclude_topics, exclude_scripts, count, language):
            generation_exclusions.append((list(exclude_topics), list(exclude_scripts), count))
            offset = sum(item[2] for item in generation_exclusions[:-1])
            return [
                {"topic": f"Resumed chunk topic {offset + index}", "title": f"Resume {offset + index}", "script": "R" * 220}
                for index in range(count)
            ]
        enqueued = []
        def enqueue(workspace_id, batch_req, request):
            enqueued.append(batch_req)
            return {"batch": {
                "batch_id": f"new-{len(enqueued)}", "job_count": len(batch_req.jobs),
                "variant_count": batch_req.total_target, "status": "queued_for_render",
                "idempotent_replay": False,
            }, "plan": {}, "execution_status": "queued_for_render", "publishing_status": "requires_human_approval"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()), \
             patch("hosted_trend_store.read_shared_trends", return_value={"items": [{"topic": "current trend"}]}), \
             patch("local_ollama.generate_short_content_batch", side_effect=generate), \
             patch.object(self.api, "hosted_create_production_batch", side_effect=enqueue):
            req = self.api.HostedProductionAutoBatchReq(
                idempotency_key="auto-resume-existing-chunk",
                platform_ids=["youtube", "tiktok"],
                total_target=300,
            )
            result = self.api.hosted_generate_production_batch(WORKSPACE_ID, req, self.request())

        self.assertEqual(result["batch"]["chunk_count"], 3)
        self.assertEqual(result["batch"]["job_count"], 212)
        self.assertEqual(result["batch"]["variant_count"], 300)
        self.assertEqual(result["generation"]["reused_chunks"], 1)
        self.assertEqual(result["generation"]["master_items"], 141)
        self.assertEqual(len(enqueued), 2)
        self.assertIn("Already queued chunk topic", generation_exclusions[0][0])
        self.assertIn("Previously queued script " * 8, generation_exclusions[0][1])

    def test_atomic_chunk_schema_has_no_arbitrary_total_output_ceiling(self):
        req = self.build_request(total_target=5000)
        self.assertEqual(req.total_target, 5000)
        self.assertLessEqual(len(req.jobs), 100)

    def test_auto_batch_total_target_has_no_arbitrary_200_output_ceiling(self):
        req = self.api.HostedProductionAutoBatchReq(
            idempotency_key="auto-batch-unbounded",
            platform_ids=["youtube", "tiktok"],
            total_target=5000,
        )
        self.assertEqual(req.total_target, 5000)


    def test_auto_batch_rejects_original_heavy_mix_that_cannot_supply_one_adaptation_per_chunk(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], []]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()), \
             patch("local_ollama.generate_short_content_batch") as generator:
            req = self.api.HostedProductionAutoBatchReq(
                idempotency_key="auto-original-heavy",
                platform_ids=["youtube", "tiktok"],
                total_target=300,
                original_share=0.9999,
            )
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_generate_production_batch(WORKSPACE_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        self.assertIn("one adapted variant per atomic chunk", raised.exception.detail)
        generator.assert_not_called()

    def test_production_plan_request_has_no_arbitrary_1000_output_ceiling(self):
        req = self.api.HostedProductionPlanReq(
            platform_ids=["youtube", "tiktok"],
            total_target=10000,
        )
        self.assertEqual(req.total_target, 10000)

    def test_production_request_progress_is_workspace_and_user_scoped(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [
            {"batch_id": "a", "job_ids": ["1", "2"], "job_count": 2, "variant_count": 3, "status": "queued_for_render", "plan": {"parent_request": {"request_id": "f" * 24, "chunk_count": 4, "total_target": 12}}},
            {"batch_id": "b", "job_ids": ["3"], "job_count": 1, "variant_count": 2, "status": "rendering", "plan": {"parent_request": {"request_id": "f" * 24, "chunk_count": 4, "total_target": 12}}},
        ]]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_get_production_batch_request(
                WORKSPACE_ID, "progress-request-key", self.request()
            )
        self.assertEqual(result["progress"]["chunks_total"], 2)
        self.assertEqual(result["progress"]["chunks_expected"], 4)
        self.assertEqual(result["progress"]["chunks_pending"], 2)
        self.assertEqual(result["progress"]["jobs_total"], 3)
        self.assertEqual(result["progress"]["variants_total"], 5)
        self.assertEqual(result["progress"]["variants_expected"], 12)
        self.assertEqual(result["status"], "rendering")
        query = client.select.call_args.args[1]
        self.assertEqual(query["workspace_id"], f"eq.{WORKSPACE_ID}")
        self.assertEqual(query["created_by"], f"eq.{USER_ID}")
        self.assertIn("like.nexus:", query["idempotency_key"])



    def test_production_request_progress_reports_completed_chunks(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [{
            "batch_id": "completed-chunk", "job_ids": ["1"], "job_count": 1,
            "variant_count": 30, "status": "completed",
            "plan": {"parent_request": {"request_id": "c" * 24, "chunk_count": 1, "total_target": 30}},
        }]]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_get_production_batch_request(
                WORKSPACE_ID, "completed-progress-key", self.request()
            )
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["progress"]["chunks_completed"], 1)

    def test_production_request_progress_paginates_past_default_rest_row_limit(self):
        parent = {"parent_request": {"request_id": "b" * 24, "chunk_count": 1001, "total_target": 30000}}
        first_page = [
            {"batch_id": f"chunk-{index}", "job_ids": [], "job_count": 1, "variant_count": 30,
             "status": "queued_for_render", "plan": parent}
            for index in range(1000)
        ]
        last_page = [{
            "batch_id": "chunk-1000", "job_ids": [], "job_count": 1, "variant_count": 30,
            "status": "queued_for_render", "plan": parent,
        }]
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], first_page, last_page]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_get_production_batch_request(
                WORKSPACE_ID, "progress-pagination-key", self.request()
            )
        self.assertEqual(result["progress"]["chunks_total"], 1001)
        self.assertEqual(result["progress"]["chunks_pending"], 0)
        self.assertEqual(result["progress"]["variants_total"], 30030)
        self.assertEqual(client.select.call_args_list[1].args[1]["offset"], "0")
        self.assertEqual(client.select.call_args_list[2].args[1]["offset"], "1000")

    def test_rejects_batch_with_incomplete_platform_allocations(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], self.channel_rows()]
        jobs = [
            self.api.HostedProductionBatchJobReq(
                channel_id=YOUTUBE_CHANNEL,
                topic=f"Topic {index}",
                platform_ids=["tiktok"],
            )
            for index in range(21)
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_production_batch(
                    WORKSPACE_ID, self.build_request(jobs=jobs), self.request()
                )
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()


if __name__ == "__main__":
    unittest.main()
