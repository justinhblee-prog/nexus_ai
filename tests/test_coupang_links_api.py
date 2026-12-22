"""Coupang Partners link auto-fill API (home-PC bot) and JTRENDS publish-queue html."""
from __future__ import annotations

import asyncio
import importlib
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse

ROOT = Path(__file__).resolve().parents[1]
USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
REQ_ID = "33333333-3333-4333-8333-333333333333"


def _stubs():
    return {name: types.ModuleType(name) for name in ("video_maker", "yt_uploader", "trend_radar")}


def _request(path="/api/coupang-targets", hosted=True, headers=None):
    state = {"hosted_user": {"user_id": USER_ID, "role": "authenticated"}, "hosted_access_token": "verified.user.jwt"} if hosted else {}
    raw_headers = [(b"x-nexus-workspace", WORKSPACE_ID.encode())] if hosted else []
    for name, value in (headers or {}).items():
        raw_headers.append((str(name).lower().encode(), str(value).encode()))
    return Request({
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": "GET", "scheme": "https", "path": path, "raw_path": path.encode(),
        "query_string": b"", "headers": raw_headers,
        "server": ("testserver", 443), "client": ("127.0.0.1", 12345), "state": state,
    })


def _call_middleware(api, request):
    """Run the ASGI middleware coroutine without starlette's TestClient dependency."""
    called = []

    async def call_next(_request):
        called.append(True)
        return JSONResponse({"passed": True})

    response = asyncio.run(api.enforce_local_origin_and_session(request, call_next))
    return response, bool(called)


class HostedCoupangLinkTests(unittest.TestCase):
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

    def test_targets_list_pending_keywords_for_the_workspace(self):
        client = Mock()
        client.select.side_effect = [[{"role": "editor"}], [{
            "id": REQ_ID, "draft_id": "b-7", "slot_index": 2, "keyword": "미닉스 음식물 처리기",
            "product_name": "", "short_url": "", "status": "pending",
        }]]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.coupang_targets(_request(), status="pending")
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["items"][0]["link_variable"], "LINK_2")
        query = client.select.call_args_list[1].args[1]
        self.assertEqual(query["workspace_id"], f"eq.{WORKSPACE_ID}")
        self.assertEqual(query["status"], "eq.pending")
        with self.assertRaises(HTTPException):
            self.api.coupang_targets(_request(), status="weird")

    def test_link_report_updates_request_and_fills_linked_drafts(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "editor"}],
            [{"doc_key": "b-7", "blocks": [{"type": "cta", "slot": "2", "url": ""}, {"type": "cta", "slot": "1", "url": ""}]}],
            [{"post_id": "b-7:tistory", "markdown": "", "body_lines": ["구매 {{LINK_2}}"], "html": '<a href="{{ LINK_2 }}">x</a>'}],
        ]
        client.update.side_effect = lambda table, filters, payload: [{
            "id": REQ_ID, "draft_id": "b-7", "slot_index": 2, "keyword": "k", "status": payload.get("status", "done"),
            "short_url": payload.get("short_url", ""),
        }] if table == "coupang_link_requests" else [payload]
        req = self.api.CoupangLinkReportReq(id=REQ_ID, short_url="https://link.coupang.com/a/abc123", status="done")
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.coupang_link_report(req, _request("/api/coupang-links"))
        self.assertEqual(result["applied"], {"editor_docs": 1, "publish_drafts": 1})
        calls = {c.args[0]: c.args for c in client.update.call_args_list}
        doc_blocks = calls["blog_editor_docs"][2]["blocks"]
        self.assertEqual(doc_blocks[0]["url"], "https://link.coupang.com/a/abc123")
        self.assertEqual(doc_blocks[1]["url"], "")
        self.assertEqual(calls["blog_editor_docs"][2]["updated_by"], USER_ID)
        draft_patch = calls["naver_blog_drafts"][2]
        self.assertEqual(draft_patch["body_lines"], ["구매 https://link.coupang.com/a/abc123"])
        self.assertIn('href="https://link.coupang.com/a/abc123"', draft_patch["html"])
        draft_query = client.select.call_args_list[2].args[1]
        self.assertEqual(draft_query["post_id"], 'in.("b-7","b-7:naver_blog","b-7:tistory")')

    def test_link_report_rejects_non_coupang_urls_and_viewers(self):
        bad = self.api.CoupangLinkReportReq(id=REQ_ID, short_url="https://evil.example/a", status="done")
        with self.assertRaises(HTTPException) as ctx:
            self.api.coupang_link_report(bad, _request("/api/coupang-links"))
        self.assertEqual(ctx.exception.status_code, 422)
        js = self.api.CoupangLinkReportReq(id=REQ_ID, short_url="javascript:alert(1)", status="done")
        with self.assertRaises(HTTPException):
            self.api.coupang_link_report(js, _request("/api/coupang-links"))
        client = Mock()
        client.select.side_effect = [[{"role": "viewer"}]]
        ok = self.api.CoupangLinkReportReq(id=REQ_ID, short_url="https://link.coupang.com/a/x", status="done")
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as ctx:
                self.api.coupang_link_report(ok, _request("/api/coupang-links"))
        self.assertEqual(ctx.exception.status_code, 403)
        client.update.assert_not_called()

    def test_queue_inserts_new_and_requeues_changed_keywords(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "editor"}],
            [],
            [{"id": REQ_ID, "keyword": "옛 검색어", "status": "done"}],
            [{"id": REQ_ID, "draft_id": "b-7", "slot_index": 1, "keyword": "새", "status": "pending"}],
        ]
        req = self.api.CoupangLinkRequestsReq(draft_id="b-7", items=[
            {"slot_index": 2, "keyword": " 미닉스  처리기 "}, {"slot_index": 1, "keyword": "새 검색어"},
        ])
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_coupang_link_requests_queue(WORKSPACE_ID, req, _request("/api/hosted/x"))
        inserted = client.insert.call_args.args[1]
        self.assertEqual(inserted["keyword"], "미닉스 처리기")
        self.assertEqual(inserted["user_id"], USER_ID)
        self.assertEqual(inserted["status"], "pending")
        updated = client.update.call_args.args[2]
        self.assertEqual(updated["status"], "pending")
        self.assertEqual(updated["short_url"], "")
        self.assertEqual(result["count"], 1)

    def test_watcher_paths_require_the_hosted_bearer_token(self):
        src = (ROOT / "api_server.py").read_text(encoding="utf-8")
        self.assertIn("hosted_watcher_api = hosted_watcher_api or path in COUPANG_API_KEY_PATHS", src)
        self.assertEqual(self.api.COUPANG_API_KEY_PATHS, {"/api/coupang-targets", "/api/coupang-links"})

    def _key_request(self, path="/api/coupang-targets", key="nxk_" + "a" * 43):
        request = _request(path, hosted=False)
        request.state.watcher_api_key = key
        return request

    def test_api_key_targets_use_the_scoped_rpc_without_a_user_session(self):
        rpc_client = Mock()
        rpc_client.rpc.return_value = {"workspace_id": WORKSPACE_ID, "items": [{
            "id": REQ_ID, "draft_id": "b-7", "slot_index": 1, "keyword": "처리기", "status": "pending",
        }]}
        with patch.object(self.api, "SupabaseAnonRpcClient", return_value=rpc_client), \
                patch.object(self.api, "_hosted_rest_client") as user_client:
            result = self.api.coupang_targets(self._key_request(), status="pending", limit=20)
        user_client.assert_not_called()
        name, payload = rpc_client.rpc.call_args.args
        self.assertEqual(name, "coupang_targets_by_api_key")
        self.assertEqual(payload, {"p_key": "nxk_" + "a" * 43, "p_status": "pending", "p_limit": 20})
        self.assertEqual(result["items"][0]["link_variable"], "LINK_1")
        self.assertEqual(result["auth"], "api_key")

    def test_api_key_report_and_error_mapping(self):
        rpc_client = Mock()
        rpc_client.rpc.return_value = {"workspace_id": WORKSPACE_ID, "item": {"id": REQ_ID, "draft_id": "b-7", "slot_index": 2, "status": "done",
                                       "short_url": "https://link.coupang.com/a/x"}, "applied": {"editor_docs": 1, "publish_drafts": 2}}
        req = self.api.CoupangLinkReportReq(draft_id="b-7", slot_index=2, short_url="https://link.coupang.com/a/x", status="done")
        with patch.object(self.api, "SupabaseAnonRpcClient", return_value=rpc_client):
            result = self.api.coupang_link_report(req, self._key_request("/api/coupang-links"))
        name, payload = rpc_client.rpc.call_args.args
        self.assertEqual(name, "coupang_link_report_by_api_key")
        self.assertEqual((payload["p_draft_id"], payload["p_slot_index"], payload["p_id"]), ("b-7", 2, None))
        self.assertEqual(result["applied"], {"editor_docs": 1, "publish_drafts": 2})
        # malformed keys never reach Supabase
        with patch.object(self.api, "SupabaseAnonRpcClient") as anon:
            with self.assertRaises(HTTPException) as ctx:
                self.api.coupang_targets(self._key_request(key="Bearer abc"))
            self.assertEqual(ctx.exception.status_code, 401)
            anon.assert_not_called()
        for code, status, expected in (("28000", 403, 401), ("P0002", 404, 404), ("22023", 400, 422), ("PGRST202", 404, 503)):
            rpc_client.rpc.side_effect = self.api.SupabaseRestError(status, "x", provider_code=code)
            with patch.object(self.api, "SupabaseAnonRpcClient", return_value=rpc_client):
                with self.assertRaises(HTTPException) as ctx:
                    self.api.coupang_link_report(req, self._key_request("/api/coupang-links"))
            self.assertEqual(ctx.exception.status_code, expected, code)

    def test_anon_rpc_client_only_reaches_the_api_key_rpcs(self):
        import supabase_rest
        seen = []
        response = Mock(status_code=200)
        response.json.return_value = {"items": []}
        anon = supabase_rest.SupabaseAnonRpcClient(http_request=lambda *a, **k: (seen.append(k), response)[1])
        anon.rpc("coupang_targets_by_api_key", {"p_key": "nxk_x"})
        self.assertNotIn("Authorization", seen[0]["headers"])
        for call in (lambda: anon.rpc("transfer_workspace_ownership", {}), lambda: anon.select("coupang_link_requests", {}),
                     lambda: anon.update("blog_editor_docs", {}, {}), lambda: anon.count("workspace_api_keys", {})):
            with self.assertRaises(ValueError):
                call()
        with self.assertRaises(ValueError):
            supabase_rest.SupabaseRestClient("user.jwt").rpc("coupang_targets_by_api_key", {})

    def test_admin_issues_hashed_key_once_and_can_revoke(self):
        import hashlib
        client = Mock()
        key_row = {"id": REQ_ID, "name": "쿠팡 봇", "key_prefix": "nxk_abcdefgh", "scopes": ["coupang"]}
        client.select.side_effect = [
            [{"role": "admin"}], [key_row],
            [{"role": "admin"}], [{**key_row, "revoked_at": "2026-12-21T00:00:00+00:00"}],
        ]
        client.insert.return_value = None
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_api_key_create(WORKSPACE_ID, self.api.WorkspaceApiKeyReq(name=" 쿠팡  봇 "), _request("/api/hosted/x"))
        key = result["key"]
        self.assertRegex(key, r"^nxk_[A-Za-z0-9_-]{40,}$")
        stored = client.insert.call_args.args[1]
        self.assertEqual(stored["key_hash"], hashlib.sha256(key.encode()).hexdigest())
        self.assertNotIn(key, str(stored.values()))
        self.assertEqual(stored["key_prefix"], key[:12])
        self.assertEqual(stored["name"], "쿠팡 봇")
        self.assertEqual(stored["scopes"], ["coupang", "publish"])
        # Column-restricted table: write with return=minimal and read the safe columns back.
        self.assertEqual(client.insert.call_args.kwargs["prefer"], "return=minimal")
        self.assertIsNone(client.insert.call_args.kwargs.get("params"))
        read_back = client.select.call_args_list[1]
        self.assertEqual(read_back.args[0], "workspace_api_keys")
        self.assertNotIn("key_hash", read_back.args[1]["select"])
        self.assertEqual(read_back.args[1]["key_prefix"], f"eq.{key[:12]}")
        self.assertNotIn("key_hash", result["item"])
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            revoked = self.api.hosted_workspace_api_key_revoke(WORKSPACE_ID, REQ_ID, _request("/api/hosted/x"))
        self.assertTrue(revoked["item"]["revoked_at"])
        self.assertEqual(client.update.call_args.kwargs["prefer"], "return=minimal")
        revoke_read = client.select.call_args_list[3]
        self.assertEqual(revoke_read.args[1]["id"], f"eq.{REQ_ID}")
        self.assertNotIn("key_hash", revoke_read.args[1]["select"])
        editor = Mock()
        editor.select.return_value = [{"role": "editor"}]
        with patch.object(self.api, "_hosted_rest_client", return_value=editor):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_workspace_api_key_create(WORKSPACE_ID, self.api.WorkspaceApiKeyReq(name="x"), _request("/api/hosted/x"))
        self.assertEqual(ctx.exception.status_code, 403)
        editor.insert.assert_not_called()

    def test_middleware_lets_api_key_through_only_on_coupang_paths(self):
        key = "nxk_" + "b" * 43
        rpc_client = Mock()
        rpc_client.rpc.return_value = {"workspace_id": WORKSPACE_ID, "items": []}
        with patch.object(self.api, "SupabaseAnonRpcClient", return_value=rpc_client):
            ok_request = _request("/api/coupang-targets", hosted=False, headers={"X-Api-Key": key})
            ok, ok_called = _call_middleware(self.api, ok_request)
            self.assertTrue(ok_called)
            self.assertEqual(ok.status_code, 200)
            self.assertEqual(ok_request.state.watcher_api_key, key)
            result = self.api.coupang_targets(ok_request, status="pending")
            self.assertEqual(result["auth"], "api_key")
            denied_request = _request(f"/api/hosted/workspaces/{WORKSPACE_ID}/api-keys", hosted=False, headers={"X-Api-Key": key})
            denied, denied_called = _call_middleware(self.api, denied_request)
            self.assertFalse(denied_called)
            self.assertEqual(denied.status_code, 401)
            # The Naver/Tistory publish watcher paths now accept the same key.
            manifest_request = _request("/api/naver-blog/manifest", hosted=False, headers={"X-Api-Key": key})
            manifest, manifest_called = _call_middleware(self.api, manifest_request)
            self.assertTrue(manifest_called)
            self.assertEqual(manifest.status_code, 200)
            self.assertEqual(manifest_request.state.watcher_api_key, key)
            report_request = _request("/api/publish/report", hosted=False, headers={"X-Api-Key": key})
            report, report_called = _call_middleware(self.api, report_request)
            self.assertTrue(report_called)
            self.assertEqual(report_request.state.watcher_api_key, key)
            bad_format = _request("/api/coupang-targets", hosted=False, headers={"X-Api-Key": "Bearer abc"})
            bad, bad_called = _call_middleware(self.api, bad_format)
            self.assertFalse(bad_called)
            self.assertEqual(bad.status_code, 401)

    def test_manifest_reports_html_and_unresolved_links(self):
        item = self.api._manifest_item_from_row({
            "post_id": "b-7:tistory", "markdown": "", "body_lines": ["{{LINK_10}}", "{{LINK_2}}"], "html": "<p>{{LINK_2}}</p>",
        })
        self.assertEqual(item["unresolved_links"], ["LINK_2", "LINK_10"])
        self.assertEqual(item["html"], "<p>{{LINK_2}}</p>")


class LocalCoupangLinkTests(unittest.TestCase):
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
        self.cwd = os.getcwd()
        os.chdir(self.temp.name)
        self.api.init_app_db()

    def tearDown(self):
        os.chdir(self.cwd)
        self.temp.cleanup()

    def test_queue_bot_link_and_fill_queue_draft(self):
        api = self.api
        api.naver_blog_draft_save(api.NaverBlogDraftReq(
            post_id="b-9:naver_blog", title="비교", body_lines=["👉 {{LINK_1}}"], html='<a href="{{LINK_1}}">x</a>',
        ), _request(hosted=False))
        api.coupang_link_requests_queue_local(api.CoupangLinkRequestsReq(draft_id="b-9", items=[{"slot_index": 1, "keyword": "처리기"}]))
        targets = api.coupang_targets(_request(hosted=False))
        self.assertEqual([t["keyword"] for t in targets["items"]], ["처리기"])
        manifest = api.naver_blog_manifest(_request(hosted=False))
        self.assertEqual(manifest["items"][0]["unresolved_links"], ["LINK_1"])
        result = api.coupang_link_report(api.CoupangLinkReportReq(
            draft_id="b-9", slot_index=1, short_url="https://link.coupang.com/a/zz9", status="done",
        ), _request("/api/coupang-links", hosted=False))
        self.assertEqual(result["applied"]["publish_drafts"], 1)
        item = api.naver_blog_manifest(_request(hosted=False))["items"][0]
        self.assertEqual(item["body_lines"], ["👉 https://link.coupang.com/a/zz9"])
        self.assertIn("https://link.coupang.com/a/zz9", item["html"])
        self.assertEqual(item["unresolved_links"], [])
        self.assertEqual(api.coupang_targets(_request(hosted=False))["count"], 0)

    def test_local_api_key_must_match_env(self):
        key = "k" * 32
        with patch.dict(os.environ, {"NEXUS_WATCHER_API_KEY": ""}):
            request = _request("/api/coupang-targets", hosted=False, headers={"X-Api-Key": "anything"})
            response, called = _call_middleware(self.api, request)
            self.assertFalse(called)
            self.assertEqual(response.status_code, 401)
        with patch.dict(os.environ, {"NEXUS_WATCHER_API_KEY": key}):
            wrong = _request("/api/coupang-targets", hosted=False, headers={"X-Api-Key": "x" * 32})
            response, called = _call_middleware(self.api, wrong)
            self.assertFalse(called)
            self.assertEqual(response.status_code, 401)
            good = _request("/api/coupang-targets", hosted=False, headers={"X-Api-Key": key})
            response, called = _call_middleware(self.api, good)
            self.assertTrue(called)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(good.state.watcher_api_key, key)
            self.assertEqual(self.api.coupang_targets(good)["count"], 0)


class CoupangMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = (ROOT / "supabase/migrations/20261221130000_nexus_coupang_link_requests.sql").read_text(encoding="utf-8")

    def test_workspace_scoped_rls_and_link_constraint(self):
        self.assertIn("UNIQUE (workspace_id, draft_id, slot_index)", self.sql)
        self.assertIn("ALTER TABLE public.coupang_link_requests ENABLE ROW LEVEL SECURITY", self.sql)
        self.assertIn("REVOKE ALL ON TABLE public.coupang_link_requests FROM PUBLIC, anon, authenticated", self.sql)
        self.assertIn("short_url ~ '^https://link\\.coupang\\.com/'", self.sql)
        self.assertIn("status IN ('pending','done','failed')", self.sql)
        self.assertIn("ADD COLUMN IF NOT EXISTS html text", self.sql)
        self.assertNotIn("service_role", self.sql.lower())

    def test_api_keys_are_hashed_and_rpcs_are_definer_scoped(self):
        self.assertIn("key_hash text NOT NULL UNIQUE", self.sql)
        self.assertIn("GRANT SELECT (id, workspace_id, name, key_prefix, scopes, created_by, created_at, last_used_at, revoked_at)", self.sql)
        self.assertIn("encode(sha256(convert_to(p_key, 'UTF8')), 'hex')", self.sql)
        self.assertIn("REVOKE ALL ON FUNCTION private.resolve_workspace_api_key(text, text) FROM PUBLIC, anon, authenticated", self.sql)
        self.assertEqual(self.sql.count("SET search_path = ''"), 3)
        self.assertIn("AND wm.role IN ('owner','admin','editor')", self.sql)
        self.assertNotIn("GRANT EXECUTE ON FUNCTION private.", self.sql)


if __name__ == "__main__":
    unittest.main()
