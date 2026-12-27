import importlib
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
from starlette.requests import Request

USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"


class HostedHistoryApiTests(unittest.TestCase):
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
        stubs["trend_radar"].MARKET_REGIONS = tuple((code,) for code in ("KR", "US"))
        cls.module_patch = patch.dict(sys.modules, stubs)
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def request(self):
        path = f"/api/hosted/workspaces/{WORKSPACE_ID}/intelligence/history"
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "GET", "scheme": "https", "path": path, "raw_path": path.encode(),
            "query_string": b"", "headers": [], "server": ("testserver", 443), "client": ("127.0.0.1", 1),
            "state": {"hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                      "hosted_access_token": "verified.user.jwt"},
        })

    def call(self, **kw):
        args = dict(date_from="2026-12-01", date_to="2026-12-03", granularity="day", region="", source="", q="")
        args.update(kw)
        return self.api.hosted_workspace_intelligence_history(WORKSPACE_ID, self.request(), **args)

    def test_requires_membership_and_returns_unknown_for_empty_buckets(self):
        client = Mock()
        rows = [{"observed_at": "2026-12-01T03:00:00Z", "source_name": "YouTube", "region": "KR", "topic": "x",
                 "observation_id": "a"}]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="viewer"
        ) as member, patch("hosted_trend_store._select_bounded_pages", return_value=rows):
            out = self.call()
        member.assert_called_once_with(client, WORKSPACE_ID, USER_ID)
        self.assertEqual([p["total"] for p in out["series"]], [1, None, None])
        self.assertEqual(out["unit"], "collected_observations")

    def test_rejects_bad_input(self):
        for kw in ({"granularity": "hour"}, {"date_from": "nope"}, {"region": "K R!"},
                   {"date_from": "2026-01-01"}):
            with patch.object(self.api, "_hosted_rest_client", return_value=Mock()), patch.object(
                self.api, "_require_workspace_member", return_value="viewer"
            ), self.assertRaises(HTTPException) as raised:
                self.call(**kw)
            self.assertEqual(raised.exception.status_code, 422, kw)
