import importlib
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch
from uuid import UUID

from fastapi import HTTPException
from starlette.requests import Request
from supabase_rest import SupabaseRestError

USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
JOB_ID = UUID("33333333-3333-4333-8333-333333333333")


class HostedStudioProjectApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env_patch = patch.dict(os.environ, {"NEXUS_API_PASSWORD": "unit-test-password-12", "NEXUS_SESSION_SECRET": "s" * 48, "NEXUS_HOSTED_AUTH_ENABLED": "true", "NEXUS_SUPABASE_URL": "https://example-project.supabase.co", "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key"})
        cls.env_patch.start()
        cls.stubs = {"video_maker": types.ModuleType("video_maker"), "yt_uploader": types.ModuleType("yt_uploader"), "trend_radar": types.ModuleType("trend_radar")}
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
        return Request(
            {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": "GET",
                "scheme": "https",
                "path": path,
                "raw_path": path.encode(),
                "query_string": b"",
                "headers": [],
                "server": ("testserver", 443),
                "client": ("127.0.0.1", 12345),
                "state": {"hosted_user": {"user_id": USER_ID, "role": "authenticated"}, "hosted_access_token": "verified.user.jwt"},
            }
        )

    def project(self):
        return {
            "schema_version": 1,
            "project_id": "project-1",
            "revision": 1,
            "profile": {"width": 1080, "height": 1920, "fps_num": 30, "fps_den": 1},
            "duration_ms": 60000,
            "language_variants": ["ko", "en", "ja"],
            "tracks": [{"id": "video", "kind": "video", "order": 0, "clips": []}, {"id": "audio", "kind": "audio", "order": 1, "clips": []}, {"id": "captions", "kind": "caption", "order": 2, "language": "ko", "cues": [{"id": "cue-1", "start_ms": 0, "end_ms": 1000, "text": "안녕하세요"}]}],
        }

    def test_get_loads_project_through_workspace_rpc(self):
        client = Mock()
        client.rpc.return_value = self.project()
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_studio_project_get(WORKSPACE_ID, JOB_ID, self.request())
        self.assertEqual(result["revision"], 1)
        self.assertEqual(result["project"]["project_id"], "project-1")
        client.rpc.assert_called_once_with("load_hosted_studio_project", {"p_workspace_id": WORKSPACE_ID, "p_job_id": str(JOB_ID)})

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
        current["tracks"][0]["clips"] = [{"id": "clip-1", "asset_id": "44444444-4444-4444-8444-444444444444", "source_in_ms": 0, "source_out_ms": 5000, "timeline_start_ms": 0, "rate": 1.0}]
        saved = {"saved": True, "revision": 2, "project": {**current, "revision": 2}}
        client = Mock()
        client.rpc.side_effect = [current, saved]
        req = self.api.HostedStudioTimelineCommandReq(expected_revision=1, command={"type": "move", "track_id": "video", "clip_id": "clip-1", "timeline_start_ms": 500})
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_studio_project_command(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(result["revision"], 2)
        self.assertEqual(client.rpc.call_args_list[1].args[0], "save_hosted_studio_project")
        self.assertEqual(client.rpc.call_args_list[1].args[1]["p_expected_revision"], 1)
        self.assertEqual(client.rpc.call_args_list[1].args[1]["p_document"]["tracks"][0]["clips"][0]["timeline_start_ms"], 500)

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
        client.rpc.side_effect = SupabaseRestError(400, "Studio project is locked after approval or render handoff")
        req = self.api.HostedStudioProjectSaveReq(expected_revision=1, project=self.project())
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_studio_project_save(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 409)

    def test_timeline_command_maps_render_lock_to_http_409(self):
        current = self.project()
        current["tracks"][0]["clips"] = [{"id": "clip-1", "asset_id": "44444444-4444-4444-8444-444444444444", "source_in_ms": 0, "source_out_ms": 5000, "timeline_start_ms": 0, "rate": 1.0}]
        client = Mock()
        client.rpc.side_effect = [current, SupabaseRestError(400, "Studio project is locked after approval or render handoff")]
        req = self.api.HostedStudioTimelineCommandReq(expected_revision=1, command={"type": "move", "track_id": "video", "clip_id": "clip-1", "timeline_start_ms": 500})
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_studio_project_command(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 409)


    def test_revision_history_lists_metadata_through_membership_checked_rpc(self):
        client = Mock()
        client.rpc.return_value = [{"revision": 1, "created_at": "2026-12-07T00:00:00Z"}]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_studio_project_revisions(WORKSPACE_ID, JOB_ID, self.request())
        self.assertEqual(result["revisions"][0]["revision"], 1)
        client.rpc.assert_called_once_with(
            "list_hosted_studio_project_revisions",
            {"p_workspace_id": WORKSPACE_ID, "p_job_id": str(JOB_ID), "p_limit": 100},
        )

    def test_revision_restore_appends_from_historical_snapshot_with_current_revision_guard(self):
        client = Mock()
        restored = {**self.project(), "revision": 4}
        client.rpc.return_value = {"saved": True, "revision": 4, "project": restored}
        req = self.api.HostedStudioProjectRestoreReq(expected_revision=3, target_revision=1)
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_studio_project_restore(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(result["revision"], 4)
        client.rpc.assert_called_once_with(
            "restore_hosted_studio_project_revision",
            {
                "p_workspace_id": WORKSPACE_ID,
                "p_job_id": str(JOB_ID),
                "p_expected_revision": 3,
                "p_target_revision": 1,
            },
        )

    def test_revision_restore_rejects_current_or_future_target_before_database_access(self):
        client = Mock()
        req = self.api.HostedStudioProjectRestoreReq(expected_revision=3, target_revision=3)
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_studio_project_restore(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

    def test_revision_restore_maps_stale_revision_to_http_409(self):
        client = Mock()
        client.rpc.side_effect = SupabaseRestError(400, "Studio project revision conflict")
        req = self.api.HostedStudioProjectRestoreReq(expected_revision=3, target_revision=1)
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_studio_project_restore(WORKSPACE_ID, JOB_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 409)

    def test_revision_history_limit_is_bounded(self):
        client = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_studio_project_revisions(WORKSPACE_ID, JOB_ID, self.request(), limit=101)
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()


if __name__ == "__main__":
    unittest.main()
