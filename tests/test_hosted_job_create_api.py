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
            },
        )
        client = Mock()
        client.rpc.side_effect = [
            {"job_id": "job-studio-1", "idempotent_replay": False},
            {"saved": True, "job_id": "job-studio-1"},
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "_require_workspace_member", return_value="owner"):
            result = self.api.hosted_create_job(WORKSPACE_ID, body, self.request())
        self.assertEqual(result["job"]["job_id"], "job-studio-1")
        self.assertEqual(client.rpc.call_args_list[1].args[0], "save_hosted_shorts_job_studio_settings")
        settings = client.rpc.call_args_list[1].args[1]["p_settings"]
        self.assertEqual(settings["voice_profile"], "ko-KR-InJoonNeural")
        self.assertEqual(settings["scene_plan"], ["opening shot"])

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

    def test_exact_retry_returns_existing_job_without_duplicate_creation(self):
        result, client = self.call_with_rpc_result({"job_id": "job-existing", "idempotent_replay": True})
        self.assertEqual(result["job"]["job_id"], "job-existing")
        self.assertTrue(result["idempotent_replay"])
        client.rpc.assert_called_once()

    def test_trend_endpoint_supports_weekly_market_read_model(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [], []]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "_require_workspace_member", return_value="owner"):
            result = self.api.hosted_workspace_trends(WORKSPACE_ID, self.request(), period="weekly")
        self.assertEqual(result["period_type"], "weekly")
        self.assertEqual(result["market_summary"]["KR"]["signal_count"], 0)
        self.assertFalse(result["global_ranking_available"])
        self.assertEqual(client.select.call_args_list[1].args[1]["period_type"], "eq.weekly")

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
            voice_profile="ko-KR-InJoonNeural",
            voice_rate=8,
            voice_pitch=-2,
        )
        with patch.dict(sys.modules, {"edge_tts": fake_edge_tts}), \
             patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "_require_workspace_member", return_value="editor"):
            result = asyncio.run(self.api.hosted_voice_preview(WORKSPACE_ID, body, self.request()))
        self.assertEqual(result["content_type"], "audio/mpeg")
        self.assertEqual(result["voice_profile"], "ko-KR-InJoonNeural")
        self.assertEqual(len(base64.b64decode(result["audio_base64"])), len(b"nexus-voice-preview" * 80))
        self.assertEqual(client.select.call_count, 0)

    def test_voice_preview_rejects_whitespace_only_text_before_provider_call(self):
        fake_edge_tts = types.SimpleNamespace(Communicate=Mock())
        body = self.api.HostedVoicePreviewReq(text=" \n\t ")
        client = Mock()
        with patch.dict(sys.modules, {"edge_tts": fake_edge_tts}), \\
             patch.object(self.api, "_hosted_rest_client", return_value=client), \\
             patch.object(self.api, "_require_workspace_member", return_value="editor"), \\
             patch.object(self.api.tempfile, "NamedTemporaryFile") as temp_file:
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(self.api.hosted_voice_preview(WORKSPACE_ID, body, self.request()))
        self.assertEqual(raised.exception.status_code, 422)
        fake_edge_tts.Communicate.assert_not_called()
        temp_file.assert_not_called()

    def test_voice_preview_removes_partial_temp_audio_when_provider_fails(self):
        from pathlib import Path

        created_paths = []

        class FailingCommunicate:
            def __init__(self, text, voice, rate, pitch):
                pass

            async def save(self, path):
                created_paths.append(path)
                Path(path).write_bytes(b"partial voice preview")
                raise RuntimeError("simulated provider failure")

        fake_edge_tts = types.SimpleNamespace(Communicate=FailingCommunicate)
        body = self.api.HostedVoicePreviewReq(text="NEXUS")
        client = Mock()
        with patch.dict(sys.modules, {"edge_tts": fake_edge_tts}), \\
             patch.object(self.api, "_hosted_rest_client", return_value=client), \\
             patch.object(self.api, "_require_workspace_member", return_value="editor"):
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(self.api.hosted_voice_preview(WORKSPACE_ID, body, self.request()))
        self.assertEqual(raised.exception.status_code, 502)
        self.assertEqual(len(created_paths), 1)
        self.assertFalse(Path(created_paths[0]).exists())

    def test_voice_preview_rejects_non_member_before_generating_audio(self):
        body = self.api.HostedVoicePreviewReq(text="NEXUS")
        client = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client), \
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
