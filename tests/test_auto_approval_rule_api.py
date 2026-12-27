import importlib
import os
import re
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import UUID

from fastapi import HTTPException
from starlette.requests import Request

USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
APPROVAL_ID = UUID("55555555-5555-4555-8555-555555555555")
MIGRATION = Path(__file__).resolve().parents[1] / "supabase" / "migrations" / "20261227230000_nexus_auto_approval_rules.sql"


class AutoApprovalRuleApiTests(unittest.TestCase):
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
        stubs = {name: types.ModuleType(name) for name in ("video_maker", "yt_uploader", "trend_radar")}
        stubs["trend_radar"].MARKET_REGIONS = tuple((code,) for code in ("KR", "US", "JP", "GB"))
        cls.module_patch = patch.dict(sys.modules, stubs)
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")
        cls.RestError = cls.api.SupabaseRestError

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def request(self):
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST",
            "scheme": "https", "path": "/x", "raw_path": b"/x", "query_string": b"", "headers": [],
            "server": ("testserver", 443), "client": ("127.0.0.1", 1),
            "state": {"hosted_user": {"user_id": USER_ID, "role": "authenticated"}, "hosted_access_token": "t"},
        })

    def _request_trend(self, rpc_result=None, rpc_error=None):
        client = Mock()
        client.select.return_value = []
        client.insert.return_value = [{"approval_id": str(APPROVAL_ID), "status": "pending"}]
        if rpc_error:
            client.rpc.side_effect = rpc_error
        else:
            client.rpc.return_value = rpc_result
        body = self.api.HostedTrendApprovalReq(topic="AI agents", region="kr")
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ):
            return client, self.api.hosted_trend_approval_request(WORKSPACE_ID, body, self.request())

    def test_matching_rule_returns_the_approved_row(self):
        client, result = self._request_trend({"auto": True, "approval": {"approval_id": str(APPROVAL_ID), "status": "approved"}})
        self.assertTrue(result["auto_approved"])
        self.assertEqual(result["approval"]["status"], "approved")
        client.rpc.assert_called_once_with("auto_approve_workspace_trend", {"p_approval_id": str(APPROVAL_ID)})

    def test_rule_miss_keeps_the_request_pending_with_a_reason(self):
        _, result = self._request_trend({"auto": False, "reason": "daily_cap_reached"})
        self.assertFalse(result["auto_approved"])
        self.assertEqual(result["auto_reason"], "daily_cap_reached")
        self.assertEqual(result["approval"]["status"], "pending")

    def test_missing_migration_never_blocks_the_normal_pending_flow(self):
        _, result = self._request_trend(rpc_error=self.RestError(404, "missing function"))
        self.assertTrue(result["created"])
        self.assertFalse(result["auto_approved"])
        self.assertEqual(result["auto_reason"], "auto_approval_unavailable")

    def test_only_owner_or_admin_can_save_a_rule(self):
        client = Mock()
        body = self.api.HostedAutoApprovalRuleReq(enabled=True)
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_auto_approval_rule_put(WORKSPACE_ID, body, self.request())
        self.assertEqual(raised.exception.status_code, 403)
        client.insert.assert_not_called()

    def test_rule_is_normalized_and_stamped_with_the_admin(self):
        client = Mock()
        client.select.return_value = []
        client.insert.return_value = [{"workspace_id": WORKSPACE_ID}]
        body = self.api.HostedAutoApprovalRuleReq(
            enabled=True, scope="country_top", top_n=5, countries=["kr", "US", "xx1", "kr"],
            min_evidence=3, daily_cap=7, banned_categories=[" Politics ", "", "Politics"],
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="admin"
        ):
            result = self.api.hosted_auto_approval_rule_put(WORKSPACE_ID, body, self.request())
        payload = client.insert.call_args.args[1]
        self.assertEqual(payload["countries"], ["KR", "US"])
        self.assertEqual(payload["banned_categories"], ["Politics"])
        self.assertEqual(payload["updated_by"], USER_ID)
        self.assertTrue(result["saved"])

    def test_invalid_rule_values_are_rejected(self):
        for kwargs in ({"top_n": 7}, {"scope": "everything"}, {"daily_cap": 0}, {"min_evidence": 5}):
            with self.assertRaises(Exception):
                self.api.HostedAutoApprovalRuleReq(**kwargs)

    def test_get_returns_disabled_defaults_when_unconfigured(self):
        client = Mock()
        client.select.return_value = []
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="viewer"
        ):
            result = self.api.hosted_auto_approval_rule_get(WORKSPACE_ID, self.request())
        self.assertFalse(result["rule"]["enabled"])
        self.assertFalse(result["can_manage"])
        self.assertEqual(result["stage"], "trend_selection")

    def test_migration_limits_auto_approval_to_trend_selection_and_keeps_human_gates(self):
        sql = MIGRATION.read_text(encoding="utf-8")
        self.assertIn("'trend_selection'", sql)
        self.assertNotIn("production_start", sql)
        self.assertNotIn("final_review", sql)
        self.assertNotIn("allow_auto_publish = true", sql)
        self.assertRegex(sql, r"enabled boolean NOT NULL DEFAULT false")
        self.assertIn("REVOKE ALL ON FUNCTION public.auto_approve_workspace_trend(uuid) FROM PUBLIC, anon;", sql)
        self.assertIn("public_trend_signals", sql, "rank and evidence must be recomputed server side")


if __name__ == "__main__":
    unittest.main()
