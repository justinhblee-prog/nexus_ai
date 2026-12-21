"""Server-side drafts for the 02 제작 blog block editor."""
from __future__ import annotations

import importlib
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import HTTPException
from starlette.requests import Request

from supabase_rest import SupabaseRestError

ROOT = Path(__file__).resolve().parents[1]
USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"


def _stubs():
    return {
        "video_maker": types.ModuleType("video_maker"),
        "yt_uploader": types.ModuleType("yt_uploader"),
        "trend_radar": types.ModuleType("trend_radar"),
    }


class HostedBlogEditorDocTests(unittest.TestCase):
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

    def request(self):
        path = "/api/hosted/workspaces/" + WORKSPACE_ID + "/blog-editor/docs/b:1"
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "GET", "scheme": "https", "path": path, "raw_path": path.encode(),
            "query_string": b"", "headers": [], "server": ("testserver", 443),
            "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def req(self, **kw):
        data = {
            "title": "  미닉스   음식물 처리기 ",
            "template": "compare",
            "blocks": [
                {"type": "summary", "items": "a\nb\nc", "extra": "drop", "nested": {"x": 1}},
                {"type": "script", "text": "<script>"},
                {"type": "cta", "product": "X", "url": "https://link.coupang.com/a/1"},
            ],
        }
        data.update(kw)
        return self.api.BlogEditorDocReq(**data)

    def test_get_returns_member_scoped_doc_or_null(self):
        client = Mock()
        client.select.side_effect = [[{"role": "viewer"}], []]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_blog_editor_doc_get(WORKSPACE_ID, "b:1", self.request())
        self.assertIsNone(result["doc"])
        query = client.select.call_args_list[1].args[1]
        self.assertEqual(query["workspace_id"], f"eq.{WORKSPACE_ID}")
        self.assertEqual(query["doc_key"], "eq.b:1")

        client = Mock()
        client.select.side_effect = [[{"role": "viewer"}], [{
            "doc_key": "b:1", "title": "t", "template": "lookbook", "updated_at": "2026-12-21T00:00:00Z",
            "blocks": [{"type": "intro", "text": "hi"}, {"type": "bad"}],
        }]]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_blog_editor_doc_get(WORKSPACE_ID, "b:1", self.request())
        self.assertEqual(result["doc"]["template"], "lookbook")
        self.assertEqual(result["doc"]["blocks"], [{"type": "intro", "text": "hi"}])

    def test_put_inserts_cleaned_blocks_for_editors(self):
        client = Mock()
        client.select.side_effect = [[{"role": "editor"}], []]
        client.insert.side_effect = lambda table, payload: [payload]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_blog_editor_doc_put(WORKSPACE_ID, "b:1", self.req(), self.request())
        self.assertTrue(result["created"])
        table, payload = client.insert.call_args.args
        self.assertEqual(table, "blog_editor_docs")
        self.assertEqual(payload["workspace_id"], WORKSPACE_ID)
        self.assertEqual(payload["updated_by"], USER_ID)
        self.assertEqual(payload["title"], "미닉스 음식물 처리기")
        self.assertEqual([b["type"] for b in payload["blocks"]], ["summary", "cta"])
        self.assertNotIn("extra", payload["blocks"][0])
        self.assertNotIn("nested", payload["blocks"][0])
        self.assertNotIn("html", payload)

    def test_put_updates_existing_doc(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [{"doc_key": "b:1"}]]
        client.update.side_effect = lambda table, filters, payload: [{"doc_key": "b:1", **payload}]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_blog_editor_doc_put(WORKSPACE_ID, "b:1", self.req(template="lookbook"), self.request())
        self.assertFalse(result["created"])
        filters = client.update.call_args.args[1]
        self.assertEqual(filters, {"workspace_id": f"eq.{WORKSPACE_ID}", "doc_key": "eq.b:1"})
        client.insert.assert_not_called()

    def test_put_rejects_viewers_bad_keys_and_templates(self):
        client = Mock()
        client.select.side_effect = [[{"role": "viewer"}]]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_blog_editor_doc_put(WORKSPACE_ID, "b:1", self.req(), self.request())
        self.assertEqual(ctx.exception.status_code, 403)
        client.insert.assert_not_called()
        with self.assertRaises(HTTPException) as ctx:
            self.api.hosted_blog_editor_doc_put(WORKSPACE_ID, "b/1", self.req(), self.request())
        self.assertEqual(ctx.exception.status_code, 422)
        with self.assertRaises(HTTPException) as ctx:
            self.api.hosted_blog_editor_doc_put(WORKSPACE_ID, "b:1", self.req(template="other"), self.request())
        self.assertEqual(ctx.exception.status_code, 422)

    def test_missing_table_reports_pending_migration(self):
        client = Mock()
        client.select.side_effect = [[{"role": "editor"}], SupabaseRestError(404, "missing", table="blog_editor_docs")]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_blog_editor_doc_get(WORKSPACE_ID, "b:1", self.request())
        self.assertEqual(ctx.exception.status_code, 503)


class BlogEditorDocsMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = (ROOT / "supabase/migrations/20261221120000_nexus_blog_editor_docs.sql").read_text(encoding="utf-8")

    def test_table_is_workspace_scoped_with_rls(self):
        self.assertIn("REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE", self.sql)
        self.assertIn("UNIQUE (workspace_id, doc_key)", self.sql)
        self.assertIn("ALTER TABLE public.blog_editor_docs ENABLE ROW LEVEL SECURITY", self.sql)
        self.assertIn("REVOKE ALL ON TABLE public.blog_editor_docs FROM PUBLIC, anon, authenticated", self.sql)
        self.assertEqual(self.sql.count("updated_by = (SELECT auth.uid())"), 2)
        self.assertEqual(self.sql.count("ARRAY['owner','admin','editor','viewer']"), 1)
        self.assertEqual(self.sql.count("ARRAY['owner','admin','editor']"), 4)
        self.assertNotIn("service_role", self.sql.lower())

    def test_stores_blocks_not_html(self):
        self.assertIn("template IN ('compare','lookbook')", self.sql)
        self.assertNotIn("html text", self.sql.lower())


if __name__ == "__main__":
    unittest.main()
