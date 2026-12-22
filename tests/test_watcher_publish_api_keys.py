"""X-Api-Key support on the Naver/Tistory publish watcher endpoints and the blog queue flow."""
from __future__ import annotations

import asyncio
import importlib
import os
import sys
import types
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse

ROOT = Path(__file__).resolve().parents[1]
USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
API_KEY = "nxk_" + "a" * 43
PENDING = ("pending", "queued", "ready", "draft", "approved")


def _stubs():
    return {name: types.ModuleType(name) for name in ("video_maker", "yt_uploader", "trend_radar")}


def _request(path="/api/naver-blog/manifest", hosted=True, method="GET", headers=None, state_extra=None):
    state = ({"hosted_user": {"user_id": USER_ID, "role": "authenticated"},
              "hosted_access_token": "verified.user.jwt"} if hosted else {})
    if state_extra:
        state.update(state_extra)
    raw_headers = []
    for name, value in (headers or {}).items():
        raw_headers.append((str(name).lower().encode(), str(value).encode()))
    request = Request({
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": method, "scheme": "https", "path": path, "raw_path": path.encode(),
        "query_string": b"", "headers": raw_headers,
        "server": ("testserver", 443), "client": ("127.0.0.1", 12345), "state": state,
    })
    return request


def _call_middleware(api, request):
    called = []

    async def call_next(_request):
        called.append(True)
        return JSONResponse({"passed": True})

    response = asyncio.run(api.enforce_local_origin_and_session(request, call_next))
    return response, bool(called)


def _key_request(path="/api/naver-blog/manifest", method="GET", key=API_KEY):
    request = _request(path, hosted=False, method=method)
    request.state.watcher_api_key = key
    return request


class _FakeStore:
    """Minimal in-memory stand-in for the two PostgREST tables used by the blog publish flow."""

    def __init__(self):
        self.drafts = {}
        self.reports = []
        self.role = "editor"

    def select(self, table, query):
        if table == "workspace_members":
            role = self.role
            return [{"role": role}] if query.get("workspace_id") == f"eq.{WORKSPACE_ID}" else []
        if table == "naver_blog_drafts":
            rows = [dict(row) for row in self.drafts.values() if row["workspace_id"] == WORKSPACE_ID]
            if query.get("post_id", "").startswith("eq."):
                rows = [r for r in rows if r["post_id"] == query["post_id"][3:]]
            if query.get("channel", "").startswith("eq."):
                rows = [r for r in rows if r["channel"] == query["channel"][3:]]
            status = query.get("status", "")
            if status.startswith("in.(") and status.endswith(")"):
                allowed = status[4:-1].split(",")
                rows = [r for r in rows if r["status"] in allowed]
            if query.get("order", "").startswith("created_at.desc"):
                rows.sort(key=lambda r: (r["created_at"], r["post_id"]), reverse=True)
            else:
                rows.sort(key=lambda r: (r["created_at"], r["post_id"]))
            return rows[: int(query.get("limit", "100"))]
        if table == "publish_reports":
            rows = [dict(r) for r in self.reports if r["workspace_id"] == WORKSPACE_ID]
            return rows
        raise AssertionError("unexpected select table " + table)

    def insert(self, table, payload):
        if table == "naver_blog_drafts":
            row = {"draft_id": f"d-{len(self.drafts) + 1}", "created_at": payload.get("created_at"), **payload}
            self.drafts[row["post_id"]] = row
            return [dict(row)]
        if table == "publish_reports":
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            row = {"report_id": f"r-{len(self.reports) + 1}", "created_at": now, **payload}
            self.reports.append(row)
            return [dict(row)]
        raise AssertionError("unexpected insert table " + table)

    def update(self, table, filters, payload):
        rows = []
        if table == "naver_blog_drafts":
            for key, row in self.drafts.items():
                if filters.get("post_id") == f"eq.{row['post_id']}" and row["workspace_id"] == WORKSPACE_ID:
                    row.update(payload)
                    rows.append(dict(row))
        else:
            raise AssertionError("unexpected update table " + table)
        return rows


class _FakeAnonRpc:
    """Emulates the SECURITY DEFINER publish watcher RPCs against the shared fake store."""

    store = None
    calls = []

    def rpc(self, name, payload):
        self.calls.append((name, dict(payload)))
        store = self.store
        if payload.get("p_key") != API_KEY:
            raise SupabaseRestErrorValue(403, "bad key", provider_code="28000")
        if name == "naver_blog_manifest_by_api_key":
            channel = payload.get("p_channel") or "naver_blog"
            limit = int(payload.get("p_limit") or 20)
            items = [dict(row) for row in store.drafts.values()
                     if row["workspace_id"] == WORKSPACE_ID and row["channel"] == channel
                     and row["status"] in PENDING]
            items.sort(key=lambda r: (r["created_at"], r["post_id"]))
            return {"workspace_id": WORKSPACE_ID, "channel": channel, "items": items[:limit]}
        if name == "publish_report_create_by_api_key":
            draft = store.drafts.get(payload["p_post_id"])
            if draft and draft["channel"] == payload["p_channel"]:
                draft["status"] = payload["p_status"]
                draft["updated_at"] = payload["p_saved_at"]
            row = store.insert("publish_reports", {
                "workspace_id": WORKSPACE_ID, "user_id": USER_ID,
                "post_id": payload["p_post_id"], "channel": payload["p_channel"],
                "status": payload["p_status"], "title": payload["p_title"],
                "editor_url": payload["p_editor_url"], "saved_at": payload["p_saved_at"],
                "error": payload["p_error"],
            })[0]
            return {"workspace_id": WORKSPACE_ID, "item": row}
        if name == "publish_reports_by_api_key":
            items = [dict(row) for row in store.reports if row["workspace_id"] == WORKSPACE_ID]
            channel = payload.get("p_channel") or ""
            if channel:
                items = [r for r in items if r["channel"] == channel]
            return {"workspace_id": WORKSPACE_ID, "channel": channel, "items": items}
        raise AssertionError("unexpected rpc " + name)


class SupabaseRestErrorValue(Exception):
    def __init__(self, status_code, message, provider_code=None):
        super().__init__(message)
        self.status_code = status_code
        self.provider_code = provider_code


class HostedWatcherApiKeyTests(unittest.TestCase):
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

    def test_manifest_with_api_key_uses_scoped_rpc_without_a_user_session(self):
        rpc_client = Mock()
        rpc_client.rpc.return_value = {
            "workspace_id": WORKSPACE_ID,
            "channel": "naver_blog",
            "items": [{
                "post_id": "b-7:naver_blog", "channel": "naver_blog", "title": "경량패딩 추천",
                "body_lines": ["첫 문단", "{{LINK_1}}"], "markdown": "", "html": "<p>{{LINK_1}}</p>",
                "images": [], "tags": ["경량패딩"], "status": "approved",
                "created_at": "2026-12-18T00:00:00Z", "updated_at": "2026-12-18T00:01:00Z",
            }],
        }
        with patch.object(self.api, "SupabaseAnonRpcClient", return_value=rpc_client), \
                patch.object(self.api, "_hosted_rest_client") as user_client:
            result = self.api.naver_blog_manifest(_key_request(), channel="naver_blog", limit=20)
        user_client.assert_not_called()
        name, payload = rpc_client.rpc.call_args.args
        self.assertEqual(name, "naver_blog_manifest_by_api_key")
        self.assertEqual(payload, {"p_key": API_KEY, "p_channel": "naver_blog", "p_limit": 20})
        self.assertEqual(result["auth"], "api_key")
        self.assertEqual(result["storage"], "server")
        self.assertEqual(result["workspace_id"], WORKSPACE_ID)
        self.assertEqual(result["count"], 1)
        item = result["items"][0]
        self.assertEqual(item["post_id"], "b-7:naver_blog")
        self.assertEqual(item["unresolved_links"], ["LINK_1"])
        self.assertIn("pending", result["pending_statuses"])

    def test_report_create_with_api_key_shape_validation_and_error_mapping(self):
        rpc_client = Mock()
        rpc_client.rpc.return_value = {
            "workspace_id": WORKSPACE_ID,
            "item": {
                "report_id": "r-1", "post_id": "nexus-1:naver_blog", "channel": "naver_blog",
                "status": "draft_saved", "title": "경량패딩 추천",
                "editor_url": "https://blog.naver.com/PostWriteForm.naver?logNo=1",
                "saved_at": "2026-12-18T00:30:00+00:00", "error": "",
                "created_at": "2026-12-18T00:31:00+00:00",
            },
        }
        req = self.api.PublishReportReq(
            post_id=" nexus-1:naver_blog ", channel="naver_blog", status="draft_saved",
            title="  경량패딩  추천  ", editor_url="https://blog.naver.com/PostWriteForm.naver?logNo=1",
            saved_at="2026-12-18T09:30:00+09:00",
        )
        with patch.object(self.api, "SupabaseAnonRpcClient", return_value=rpc_client), \
                patch.object(self.api, "_hosted_rest_client") as user_client:
            result = self.api.publish_report_create(req, _key_request("/api/publish/report", "POST"))
        user_client.assert_not_called()
        name, payload = rpc_client.rpc.call_args.args
        self.assertEqual(name, "publish_report_create_by_api_key")
        self.assertEqual(payload["p_key"], API_KEY)
        self.assertEqual(payload["p_post_id"], "nexus-1:naver_blog")
        self.assertEqual(payload["p_channel"], "naver_blog")
        self.assertEqual(payload["p_status"], "draft_saved")
        self.assertEqual(payload["p_title"], "경량패딩 추천")
        self.assertEqual(payload["p_saved_at"], "2026-12-18T00:30:00+00:00")
        self.assertEqual(result["auth"], "api_key")
        self.assertEqual(result["storage"], "server")
        self.assertEqual(result["item"]["status_label"], "임시저장")

        # Validation happens before the RPC is reached.
        for bad in (
            dict(post_id="p", status="unknown"),
            dict(post_id="p", status="draft_saved", editor_url="javascript:alert(1)"),
            dict(post_id="   ", status="draft_saved"),
        ):
            with self.subTest(bad=bad), self.assertRaises(HTTPException) as raised:
                self.api.publish_report_create(self.api.PublishReportReq(**bad), _key_request("/api/publish/report", "POST"))
            self.assertEqual(raised.exception.status_code, 422)

        # Malformed key never reaches Supabase.
        with patch.object(self.api, "SupabaseAnonRpcClient") as anon:
            with self.assertRaises(HTTPException) as raised:
                self.api.naver_blog_manifest(_key_request(key="Bearer abc"))
            self.assertEqual(raised.exception.status_code, 401)
            anon.assert_not_called()

        for code, status, expected in (("28000", 403, 401), ("22023", 400, 422), ("PGRST202", 404, 503), ("42P01", 404, 503)):
            rpc_client.rpc.side_effect = self.api.SupabaseRestError(status, "x", provider_code=code)
            with patch.object(self.api, "SupabaseAnonRpcClient", return_value=rpc_client):
                with self.assertRaises(HTTPException) as raised:
                    self.api.publish_report_create(req, _key_request("/api/publish/report", "POST"))
            self.assertEqual(raised.exception.status_code, expected, code)

    def test_report_list_with_api_key_collapses_latest_status_per_post(self):
        rpc_client = Mock()
        rpc_client.rpc.return_value = {
            "workspace_id": WORKSPACE_ID,
            "items": [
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
        }
        with patch.object(self.api, "SupabaseAnonRpcClient", return_value=rpc_client), \
                patch.object(self.api, "_hosted_rest_client") as user_client:
            result = self.api.publish_report_list(_key_request("/api/publish/report"), channel="", limit=50)
        user_client.assert_not_called()
        name, payload = rpc_client.rpc.call_args.args
        self.assertEqual(name, "publish_reports_by_api_key")
        self.assertEqual(payload, {"p_key": API_KEY, "p_channel": "", "p_limit": 50})
        self.assertEqual(result["auth"], "api_key")
        self.assertEqual(result["workspace_id"], WORKSPACE_ID)
        self.assertEqual(result["history_count"], 3)
        self.assertEqual(result["summary"]["draft_saved"], 1)
        self.assertEqual(result["summary"]["published"], 1)
        self.assertEqual(result["summary"]["failed"], 0)
        latest = {(row["post_id"], row["channel"]): row for row in result["items"]}
        self.assertEqual(latest[("post-1", "naver_blog")]["status"], "draft_saved")

    def test_middleware_allows_api_key_on_watcher_paths_and_still_blocks_other_paths(self):
        for path, method in (
            ("/api/naver-blog/manifest", "GET"),
            ("/api/publish/report", "POST"),
            ("/api/publish/report", "GET"),
            ("/api/coupang-targets", "GET"),
        ):
            request = _request(path, hosted=False, method=method, headers={"X-Api-Key": API_KEY})
            response, called = _call_middleware(self.api, request)
            self.assertTrue(called, path)
            self.assertEqual(response.status_code, 200, path)
            self.assertEqual(request.state.watcher_api_key, API_KEY)
            self.assertFalse(hasattr(request.state, "hosted_user"))

        denied = _request("/api/hosted/workspaces/" + WORKSPACE_ID + "/api-keys", hosted=False,
                          headers={"X-Api-Key": API_KEY})
        response, called = _call_middleware(self.api, denied)
        self.assertFalse(called)
        self.assertEqual(response.status_code, 401)

        malformed = _request("/api/naver-blog/manifest", hosted=False, headers={"X-Api-Key": "Bearer abc"})
        response, called = _call_middleware(self.api, malformed)
        self.assertFalse(called)
        self.assertEqual(response.status_code, 401)

        # Without X-Api-Key the bearer requirement is unchanged.
        bare = _request("/api/naver-blog/manifest", hosted=False)
        response, called = _call_middleware(self.api, bare)
        self.assertFalse(called)
        self.assertEqual(response.status_code, 401)

    def test_anon_rpc_allowlist_covers_publish_watcher_rpcs(self):
        import supabase_rest
        seen = []
        response = Mock(status_code=200)
        response.json.return_value = {"items": []}
        anon = supabase_rest.SupabaseAnonRpcClient(http_request=lambda *a, **k: (seen.append(k), response)[1])
        for name in ("naver_blog_manifest_by_api_key", "publish_report_create_by_api_key", "publish_reports_by_api_key"):
            anon.rpc(name, {"p_key": "nxk_x"})
            self.assertNotIn("Authorization", seen[-1]["headers"])
        for call in (
            lambda: anon.rpc("claim_next_shorts_job_for_workspace", {}),
            lambda: anon.select("naver_blog_drafts", {}),
            lambda: anon.update("publish_reports", {}, {}),
        ):
            with self.assertRaises(ValueError):
                call()
        with self.assertRaises(ValueError):
            supabase_rest.SupabaseRestClient("user.jwt").rpc("naver_blog_manifest_by_api_key", {})

    def test_blog_queue_review_approve_manifest_report_flow_end_to_end(self):
        store = _FakeStore()
        rpc = _FakeAnonRpc()
        rpc.store = store
        rpc.calls = []
        user_request = _request("/api/hosted/workspaces/" + WORKSPACE_ID + "/naver-blog/drafts", hosted=True)

        store_patch = patch.object(self.api, "_hosted_rest_client", return_value=store)
        store_patch.start()
        self.addCleanup(store_patch.stop)

        # 1) 02 제작: block editor sends the post to the Naver queue (status pending).
        queued = self.api.hosted_naver_blog_draft_save(
            WORKSPACE_ID,
            self.api.NaverBlogDraftReq(
                post_id="b-7:naver_blog", channel="naver_blog", title="AI안경 비교",
                body_lines=["도입", "{{LINK_1}} CTA"], html="<p>도입</p><p>{{LINK_1}}</p>",
                images=[{"placeholder": "img1", "url": "https://example.test/1.png"}],
                tags=["AI안경"], status="pending",
            ),
            user_request,
        )
        self.assertTrue(queued["created"])
        self.assertEqual(queued["item"]["status"], "pending")

        # 2) 03 검토·승인: the queue lists the pending draft and the editor approves it.
        listed = self.api.hosted_naver_blog_drafts_list(WORKSPACE_ID, user_request, limit=50)
        self.assertEqual([item["post_id"] for item in listed["items"]], ["b-7:naver_blog"])
        approved = self.api.hosted_naver_blog_draft_save(
            WORKSPACE_ID,
            self.api.NaverBlogDraftReq(
                post_id="b-7:naver_blog", channel="naver_blog", title="AI안경 비교",
                body_lines=["도입", "{{LINK_1}} CTA"], html="<p>도입</p><p>{{LINK_1}}</p>",
                images=[{"placeholder": "img1", "url": "https://example.test/1.png"}],
                tags=["AI안경"], status="approved",
            ),
            user_request,
        )
        self.assertFalse(approved["created"])
        self.assertEqual(approved["item"]["status"], "approved")

        # 3) Bearer manifest still returns the approved draft for the watcher.
        fake_client = Mock()
        fake_client.select.side_effect = [[{"role": "editor"}], store.select("naver_blog_drafts", {
            "workspace_id": f"eq.{WORKSPACE_ID}", "channel": "eq.naver_blog",
            "status": "in.(" + ",".join(PENDING) + ")", "order": "created_at.asc,post_id.asc", "limit": "20"})]
        with patch.object(self.api, "_hosted_rest_client", return_value=fake_client):
            bearer_manifest = self.api.naver_blog_manifest(
                _request("/api/naver-blog/manifest", headers={"X-Nexus-Workspace": WORKSPACE_ID})
            )
        self.assertEqual(bearer_manifest["count"], 1)
        self.assertEqual(bearer_manifest["items"][0]["status"], "approved")

        # 4) The home-PC watcher uses X-Api-Key: manifest -> claim -> report draft_saved.
        with patch.object(self.api, "SupabaseAnonRpcClient", return_value=rpc):
            key_manifest = self.api.naver_blog_manifest(_key_request(), channel="naver_blog", limit=20)
            self.assertEqual(key_manifest["count"], 1)
            self.assertEqual(key_manifest["items"][0]["post_id"], "b-7:naver_blog")
            report = self.api.publish_report_create(
                self.api.PublishReportReq(
                    post_id="b-7:naver_blog", channel="naver_blog", status="draft_saved",
                    title="AI안경 비교", editor_url="https://blog.naver.com/PostWriteForm.naver?logNo=77",
                    saved_at="2026-12-23T09:00:00+09:00",
                ),
                _key_request("/api/publish/report", "POST"),
            )
            self.assertEqual(report["auth"], "api_key")
            self.assertEqual(report["item"]["status"], "draft_saved")
            after_manifest = self.api.naver_blog_manifest(_key_request(), channel="naver_blog", limit=20)
            self.assertEqual(after_manifest["count"], 0)
            reports = self.api.publish_report_list(_key_request("/api/publish/report"), channel="naver_blog", limit=50)
            self.assertEqual(reports["items"][0]["status"], "draft_saved")
            self.assertEqual(reports["items"][0]["editor_url"], "https://blog.naver.com/PostWriteForm.naver?logNo=77")
            self.assertEqual(reports["summary"]["draft_saved"], 1)
        self.assertEqual(store.drafts["b-7:naver_blog"]["status"], "draft_saved")


class LocalWatcherApiKeyTests(unittest.TestCase):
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

    def test_local_api_key_matches_env_on_publish_watcher_paths(self):
        key = "k" * 32
        with patch.dict(os.environ, {"NEXUS_WATCHER_API_KEY": key}):
            for path, method in (("/api/naver-blog/manifest", "GET"), ("/api/publish/report", "POST")):
                good = _request(path, hosted=False, method=method, headers={"X-Api-Key": key})
                response, called = _call_middleware(self.api, good)
                self.assertTrue(called, path)
                self.assertEqual(good.state.watcher_api_key, key)
                wrong = _request(path, hosted=False, method=method, headers={"X-Api-Key": "x" * 32})
                response, called = _call_middleware(self.api, wrong)
                self.assertFalse(called)
                self.assertEqual(response.status_code, 401)


class PublishWatcherMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = (ROOT / "supabase/migrations/20261223000000_nexus_publish_watcher_api_keys.sql").read_text(encoding="utf-8")
        cls.claim_sql = (ROOT / "supabase/migrations/20261223001000_nexus_render_worker_workspace_claim.sql").read_text(encoding="utf-8")

    def test_scopes_allow_publish_and_keys_are_hashed_and_revoked_safely(self):
        self.assertIn("scopes <@ ARRAY['coupang','publish']::text[]", self.sql)
        self.assertIn("encode(sha256(convert_to(p_key, 'UTF8')), 'hex')", self.sql)
        self.assertIn("k.revoked_at IS NULL", self.sql)
        self.assertIn("AND k.scopes && p_scopes", self.sql)
        self.assertIn("AND wm.role IN ('owner','admin','editor')", self.sql)
        self.assertIn("REVOKE ALL ON FUNCTION private.resolve_workspace_api_key_context(text, text[]) FROM PUBLIC, anon, authenticated", self.sql)
        self.assertNotIn("GRANT EXECUTE ON FUNCTION private.", self.sql)
        self.assertNotIn("service_role", self.sql.lower())

    def test_public_rpcs_are_definer_scoped_and_anon_executable(self):
        self.assertEqual(self.sql.count("SET search_path = ''"), 4)
        for signature in (
            "public.naver_blog_manifest_by_api_key(text, text, integer)",
            "public.publish_report_create_by_api_key(text, text, text, text, text, text, timestamptz, text)",
            "public.publish_reports_by_api_key(text, text, integer)",
        ):
            self.assertIn(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC, authenticated", self.sql)
            self.assertIn(f"GRANT EXECUTE ON FUNCTION {signature} TO anon", self.sql)
        self.assertIn("ARRAY['publish','coupang']", self.sql)
        self.assertIn("v_status NOT IN ('draft_saved','published','failed')", self.sql)
        self.assertIn("AND status IN ('pending','queued','ready','draft','approved')", self.sql)

    def test_workspace_scoped_claim_is_service_role_only(self):
        self.assertIn("public.claim_next_shorts_job_for_workspace(", self.claim_sql)
        self.assertIn("IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role'", self.claim_sql)
        self.assertIn("AND j.workspace_id = p_workspace_id", self.claim_sql)
        self.assertIn("REVOKE ALL ON FUNCTION public.claim_next_shorts_job_for_workspace(text, text, integer, integer) FROM PUBLIC, anon, authenticated", self.claim_sql)
        self.assertIn("GRANT EXECUTE ON FUNCTION public.claim_next_shorts_job_for_workspace(text, text, integer, integer) TO service_role", self.claim_sql)


if __name__ == "__main__":
    unittest.main()
