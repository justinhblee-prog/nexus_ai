import importlib
import asyncio
import json
import os
import sys
import types
import unittest
import hashlib
from unittest.mock import AsyncMock, Mock, patch
from uuid import UUID

from fastapi import HTTPException
from starlette.requests import Request
from supabase_rest import SupabaseRestError
from supabase_admin import SupabaseAdminError

USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
JOB_ID = UUID("33333333-3333-4333-8333-333333333333")


class HostedStudioProjectApiTests(unittest.TestCase):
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
        path = f"/api/hosted/workspaces/{WORKSPACE_ID}/jobs/{JOB_ID}/studio-project"
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "GET", "scheme": "https", "path": path,
            "raw_path": path.encode(), "query_string": b"", "headers": [],
            "server": ("testserver", 443), "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def project(self):
        return {
            "schema_version": 1, "project_id": "project-1", "revision": 1,
            "profile": {"width": 1080, "height": 1920, "fps_num": 30, "fps_den": 1},
            "duration_ms": 60000, "language_variants": ["ko", "en", "ja"],
            "tracks": [
                {"id": "video", "kind": "video", "order": 0, "clips": []},
                {"id": "audio", "kind": "audio", "order": 1, "clips": []},
                {"id": "captions", "kind": "caption", "order": 2, "language": "ko",
                 "cues": [{"id": "cue-1", "start_ms": 0, "end_ms": 1000, "text": "안녕하세요"}]},
            ],
        }

    def test_get_loads_project_through_workspace_rpc(self):
        client = Mock()
        client.rpc.return_value = self.project()
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_studio_project_get(WORKSPACE_ID, JOB_ID, self.request())
        self.assertEqual(result["revision"], 1)
        self.assertEqual(result["project"]["project_id"], "project-1")
        client.rpc.assert_called_once_with("load_hosted_studio_project", {
            "p_workspace_id": WORKSPACE_ID, "p_job_id": str(JOB_ID),
        })

    def test_save_validates_and_persists_with_expected_revision(self):
        client = Mock()
        client.rpc.return_value = {"saved": True, "revision": 2, "project": self.project()}
        req = self.api.HostedStudioProjectSaveReq(expected_revision=1, project=self.project())
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_studio_project_save(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertTrue(result["saved"])
        args = client.rpc.call_args.args
        self.assertEqual(args[0], "save_hosted_studio_project")
        self.assertEqual(args[1]["p_expected_revision"], 1)
        self.assertEqual(args[1]["p_workspace_id"], WORKSPACE_ID)

    def test_timeline_command_uses_revision_guard_and_persists_next_revision(self):
        current = self.project()
        current["tracks"][0]["clips"] = [{
            "id": "clip-1", "asset_id": "44444444-4444-4444-8444-444444444444",
            "source_in_ms": 0, "source_out_ms": 5000,
            "timeline_start_ms": 0, "rate": 1.0,
        }]
        saved = {"saved": True, "revision": 2, "project": {**current, "revision": 2}}
        client = Mock()
        client.rpc.side_effect = [current, saved]
        req = self.api.HostedStudioTimelineCommandReq(
            expected_revision=1,
            command={"type": "move", "track_id": "video", "clip_id": "clip-1", "timeline_start_ms": 500},
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_studio_project_command(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(result["revision"], 2)
        self.assertEqual(client.rpc.call_args_list[1].args[0], "save_hosted_studio_project")
        self.assertEqual(client.rpc.call_args_list[1].args[1]["p_expected_revision"], 1)
        self.assertEqual(client.rpc.call_args_list[1].args[1]["p_document"]["tracks"][0]["clips"][0]["timeline_start_ms"], 500)


    def test_timeline_split_rebases_clip_local_keyframes_and_persists(self):
        current = self.project()
        current["tracks"][0]["clips"] = [{
            "id": "clip-1", "asset_id": "44444444-4444-4444-8444-444444444444",
            "source_in_ms": 1000, "source_out_ms": 6000,
            "timeline_start_ms": 200, "rate": 1.0,
            "keyframes": [
                {"id": "kf-left", "at_ms": 500, "property": "opacity", "value": 0.5},
                {"id": "kf-right", "at_ms": 2500, "property": "opacity", "value": 0.8},
            ],
        }]
        command = {
            "type": "split", "track_id": "video", "clip_id": "clip-1",
            "source_at_ms": 3000, "new_clip_id": "clip-2",
        }
        expected_project = self.api.apply_timeline_command(current, command)
        expected_project["revision"] = 2
        saved = {"saved": True, "revision": 2, "project": expected_project}
        client = Mock()
        client.rpc.side_effect = [current, saved]
        req = self.api.HostedStudioTimelineCommandReq(
            expected_revision=1, command=command,
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_studio_project_command(WORKSPACE_ID, JOB_ID, req, self.request())
        clips = result["project"]["tracks"][0]["clips"]
        self.assertEqual([item["id"] for item in clips], ["clip-1", "clip-2"])
        self.assertEqual(clips[0]["source_out_ms"], 3000)
        self.assertEqual(clips[1]["source_in_ms"], 3000)
        self.assertEqual(clips[1]["timeline_start_ms"], 2200)
        self.assertEqual(clips[0]["keyframes"], [
            {"id": "kf-left", "at_ms": 500, "property": "opacity", "value": 0.5},
        ])
        self.assertEqual(clips[1]["keyframes"], [
            {"id": "kf-right", "at_ms": 500, "property": "opacity", "value": 0.8},
        ])
        self.assertEqual(client.rpc.call_args_list[1].args[1]["p_expected_revision"], 1)

    def test_timeline_split_at_keyframe_boundary_respects_playback_rate(self):
        project = self.project()
        project["tracks"][0]["clips"] = [{
            "id": "clip-1", "asset_id": "44444444-4444-4444-8444-444444444444",
            "source_in_ms": 1000, "source_out_ms": 6000,
            "timeline_start_ms": 200, "rate": 2.0,
            "keyframes": [
                {"id": "kf-before", "at_ms": 999, "property": "opacity", "value": 0.4},
                {"id": "kf-boundary", "at_ms": 1000, "property": "opacity", "value": 0.6},
                {"id": "kf-after", "at_ms": 1001, "property": "opacity", "value": 0.8},
            ],
        }]
        updated = self.api.apply_timeline_command(project, {
            "type": "split", "track_id": "video", "clip_id": "clip-1",
            "source_at_ms": 3000, "new_clip_id": "clip-2",
        })
        left, right = updated["tracks"][0]["clips"]
        self.assertEqual(left["source_out_ms"], 3000)
        self.assertEqual(left["keyframes"], [
            {"id": "kf-before", "at_ms": 999, "property": "opacity", "value": 0.4},
        ])
        self.assertEqual(right["timeline_start_ms"], 1200)
        self.assertEqual(right["keyframes"], [
            {"id": "kf-boundary", "at_ms": 0, "property": "opacity", "value": 0.6},
            {"id": "kf-after", "at_ms": 1, "property": "opacity", "value": 0.8},
        ])

    def test_project_frame_rate_rejects_huge_integer_without_float_overflow(self):
        project = self.project()
        project["profile"]["fps_num"] = 10 ** 1000
        with self.assertRaises(self.api.ProjectValidationError) as raised:
            self.api.validate_project_document(project)
        self.assertEqual(str(raised.exception), "project_frame_rate_exceeds_limit")

    def test_save_enforces_limit_on_actual_compact_json_bytes(self):
        client = Mock()
        project = self.project()
        cues = []
        for index in range(600):
            start = index * 100
            cues.append({
                "id": f"large-cue-{index}",
                "start_ms": start,
                "end_ms": start + 50,
                "text": '"' * 2000,
            })
        project["tracks"][2]["cues"] = cues
        serialized_size = len(json.dumps(project, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        python_repr_size = len(str(project).encode("utf-8"))
        self.assertGreater(serialized_size, 2 * 1024 * 1024)
        self.assertLess(python_repr_size, 2 * 1024 * 1024)
        req = self.api.HostedStudioProjectSaveReq(expected_revision=1, project=project)
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_studio_project_save(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 413)
        client.rpc.assert_not_called()

    def test_save_rejects_invalid_project_before_database_access(self):
        client = Mock()
        project = self.project()
        project["tracks"][2]["cues"][0]["end_ms"] = 0
        req = self.api.HostedStudioProjectSaveReq(expected_revision=0, project=project)
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_studio_project_save(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

    def test_save_maps_revision_conflict_to_http_409(self):
        client = Mock()
        client.rpc.side_effect = SupabaseRestError(400, "Studio project revision conflict")
        req = self.api.HostedStudioProjectSaveReq(expected_revision=1, project=self.project())
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_studio_project_save(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 409)

    def test_invalid_workspace_is_rejected_before_database_access(self):
        client = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_studio_project_get("invalid", JOB_ID, self.request())
        self.assertEqual(raised.exception.status_code, 404)
        client.rpc.assert_not_called()


    def test_save_maps_render_lock_to_http_409(self):
        client = Mock()
        client.rpc.side_effect = SupabaseRestError(
            400, "Studio project is locked after approval or render handoff"
        )
        req = self.api.HostedStudioProjectSaveReq(expected_revision=1, project=self.project())
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_studio_project_save(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 409)

    def test_timeline_command_maps_concurrent_revision_conflict_to_http_409(self):
        current = self.project()
        current["tracks"][0]["clips"] = [{
            "id": "clip-1", "asset_id": "44444444-4444-4444-8444-444444444444",
            "source_in_ms": 0, "source_out_ms": 5000,
            "timeline_start_ms": 0, "rate": 1.0,
        }]
        client = Mock()
        client.rpc.side_effect = [
            current,
            SupabaseRestError(400, "Studio project revision conflict"),
        ]
        req = self.api.HostedStudioTimelineCommandReq(
            expected_revision=1,
            command={"type": "move", "track_id": "video", "clip_id": "clip-1", "timeline_start_ms": 500},
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_studio_project_command(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(client.rpc.call_count, 2)
        self.assertEqual(client.rpc.call_args.args[0], "save_hosted_studio_project")

    def test_timeline_command_maps_render_lock_to_http_409(self):
        current = self.project()
        current["tracks"][0]["clips"] = [{
            "id": "clip-1", "asset_id": "44444444-4444-4444-8444-444444444444",
            "source_in_ms": 0, "source_out_ms": 5000,
            "timeline_start_ms": 0, "rate": 1.0,
        }]
        client = Mock()
        client.rpc.side_effect = [
            current,
            SupabaseRestError(400, "Studio project is locked after approval or render handoff"),
        ]
        req = self.api.HostedStudioTimelineCommandReq(
            expected_revision=1,
            command={"type": "move", "track_id": "video", "clip_id": "clip-1", "timeline_start_ms": 500},
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_studio_project_command(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 409)


    def test_asset_upload_uses_server_side_private_storage_after_editor_and_stage_checks(self):
        client = Mock()
        client.select.side_effect = [
            [{"job_id": str(JOB_ID), "stage": "queued"}],
            [],
        ]
        client.rpc.return_value = {"asset_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"}
        admin = Mock()
        upload = Mock()
        upload.filename = "sample.mp4"
        upload.content_type = "video/mp4"
        upload.read = AsyncMock(return_value=b"\x00\x00\x00\x18ftypisom" + b"x" * 32)
        upload.close = AsyncMock()
        request = self.request()
        request.form = AsyncMock(return_value={"file": upload})
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="editor"):
                with patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
                    result = asyncio.run(self.api.hosted_studio_asset_upload(WORKSPACE_ID, JOB_ID, request))
        self.assertEqual(result["asset"]["asset_id"], "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
        self.assertEqual(result["asset"]["asset_kind"], "source_video")
        admin.upload_storage_object.assert_called_once()
        client.rpc.assert_called_once()
        self.assertEqual(client.rpc.call_args.args[0], "register_hosted_studio_asset")
        self.assertEqual(client.rpc.call_args.args[1]["p_workspace_id"], WORKSPACE_ID)
        self.assertEqual(client.rpc.call_args.args[1]["p_job_id"], str(JOB_ID))
        self.assertEqual(client.rpc.call_args.args[1]["p_asset_kind"], "source_video")
        self.assertEqual(client.rpc.call_args.args[1]["p_media_type"], "video/mp4")
        self.assertEqual(client.rpc.call_args.args[1]["p_size_bytes"], 44)
        admin.create_asset.assert_not_called()
        upload.close.assert_awaited_once()

    def test_asset_upload_cleans_storage_if_atomic_registration_rejects_locked_job(self):
        client = Mock()
        client.select.side_effect = [
            [{"job_id": str(JOB_ID), "stage": "queued"}],
            [],
        ]
        client.rpc.side_effect = SupabaseRestError(409, "job is no longer queued")
        admin = Mock()
        upload = Mock()
        upload.filename = "sample.mp4"
        upload.content_type = "video/mp4"
        upload.read = AsyncMock(return_value=bytes.fromhex("000000186674797069736f6d") + b"x" * 32)
        upload.close = AsyncMock()
        request = self.request()
        request.form = AsyncMock(return_value={"file": upload})
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="editor"):
                with patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
                    with self.assertRaises(HTTPException) as raised:
                        asyncio.run(self.api.hosted_studio_asset_upload(WORKSPACE_ID, JOB_ID, request))
        self.assertEqual(raised.exception.status_code, 409)
        admin.upload_storage_object.assert_called_once()
        admin.delete_asset.assert_called_once_with(admin.upload_storage_object.call_args.args[0])
        admin.delete_storage_object.assert_called_once_with(admin.upload_storage_object.call_args.args[0])
        upload.close.assert_awaited_once()

    def test_asset_upload_rejects_viewer_before_reading_or_storage(self):
        client = Mock()
        request = self.request()
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="viewer"):
                with patch.object(self.api, "SupabaseAdminRestClient") as admin_class:
                    with self.assertRaises(HTTPException) as raised:
                        asyncio.run(self.api.hosted_studio_asset_upload(WORKSPACE_ID, JOB_ID, request))
        self.assertEqual(raised.exception.status_code, 403)
        client.select.assert_not_called()
        admin_class.assert_not_called()

    def test_delete_asset_uses_atomic_job_scoped_rpc(self):
        asset_id = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
        storage_key = f"{WORKSPACE_ID}/{JOB_ID}/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-source.mp4"
        client = Mock()
        client.rpc.return_value = {
            "deleted": True, "cleanup_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            "cleanup_status": "pending", "storage_key": storage_key,
        }
        admin = Mock()
        admin.finish_hosted_studio_asset_cleanup.return_value = True
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="editor"):
                with patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
                    result = self.api.hosted_studio_asset_delete(
                        WORKSPACE_ID, JOB_ID, asset_id, self.request()
                    )
        self.assertTrue(result["deleted"])
        self.assertEqual(client.rpc.call_args_list[0].args[0], "delete_hosted_studio_asset")
        self.assertEqual(client.rpc.call_args_list[0].args[1], {
            "p_workspace_id": WORKSPACE_ID,
            "p_job_id": str(JOB_ID),
            "p_asset_id": str(asset_id),
        })
        admin.delete_storage_object.assert_called_once_with(storage_key)
        admin.finish_hosted_studio_asset_cleanup.assert_called_once_with(
            "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", success=True
        )
        admin.delete_asset.assert_not_called()

    def test_delete_asset_persists_retry_when_storage_delete_fails(self):
        asset_id = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
        storage_key = f"{WORKSPACE_ID}/{JOB_ID}/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-source.mp4"
        client = Mock()
        client.rpc.return_value = {
            "deleted": True, "cleanup_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            "cleanup_status": "pending", "storage_key": storage_key,
        }
        admin = Mock()
        admin.delete_storage_object.side_effect = self.api.SupabaseAdminError("temporary storage failure")
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="editor"):
                with patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_studio_asset_delete(WORKSPACE_ID, JOB_ID, asset_id, self.request())
        self.assertEqual(raised.exception.status_code, 502)
        self.assertIn("queued for retry", raised.exception.detail)
        admin.finish_hosted_studio_asset_cleanup.assert_called_once_with(
            "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            success=False, error_code="storage_delete_failed",
        )

    def test_delete_asset_retry_of_completed_cleanup_skips_storage_call(self):
        asset_id = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
        storage_key = f"{WORKSPACE_ID}/{JOB_ID}/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-source.mp4"
        client = Mock()
        client.rpc.return_value = {
            "deleted": True, "cleanup_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            "cleanup_status": "completed", "storage_key": storage_key,
        }
        admin = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="editor"):
                with patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
                    result = self.api.hosted_studio_asset_delete(WORKSPACE_ID, JOB_ID, asset_id, self.request())
        self.assertEqual(result["cleanup_status"], "completed")
        admin.delete_storage_object.assert_not_called()
        client.rpc.assert_called_once()

    def test_delete_asset_rejects_concurrent_project_reference(self):
        client = Mock()
        client.rpc.side_effect = SupabaseRestError(409, "Studio media is still referenced by the project")
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="editor"):
                with patch.object(self.api, "SupabaseAdminRestClient") as admin_class:
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_studio_asset_delete(
                            WORKSPACE_ID, JOB_ID, UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"), self.request()
                        )
        self.assertEqual(raised.exception.status_code, 409)
        admin_class.assert_not_called()

    def test_signed_asset_url_requires_workspace_membership_and_returns_short_lived_url(self):
        client = Mock()
        client.select.return_value = [{"storage_key": "wsp_22222222-2222-4222-8222-222222222222/33333333-3333-4333-8333-333333333333/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-source.mp4", "media_type": "video/mp4"}]
        admin = Mock()
        admin.create_signed_url.return_value = "https://storage.example/signed/private"
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="viewer"):
                with patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
                    result = self.api.hosted_studio_asset_signed_url(WORKSPACE_ID, JOB_ID, UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"), self.request())
        self.assertEqual(result["url"], "https://storage.example/signed/private")
        admin.create_signed_url.assert_called_once_with(client.select.return_value[0]["storage_key"], 300)
        self.assertEqual(client.select.call_args.args[0], "shorts_assets")
        self.assertEqual(client.select.call_args.args[1]["storage_key"], f"like.{WORKSPACE_ID}/{JOB_ID}/%")


    def test_asset_list_returns_only_active_assets_scoped_to_workspace_job(self):
        client = Mock()
        client.select.side_effect = [
            [{"job_id": str(JOB_ID)}],
            [{
                "asset_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                "asset_kind": "source_video", "media_type": "video/mp4",
                "size_bytes": 4096, "created_at": "2026-12-11T10:00:00Z",
            }],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="viewer"):
                result = self.api.hosted_studio_asset_list(WORKSPACE_ID, JOB_ID, self.request())
        self.assertEqual(len(result["assets"]), 1)
        self.assertEqual(result["assets"][0]["asset_kind"], "source_video")
        self.assertEqual(result["assets"][0]["size_bytes"], 4096)
        query = client.select.call_args_list[1].args[1]
        self.assertEqual(client.select.call_args_list[1].args[0], "shorts_assets")
        self.assertEqual(query["workspace_id"], f"eq.{WORKSPACE_ID}")
        self.assertEqual(query["storage_key"], f"like.{WORKSPACE_ID}/{JOB_ID}/%")
        self.assertEqual(query["deleted_at"], "is.null")
        self.assertEqual(query["limit"], "32")

    def test_asset_list_normalizes_invalid_size_metadata_without_failing_entire_response(self):
        client = Mock()
        client.select.side_effect = [
            [{"job_id": str(JOB_ID)}],
            [
                {"asset_id": "asset-valid", "size_bytes": "4096"},
                {"asset_id": "asset-invalid", "size_bytes": "not-a-number"},
                {"asset_id": "asset-negative", "size_bytes": -20},
            ],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="viewer"):
                result = self.api.hosted_studio_asset_list(WORKSPACE_ID, JOB_ID, self.request())
        self.assertEqual([item["size_bytes"] for item in result["assets"]], [4096, 0, 0])

    def test_asset_list_rejects_missing_job(self):
        client = Mock()
        client.select.return_value = []
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="viewer"):
                with self.assertRaises(HTTPException) as raised:
                    self.api.hosted_studio_asset_list(WORKSPACE_ID, JOB_ID, self.request())
        self.assertEqual(raised.exception.status_code, 404)
        client.select.assert_called_once()

    def test_signed_asset_url_rejects_assets_outside_the_requested_job(self):
        client = Mock()
        client.select.return_value = []
        admin = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="viewer"):
                with patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_studio_asset_signed_url(
                            WORKSPACE_ID, JOB_ID, UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"), self.request()
                        )
        self.assertEqual(raised.exception.status_code, 404)
        admin.create_signed_url.assert_not_called()

    def test_asset_upload_rejects_mismatched_mp4_signature_before_storage(self):
        client = Mock()
        client.select.side_effect = [
            [{"job_id": str(JOB_ID), "stage": "queued"}],
            [],
        ]
        admin = Mock()
        upload = Mock()
        upload.filename = "spoofed.mp4"
        upload.content_type = "video/mp4"
        upload.read = AsyncMock(return_value=b"not-an-mp4-container")
        upload.close = AsyncMock()
        request = self.request()
        request.form = AsyncMock(return_value={"file": upload})
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="editor"):
                with patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
                    with self.assertRaises(HTTPException) as raised:
                        asyncio.run(self.api.hosted_studio_asset_upload(WORKSPACE_ID, JOB_ID, request))
        self.assertEqual(raised.exception.status_code, 415)
        admin.upload_storage_object.assert_not_called()
        admin.create_asset.assert_not_called()
        upload.close.assert_awaited_once()

    def test_asset_upload_enforces_per_job_asset_count_before_reading_file(self):
        client = Mock()
        client.select.side_effect = [
            [{"job_id": str(JOB_ID), "stage": "queued"}],
            [{"asset_id": str(index), "size_bytes": 1} for index in range(32)],
        ]
        request = self.request()
        request.form = AsyncMock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="editor"):
                with patch.object(self.api, "SupabaseAdminRestClient") as admin_class:
                    with self.assertRaises(HTTPException) as raised:
                        asyncio.run(self.api.hosted_studio_asset_upload(WORKSPACE_ID, JOB_ID, request))
        self.assertEqual(raised.exception.status_code, 409)
        request.form.assert_not_awaited()
        admin_class.assert_not_called()

    def test_asset_upload_rejects_existing_job_storage_quota_before_reading_file(self):
        client = Mock()
        client.select.side_effect = [
            [{"job_id": str(JOB_ID), "stage": "queued"}],
            [{"asset_id": "existing", "size_bytes": 250 * 1024 * 1024}],
        ]
        request = self.request()
        request.form = AsyncMock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="editor"):
                with patch.object(self.api, "SupabaseAdminRestClient") as admin_class:
                    with self.assertRaises(HTTPException) as raised:
                        asyncio.run(self.api.hosted_studio_asset_upload(WORKSPACE_ID, JOB_ID, request))
        self.assertEqual(raised.exception.status_code, 413)
        request.form.assert_not_awaited()
        admin_class.assert_not_called()

    def test_asset_upload_rejects_file_that_would_exceed_job_storage_quota(self):
        client = Mock()
        client.select.side_effect = [
            [{"job_id": str(JOB_ID), "stage": "queued"}],
            [{"asset_id": "existing", "size_bytes": 249 * 1024 * 1024}],
        ]
        admin = Mock()
        upload = Mock()
        upload.filename = "sample.mp4"
        upload.content_type = "video/mp4"
        upload.read = AsyncMock(return_value=bytes.fromhex("000000186674797069736f6d") + b"x" * (2 * 1024 * 1024))
        upload.close = AsyncMock()
        request = self.request()
        request.form = AsyncMock(return_value={"file": upload})
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="editor"):
                with patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
                    with self.assertRaises(HTTPException) as raised:
                        asyncio.run(self.api.hosted_studio_asset_upload(WORKSPACE_ID, JOB_ID, request))
        self.assertEqual(raised.exception.status_code, 413)
        admin.upload_storage_object.assert_not_called()
        upload.close.assert_awaited_once()

    def test_signed_upload_ticket_checks_editor_job_and_job_quota(self):
        client = Mock()
        client.select.side_effect = [
            [{"job_id": str(JOB_ID), "stage": "queued"}],
            [{"asset_id": "existing", "size_bytes": 1024}],
        ]
        admin = Mock()
        admin.create_signed_upload_url.return_value = {
            "token": "signed-upload-token",
            "upload_endpoint": "https://example-project.storage.supabase.co/storage/v1/upload/resumable",
        }
        request = self.request()
        req = self.api.HostedStudioAssetUploadTicketReq(media_type="video/mp4", size_bytes=4096)
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="editor"):
                with patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
                    result = self.api.hosted_studio_asset_upload_ticket(WORKSPACE_ID, JOB_ID, req, request)
        self.assertEqual(result["token"], "signed-upload-token")
        self.assertEqual(result["bucket"], "nexus-shorts")
        self.assertTrue(result["storage_key"].startswith(f"{WORKSPACE_ID}/{JOB_ID}/"))
        self.assertTrue(result["storage_key"].endswith("-source.mp4"))
        admin.create_signed_upload_url.assert_called_once_with(result["storage_key"])

    def test_signed_upload_ticket_rejects_non_editor_without_creating_token(self):
        client = Mock()
        request = self.request()
        req = self.api.HostedStudioAssetUploadTicketReq(media_type="image/png", size_bytes=100)
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="viewer"):
                with patch.object(self.api, "SupabaseAdminRestClient") as admin_class:
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_studio_asset_upload_ticket(WORKSPACE_ID, JOB_ID, req, request)
        self.assertEqual(raised.exception.status_code, 403)
        client.select.assert_not_called()
        admin_class.assert_not_called()

    def test_signed_upload_completion_verifies_storage_metadata_and_signature(self):
        client = Mock()
        client.select.side_effect = [
            [{"job_id": str(JOB_ID), "stage": "queued"}],
            [],
        ]
        client.rpc.return_value = {"asset_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"}
        admin = Mock()
        uploaded_bytes = bytes.fromhex("000000186674797069736f6d") + b"verified-media-payload"
        admin.get_storage_object_info.return_value = {"size_bytes": len(uploaded_bytes), "media_type": "video/mp4"}
        admin.download_storage_object.return_value = uploaded_bytes
        request = self.request()
        asset_ticket_id = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
        req = self.api.HostedStudioAssetUploadCompleteReq(
            media_type="video/mp4", size_bytes=len(uploaded_bytes),
            checksum_sha256=hashlib.sha256(uploaded_bytes).hexdigest()
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="editor"):
                with patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
                    result = self.api.hosted_studio_asset_upload_complete(
                        WORKSPACE_ID, JOB_ID, asset_ticket_id, req, request
                    )
        self.assertEqual(result["asset"]["asset_id"], "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
        self.assertEqual(result["asset"]["size_bytes"], len(uploaded_bytes))
        client.rpc.assert_called_once()
        self.assertEqual(client.rpc.call_args.args[0], "register_hosted_studio_asset")
        self.assertEqual(
            client.rpc.call_args.args[1]["p_checksum_sha256"],
            hashlib.sha256(uploaded_bytes).hexdigest(),
        )
        admin.download_storage_object.assert_called_once()
        admin.delete_storage_object.assert_not_called()

    def test_signed_upload_completion_rejects_and_cleans_checksum_mismatch(self):
        client = Mock()
        client.select.side_effect = [
            [{"job_id": str(JOB_ID), "stage": "queued"}],
            [],
        ]
        admin = Mock()
        uploaded_bytes = bytes.fromhex("000000186674797069736f6d") + b"actual-content"
        admin.get_storage_object_info.return_value = {"size_bytes": len(uploaded_bytes), "media_type": "video/mp4"}
        admin.download_storage_object.return_value = uploaded_bytes
        request = self.request()
        asset_ticket_id = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
        req = self.api.HostedStudioAssetUploadCompleteReq(
            media_type="video/mp4", size_bytes=len(uploaded_bytes), checksum_sha256="a" * 64
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="editor"):
                with patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_studio_asset_upload_complete(
                            WORKSPACE_ID, JOB_ID, asset_ticket_id, req, request
                        )
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()
        admin.delete_storage_object.assert_called_once()

    def test_signed_upload_completion_removes_media_with_invalid_signature(self):
        client = Mock()
        client.select.side_effect = [
            [{"job_id": str(JOB_ID), "stage": "queued"}],
            [],
        ]
        admin = Mock()
        invalid_bytes = b"not-an-mp4-sign"
        admin.get_storage_object_info.return_value = {"size_bytes": len(invalid_bytes), "media_type": "video/mp4"}
        admin.download_storage_object.return_value = invalid_bytes
        request = self.request()
        asset_ticket_id = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
        req = self.api.HostedStudioAssetUploadCompleteReq(
            media_type="video/mp4", size_bytes=len(invalid_bytes),
            checksum_sha256=hashlib.sha256(invalid_bytes).hexdigest()
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with patch.object(self.api, "_require_workspace_member", return_value="editor"):
                with patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
                    with self.assertRaises(HTTPException) as raised:
                        self.api.hosted_studio_asset_upload_complete(
                            WORKSPACE_ID, JOB_ID, asset_ticket_id, req, request
                        )
        self.assertEqual(raised.exception.status_code, 415)
        client.rpc.assert_not_called()
        admin.delete_storage_object.assert_called_once()


    def test_signed_upload_completion_cleans_object_when_storage_verification_service_fails(self):
        asset_ticket_id = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
        expected_key = f"{WORKSPACE_ID}/{JOB_ID}/{asset_ticket_id.hex}-source.mp4"
        for failed_step in ("metadata", "signature"):
            with self.subTest(failed_step=failed_step):
                client = Mock()
                client.select.side_effect = [
                    [{"job_id": str(JOB_ID), "stage": "queued"}],
                    [],
                ]
                admin = Mock()
                admin.get_storage_object_info.return_value = {
                    "size_bytes": 44, "media_type": "video/mp4"
                }
                if failed_step == "metadata":
                    admin.get_storage_object_info.side_effect = SupabaseAdminError(
                        "Storage metadata temporarily unavailable", 502
                    )
                else:
                    admin.download_storage_object.side_effect = SupabaseAdminError(
                        "Storage content verification temporarily unavailable", 502
                    )
                request = self.request()
                req = self.api.HostedStudioAssetUploadCompleteReq(
                    media_type="video/mp4", size_bytes=44, checksum_sha256="c" * 64
                )
                with patch.object(self.api, "_hosted_rest_client", return_value=client):
                    with patch.object(self.api, "_require_workspace_member", return_value="editor"):
                        with patch.object(self.api, "SupabaseAdminRestClient", return_value=admin):
                            with self.assertRaises(HTTPException) as raised:
                                self.api.hosted_studio_asset_upload_complete(
                                    WORKSPACE_ID, JOB_ID, asset_ticket_id, req, request
                                )
                self.assertEqual(raised.exception.status_code, 502)
                admin.delete_storage_object.assert_called_once_with(expected_key)
                client.rpc.assert_not_called()


if __name__ == "__main__":
    unittest.main()
