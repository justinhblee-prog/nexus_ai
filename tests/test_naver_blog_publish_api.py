"""Naver/Tistory blog manifest + publish registration status API (issue #7886)."""
from __future__ import annotations

import importlib
import os
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
from starlette.requests import Request

USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"


def _stubs():
    return {
        "video_maker": types.ModuleType("video_maker"),
        "yt_uploader": types.ModuleType("yt_uploader"),
        "trend_radar": types.ModuleType("trend_radar"),
    }


class LocalNaverBlogPublishTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env_patch = patch.dict(os.environ, {"NEXUS_HOSTED_AUTH_ENABLED": "false"})
        cls.env_patch.start()
        cls.module_patch = patch.dict(sys.modules, _stubs())
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.previous_cwd = os.getcwd()
        os.chdir(self.temp.name)
        self.api.init_app_db()

    def tearDown(self):
        os.chdir(self.previous_cwd)
        self.temp.cleanup()

    def request(self):
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "GET", "scheme": "http", "path": "/api/naver-blog/manifest",
            "raw_path": b"/api/naver-blog/manifest", "query_string": b"", "headers": [],
            "server": ("testserver", 80), "client": ("127.0.0.1", 12345),
        })

    def test_draft_to_manifest_to_report_status_flow(self):
        saved = self.api.naver_blog_draft_save(
            self.api.NaverBlogDraftReq(
                post_id="nexus-2026-12-18-001",
                title="  경량패딩   추천 베스트3  ",
                body_lines=["첫 문단", "{{image:thumb}}", "둘째 문단"],
                images=[{"placeholder": "thumb", "url": "https://example.test/thumb.png", "filename": "thumb.png"}],
                tags=["#경량패딩", "패션"],
                status="pending",
            ),
            self.request(),
        )
        self.assertEqual(saved["storage"], "local")
        self.assertEqual(saved["item"]["title"], "경량패딩 추천 베스트3")
        self.assertEqual(saved["item"]["tags"], ["경량패딩", "패션"])
        self.assertEqual(saved["item"]["images"][0]["placeholder"], "thumb")

        manifest = self.api.naver_blog_manifest(self.request())
        self.assertEqual(manifest["count"], 1)
        item = manifest["items"][0]
        self.assertEqual(item["post_id"], "nexus-2026-12-18-001")
        self.assertEqual(item["status"], "pending")
        self.assertEqual(item["body_lines"], ["첫 문단", "{{image:thumb}}", "둘째 문단"])
        self.assertEqual(item["images"][0]["url"], "https://example.test/thumb.png")
        self.assertEqual(item["tags"], ["경량패딩", "패션"])
        self.assertIn("pending", manifest["pending_statuses"])

        saved_report = self.api.publish_report_create(
            self.api.PublishReportReq(
                post_id="nexus-2026-12-18-001",
                channel="naver_blog",
                status="draft_saved",
                title="경량패딩 추천 베스트3",
                editor_url="https://blog.naver.com/PostWriteForm.naver?logNo=1",
                saved_at="2026-12-18T09:30:00+09:00",
                error="",
            ),
            self.request(),
        )
        self.assertEqual(saved_report["item"]["status"], "draft_saved")
        self.assertEqual(saved_report["item"]["status_label"], "임시저장")
        self.assertEqual(saved_report["storage"], "local")

        # Once the watcher reported draft_saved, the draft is no longer pending.
        self.assertEqual(self.api.naver_blog_manifest(self.request())["count"], 0)

        reports = self.api.publish_report_list(self.request())
        self.assertEqual(len(reports["items"]), 1)
        row = reports["items"][0]
        self.assertEqual(row["status"], "draft_saved")
        self.assertEqual(row["editor_url"], "https://blog.naver.com/PostWriteForm.naver?logNo=1")
        # saved_at is normalized to UTC.
        self.assertEqual(row["saved_at"], "2026-12-18T00:30:00+00:00")
        self.assertEqual(reports["summary"]["draft_saved"], 1)
        self.assertEqual(reports["by_channel"]["naver_blog"]["draft_saved"], 1)

    def test_report_history_collapses_to_latest_per_post_and_channel(self):
        self.api.naver_blog_draft_save(
            self.api.NaverBlogDraftReq(post_id="post-1", title="가습기 비교", body_lines=["본문"]),
            self.request(),
        )
        self.api.publish_report_create(
            self.api.PublishReportReq(post_id="post-1", status="failed", title="가습기 비교",
                                      error="SmartEditor timeout", saved_at="2026-12-18T01:00:00Z"),
            self.request(),
        )
        self.api.publish_report_create(
            self.api.PublishReportReq(post_id="post-1", status="draft_saved", title="가습기 비교",
                                      editor_url="https://blog.naver.com/PostWriteForm.naver?logNo=9",
                                      saved_at="2026-12-18T02:00:00Z"),
            self.request(),
        )
        self.api.publish_report_create(
            self.api.PublishReportReq(post_id="post-2", channel="tistory", status="published",
                                      title="비니 스타일링", editor_url="https://example.tistory.com/1",
                                      saved_at="2026-12-18T03:00:00Z"),
            self.request(),
        )
        reports = self.api.publish_report_list(self.request())
        self.assertEqual(reports["history_count"], 3)
        latest = {(row["post_id"], row["channel"]): row for row in reports["items"]}
        self.assertEqual(latest[("post-1", "naver_blog")]["status"], "draft_saved")
        self.assertEqual(latest[("post-2", "tistory")]["status"], "published")
        self.assertEqual(reports["summary"]["draft_saved"], 1)
        self.assertEqual(reports["summary"]["published"], 1)
        self.assertEqual(reports["summary"]["failed"], 0)
        self.assertEqual(reports["summary"]["total"], 2)
        self.assertEqual(reports["by_channel"]["tistory"]["published"], 1)

        naver_only = self.api.publish_report_list(self.request(), channel="naver_blog")
        self.assertEqual([row["post_id"] for row in naver_only["items"]], ["post-1"])

    def test_report_list_offset_pagination_and_validation(self):
        for index in range(1, 6):
            self.api.publish_report_create(
                self.api.PublishReportReq(
                    post_id=f"post-{index}", channel="tistory", status="published",
                    title=f"글 {index}", editor_url=f"https://example.tistory.com/{index}",
                    saved_at=f"2026-12-18T0{index}:00:00Z",
                ),
                self.request(),
            )
        first = self.api.publish_report_list(self.request(), limit=2, offset=0)
        self.assertEqual([row["post_id"] for row in first["items"]], ["post-5", "post-4"])
        self.assertEqual(first["total"], 5)
        self.assertEqual(first["offset"], 0)
        self.assertEqual(first["limit"], 2)
        self.assertTrue(first["has_more"])
        self.assertEqual(first["summary"]["total"], 5)

        second = self.api.publish_report_list(self.request(), limit=2, offset=2)
        self.assertEqual([row["post_id"] for row in second["items"]], ["post-3", "post-2"])
        self.assertEqual(second["offset"], 2)
        self.assertTrue(second["has_more"])
        # Counts cover every record, not just the requested page.
        self.assertEqual(second["summary"]["total"], 5)
        self.assertEqual(second["by_channel"]["tistory"]["total"], 5)

        last = self.api.publish_report_list(self.request(), limit=2, offset=4)
        self.assertEqual([row["post_id"] for row in last["items"]], ["post-1"])
        self.assertFalse(last["has_more"])

        beyond = self.api.publish_report_list(self.request(), limit=2, offset=10)
        self.assertEqual(beyond["items"], [])
        self.assertFalse(beyond["has_more"])
        self.assertEqual(beyond["total"], 5)

        filtered = self.api.publish_report_list(self.request(), channel="tistory", limit=1, offset=1)
        self.assertEqual([row["post_id"] for row in filtered["items"]], ["post-4"])
        self.assertEqual(filtered["total"], 5)
        self.assertEqual(filtered["by_channel"]["tistory"]["total"], 5)

        for bad_offset in (-1, 100001):
            with self.subTest(offset=bad_offset), self.assertRaises(HTTPException) as raised:
                self.api.publish_report_list(self.request(), offset=bad_offset)
            self.assertEqual(raised.exception.status_code, 422)
        with self.assertRaises(HTTPException) as raised:
            self.api.publish_report_list(self.request(), limit=0)
        self.assertEqual(raised.exception.status_code, 422)

    def test_report_and_draft_inputs_are_validated(self):
        bad_cases = [
            dict(post_id="p", status="unknown"),
            dict(post_id="p", status="draft_saved", channel="../../etc"),
            dict(post_id="p", status="draft_saved", editor_url="javascript:alert(1)"),
            dict(post_id="p", status="draft_saved", editor_url="https://example.test/a b"),
            dict(post_id="p", status="draft_saved", saved_at="not-a-date"),
        ]
        for kwargs in bad_cases:
            with self.subTest(kwargs=kwargs), self.assertRaises(HTTPException) as raised:
                self.api.publish_report_create(self.api.PublishReportReq(**kwargs), self.request())
            self.assertEqual(raised.exception.status_code, 422)
        with self.assertRaises(HTTPException) as raised:
            self.api.naver_blog_draft_save(self.api.NaverBlogDraftReq(post_id="bad id!", title="x"), self.request())
        self.assertEqual(raised.exception.status_code, 422)
        with self.assertRaises(HTTPException) as raised:
            self.api.naver_blog_manifest(self.request(), limit=0)
        self.assertEqual(raised.exception.status_code, 422)


class HostedNaverBlogPublishTests(unittest.TestCase):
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
        cls.module_patch = patch.dict(sys.modules, _stubs())
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def request(self, path="/api/hosted/workspaces/" + WORKSPACE_ID + "/publish/report", headers=None):
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "GET", "scheme": "https", "path": path, "raw_path": path.encode(),
            "query_string": b"", "headers": headers or [], "server": ("testserver", 443),
            "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def test_hosted_manifest_filters_pending_drafts_and_shapes_watcher_payload(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [{
                "post_id": "nexus-1", "channel": "naver_blog", "title": "경량패딩 추천",
                "body_lines": ["첫 문단", "{{image:thumb}}"], "markdown": "",
                "images": [{"placeholder": "thumb", "url": "https://example.test/t.png"}],
                "tags": ["경량패딩"], "status": "pending",
                "created_at": "2026-12-18T00:00:00Z", "updated_at": "2026-12-18T00:00:00Z",
            }],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_naver_blog_manifest(WORKSPACE_ID, self.request(), channel="naver_blog", limit=20)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["workspace_id"], WORKSPACE_ID)
        item = result["items"][0]
        self.assertEqual(item["post_id"], "nexus-1")
        self.assertEqual(item["body_lines"], ["첫 문단", "{{image:thumb}}"])
        self.assertEqual(item["images"][0]["placeholder"], "thumb")
        self.assertEqual(item["tags"], ["경량패딩"])
        draft_query = client.select.call_args_list[1].args[1]
        self.assertEqual(draft_query["workspace_id"], f"eq.{WORKSPACE_ID}")
        self.assertEqual(draft_query["status"], "in.(pending,queued,ready,draft,approved)")
        self.assertEqual(draft_query["channel"], "eq.naver_blog")

    def test_hosted_report_create_inserts_and_syncs_draft_status(self):
        client = Mock()
        client.select.return_value = [{"role": "editor"}]
        report_row = {
            "report_id": "r-1", "post_id": "nexus-1", "channel": "naver_blog", "status": "draft_saved",
            "title": "경량패딩 추천", "editor_url": "https://blog.naver.com/PostWriteForm.naver?logNo=1",
            "saved_at": "2026-12-18T00:30:00+00:00", "error": "", "created_at": "2026-12-18T00:31:00+00:00",
        }
        client.insert.return_value = [report_row]
        req = self.api.PublishReportReq(
            post_id=" nexus-1 ", channel="naver_blog", status="draft_saved", title="경량패딩 추천",
            editor_url="https://blog.naver.com/PostWriteForm.naver?logNo=1",
            saved_at="2026-12-18T09:30:00+09:00",
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_publish_report_create(WORKSPACE_ID, req, self.request())
        self.assertEqual(result["item"]["status"], "draft_saved")
        self.assertEqual(result["item"]["status_label"], "임시저장")
        payload = client.insert.call_args.args[1]
        self.assertEqual(payload["workspace_id"], WORKSPACE_ID)
        self.assertEqual(payload["user_id"], USER_ID)
        self.assertEqual(payload["post_id"], "nexus-1")
        self.assertEqual(payload["channel"], "naver_blog")
        self.assertEqual(payload["status"], "draft_saved")
        self.assertEqual(payload["saved_at"], "2026-12-18T00:30:00+00:00")
        client.update.assert_called_once()
        self.assertEqual(client.update.call_args.args[0], "naver_blog_drafts")
        self.assertEqual(client.update.call_args.args[2]["status"], "draft_saved")

    def test_hosted_report_list_supports_offset_channel_and_full_counts(self):
        rows = [
            {"report_id": "r-1", "post_id": "post-1", "channel": "naver_blog", "status": "failed",
             "title": "가습기", "editor_url": "", "saved_at": "2026-12-18T01:00:00+00:00",
             "error": "timeout", "created_at": "2026-12-18T01:00:00+00:00"},
            {"report_id": "r-2", "post_id": "post-2", "channel": "tistory", "status": "published",
             "title": "비니", "editor_url": "https://example.tistory.com/1", "saved_at": "2026-12-18T02:00:00+00:00",
             "error": "", "created_at": "2026-12-18T02:00:00+00:00"},
            {"report_id": "r-3", "post_id": "post-3", "channel": "tistory", "status": "published",
             "title": "패딩", "editor_url": "https://example.tistory.com/2", "saved_at": "2026-12-18T03:00:00+00:00",
             "error": "", "created_at": "2026-12-18T03:00:00+00:00"},
        ]
        client = Mock()
        client.select.side_effect = [[{"role": "viewer"}], rows]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            page = self.api.hosted_publish_report_list(WORKSPACE_ID, self.request(), limit=1, offset=1)
        self.assertEqual([row["post_id"] for row in page["items"]], ["post-2"])
        self.assertEqual(page["total"], 3)
        self.assertEqual(page["offset"], 1)
        self.assertEqual(page["limit"], 1)
        self.assertTrue(page["has_more"])
        # Counts cover every fetched record, not only the page.
        self.assertEqual(page["summary"]["total"], 3)
        self.assertEqual(page["summary"]["published"], 2)
        self.assertEqual(page["by_channel"]["tistory"]["total"], 2)
        report_query = client.select.call_args_list[1].args[1]
        self.assertEqual(report_query["limit"], str(self.api.PUBLISH_REPORT_ROW_PAGE))
        self.assertEqual(report_query["offset"], "0")
        self.assertNotIn("channel", report_query)

        channel_client = Mock()
        channel_client.select.side_effect = [[{"role": "viewer"}], [rows[1], rows[2]]]
        with patch.object(self.api, "_hosted_rest_client", return_value=channel_client):
            channel_page = self.api.hosted_publish_report_list(
                WORKSPACE_ID, self.request(), channel="tistory", limit=1, offset=1
            )
        self.assertEqual([row["post_id"] for row in channel_page["items"]], ["post-2"])
        self.assertEqual(channel_page["total"], 2)
        self.assertEqual(channel_page["by_channel"]["tistory"]["total"], 2)
        self.assertEqual(channel_client.select.call_args_list[1].args[1]["channel"], "eq.tistory")

        with patch.object(self.api, "_hosted_rest_client", return_value=channel_client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_publish_report_list(WORKSPACE_ID, self.request(), offset=-1)
        self.assertEqual(raised.exception.status_code, 422)

    def test_hosted_report_list_reads_publish_history_beyond_one_page(self):
        first_batch = [
            {"report_id": f"r-{i}", "post_id": f"post-{i}", "channel": "tistory", "status": "published",
             "title": f"글 {i}", "editor_url": f"https://example.tistory.com/{i}",
             "saved_at": f"2026-12-18T00:00:{i % 60:02d}.{i:06d}+00:00", "error": "",
             "created_at": f"2026-12-18T00:00:{i % 60:02d}.{i:06d}+00:00"}
            for i in range(self.api.PUBLISH_REPORT_ROW_PAGE)
        ]
        tail_batch = [
            {"report_id": f"r-tail-{i}", "post_id": f"post-tail-{i}", "channel": "tistory", "status": "published",
             "title": f"옛글 {i}", "editor_url": "", "saved_at": "2026-12-01T00:00:00+00:00",
             "error": "", "created_at": "2026-12-01T00:00:00+00:00"}
            for i in range(5)
        ]
        client = Mock()
        client.select.side_effect = [[{"role": "viewer"}], first_batch, tail_batch]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            page = self.api.hosted_publish_report_list(
                WORKSPACE_ID, self.request(), channel="tistory", limit=10,
                offset=self.api.PUBLISH_REPORT_ROW_PAGE,
            )
        page_size = self.api.PUBLISH_REPORT_ROW_PAGE
        self.assertEqual(page["total"], page_size + 5)
        self.assertEqual(page["offset"], page_size)
        self.assertEqual(page["has_more"], False)
        self.assertEqual(len(page["items"]), 5)
        self.assertEqual({row["post_id"] for row in page["items"]}, {f"post-tail-{i}" for i in range(5)})
        self.assertEqual(page["summary"]["total"], page_size + 5)
        queries = [call.args[1] for call in client.select.call_args_list[1:]]
        self.assertEqual(
            [(query["limit"], query["offset"]) for query in queries],
            [(str(page_size), "0"), (str(page_size), str(page_size))],
        )
        self.assertTrue(all(query["channel"] == "eq.tistory" for query in queries))

    def test_hosted_report_list_collapses_latest_and_requires_editor_for_write(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "viewer"}],
            [
                {"report_id": "r-1", "post_id": "post-1", "channel": "naver_blog", "status": "failed",
                 "title": "가습기", "editor_url": "", "saved_at": "2026-12-18T01:00:00+00:00",
                 "error": "timeout", "created_at": "2026-12-18T01:00:00+00:00"},
                {"report_id": "r-2", "post_id": "post-1", "channel": "naver_blog", "status": "draft_saved",
                 "title": "가습기", "editor_url": "https://blog.naver.com/PostWriteForm.naver?logNo=2",
                 "saved_at": "2026-12-18T02:00:00+00:00", "error": "", "created_at": "2026-12-18T02:00:00+00:00"},
                {"report_id": "r-3", "post_id": "post-2", "channel": "tistory", "status": "published",
                 "title": "비니", "editor_url": "https://example.tistory.com/1",
                 "saved_at": "2026-12-18T03:00:00+00:00", "error": "", "created_at": "2026-12-18T03:00:00+00:00"},
            ],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            reports = self.api.hosted_publish_report_list(WORKSPACE_ID, self.request(), limit=50)
        self.assertEqual(reports["summary"]["draft_saved"], 1)
        self.assertEqual(reports["summary"]["published"], 1)
        self.assertEqual(reports["summary"]["failed"], 0)
        self.assertEqual(reports["by_channel"]["tistory"]["published"], 1)
        latest = {(row["post_id"], row["channel"]): row for row in reports["items"]}
        self.assertEqual(latest[("post-1", "naver_blog")]["status"], "draft_saved")
        self.assertEqual(latest[("post-1", "naver_blog")]["editor_url"],
                         "https://blog.naver.com/PostWriteForm.naver?logNo=2")

        viewer_client = Mock()
        viewer_client.select.return_value = [{"role": "viewer"}]
        with patch.object(self.api, "_hosted_rest_client", return_value=viewer_client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_publish_report_create(
                    WORKSPACE_ID,
                    self.api.PublishReportReq(post_id="post-1", status="published"),
                    self.request(),
                )
        self.assertEqual(raised.exception.status_code, 403)
        viewer_client.insert.assert_not_called()

    def test_watcher_paths_resolve_workspace_from_header_or_single_membership(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [{"post_id": "p1", "channel": "naver_blog", "title": "t", "body_lines": ["b"],
              "images": [], "tags": [], "status": "pending", "markdown": ""}],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.naver_blog_manifest(
                self.request(path="/api/naver-blog/manifest",
                             headers=[(b"x-nexus-workspace", WORKSPACE_ID.encode())]),
            )
        self.assertEqual(result["workspace_id"], WORKSPACE_ID)
        self.assertEqual(result["items"][0]["post_id"], "p1")

        single = Mock()
        single.select.side_effect = [
            [{"workspace_id": WORKSPACE_ID, "role": "owner"}],
            [],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=single):
            manifest = self.api.naver_blog_manifest(self.request(path="/api/naver-blog/manifest"))
        self.assertEqual(manifest["workspace_id"], WORKSPACE_ID)
        self.assertEqual(manifest["count"], 0)

        multiple = Mock()
        multiple.select.return_value = [
            {"workspace_id": WORKSPACE_ID, "role": "owner"},
            {"workspace_id": "wsp_33333333-3333-4333-8333-333333333333", "role": "editor"},
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=multiple):
            with self.assertRaises(HTTPException) as raised:
                self.api.naver_blog_manifest(self.request(path="/api/naver-blog/manifest"))
        self.assertEqual(raised.exception.status_code, 422)

    def test_generic_publish_report_path_uses_verified_token_and_workspace(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "editor"}],
        ]
        client.insert.return_value = [{
            "report_id": "r-9", "post_id": "nexus-2", "channel": "tistory", "status": "published",
            "title": "비니", "editor_url": "https://example.tistory.com/2",
            "saved_at": "2026-12-18T04:00:00+00:00", "error": "", "created_at": "2026-12-18T04:00:00+00:00",
        }]
        req = self.api.PublishReportReq(
            post_id="nexus-2", channel="tistory", status="published", title="비니",
            editor_url="https://example.tistory.com/2", saved_at="2026-12-18T13:00:00+09:00",
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.publish_report_create(
                req, self.request(path="/api/publish/report"),
                workspace_id=WORKSPACE_ID,
            )
        self.assertEqual(result["storage"], "server")
        self.assertEqual(result["workspace_id"], WORKSPACE_ID)
        self.assertEqual(result["item"]["post_id"], "nexus-2")
        self.assertEqual(client.insert.call_args.args[0], "publish_reports")

    def test_hosted_draft_save_creates_then_updates_by_workspace_and_post_id(self):
        create_client = Mock()
        create_client.select.side_effect = [[{"role": "owner"}], []]
        row = {"post_id": "nexus-3", "channel": "naver_blog", "title": "가습기", "body_lines": ["본문"],
               "markdown": "", "images": [], "tags": [], "status": "pending",
               "created_at": "2026-12-18T00:00:00+00:00", "updated_at": "2026-12-18T00:00:00+00:00"}
        create_client.insert.return_value = [row]
        req = self.api.NaverBlogDraftReq(post_id="nexus-3", title=" 가습기 ", body_lines=["본문"], tags=["#가습기"])
        with patch.object(self.api, "_hosted_rest_client", return_value=create_client):
            created = self.api.naver_blog_draft_save(
                req, self.request(path="/api/naver-blog/drafts"), workspace_id=WORKSPACE_ID,
            )
        self.assertTrue(created["created"])
        self.assertEqual(create_client.insert.call_args.args[1]["workspace_id"], WORKSPACE_ID)
        self.assertEqual(create_client.insert.call_args.args[1]["user_id"], USER_ID)
        self.assertEqual(create_client.insert.call_args.args[1]["tags"], ["가습기"])

        update_client = Mock()
        update_client.select.side_effect = [[{"role": "owner"}], [{"post_id": "nexus-3"}]]
        update_client.update.return_value = [row]
        with patch.object(self.api, "_hosted_rest_client", return_value=update_client):
            updated = self.api.naver_blog_draft_save(
                req, self.request(path="/api/naver-blog/drafts"), workspace_id=WORKSPACE_ID,
            )
        self.assertFalse(updated["created"])
        self.assertEqual(update_client.update.call_args.args[0], "naver_blog_drafts")
        self.assertEqual(update_client.update.call_args.args[1]["post_id"], "eq.nexus-3")


if __name__ == "__main__":
    unittest.main()
