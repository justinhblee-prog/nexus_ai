import importlib
import os
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch
from uuid import UUID

from fastapi import HTTPException

from supabase_rest import SupabaseRestError
from starlette.requests import Request


USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
DELEGATE_ID = "33333333-3333-4333-8333-333333333333"
APPROVAL_ID = UUID("55555555-5555-4555-8555-555555555555")


class HostedApprovalApiTests(unittest.TestCase):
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
        cls.stubs["trend_radar"].MARKET_REGIONS = tuple((code,) for code in ("KR", "US", "JP", "GB"))
        cls.module_patch = patch.dict(sys.modules, cls.stubs)
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def request(self, path="/api/hosted/workspaces/test", method="POST"):
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": method, "scheme": "https", "path": path,
            "raw_path": path.encode(), "query_string": b"", "headers": [],
            "server": ("testserver", 443), "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def test_trend_request_persists_pending_record_with_stable_key(self):
        client = Mock()
        client.select.return_value = []
        client.insert.return_value = [{"approval_id": str(APPROVAL_ID), "status": "pending"}]
        body = self.api.HostedTrendApprovalReq(
            topic="AI agents", region="kr", category="Technology",
            source_name="Google News KR", source_url="https://example.test/trend",
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ):
            result = self.api.hosted_trend_approval_request(WORKSPACE_ID, body, self.request())
        self.assertTrue(result["created"])
        payload = client.insert.call_args.args[1]
        self.assertEqual(payload["status"], "pending")
        self.assertEqual(payload["region"], "KR")
        self.assertEqual(payload["category"], "Technology")
        self.assertEqual(len(payload["trend_key"]), 64)

    def test_viewer_cannot_request_a_trend_approval(self):
        client = Mock()
        body = self.api.HostedTrendApprovalReq(topic="AI agents")
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="viewer"
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_trend_approval_request(WORKSPACE_ID, body, self.request())
        self.assertEqual(raised.exception.status_code, 403)
        client.insert.assert_not_called()

    def test_trend_review_uses_scoped_database_rpc(self):
        client = Mock()
        client.rpc.return_value = {"approval": {"approval_id": str(APPROVAL_ID), "status": "approved"}}
        body = self.api.HostedTrendApprovalReviewReq(decision="approve")
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ):
            result = self.api.hosted_trend_approval_review(WORKSPACE_ID, APPROVAL_ID, body, self.request())
        self.assertEqual(result["approval"]["status"], "approved")
        client.rpc.assert_called_once_with("review_workspace_trend_approval", {
            "p_approval_id": str(APPROVAL_ID), "p_decision": "approve",
        })

    def test_trend_review_conflict_is_returned_as_409(self):
        client = Mock()
        client.rpc.return_value = {"error": "not_reviewable"}
        body = self.api.HostedTrendApprovalReviewReq(decision="reject")
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="owner"
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_trend_approval_review(WORKSPACE_ID, APPROVAL_ID, body, self.request())
        self.assertEqual(raised.exception.status_code, 409)

    def test_policy_get_returns_self_approval_and_delegated_capabilities(self):
        client = Mock()
        client.select.side_effect = [
            [{"trend_approval_mode": "delegated", "production_approval_mode": "required",
              "publishing_approval_mode": "delegated", "prevent_self_approval": False}],
            [{"delegation_id": "delegation-1", "delegate_user_id": USER_ID, "scope": {}}],
            [{"delegation_id": "delegation-1", "delegator_user_id": DELEGATE_ID}],
            [{"user_id": DELEGATE_ID, "role": "admin"}],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="owner"
        ):
            result = self.api.hosted_approval_policy_get(WORKSPACE_ID, self.request(method="GET"))
        self.assertFalse(result["policy"]["prevent_self_approval"])
        self.assertTrue(result["can_manage"])
        self.assertTrue(result["can_review_delegated"])
        self.assertTrue(result["can_review_trend_delegated"])

    def test_policy_put_persists_self_approval_preference(self):
        client = Mock()
        client.select.return_value = []
        client.insert.return_value = [{"workspace_id": WORKSPACE_ID}]
        body = self.api.HostedApprovalPolicyReq(prevent_self_approval=False)
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="owner"
        ):
            result = self.api.hosted_approval_policy_put(WORKSPACE_ID, body, self.request())
        self.assertTrue(result["saved"])
        self.assertFalse(client.insert.call_args.args[1]["prevent_self_approval"])

    def test_auto_publication_is_rejected_even_for_admin(self):
        client = Mock()
        body = self.api.HostedApprovalPolicyReq(allow_auto_publish=True)
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="owner"
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_approval_policy_put(WORKSPACE_ID, body, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.insert.assert_not_called()

    def test_delegation_scope_is_normalized_before_persistence(self):
        client = Mock()
        client.insert.return_value = [{"delegation_id": "delegation-2"}]
        body = self.api.HostedApprovalDelegationReq(
            delegate_user_id=UUID(DELEGATE_ID),
            scope={
                "countries": ["kr", "us"], "platforms": ["YouTube"],
                "channels": ["44444444-4444-4444-8444-444444444444"],
                "categories": ["Technology"],
            },
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            note="regional approval",
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", side_effect=["owner", "editor"]
        ):
            result = self.api.hosted_approval_delegation_create(WORKSPACE_ID, body, self.request())
        self.assertTrue(result["created"])
        scope = client.insert.call_args.args[1]["scope"]
        self.assertEqual(scope["countries"], ["KR", "US"])
        self.assertEqual(scope["platforms"], ["youtube"])
        self.assertEqual(scope["categories"], ["technology"])

    def test_delegation_revoke_uses_restricted_database_rpc(self):
        client = Mock()
        client.rpc.return_value = {"delegation": {"delegation_id": "delegation-1", "revoked_at": "2026-12-03T00:00:00Z"}}
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="admin"
        ):
            result = self.api.hosted_approval_delegation_revoke(WORKSPACE_ID, APPROVAL_ID, self.request())
        self.assertTrue(result["revoked"])
        client.rpc.assert_called_once_with("revoke_workspace_approval_delegation", {"p_delegation_id": str(APPROVAL_ID)})

    def test_delegation_revoke_conflict_is_returned_as_409(self):
        client = Mock()
        client.rpc.return_value = {"error": "already_revoked"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="owner"
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_approval_delegation_revoke(WORKSPACE_ID, APPROVAL_ID, self.request())
        self.assertEqual(raised.exception.status_code, 409)

    def test_workspace_admin_can_load_members_for_delegation(self):
        client = Mock()
        client.select.side_effect = [
            [{"role": "admin"}],
            [{"user_id": DELEGATE_ID, "role": "editor"}],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_workspace_members(WORKSPACE_ID, self.request(method="GET"))
        self.assertEqual(result["items"][0]["user_id"], DELEGATE_ID)
    def test_approval_events_are_workspace_scoped(self):
        client = Mock()
        client.select.return_value = [{"event_id": "event-1", "decision": "approved"}]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="viewer"
        ):
            result = self.api.hosted_approval_events(WORKSPACE_ID, self.request(method="GET"))
        self.assertEqual(result["count"], 1)
        self.assertEqual(client.select.call_args.args[0], "workspace_approval_events")



    def test_trend_queue_marks_only_country_and_category_scoped_items_reviewable(self):
        client = Mock()
        client.select.side_effect = [
            [
                {"approval_id": "kr-technology", "region": "KR", "category": "Technology",
                 "requested_by": DELEGATE_ID, "status": "pending"},
                {"approval_id": "us-finance", "region": "US", "category": "Finance",
                 "requested_by": DELEGATE_ID, "status": "pending"},
            ],
            [{"trend_approval_mode": "delegated", "prevent_self_approval": False}],
            [{"scope": {"countries": ["KR"], "categories": ["technology"],
                        "platforms": ["youtube"], "channels": []},
              "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
              "revoked_at": None, "delegator_user_id": DELEGATE_ID}],
            [{"user_id": DELEGATE_ID, "role": "admin"}],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ):
            result = self.api.hosted_trend_approvals_list(
                WORKSPACE_ID, self.request(method="GET"), status="pending"
            )
        self.assertTrue(result["items"][0]["can_review"])
        self.assertFalse(result["items"][1]["can_review"])

    def test_trend_queue_revalidates_delegator_role_before_granting_review(self):
        client = Mock()
        client.select.side_effect = [
            [{"approval_id": "kr-technology", "region": "KR", "category": "Technology",
              "requested_by": DELEGATE_ID, "status": "pending"}],
            [{"trend_approval_mode": "delegated", "prevent_self_approval": True}],
            [{"scope": {"countries": ["KR"], "categories": ["technology"]},
              "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
              "revoked_at": None, "delegator_user_id": DELEGATE_ID}],
            [],  # The delegator has since lost owner/admin membership.
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ):
            result = self.api.hosted_trend_approvals_list(
                WORKSPACE_ID, self.request(method="GET"), status="pending"
            )
        self.assertFalse(result["items"][0]["can_review"])
        self.assertEqual(client.select.call_args_list[-1].args[0], "workspace_members")

    def test_trend_queue_prevents_self_approval_when_policy_requires_it(self):
        client = Mock()
        client.select.side_effect = [
            [{"approval_id": "own-request", "region": "KR", "category": "Technology",
              "requested_by": USER_ID, "status": "pending"}],
            [{"trend_approval_mode": "required", "prevent_self_approval": True}],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="owner"
        ):
            result = self.api.hosted_trend_approvals_list(
                WORKSPACE_ID, self.request(method="GET"), status="pending"
            )
        self.assertFalse(result["items"][0]["can_review"])

    def test_trend_queue_does_not_grant_delegated_review_in_required_mode(self):
        client = Mock()
        client.select.side_effect = [
            [{"approval_id": "kr-technology", "region": "KR", "category": "Technology",
              "requested_by": DELEGATE_ID, "status": "pending"}],
            [{"trend_approval_mode": "required"}],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ):
            result = self.api.hosted_trend_approvals_list(
                WORKSPACE_ID, self.request(method="GET"), status="pending"
            )
        self.assertFalse(result["items"][0]["can_review"])

    def test_production_approval_list_does_not_read_service_role_only_studio_settings(self):
        client = Mock()
        approval = {
            "approval_id": str(APPROVAL_ID),
            "job_id": "66666666-6666-4666-8666-666666666666",
            "requested_by": DELEGATE_ID,
            "status": "pending",
        }
        job = {
            "job_id": approval["job_id"],
            "channel_id": "77777777-7777-4777-8777-777777777777",
            "topic": "AI agents",
            "title": "AI agents",
            "stage": "queued",
            "created_by": DELEGATE_ID,
        }
        client.select.side_effect = [
            [approval],
            [job],
            [],
            [{"production_approval_mode": "required"}],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="owner"
        ):
            result = self.api.hosted_production_approvals_list(
                WORKSPACE_ID, self.request(method="GET")
            )
        self.assertTrue(result["items"][0]["can_review"])
        self.assertFalse(result["delegated_review_context_available"])
        self.assertEqual(result["approval_mode"], "required")
        queried_tables = [call.args[0] for call in client.select.call_args_list]
        self.assertNotIn("shorts_job_studio_settings", queried_tables)

    def test_delegated_production_review_fails_closed_without_member_scoped_settings_reader(self):
        client = Mock()
        approval = {
            "approval_id": str(APPROVAL_ID),
            "job_id": "66666666-6666-4666-8666-666666666666",
            "requested_by": DELEGATE_ID,
            "status": "pending",
        }
        job = {
            "job_id": approval["job_id"],
            "channel_id": "77777777-7777-4777-8777-777777777777",
            "topic": "AI agents",
            "title": "AI agents",
            "stage": "queued",
            "created_by": DELEGATE_ID,
        }
        client.select.side_effect = [
            [approval],
            [job],
            [],
            [{"production_approval_mode": "delegated"}],
        ]
        client.rpc.side_effect = SupabaseRestError(
            404, "Requested workspace operation was not found", provider_code="PGRST202"
        )
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ), patch.object(self.api, "_hosted_user_has_delegated_authority") as delegated_check:
            result = self.api.hosted_production_approvals_list(
                WORKSPACE_ID, self.request(method="GET")
            )
        self.assertFalse(result["items"][0]["can_review"])
        self.assertFalse(result["delegated_review_context_available"])
        delegated_check.assert_not_called()
        queried_tables = [call.args[0] for call in client.select.call_args_list]
        self.assertNotIn("shorts_job_studio_settings", queried_tables)


    def test_delegated_production_review_uses_minimal_member_scoped_context_rpc(self):
        client = Mock()
        approval = {
            "approval_id": str(APPROVAL_ID),
            "job_id": "66666666-6666-4666-8666-666666666666",
            "requested_by": DELEGATE_ID,
            "status": "pending",
        }
        job = {
            "job_id": approval["job_id"],
            "channel_id": "77777777-7777-4777-8777-777777777777",
            "topic": "AI agents",
            "title": "AI agents",
            "stage": "queued",
            "created_by": DELEGATE_ID,
        }
        client.select.side_effect = [
            [approval],
            [job],
            [],
            [{"production_approval_mode": "delegated"}],
        ]
        client.rpc.return_value = [{
            "job_id": approval["job_id"],
            "trend_context": {"region": "KR", "category": "technology"},
        }]
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="editor"
        ), patch.object(self.api, "_hosted_user_has_delegated_authority", return_value=True) as delegated_check:
            result = self.api.hosted_production_approvals_list(
                WORKSPACE_ID, self.request(method="GET")
            )
        self.assertTrue(result["items"][0]["can_review"])
        self.assertTrue(result["delegated_review_context_available"])
        client.rpc.assert_called_once_with("read_hosted_shorts_job_trend_context", {
            "p_workspace_id": WORKSPACE_ID,
            "p_job_ids": [approval["job_id"]],
        })
        scope = delegated_check.call_args.args[3]
        self.assertEqual(scope["country_code"], "KR")
        self.assertEqual(scope["category"], "technology")



    def test_approve_requires_confirmed_job_object_from_atomic_rpc(self):
        client = Mock()
        client.rpc.return_value = {"job": None, "variant_status_sync": "complete"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_approve_job(APPROVAL_ID, self.request(
                    path=f"/api/hosted/jobs/{APPROVAL_ID}/approve"
                ))
        self.assertEqual(raised.exception.status_code, 502)

    def test_reject_requires_confirmed_job_object_from_atomic_rpc(self):
        client = Mock()
        client.rpc.return_value = {"variant_status_sync": "complete"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_reject_job(APPROVAL_ID, self.request(
                    path=f"/api/hosted/jobs/{APPROVAL_ID}/reject"
                ))
        self.assertEqual(raised.exception.status_code, 502)

if __name__ == "__main__":
    unittest.main()
