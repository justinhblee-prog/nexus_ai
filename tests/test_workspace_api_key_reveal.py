"""Owner/admin re-view & copy of workspace API keys (encrypted copy + reveal endpoint)."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import importlib
import json
import os
import re
import secrets
import sys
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
KEY_ID = "33333333-3333-4333-8333-333333333333"
REVEAL_PATH = f"/api/hosted/workspaces/{WORKSPACE_ID}/api-keys/{KEY_ID}/reveal"
MIGRATION = ROOT / "supabase/migrations/20270102200000_nexus_workspace_api_key_reveal.sql"


def _stubs():
    return {name: types.ModuleType(name) for name in ("video_maker", "yt_uploader", "trend_radar")}


def _request(path=REVEAL_PATH, hosted=True, method="POST", headers=None):
    state = ({"hosted_user": {"user_id": USER_ID, "role": "authenticated"},
              "hosted_access_token": "verified.user.jwt"} if hosted else {})
    raw_headers = [(b"x-nexus-workspace", WORKSPACE_ID.encode())] if hosted else []
    for name, value in (headers or {}).items():
        raw_headers.append((str(name).lower().encode(), str(value).encode()))
    return Request({
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": method, "scheme": "https", "path": path, "raw_path": path.encode(),
        "query_string": b"", "headers": raw_headers,
        "server": ("testserver", 443), "client": ("127.0.0.1", 12345), "state": state,
    })


def _call_middleware(api, request):
    called = []

    async def call_next(_request):
        called.append(True)
        return JSONResponse({"passed": True})

    response = asyncio.run(api.enforce_local_origin_and_session(request, call_next))
    return response, bool(called)


def _new_key():
    return "nxk_" + secrets.token_urlsafe(32)


class WorkspaceApiKeyRevealTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vault_key = base64.urlsafe_b64encode(b"k" * 32).decode("ascii").rstrip("=")
        cls.env_patch = patch.dict(os.environ, {
            "NEXUS_API_PASSWORD": "unit-test-password-12",
            "NEXUS_SESSION_SECRET": "s" * 48,
            "NEXUS_HOSTED_AUTH_ENABLED": "true",
            "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
            "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key",
            "NEXUS_TOKEN_ENCRYPTION_KEY": cls.vault_key,
            "NEXUS_TOKEN_ENCRYPTION_KEY_VERSION": "v1",
        })
        cls.env_patch.start()
        cls.module_patch = patch.dict(sys.modules, _stubs())
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")
        import token_vault
        cls.token_vault = token_vault

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def _row(self, key, *, revoked_at=None, with_ciphertext=True):
        row = {
            "id": KEY_ID, "workspace_id": WORKSPACE_ID, "name": "집 PC 봇",
            "key_prefix": key[:12], "scopes": ["coupang", "publish"],
            "created_by": USER_ID, "created_at": "2027-01-01T00:00:00+00:00",
            "last_used_at": None, "revoked_at": revoked_at,
            "encrypted_key": None, "encrypted_key_version": None,
        }
        if with_ciphertext:
            encrypted = self.token_vault.encrypt_workspace_api_key(key)
            row["encrypted_key"] = encrypted["ciphertext_hex"]
            row["encrypted_key_version"] = encrypted["key_version"]
        return row

    # ---- issue: encrypted copy next to the auth-only hash -------------------------------

    def test_issue_stores_encrypted_copy_and_keeps_hash_authentication(self):
        key_holder = {}
        client = Mock()
        client.insert.return_value = None

        def select(table, query):
            if table == "workspace_members":
                return [{"role": "admin"}]
            readback = {"id": KEY_ID, "workspace_id": WORKSPACE_ID, "name": "집 PC 봇",
                        "key_prefix": query["key_prefix"].split(".", 1)[1][:12], "scopes": ["coupang", "publish"],
                        "created_by": USER_ID, "created_at": "2027-01-01T00:00:00+00:00",
                        "last_used_at": None, "revoked_at": None}
            return [readback]

        client.select.side_effect = select
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_api_key_create(
                WORKSPACE_ID, self.api.WorkspaceApiKeyReq(name="집 PC 봇"), _request())
        key = result["key"]
        key_holder["key"] = key
        self.assertRegex(key, r"^nxk_[A-Za-z0-9_-]{40,}$")
        stored = client.insert.call_args.args[1]
        # Auth flow unchanged: SHA-256 hash + prefix only decide X-Api-Key validity.
        self.assertEqual(stored["key_hash"], hashlib.sha256(key.encode()).hexdigest())
        self.assertEqual(stored["key_prefix"], key[:12])
        self.assertNotIn(key, str(stored.values()))
        # Embedded encrypted copy: not plaintext, decrypts with the server vault key back to the key.
        self.assertRegex(stored["encrypted_key"], r"^[0-9a-f]+$")
        self.assertGreaterEqual(len(stored["encrypted_key"]), 58)
        self.assertLessEqual(len(stored["encrypted_key"]), 8192)
        self.assertNotIn(key, stored["encrypted_key"])
        self.assertEqual(stored["encrypted_key_version"], "v1")
        self.assertEqual(self.token_vault.decrypt_workspace_api_key(stored["encrypted_key"], "v1"), key)
        # Response still shows the key once, never exposes the ciphertext/hash, and marks it revealable.
        self.assertTrue(result["item"]["can_reveal"])
        self.assertNotIn("encrypted_key", result["item"])
        self.assertNotIn("key_hash", result["item"])
        self.assertEqual(client.insert.call_args.kwargs["prefer"], "return=minimal")

    def test_issue_falls_back_to_hash_only_when_migration_is_not_applied(self):
        client = Mock()
        missing = self.api.SupabaseRestError(400, "column missing", provider_code="PGRST204")
        client.insert.side_effect = [missing, None]
        client.select.side_effect = [
            [{"role": "owner"}],
            [{"id": KEY_ID, "workspace_id": WORKSPACE_ID, "name": "봇", "key_prefix": "nxk_placeholder",
              "scopes": ["coupang", "publish"], "created_by": USER_ID, "created_at": "2027-01-01T00:00:00+00:00",
              "last_used_at": None, "revoked_at": None}],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_api_key_create(
                WORKSPACE_ID, self.api.WorkspaceApiKeyReq(name="봇"), _request())
        key = result["key"]
        self.assertEqual(client.insert.call_count, 2)
        first, second = client.insert.call_args_list
        self.assertIn("encrypted_key", first.args[1])
        self.assertNotIn("encrypted_key", second.args[1])
        self.assertEqual(second.args[1]["key_hash"], hashlib.sha256(key.encode()).hexdigest())
        self.assertTrue(result["key"].startswith("nxk_"))
        self.assertFalse(result["item"]["can_reveal"])

    def test_issue_still_works_without_a_token_vault(self):
        client = Mock()
        client.insert.return_value = None
        client.select.side_effect = [
            [{"role": "owner"}],
            [{"id": KEY_ID, "workspace_id": WORKSPACE_ID, "name": "봇", "key_prefix": "nxk_x",
              "scopes": ["coupang", "publish"], "created_by": USER_ID, "created_at": "2027-01-01T00:00:00+00:00",
              "last_used_at": None, "revoked_at": None}],
        ]
        with patch.dict(os.environ, {"NEXUS_TOKEN_ENCRYPTION_KEY": "", "NEXUS_TOKEN_ENCRYPTION_KEYS_JSON": ""}), \
                patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_api_key_create(
                WORKSPACE_ID, self.api.WorkspaceApiKeyReq(name="봇"), _request())
        self.assertEqual(client.insert.call_count, 1)
        self.assertNotIn("encrypted_key", client.insert.call_args.args[1])
        self.assertTrue(result["key"].startswith("nxk_"))
        self.assertFalse(result["item"]["can_reveal"])

    # ---- reveal: owner/admin only, no-store, active keys only --------------------------

    def test_owner_and_admin_can_reveal_with_no_store_headers(self):
        for role in ("owner", "admin"):
            key = _new_key()
            client = Mock()
            client.select.side_effect = [[{"role": role}], [self._row(key)]]
            with patch.object(self.api, "_hosted_rest_client", return_value=client):
                response = self.api.hosted_workspace_api_key_reveal(WORKSPACE_ID, KEY_ID, _request())
            self.assertIsInstance(response, JSONResponse)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers.get("cache-control"), "no-store")
            body = json.loads(response.body.decode("utf-8"))
            self.assertEqual(body["key"], key)
            self.assertNotIn(key, json.dumps(body["item"]))
            self.assertNotIn("encrypted_key", body["item"])
            self.assertNotIn("key_hash", body["item"])
            self.assertTrue(body["item"]["can_reveal"])
            query = client.select.call_args_list[1].args[1]
            self.assertIn("encrypted_key", query["select"])
            self.assertNotIn("key_hash", query["select"])
            self.assertEqual(query["workspace_id"], f"eq.{WORKSPACE_ID}")
            self.assertEqual(query["id"], f"eq.{KEY_ID}")

    def test_non_admin_roles_are_rejected_before_reading_the_key(self):
        for role in ("editor", "viewer"):
            client = Mock()
            client.select.return_value = [{"role": role}]
            with patch.object(self.api, "_hosted_rest_client", return_value=client):
                with self.assertRaises(HTTPException) as ctx:
                    self.api.hosted_workspace_api_key_reveal(WORKSPACE_ID, KEY_ID, _request())
            self.assertEqual(ctx.exception.status_code, 403)
            # Only the membership lookup ran; the encrypted key row was never requested.
            self.assertEqual(client.select.call_count, 1)
            self.assertEqual(client.select.call_args.args[0], "workspace_members")
        # A non-member gets the existing 404 from the shared membership check.
        outsider = Mock()
        outsider.select.return_value = []
        with patch.object(self.api, "_hosted_rest_client", return_value=outsider):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_workspace_api_key_reveal(WORKSPACE_ID, KEY_ID, _request())
        self.assertEqual(ctx.exception.status_code, 404)
        self.assertEqual(outsider.select.call_count, 1)

    def test_revoked_key_is_never_revealed(self):
        key = _new_key()
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [self._row(key, revoked_at="2027-01-02T00:00:00+00:00")]]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_workspace_api_key_reveal(WORKSPACE_ID, KEY_ID, _request())
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertNotIn(key, str(ctx.exception.detail))

    def test_legacy_key_without_ciphertext_is_reported_honestly(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [self._row(_new_key(), with_ciphertext=False)]]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_workspace_api_key_reveal(WORKSPACE_ID, KEY_ID, _request())
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("before encrypted storage", ctx.exception.detail)

    def test_missing_key_and_bad_id(self):
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], []]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_workspace_api_key_reveal(WORKSPACE_ID, KEY_ID, _request())
        self.assertEqual(ctx.exception.status_code, 404)
        with patch.object(self.api, "_hosted_rest_client") as no_client:
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_workspace_api_key_reveal(WORKSPACE_ID, "not-a-uuid", _request())
        self.assertEqual(ctx.exception.status_code, 422)
        no_client.assert_not_called()

    def test_tampered_ciphertext_and_unconfigured_vault_fail_closed(self):
        key = _new_key()
        tampered = self._row(key)
        hexed = tampered["encrypted_key"]
        tampered["encrypted_key"] = hexed[:-2] + ("00" if hexed[-2:] != "00" else "ff")
        client = Mock()
        client.select.side_effect = [[{"role": "owner"}], [tampered]]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_workspace_api_key_reveal(WORKSPACE_ID, KEY_ID, _request())
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertNotIn(key, str(ctx.exception.detail))
        # A prefix mismatch between the decrypted key and key_prefix is also rejected.
        mismatched = self._row(key)
        mismatched["key_prefix"] = "nxk_something"
        client2 = Mock()
        client2.select.side_effect = [[{"role": "owner"}], [mismatched]]
        with patch.object(self.api, "_hosted_rest_client", return_value=client2):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_workspace_api_key_reveal(WORKSPACE_ID, KEY_ID, _request())
        self.assertEqual(ctx.exception.status_code, 409)
        # Without the server vault key the endpoint says it is not configured instead of leaking anything.
        client3 = Mock()
        client3.select.side_effect = [[{"role": "owner"}], [self._row(key)]]
        with patch.dict(os.environ, {"NEXUS_TOKEN_ENCRYPTION_KEY": "", "NEXUS_TOKEN_ENCRYPTION_KEYS_JSON": ""}), \
                patch.object(self.api, "_hosted_rest_client", return_value=client3):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_workspace_api_key_reveal(WORKSPACE_ID, KEY_ID, _request())
        self.assertEqual(ctx.exception.status_code, 503)

    def test_reveal_reports_missing_migration(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            self.api.SupabaseRestError(400, "column missing", provider_code="42703"),
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as ctx:
                self.api.hosted_workspace_api_key_reveal(WORKSPACE_ID, KEY_ID, _request())
        self.assertEqual(ctx.exception.status_code, 503)
        self.assertIn("migration", ctx.exception.detail)

    def test_watcher_api_key_cannot_call_the_reveal_endpoint(self):
        request = _request(hosted=False, headers={"X-Api-Key": _new_key()})
        response, called = _call_middleware(self.api, request)
        self.assertFalse(called)
        self.assertEqual(response.status_code, 401)

    # ---- list: capability flag, no ciphertext, legacy & missing-migration handling ----

    def test_list_marks_reveal_capability_without_returning_ciphertext(self):
        key = _new_key()
        rows = [
            self._row(key),
            {**self._row(_new_key(), with_ciphertext=False), "id": "44444444-4444-4444-8444-444444444444"},
            self._row(key, revoked_at="2027-01-02T00:00:00+00:00"),
        ]
        client = Mock()
        client.select.side_effect = [[{"role": "admin"}], rows]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_api_keys_list(WORKSPACE_ID, _request(method="GET"))
        self.assertEqual(result["count"], 3)
        self.assertEqual([item["can_reveal"] for item in result["items"]], [True, False, False])
        for item in result["items"]:
            self.assertNotIn("encrypted_key", item)
            self.assertNotIn("encrypted_key_version", item)
            self.assertNotIn("key_hash", item)
        query = client.select.call_args_list[1].args[1]
        self.assertNotIn("key_hash", query["select"])

    def test_list_falls_back_while_the_migration_is_not_applied(self):
        client = Mock()
        missing = self.api.SupabaseRestError(400, "column missing", provider_code="42703")
        client.select.side_effect = [
            [{"role": "owner"}],
            missing,
            [{"id": KEY_ID, "workspace_id": WORKSPACE_ID, "name": "봇", "key_prefix": "nxk_abcdefgh",
              "scopes": ["coupang", "publish"], "created_by": USER_ID, "created_at": "2027-01-01T00:00:00+00:00",
              "last_used_at": None, "revoked_at": None}],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_api_keys_list(WORKSPACE_ID, _request(method="GET"))
        self.assertEqual(result["count"], 1)
        self.assertFalse(result["items"][0]["can_reveal"])
        self.assertEqual(client.select.call_args_list[2].args[1]["select"], self.api.WORKSPACE_API_KEY_COLUMNS)

    def test_revoke_response_stays_safe_after_the_change(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [self._row(_new_key(), revoked_at="2027-01-02T00:00:00+00:00")],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_api_key_revoke(WORKSPACE_ID, KEY_ID, _request())
        self.assertTrue(result["item"]["revoked_at"])
        self.assertFalse(result["item"]["can_reveal"])
        self.assertNotIn("encrypted_key", result["item"])

    # ---- source / migration contract ---------------------------------------------------

    def test_migration_is_additive_and_scoped_to_owner_admin(self):
        sql = MIGRATION.read_text(encoding="utf-8")
        self.assertIn("ADD COLUMN IF NOT EXISTS encrypted_key text", sql)
        self.assertIn("ADD COLUMN IF NOT EXISTS encrypted_key_version text", sql)
        self.assertIn("CHECK (", sql)
        # PostgreSQL regex repetition bounds cap at 255, so {58,8192} would fail at
        # evaluation time (SQLSTATE 2201B); the SQL contract is hex regex + length().
        self.assertIn("encrypted_key ~ '^[0-9a-f]+$'", sql)
        self.assertIn("length(encrypted_key) BETWEEN 58 AND 8192", sql)
        self.assertNotIn("{58,8192}", sql)
        self.assertIn("encrypted_key_version ~ '^[A-Za-z0-9_-]{1,32}$'", sql)
        self.assertIn("GRANT SELECT (encrypted_key, encrypted_key_version)", sql)
        self.assertIn("GRANT INSERT (encrypted_key, encrypted_key_version)", sql)
        # No plaintext column, no RLS/policy weakening, no destructive statement.
        self.assertNotRegex(sql, r"(?i)\b(DROP\s+COLUMN|DROP\s+POLICY|CREATE\s+POLICY|ALTER\s+POLICY)\b")
        self.assertNotRegex(sql, r"(?i)\b(plaintext|plain_key|key_plain|raw_key)\b")
        self.assertNotIn("DISABLE ROW LEVEL SECURITY", sql)
        # The existing hash-only column grants stay untouched in their original migration.
        original = (ROOT / "supabase/migrations/20261221130000_nexus_coupang_link_requests.sql").read_text(encoding="utf-8")
        self.assertIn("GRANT SELECT (id, workspace_id, name, key_prefix, scopes, created_by, created_at, last_used_at, revoked_at)", original)
        self.assertNotIn("key_hash", self.api.WORKSPACE_API_KEY_COLUMNS)
        self.assertNotIn("encrypted", self.api.WORKSPACE_API_KEY_COLUMNS)

    def test_endpoint_source_contract(self):
        src = (ROOT / "api_server.py").read_text(encoding="utf-8")
        self.assertIn('@app.post("/api/hosted/workspaces/{workspace_id}/api-keys/{key_id}/reveal")', src)
        self.assertIn('"Cache-Control": "no-store"', src)
        self.assertIn("encrypt_workspace_api_key", src)
        self.assertIn("decrypt_workspace_api_key", src)
        reveal = src.split("def hosted_workspace_api_key_reveal", 1)[1].split("\n@app.", 1)[0]
        self.assertIn("_require_workspace_api_key_admin", reveal)
        self.assertIn("revoked_at", reveal)
        self.assertIn("no-store", reveal)
        # The plaintext key is never logged.
        self.assertNotRegex(reveal, r"logger\.\w+\([^)]*\bkey\b")

    def test_ui_exposes_view_copy_hide(self):
        src = (ROOT / "frontend/nexus-api-keys.js").read_text(encoding="utf-8")
        for needle in ("data-ak-reveal", "data-ak-copy", "숨기기", "보기", "복사", "/reveal",
                       "이전 발급 키 (재발급 시 다시 보기 가능)", "can_reveal"):
            self.assertIn(needle, src)
        self.assertNotRegex(src, r"localStorage|sessionStorage")


if __name__ == "__main__":
    unittest.main()
