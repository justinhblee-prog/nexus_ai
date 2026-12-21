import unittest
from unittest.mock import Mock

import requests

from supabase_rest import SupabaseRestClient, SupabaseRestError


ENV = {
    "NEXUS_HOSTED_AUTH_ENABLED": "true",
    "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
    "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key",
}


class SupabaseRestClientTests(unittest.TestCase):
    def test_select_uses_user_jwt_and_publishable_key_not_service_role(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{"workspace_id": "wsp_1"}]
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        result = client.select("workspaces", {"select": "workspace_id"})
        self.assertEqual(result, [{"workspace_id": "wsp_1"}])
        args, kwargs = http.call_args
        self.assertEqual(args[0], "GET")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer verified.user.jwt")
        self.assertEqual(kwargs["headers"]["apikey"], ENV["NEXUS_SUPABASE_PUBLISHABLE_KEY"])
        self.assertNotIn("service_role", str(kwargs["headers"]).lower())

    def test_mutations_are_scoped_to_explicit_workspace_filters(self):
        http = Mock()
        response = Mock(status_code=201)
        response.json.return_value = [{"job_id": "job-1"}]
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        result = client.update("shorts_jobs", {"job_id": "eq.job-1", "workspace_id": "eq.wsp_1"}, {"title": "Updated"})
        self.assertEqual(result[0]["job_id"], "job-1")
        self.assertEqual(http.call_args.kwargs["params"]["workspace_id"], "eq.wsp_1")
        self.assertEqual(http.call_args.kwargs["headers"]["Prefer"], "return=representation")

    def test_mutation_can_skip_representation_for_column_restricted_tables(self):
        http = Mock()
        response = Mock(status_code=201)
        response.json.side_effect = ValueError
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        result = client.insert("workspace_api_keys", {"name": "key"}, prefer="return=minimal")
        self.assertIsNone(result)
        self.assertEqual(http.call_args.kwargs["headers"]["Prefer"], "return=minimal")
        response.status_code = 204
        result = client.update("workspace_api_keys", {"id": "eq.x"}, {"revoked_at": "now"}, prefer="return=minimal")
        self.assertIsNone(result)
        self.assertNotIn("select", http.call_args.kwargs["params"] or {})

    def test_unsupported_tables_and_missing_user_tokens_fail_closed(self):
        with self.assertRaises(ValueError):
            SupabaseRestClient("", env=ENV)
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=Mock())
        with self.assertRaises(ValueError):
            client.select("private.youtube_oauth_credentials", {"select": "*"})

    def test_rls_errors_are_sanitized(self):
        http = Mock()
        response = Mock(status_code=403)
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        with self.assertRaises(SupabaseRestError) as raised:
            client.select("shorts_jobs", {"select": "*"})
        self.assertEqual(raised.exception.status_code, 403)
        self.assertIn("RLS", raised.exception.public_message)
        self.assertNotIn("database password", raised.exception.public_message.lower())


    def test_ownership_transfer_rpc_uses_verified_user_jwt_and_allowlist(self):
        http = Mock()
        response = Mock(status_code=204)
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        result = client.rpc("transfer_workspace_ownership", {
            "p_workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
            "p_new_owner_id": "22222222-2222-4222-8222-222222222222",
        })
        self.assertIsNone(result)
        args, kwargs = http.call_args
        self.assertEqual(args[0], "POST")
        self.assertTrue(args[1].endswith("/rest/v1/rpc/transfer_workspace_ownership"))
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer verified.user.jwt")
        self.assertEqual(kwargs["json"]["p_workspace_id"], "wsp_11111111-1111-4111-8111-111111111111")
        with self.assertRaises(ValueError):
            client.rpc("delete_auth_user", {"p_user_id": "any"})

    def test_atomic_hosted_job_rpc_is_allowlisted_and_uses_verified_user_jwt(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = {"job_id": "job-1"}
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        result = client.rpc("create_hosted_shorts_job", {
            "p_workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
            "p_channel_id": "22222222-2222-4222-8222-222222222222",
            "p_topic": "topic",
            "p_title": "",
            "p_script": "",
            "p_platform_ids": ["youtube"],
        })
        self.assertEqual(result["job_id"], "job-1")
        self.assertTrue(http.call_args.args[1].endswith("/rest/v1/rpc/create_hosted_shorts_job"))
        self.assertEqual(http.call_args.kwargs["headers"]["Authorization"], "Bearer verified.user.jwt")
        self.assertEqual(http.call_args.kwargs["json"]["p_platform_ids"], ["youtube"])

    def test_atomic_studio_job_create_rpc_is_allowlisted_and_uses_verified_user_jwt(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = {"job_id": "job-1", "idempotent_replay": False}
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        result = client.rpc("create_hosted_shorts_job_with_studio_settings", {
            "p_workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
            "p_idempotency_key": "idem-key-1234567890",
            "p_channel_id": "22222222-2222-4222-8222-222222222222",
            "p_topic": "topic",
            "p_title": "",
            "p_script": "",
            "p_platform_ids": ["youtube"],
            "p_platform_locales": {},
            "p_studio_settings": {},
        })
        self.assertEqual(result["job_id"], "job-1")
        self.assertTrue(http.call_args.args[1].endswith(
            "/rest/v1/rpc/create_hosted_shorts_job_with_studio_settings"
        ))
        self.assertEqual(http.call_args.kwargs["headers"]["Authorization"], "Bearer verified.user.jwt")

    def test_every_user_rpc_called_by_api_server_is_in_the_client_allowlist(self):
        # Hosted job creation always routes through the atomic Studio-settings RPC;
        # a mocked client must not hide an allowlist drift that breaks the live route.
        import pathlib
        import re
        from supabase_rest import _ALLOWED_RPCS

        source = (pathlib.Path(__file__).resolve().parents[1] / "api_server.py").read_text(
            encoding="utf-8"
        )
        referenced = set(re.findall(r'client\.rpc\(\s*"([a-z0-9_]+)"', source))
        referenced |= set(re.findall(r'rpc_name = "([a-z0-9_]+)"', source))
        self.assertTrue(referenced)
        self.assertEqual(set(), referenced - set(_ALLOWED_RPCS))

    def test_atomic_job_review_rpc_is_allowlisted_and_uses_verified_user_jwt(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = {
            "job": {"job_id": "job-1", "approval_status": "approved"},
            "decision": "approve",
            "variant_count": 2,
            "variant_status_sync": "complete",
        }
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        result = client.rpc("review_hosted_shorts_job", {
            "p_job_id": "22222222-2222-4222-8222-222222222222",
            "p_decision": "approve",
        })
        self.assertEqual(result["variant_count"], 2)
        self.assertTrue(http.call_args.args[1].endswith("/rest/v1/rpc/review_hosted_shorts_job"))
        self.assertEqual(http.call_args.kwargs["headers"]["Authorization"], "Bearer verified.user.jwt")
        with self.assertRaises(ValueError):
            client.rpc("unapproved_review_rpc", {"p_job_id": "job-1"})

    def test_hosted_studio_project_and_asset_rpcs_are_allowlisted(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = {"ok": True}
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        calls = [
            ("load_hosted_studio_project", {
                "p_workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
                "p_job_id": "22222222-2222-4222-8222-222222222222",
            }),
            ("save_hosted_studio_project", {
                "p_workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
                "p_job_id": "22222222-2222-4222-8222-222222222222",
                "p_expected_revision": 0,
                "p_document": {"schema_version": 1},
            }),
            ("delete_hosted_studio_asset", {
                "p_workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
                "p_job_id": "22222222-2222-4222-8222-222222222222",
                "p_asset_id": "33333333-3333-4333-8333-333333333333",
            }),            ("register_hosted_studio_asset", {
                "p_workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
                "p_job_id": "22222222-2222-4222-8222-222222222222",
                "p_asset_kind": "source_video",
                "p_storage_key": "wsp_11111111-1111-4111-8111-111111111111/22222222-2222-4222-8222-222222222222/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-source.mp4",
                "p_media_type": "video/mp4",
                "p_size_bytes": 44,
                "p_checksum_sha256": "a" * 64,
            }),
        ]
        for name, payload in calls:
            self.assertEqual(client.rpc(name, payload), {"ok": True})
            self.assertTrue(http.call_args.args[1].endswith(f"/rest/v1/rpc/{name}"))
            self.assertEqual(http.call_args.kwargs["headers"]["Authorization"], "Bearer verified.user.jwt")

    def test_workspace_approval_and_job_lifecycle_rpcs_are_allowlisted(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = {"ok": True}
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        names = [
            "review_workspace_trend_approval",
            "review_workspace_production_approval",
            "revoke_workspace_approval_delegation",
            "create_hosted_shorts_job_revision",
            "retry_failed_shorts_job_platform_variant",
        ]
        for name in names:
            self.assertEqual(client.rpc(name, {"p_workspace_id": "wsp_test"}), {"ok": True})
            self.assertTrue(http.call_args.args[1].endswith(f"/rest/v1/rpc/{name}"))

    def test_network_errors_become_safe_gateway_errors(self):
        http = Mock(side_effect=requests.Timeout("private connection details"))
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        with self.assertRaises(SupabaseRestError) as raised:
            client.select("shorts_jobs", {"select": "*"})
        self.assertEqual(raised.exception.status_code, 502)
        self.assertNotIn("private connection details", raised.exception.public_message)

    def test_count_uses_head_exact_count_with_verified_user_jwt_and_filters(self):
        http = Mock()
        response = Mock(status_code=200)
        response.headers = {"Content-Range": "0-0/1234"}
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        count = client.count("shorts_jobs", {
            "workspace_id": "eq.wsp_1",
            "stage": "eq.published",
        })
        self.assertEqual(count, 1234)
        args, kwargs = http.call_args
        self.assertEqual(args[0], "HEAD")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer verified.user.jwt")
        self.assertEqual(kwargs["headers"]["Prefer"], "count=exact")
        self.assertEqual(kwargs["headers"]["Range"], "0-0")
        self.assertEqual(kwargs["params"]["workspace_id"], "eq.wsp_1")
        self.assertEqual(kwargs["params"]["stage"], "eq.published")

    def test_count_handles_empty_and_rejects_missing_exact_content_range(self):
        http = Mock()
        empty = Mock(status_code=200)
        empty.headers = {"Content-Range": "*/0"}
        http.return_value = empty
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        self.assertEqual(client.count("shorts_jobs", {"workspace_id": "eq.wsp_1"}), 0)
        missing = Mock(status_code=200)
        missing.headers = {}
        http.return_value = missing
        with self.assertRaises(SupabaseRestError) as raised:
            client.count("shorts_jobs", {"workspace_id": "eq.wsp_1"})
        self.assertEqual(raised.exception.status_code, 502)

    def test_count_rejects_unsupported_tables(self):
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=Mock())
        with self.assertRaises(ValueError):
            client.count("private.youtube_oauth_credentials", {"select": "*"})


    def test_workspace_approval_and_studio_tables_are_allowlisted(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{"workspace_id": "wsp_1"}]
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        tables = [
            "shorts_job_studio_settings",
            "workspace_approval_delegations",
            "workspace_approval_events",
            "workspace_approval_policies",
            "workspace_production_approvals",
            "workspace_trend_approvals",
        ]
        for table in tables:
            rows = client.select(table, {"select": "workspace_id", "workspace_id": "eq.wsp_1"})
            self.assertEqual(rows, [{"workspace_id": "wsp_1"}])
            self.assertTrue(http.call_args.args[1].endswith(f"/rest/v1/{table}"))
            self.assertEqual(http.call_args.kwargs["headers"]["Authorization"], "Bearer verified.user.jwt")
            self.assertEqual(http.call_args.kwargs["params"]["workspace_id"], "eq.wsp_1")

    def test_shared_trend_tables_are_readable_with_verified_user_jwt(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{"topic": "AI"}]
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        rows = client.select("public_trend_signals", {
            "select": "topic",
            "period_type": "eq.daily",
        })
        self.assertEqual(rows, [{"topic": "AI"}])
        self.assertEqual(http.call_args.kwargs["headers"]["Authorization"], "Bearer verified.user.jwt")
    def test_workspace_approval_tables_are_allowlisted_and_use_verified_user_jwt(self):
        for table in ("shorts_job_studio_settings", "workspace_approval_delegations", "workspace_approval_events", "workspace_approval_policies", "workspace_production_approvals", "workspace_trend_approvals"):
            http = Mock()
            response = Mock(status_code=200)
            response.json.return_value = []
            http.return_value = response
            client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
            self.assertEqual(client.select(table, {"select": "*", "workspace_id": "eq.wsp_1"}), [])
            self.assertTrue(http.call_args.args[1].endswith(f"/rest/v1/{table}"))
            self.assertEqual(http.call_args.kwargs["headers"]["Authorization"], "Bearer verified.user.jwt")
            self.assertEqual(http.call_args.kwargs["params"]["workspace_id"], "eq.wsp_1")

    def test_workspace_preferences_are_accessible_only_through_verified_user_jwt(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{"layout": "global"}]
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        rows = client.select("workspace_preferences", {
            "select": "layout",
            "workspace_id": "eq.wsp_1",
            "user_id": "eq.22222222-2222-4222-8222-222222222222",
        })
        self.assertEqual(rows, [{"layout": "global"}])
        args, kwargs = http.call_args
        self.assertTrue(args[1].endswith("/rest/v1/workspace_preferences"))
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer verified.user.jwt")
        self.assertEqual(kwargs["params"]["workspace_id"], "eq.wsp_1")
        self.assertEqual(kwargs["params"]["user_id"], "eq.22222222-2222-4222-8222-222222222222")

    def test_topic_queue_delete_is_allowed_and_uses_user_jwt(self):
        http = Mock()
        http.return_value = Mock(status_code=204)
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        result = client.delete("shorts_topic_queue", {
            "topic_id": "eq.11111111-1111-4111-8111-111111111111",
            "workspace_id": "eq.wsp_11111111-1111-4111-8111-111111111111",
            "user_id": "eq.22222222-2222-4222-8222-222222222222",
        })
        self.assertIsNone(result)
        args, kwargs = http.call_args
        self.assertEqual(args[0], "DELETE")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer verified.user.jwt")
        self.assertEqual(kwargs["params"]["workspace_id"], "eq.wsp_11111111-1111-4111-8111-111111111111")
        self.assertEqual(kwargs["params"]["user_id"], "eq.22222222-2222-4222-8222-222222222222")


    def test_private_schedule_table_supports_user_jwt_scoped_reads_and_writes(self):
        http = Mock()
        read_response = Mock(status_code=200)
        read_response.json.return_value = [{"schedule_id": "schedule-1"}]
        insert_response = Mock(status_code=201)
        insert_response.json.return_value = [{"schedule_id": "schedule-1"}]
        update_response = Mock(status_code=200)
        update_response.json.return_value = [{"schedule_id": "schedule-1", "status": "cancelled"}]
        http.side_effect = [read_response, insert_response, update_response]

        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        workspace_id = "wsp_11111111-1111-4111-8111-111111111111"
        schedule_id = "22222222-2222-4222-8222-222222222222"

        rows = client.select("shorts_job_schedules", {
            "select": "schedule_id,workspace_id,job_id,scheduled_at,status",
            "workspace_id": f"eq.{workspace_id}",
        })
        self.assertEqual(rows[0]["schedule_id"], "schedule-1")

        inserted = client.insert("shorts_job_schedules", {
            "workspace_id": workspace_id,
            "job_id": "33333333-3333-4333-8333-333333333333",
            "scheduled_at": "2026-12-03T12:00:00+00:00",
            "created_by": "44444444-4444-4444-8444-444444444444",
        })
        self.assertEqual(inserted[0]["schedule_id"], "schedule-1")

        updated = client.update("shorts_job_schedules", {
            "schedule_id": f"eq.{schedule_id}",
            "workspace_id": f"eq.{workspace_id}",
            "status": "eq.scheduled",
        }, {"status": "cancelled"})
        self.assertEqual(updated[0]["status"], "cancelled")

        self.assertEqual(http.call_count, 3)
        for call in http.call_args_list:
            self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer verified.user.jwt")
            self.assertEqual(call.kwargs["headers"]["apikey"], ENV["NEXUS_SUPABASE_PUBLISHABLE_KEY"])
            self.assertNotIn("service_role", str(call.kwargs["headers"]).lower())
        self.assertEqual(http.call_args_list[0].kwargs["params"]["workspace_id"], f"eq.{workspace_id}")
        self.assertEqual(http.call_args_list[1].args[0], "POST")
        self.assertEqual(http.call_args_list[2].args[0], "PATCH")
        self.assertEqual(http.call_args_list[2].kwargs["params"]["workspace_id"], f"eq.{workspace_id}")



    def test_postgrest_error_exposes_only_safe_diagnostic_metadata(self):
        http = Mock()
        response = Mock(status_code=400)
        response.json.return_value = {
            "code": "42703",
            "message": "private database detail must not escape",
            "details": "sensitive schema information",
        }
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        with self.assertRaises(SupabaseRestError) as raised:
            client.select("public_trend_signals", {"select": "missing_column"})
        error = raised.exception
        self.assertEqual(error.status_code, 400)
        self.assertEqual(error.provider_code, "42703")
        self.assertEqual(error.table, "public_trend_signals")
        self.assertEqual(error.operation, "GET")
        self.assertEqual(error.public_message, "Supabase rejected the workspace data request")
        self.assertNotIn("private database detail", str(error))
        self.assertNotIn("sensitive schema", str(error))


    def test_postgrest_head_error_preserves_only_safe_diagnostic_metadata(self):
        http = Mock()
        response = Mock(status_code=400)
        response.json.return_value = {
            "code": "PGRST204",
            "message": "private HEAD provider detail",
            "details": "sensitive count schema",
        }
        response.headers = {}
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        with self.assertLogs("supabase_rest", level="WARNING") as captured:
            with self.assertRaises(SupabaseRestError) as raised:
                client.count("public_trend_signals", {"select": "topic"})
        error = raised.exception
        self.assertEqual(error.provider_code, "PGRST204")
        self.assertEqual(error.table, "public_trend_signals")
        self.assertEqual(error.operation, "HEAD")
        self.assertNotIn("private HEAD provider detail", " ".join(captured.output))
        self.assertNotIn("sensitive count schema", " ".join(captured.output))

    def test_postgrest_rpc_error_preserves_only_safe_diagnostic_metadata(self):
        http = Mock()
        response = Mock(status_code=400)
        response.json.return_value = {
            "code": "42883",
            "message": "private RPC provider detail",
            "details": "sensitive function signature",
        }
        http.return_value = response
        client = SupabaseRestClient("verified.user.jwt", env=ENV, http_request=http)
        with self.assertLogs("supabase_rest", level="WARNING") as captured:
            with self.assertRaises(SupabaseRestError) as raised:
                client.rpc("save_hosted_shorts_job_studio_settings", {"p_job_id": "job-1"})
        error = raised.exception
        self.assertEqual(error.provider_code, "42883")
        self.assertEqual(error.table, "rpc:save_hosted_shorts_job_studio_settings")
        self.assertEqual(error.operation, "POST")
        self.assertNotIn("private RPC provider detail", " ".join(captured.output))
        self.assertNotIn("sensitive function signature", " ".join(captured.output))


if __name__ == "__main__":
    unittest.main()
