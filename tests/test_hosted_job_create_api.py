import importlib
import asyncio
import base64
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
        cls.stubs["trend_radar"].MARKET_REGIONS = tuple((code,) for code in ("KR", "US", "JP", "GB", "CA", "KE"))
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

    def test_studio_settings_are_saved_with_the_created_job(self):
        body = self.api.HostedJobCreateReq(
            channel_id=CHANNEL_ID,
            idempotency_key=IDEMPOTENCY_KEY,
            topic="NEXUS studio settings test",
            title="Edited title",
            script="첫 문장입니다. 둘째 문장입니다. 셋째 문장입니다. 넷째 문장입니다.",
            studio_settings={
                "voice_profile": "ko-KR-InJoonNeural", "voice_rate": 8,
                "voice_pitch": -2, "caption_style": "high_contrast",
                "caption_language": "ko-KR", "scene_plan": ["opening shot"],
                "trend_context": {
                    "region": "CA", "source_name": "Google Trends CA",
                    "source_url": "https://trends.google.com/trends/trendingsearches/daily?geo=CA",
                    "source_score": 120, "source_score_label": "Approximate traffic",
                    "source_rank": 2, "observed_at": "2026-12-02T10:00:00+00:00",
                },
            },
        )
        client = Mock()
        client.rpc.return_value = {
            "job_id": "job-studio-1", "idempotent_replay": False,
            "studio_settings_saved": True,
        }
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "_require_workspace_member", return_value="owner"):
            result = self.api.hosted_create_job(WORKSPACE_ID, body, self.request())
        self.assertEqual(result["job"]["job_id"], "job-studio-1")
        client.rpc.assert_called_once()
        self.assertEqual(client.rpc.call_args.args[0], "create_hosted_shorts_job_with_studio_settings")
        settings = client.rpc.call_args.args[1]["p_studio_settings"]
        self.assertEqual(settings["voice_profile"], "ko-KR-InJoonNeural")
        self.assertEqual(settings["scene_plan"], ["opening shot"])
        self.assertEqual(settings["trend_context"]["region"], "CA")
        self.assertEqual(settings["trend_context"]["source_name"], "Google Trends CA")
        self.assertEqual(settings["trend_context"]["source_rank"], 2)

    def test_invalid_voice_settings_are_rejected_before_job_creation(self):
        body = self.api.HostedJobCreateReq(
            channel_id=CHANNEL_ID, idempotency_key=IDEMPOTENCY_KEY,
            topic="Invalid voice", studio_settings={"voice_profile": "unsupported-voice"},
        )
        client = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "_require_workspace_member", return_value="owner"):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_job(WORKSPACE_ID, body, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

    def test_invalid_trend_context_region_or_unsafe_source_is_rejected(self):
        for context in (
            {"region": "XX", "source_name": "Unknown"},
            {"region": "CA", "source_url": "javascript:alert(1)"},
            {"region": "CA", "source_url": "https://user:secret@example.test/story"},
            {"region": "CA", "source_url": "https://example.test:bad/story"},
            {"region": "CA", "source_url": "https://example.test\\\\@attacker.test/story"},
            {"region": "CA", "source_url": "https://example.test/story with spaces"},
        ):
            body = self.api.HostedJobCreateReq(
                channel_id=CHANNEL_ID, idempotency_key=IDEMPOTENCY_KEY,
                topic="Invalid trend context",
                studio_settings={"trend_context": context},
            )
            client = Mock()
            with patch.object(self.api, "_hosted_rest_client", return_value=client), \
                 patch.object(self.api, "_require_workspace_member", return_value="owner"):
                with self.assertRaises(HTTPException) as raised:
                    self.api.hosted_create_job(WORKSPACE_ID, body, self.request())
            self.assertEqual(raised.exception.status_code, 422)
            client.rpc.assert_not_called()

    def test_approve_and_reject_use_atomic_human_review_rpc(self):
        job_id = UUID("44444444-4444-4444-8444-444444444444")
        for decision, handler in (
            ("approve", self.api.hosted_approve_job),
            ("reject", self.api.hosted_reject_job),
        ):
            client = Mock()
            client.rpc.return_value = {
                "job": {"job_id": str(job_id), "approval_status": "approved" if decision == "approve" else "rejected"},
                "variant_count": 2,
                "variant_status_sync": "complete",
            }
            with patch.object(self.api, "_hosted_rest_client", return_value=client):
                result = handler(job_id, self.request())
            client.rpc.assert_called_once_with("review_hosted_shorts_job", {
                "p_job_id": str(job_id), "p_decision": decision,
            })
            self.assertEqual(result["variant_count"], 2)
            self.assertEqual(result["variant_status_sync"], "complete")

    def test_human_review_rejects_jobs_not_waiting_for_final_review(self):
        job_id = UUID("55555555-5555-4555-8555-555555555555")
        client = Mock()
        client.rpc.return_value = {"error": "not_reviewable"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_approve_job(job_id, self.request())
        self.assertEqual(raised.exception.status_code, 409)

    def test_exact_retry_returns_existing_job_without_duplicate_creation(self):
        result, client = self.call_with_rpc_result({"job_id": "job-existing", "idempotent_replay": True})
        self.assertEqual(result["job"]["job_id"], "job-existing")
        self.assertTrue(result["idempotent_replay"])
        client.rpc.assert_called_once()

    def test_trend_endpoint_supports_weekly_market_read_model(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [], [], []]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "_require_workspace_member", return_value="owner"):
            result = self.api.hosted_workspace_trends(WORKSPACE_ID, self.request(), period="weekly")
        self.assertEqual(result["period_type"], "weekly")
        self.assertEqual(result["market_summary"]["KR"]["signal_count"], 0)
        self.assertFalse(result["global_ranking_available"])
        self.assertEqual(client.select.call_args_list[1].args[1]["period_type"], "eq.weekly")

    def test_trend_endpoint_fills_only_missing_markets_from_on_demand_public_feeds(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [{
                "region": "KR", "topic": "Stored KR trend", "source_name": "Google News KR",
                "rank_no": 1, "stale": False,
            }],
            [{"status": "success", "source_summary": {}}],
            [],
        ]
        snapshot = {
            "items": [
                {"region": "KR", "topic": "Fallback KR trend", "source_name": "Google Trends KR"},
                {"region": "US", "topic": "Fallback US trend", "source_name": "Google Trends US", "stale": False},
                {"region": "JP", "topic": "Fallback JP trend", "source_name": "Google Trends JP", "stale": False},
            ],
            "market_summary": {
                "KR": {"signal_count": 1, "source_count": 1},
                "US": {"signal_count": 1, "source_count": 1},
                "JP": {"signal_count": 1, "source_count": 1},
                "GB": {"signal_count": 0, "source_count": 0},
            },
            "scan": {"status": "partial"},
        }
        with patch.dict(os.environ, {"NEXUS_TREND_ON_DEMAND_ENABLED": "true"}), \
             patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "trend_radar", create=True) as radar, \
             patch.object(self.api, "read_shared_trends", return_value={
                 "items": [{"region": "KR", "topic": "Stored KR trend", "stale": False}],
                 "market_summary": {
                     "KR": {"signal_count": 1, "stale_signal_count": 0},
                     "US": {"signal_count": 0, "stale_signal_count": 0},
                     "JP": {"signal_count": 0, "stale_signal_count": 0},
                     "GB": {"signal_count": 0, "stale_signal_count": 0},
                 },
                 "scan": {"status": "success"},
             }):
            radar.fetch_public_trend_snapshot.return_value = snapshot
            result = self.api.hosted_workspace_trends(WORKSPACE_ID, self.request(), period="daily")
        topics = [item["topic"] for item in result["items"]]
        self.assertIn("Stored KR trend", topics)
        self.assertNotIn("Fallback KR trend", topics)
        self.assertIn("Fallback US trend", topics)
        self.assertIn("Fallback JP trend", topics)
        self.assertEqual(result["fallback_regions"], ["JP", "US"])
        self.assertEqual(result["scope"], "mixed_shared_and_on_demand_public_feeds")
        self.assertEqual(result["market_summary"]["KR"]["signal_count"], 1)
        radar.fetch_public_trend_snapshot.assert_called_once_with(period_type="daily")

    def test_trend_fallback_preserves_successful_empty_market_coverage(self):
        client = Mock()
        snapshot = {
            "items": [],
            "market_summary": {
                "KR": {
                    "signal_count": 0, "source_count": 0,
                    "successful_source_count": 2, "failed_source_count": 0,
                    "coverage_status": "scanned_no_signals",
                },
                "US": {
                    "signal_count": 0, "source_count": 0,
                    "successful_source_count": 0, "failed_source_count": 2,
                    "coverage_status": "source_failed",
                },
            },
            "scan": {"status": "partial", "successful_sources": 2, "failed_sources": 2},
        }
        with patch.dict(os.environ, {"NEXUS_TREND_ON_DEMAND_ENABLED": "true"}), \
             patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "trend_radar", create=True) as radar, \
             patch.object(self.api, "read_shared_trends", return_value={
                 "items": [],
                 "market_summary": {
                     "KR": {"signal_count": 0, "stale_signal_count": 0, "fresh_signal_count": 0},
                     "US": {"signal_count": 0, "stale_signal_count": 0, "fresh_signal_count": 0},
                 },
                 "country_coverage": [
                     {"region": "KR", "name": "대한민국", "coverage_status": "not_observed", "signal_count": 0},
                     {"region": "US", "name": "미국", "coverage_status": "not_observed", "signal_count": 0},
                 ],
                 "scan": {"status": "success"},
                 "scope": "shared_public_signals",
             }):
            radar.fetch_public_trend_snapshot.return_value = snapshot
            result = self.api.hosted_workspace_trends(WORKSPACE_ID, self.request(), period="daily")

        self.assertEqual(result["items"], [])
        self.assertEqual(result["market_summary"]["KR"]["coverage_status"], "scanned_no_signals")
        self.assertEqual(result["market_summary"]["US"]["coverage_status"], "source_failed")
        coverage_by_region = {item["region"]: item for item in result["country_coverage"]}
        self.assertEqual(coverage_by_region["KR"]["coverage_status"], "scanned_no_signals")
        self.assertEqual(coverage_by_region["US"]["coverage_status"], "source_failed")
        self.assertEqual(result["fallback_scanned_regions"], ["KR", "US"])
        self.assertEqual(result["fallback_scan"]["status"], "partial")

    def test_trend_fallback_uses_full_market_summary_not_visible_page(self):
        client = Mock()
        snapshot = {
            "items": [
                {"region": "JP", "topic": f"JP fallback {i}", "rank_no": i + 1}
                for i in range(30)
            ] + [{"region": "GB", "topic": "GB fallback", "rank_no": 1}],
            "market_summary": {"JP": {"signal_count": 30, "source_count": 1}, "GB": {"signal_count": 1, "source_count": 1}},
            "scan": {"status": "partial"},
        }
        shared_items = [
            {"region": "KR", "topic": f"KR stored {i}", "stale": False}
            for i in range(100)
        ]
        shared_summary = {
            "KR": {"signal_count": 100, "stale_signal_count": 0, "fresh_signal_count": 100},
            "US": {"signal_count": 2, "stale_signal_count": 0, "fresh_signal_count": 2},
            "JP": {"signal_count": 0, "stale_signal_count": 0, "fresh_signal_count": 0},
            "GB": {"signal_count": 0, "stale_signal_count": 0, "fresh_signal_count": 0},
        }
        with patch.dict(os.environ, {"NEXUS_TREND_ON_DEMAND_ENABLED": "true"}), \
             patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "trend_radar", create=True) as radar, \
             patch.object(self.api, "read_shared_trends", return_value={
                 "items": shared_items, "market_summary": shared_summary,
                 "scan": {"status": "success"}, "scope": "shared_public_signals",
             }):
            radar.fetch_public_trend_snapshot.return_value = snapshot
            result = self.api.hosted_workspace_trends(WORKSPACE_ID, self.request(), period="daily")
        self.assertEqual(result["fallback_regions"], ["GB", "JP"])
        self.assertEqual(result["market_summary"]["US"]["signal_count"], 2)
        self.assertNotIn("US", [item.get("region") for item in result["items"] if item.get("scope") == "on_demand_public_feeds"])
        self.assertEqual(len(result["items"]), 100)
        self.assertEqual(sum(item.get("scope") == "on_demand_public_feeds" for item in result["items"]), 26)
        self.assertEqual(sum(item.get("scope") == "shared_public_signals" for item in result["items"]), 74)

    def test_trend_endpoint_rejects_unsupported_period(self):
        client = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "_require_workspace_member", return_value="owner"):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_workspace_trends(WORKSPACE_ID, self.request(), period="monthly")
        self.assertEqual(raised.exception.status_code, 422)
        client.select.assert_not_called()

    def test_reusing_key_for_different_payload_returns_conflict(self):
        client = Mock()
        client.rpc.return_value = {"error": "idempotency_conflict"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "_require_workspace_member", return_value="owner"):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_job(WORKSPACE_ID, self.request_body(), self.request())
        self.assertEqual(raised.exception.status_code, 409)

    def test_voice_preview_generates_ephemeral_audio_for_workspace_member(self):
        class FakeCommunicate:
            def __init__(self, text, voice, rate, pitch):
                self.args = (text, voice, rate, pitch)

            async def save(self, path):
                from pathlib import Path
                Path(path).write_bytes(b"nexus-voice-preview" * 80)

        fake_edge_tts = types.SimpleNamespace(Communicate=FakeCommunicate)
        client = Mock()
        body = self.api.HostedVoicePreviewReq(
            text="NEXUS 음성 미리듣기 테스트",
            external_tts_consent=True,
            voice_profile="ko-KR-InJoonNeural",
            voice_rate=8,
            voice_pitch=-2,
        )
        with patch.dict(os.environ, {"NEXUS_EXTERNAL_TTS_ENABLED": "true"}), \
             patch.dict(sys.modules, {"edge_tts": fake_edge_tts}), \
             patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "_require_workspace_member", return_value="editor"):
            result = asyncio.run(self.api.hosted_voice_preview(WORKSPACE_ID, body, self.request()))
        self.assertEqual(result["content_type"], "audio/mpeg")
        self.assertEqual(result["voice_profile"], "ko-KR-InJoonNeural")
        self.assertEqual(len(base64.b64decode(result["audio_base64"])), len(b"nexus-voice-preview" * 80))
        self.assertEqual(client.select.call_count, 0)

    def test_voice_preview_requires_explicit_external_tts_consent_before_provider_call(self):
        body = self.api.HostedVoicePreviewReq(text="NEXUS")
        with patch.dict(os.environ, {"NEXUS_EXTERNAL_TTS_ENABLED": "true"}), \
             patch.object(self.api, "_hosted_rest_client") as client:
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(self.api.hosted_voice_preview(WORKSPACE_ID, body, self.request()))
        self.assertEqual(raised.exception.status_code, 403)
        client.assert_not_called()

    def test_voice_preview_requires_server_opt_in_even_after_user_consent(self):
        body = self.api.HostedVoicePreviewReq(text="NEXUS", external_tts_consent=True)
        with patch.dict(os.environ, {"NEXUS_EXTERNAL_TTS_ENABLED": "false"}), \
             patch.object(self.api, "_hosted_rest_client", return_value=Mock()), \
             patch.object(self.api, "_require_workspace_member", return_value="editor"):
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(self.api.hosted_voice_preview(WORKSPACE_ID, body, self.request()))
        self.assertEqual(raised.exception.status_code, 503)

    def test_voice_preview_rejects_non_member_before_generating_audio(self):
        body = self.api.HostedVoicePreviewReq(text="NEXUS", external_tts_consent=True)
        client = Mock()
        with patch.dict(os.environ, {"NEXUS_EXTERNAL_TTS_ENABLED": "true"}), \
             patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "_require_workspace_member", side_effect=HTTPException(status_code=404)):
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(self.api.hosted_voice_preview(WORKSPACE_ID, body, self.request()))
        self.assertEqual(raised.exception.status_code, 404)

    def test_voice_preview_schema_bounds_text_voice_rate_and_pitch(self):
        invalid = [
            {"text": ""},
            {"text": "x" * 501},
            {"text": "NEXUS", "voice_profile": "unsupported-voice"},
            {"text": "NEXUS", "voice_rate": 31},
            {"text": "NEXUS", "voice_pitch": -11},
        ]
        for payload in invalid:
            with self.subTest(payload=payload), self.assertRaises(ValidationError):
                self.api.HostedVoicePreviewReq(**payload)

    def test_short_or_malformed_idempotency_keys_are_rejected_by_request_schema(self):
        for value in ("short", "bad key with spaces", "bad/key/value"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                self.request_body(value)


if __name__ == "__main__":
    unittest.main()
