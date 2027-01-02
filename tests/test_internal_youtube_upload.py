import asyncio
import importlib.util
import json
import os
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi import FastAPI, HTTPException


ROOT = Path(__file__).resolve().parents[1]


def _load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class InternalYoutubeUploadEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.internal = _load("internal_youtube_upload", "internal_youtube_upload.py")

    def _request(self, authorization=None):
        headers = {} if authorization is None else {"authorization": authorization}
        return SimpleNamespace(headers=headers)

    def test_registered_on_vercel_entrypoint_with_outer_gate(self):
        entrypoint = (ROOT / "vercel_entrypoint.py").read_text(encoding="utf-8")
        self.assertIn("register_internal_youtube_upload(app)", entrypoint)
        app = FastAPI()
        gate = self.internal.register_internal_youtube_upload(app)
        routes = {(route.path, tuple(sorted(route.methods or ()))) for route in app.routes}
        self.assertIn(("/api/internal/youtube-upload/run-once", ("POST",)), routes)

        async def call_next(request):
            return "passed-through"

        other = SimpleNamespace(
            url=SimpleNamespace(path="/api/hosted/session"), method="GET", headers={})
        self.assertEqual(asyncio.run(gate(other, call_next)), "passed-through")
        blocked = SimpleNamespace(
            url=SimpleNamespace(path="/api/internal/youtube-upload/run-once"),
            method="POST", headers={})
        with patch.dict(os.environ, {"NEXUS_SUPABASE_SECRET_KEY": "sb_secret_expected",
                                     "NEXUS_SUPABASE_SERVICE_ROLE_KEY": ""}):
            response = asyncio.run(gate(blocked, call_next))
        self.assertEqual(response.status_code, 401)

    def test_missing_or_wrong_bearer_is_rejected_before_any_upload(self):
        env = {"NEXUS_SUPABASE_SECRET_KEY": "sb_secret_expected", "NEXUS_SUPABASE_SERVICE_ROLE_KEY": ""}
        with patch.dict(os.environ, env):
            for authorization in (None, "Bearer wrong", "sb_secret_expected"):
                with self.assertRaises(HTTPException) as raised:
                    self.internal.internal_youtube_upload_run_once(self._request(authorization))
                self.assertEqual(raised.exception.status_code, 401)

    def test_unconfigured_server_secret_fails_closed(self):
        env = {"NEXUS_SUPABASE_SECRET_KEY": "", "NEXUS_SUPABASE_SERVICE_ROLE_KEY": ""}
        with patch.dict(os.environ, env):
            with self.assertRaises(HTTPException) as raised:
                self.internal.internal_youtube_upload_run_once(self._request("Bearer anything"))
            self.assertEqual(raised.exception.status_code, 401)

    def test_secret_and_service_role_bearers_run_worker_once(self):
        import hosted_upload_worker
        import token_vault

        env = {
            "NEXUS_SUPABASE_SECRET_KEY": "sb_secret_expected",
            "NEXUS_SUPABASE_SERVICE_ROLE_KEY": "legacy-service-role-jwt",
        }
        for bearer in ("sb_secret_expected", "legacy-service-role-jwt"):
            with patch.dict(os.environ, env), \
                    patch.object(self.internal, "SupabaseAdminRestClient", return_value=Mock()) as admin_factory, \
                    patch.object(self.internal.GoogleOAuthConfig, "from_env", return_value=Mock()), \
                    patch.object(token_vault, "validate_token_vault_config", return_value="v1"), \
                    patch.object(hosted_upload_worker, "process_one_upload", return_value=True) as process:
                result = self.internal.internal_youtube_upload_run_once(
                    self._request(f"Bearer {bearer}"))
            self.assertEqual(result, {"ok": True, "claimed": True})
            admin_factory.assert_called_once_with()
            process.assert_called_once()
            self.assertTrue(process.call_args.args[1].startswith("vercel-run-once-"))

    def test_no_eligible_job_reports_claimed_false(self):
        import hosted_upload_worker
        import token_vault

        env = {"NEXUS_SUPABASE_SECRET_KEY": "sb_secret_expected", "NEXUS_SUPABASE_SERVICE_ROLE_KEY": ""}
        with patch.dict(os.environ, env), \
                patch.object(self.internal, "SupabaseAdminRestClient", return_value=Mock()), \
                patch.object(self.internal.GoogleOAuthConfig, "from_env", return_value=Mock()), \
                patch.object(token_vault, "validate_token_vault_config", return_value="v1"), \
                patch.object(hosted_upload_worker, "process_one_upload", return_value=False):
            result = self.internal.internal_youtube_upload_run_once(
                self._request("Bearer sb_secret_expected"))
        self.assertEqual(result, {"ok": True, "claimed": False})


class YoutubeUploadDispatchScriptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dispatch = _load(
            "youtube_public_upload_dispatch", "scripts/youtube_public_upload_dispatch.py")

    def test_opaque_secret_key_is_apikey_only_and_jwt_uses_bearer(self):
        opaque = self.dispatch.supabase_headers("sb_secret_abc")
        self.assertEqual(opaque["apikey"], "sb_secret_abc")
        self.assertNotIn("Authorization", opaque)
        legacy = self.dispatch.supabase_headers("header.payload.signature")
        self.assertEqual(legacy["Authorization"], "Bearer header.payload.signature")

    def test_storage_key_matches_worker_pattern(self):
        workspace_id = "wsp_11111111-1111-4111-8111-111111111111"
        job_id = "22222222-2222-4222-8222-222222222222"
        key = self.dispatch.build_storage_key(workspace_id, job_id)
        self.assertRegex(
            key,
            r"^wsp_[0-9a-fA-F-]{36}/[0-9a-fA-F-]{36}/[0-9a-f]{32}\.mp4$")
        with self.assertRaises(self.dispatch.DispatchError):
            self.dispatch.build_storage_key("not-a-workspace", job_id)

    def test_job_payload_is_explicitly_approved_and_public(self):
        channel = {
            "channel_id": "33333333-3333-4333-8333-333333333333",
            "created_by": "44444444-4444-4444-8444-444444444444",
        }
        payload = self.dispatch.build_job_payload(
            job_id="22222222-2222-4222-8222-222222222222",
            workspace_id="wsp_11111111-1111-4111-8111-111111111111",
            channel=channel, title="제목", description="설명",
            storage_key="wsp_11111111-1111-4111-8111-111111111111/x/y.mp4",
            privacy_status="public", now_iso="2027-01-02T00:00:00+00:00")
        self.assertEqual(payload["stage"], "approved")
        self.assertEqual(payload["approval_status"], "approved")
        self.assertEqual(payload["privacy_status"], "public")
        self.assertEqual(payload["approved_by"], channel["created_by"])
        self.assertEqual(payload["script"], "설명")
        with self.assertRaises(self.dispatch.DispatchError):
            self.dispatch.build_job_payload(
                job_id="j", workspace_id="w", channel=channel, title="t",
                description="", storage_key="k", privacy_status="everyone",
                now_iso="2027-01-02T00:00:00+00:00")

    def test_manifest_is_the_committed_approval_record(self):
        manifest = json.loads((ROOT / "youtube_upload_manifest.json").read_text(encoding="utf-8"))
        for key in ("nonce", "file_url", "title", "description", "channel_name", "privacy_status"):
            self.assertTrue(str(manifest.get(key) or "").strip(), key)
        self.assertEqual(manifest["privacy_status"], "public")
        self.assertTrue(manifest["file_url"].startswith("https://"))

    def test_dispatch_manifest_is_idempotent_for_published_job(self):
        internal = _load("internal_youtube_upload", "internal_youtube_upload.py")
        admin = Mock()
        admin._call.return_value = [{
            "job_id": "22222222-2222-4222-8222-222222222222", "stage": "published",
            "privacy_status": "public", "provider_video_id": "abc123"}]
        manifest = {"nonce": "n1", "file_url": "https://example.com/a.mp4",
                    "title": "t", "channel_name": "JTRENDS", "privacy_status": "public"}
        result = internal.dispatch_manifest(
            admin=admin, manifest=manifest,
            downloader=Mock(side_effect=AssertionError("must not download again")),
            process=Mock(side_effect=AssertionError("must not upload again")))
        self.assertEqual(result["youtube_url"], "https://www.youtube.com/watch?v=abc123")
        self.assertTrue(result["ok"])

    def test_dispatch_manifest_creates_approved_public_job_once(self):
        internal = _load("internal_youtube_upload", "internal_youtube_upload.py")
        admin = Mock()
        calls = []

        def fake_call(method, path, params=None, payload=None, prefer=None, **kwargs):
            calls.append((method, path, payload))
            if path == "shorts_jobs" and method == "GET" and params.get("topic"):
                return []
            if path == "shorts_channels":
                return [{"channel_id": "33333333-3333-4333-8333-333333333333",
                         "workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
                         "connection_id": "44444444-4444-4444-8444-444444444444",
                         "created_by": "55555555-5555-4555-8555-555555555555"}]
            if path == "youtube_connections":
                return [{"connection_id": "44444444-4444-4444-8444-444444444444",
                         "status": "connected"}]
            if path == "shorts_jobs" and method == "POST":
                return [payload]
            if path == "shorts_jobs":
                return [{"job_id": payload_job_id[0], "stage": "published",
                         "privacy_status": "public", "provider_video_id": "xyz789"}]
            raise AssertionError(path)

        payload_job_id = [None]
        original = fake_call

        def tracking(method, path, params=None, payload=None, prefer=None, **kwargs):
            if path == "shorts_jobs" and method == "POST":
                payload_job_id[0] = payload["job_id"]
            return original(method, path, params=params, payload=payload, prefer=prefer)

        admin._call.side_effect = tracking
        manifest = {"nonce": "n2", "file_url": "https://example.com/a.mp4", "title": "제목",
                    "description": "설명", "channel_name": "JTRENDS", "privacy_status": "public"}
        result = internal.dispatch_manifest(
            admin=admin, manifest=manifest,
            downloader=lambda url: b"\x00\x00\x00\x18ftypmp42" + b"0" * 32,
            process=lambda: True)
        self.assertEqual(result["youtube_url"], "https://www.youtube.com/watch?v=xyz789")
        insert = [payload for method, path, payload in calls
                  if method == "POST" and path == "shorts_jobs"][0]
        self.assertEqual(insert["stage"], "approved")
        self.assertEqual(insert["approval_status"], "approved")
        self.assertEqual(insert["privacy_status"], "public")
        self.assertEqual(insert["topic"], "youtube-dispatch:n2")
        admin.upload_storage_object.assert_called_once()

    def test_dispatch_manifest_falls_back_to_manifest_url_when_storage_rejects(self):
        from supabase_admin import SupabaseAdminError

        internal = _load("internal_youtube_upload", "internal_youtube_upload.py")
        admin = Mock()
        admin.upload_storage_object.side_effect = SupabaseAdminError(
            "Rendered media could not be stored (HTTP 413: Payload too large)", 413)
        inserts = []
        job_id_holder = [None]

        def fake_call(method, path, params=None, payload=None, prefer=None, **kwargs):
            if path == "shorts_jobs" and method == "GET" and params.get("topic"):
                return []
            if path == "shorts_channels":
                return [{"channel_id": "33333333-3333-4333-8333-333333333333",
                         "workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
                         "connection_id": "44444444-4444-4444-8444-444444444444",
                         "created_by": "55555555-5555-4555-8555-555555555555"}]
            if path == "youtube_connections":
                return [{"connection_id": "44444444-4444-4444-8444-444444444444",
                         "status": "connected"}]
            if path == "shorts_jobs" and method == "POST":
                inserts.append(payload)
                job_id_holder[0] = payload["job_id"]
                return [payload]
            if path == "shorts_jobs":
                return [{"job_id": job_id_holder[0], "stage": "published",
                         "privacy_status": "public", "provider_video_id": "xyz789"}]
            raise AssertionError(path)

        admin._call.side_effect = fake_call
        manifest = {"nonce": "n3", "file_url": "https://example.com/a.mp4", "title": "제목",
                    "description": "설명", "channel_name": "JTRENDS", "privacy_status": "public"}
        result = internal.dispatch_manifest(
            admin=admin, manifest=manifest,
            downloader=lambda url: b"\x00\x00\x00\x18ftypmp42" + b"0" * 32,
            process=lambda: True)
        self.assertEqual(result["youtube_url"], "https://www.youtube.com/watch?v=xyz789")
        self.assertEqual(inserts[0]["output_storage_key"], "https://example.com/a.mp4")


    def test_vercel_function_duration_covers_one_upload(self):
        config = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
        self.assertEqual(config["functions"]["main.py"]["maxDuration"], 300)


if __name__ == "__main__":
    unittest.main()
