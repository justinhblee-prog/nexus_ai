import base64
import json
import unittest
from unittest.mock import Mock

from supabase_admin import SupabaseAdminError, SupabaseAdminRestClient


def service_key():
    payload = base64.urlsafe_b64encode(json.dumps({"role": "service_role"}).encode()).decode().rstrip("=")
    return "header." + payload + ".signature"



ENV = {
    "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
    "NEXUS_SUPABASE_SERVICE_ROLE_KEY": service_key(),
}


class SupabaseAdminClientTests(unittest.TestCase):

    def test_studio_project_and_job_scoped_asset_are_loaded_from_private_storage(self):
        http = Mock()
        project_response = Mock(status_code=200)
        project_response.json.return_value = [{
            "project_id": "project-1", "revision": 1,
            "document": {"schema_version": 1, "project_id": "project-1", "revision": 1, "tracks": []},
        }]
        asset_response = Mock(status_code=200)
        asset_response.json.return_value = [{
            "asset_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "storage_key": "wsp_11111111-1111-4111-8111-111111111111/22222222-2222-4222-8222-222222222222/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-source.png",
            "media_type": "image/png", "size_bytes": 1200,
        }]
        storage_response = Mock(status_code=200)
        storage_response.content = b"private-image-bytes"
        http.side_effect = [project_response, asset_response, storage_response]
        client = SupabaseAdminRestClient(ENV, http_request=http)
        project = client.get_job_studio_project(
            "22222222-2222-4222-8222-222222222222",
            "wsp_11111111-1111-4111-8111-111111111111",
        )
        self.assertEqual(project["project_id"], "project-1")
        asset = client.get_studio_asset(
            "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "wsp_11111111-1111-4111-8111-111111111111",
            "22222222-2222-4222-8222-222222222222",
        )
        self.assertEqual(asset["media_type"], "image/png")
        self.assertEqual(asset["content"], b"private-image-bytes")
        self.assertIn("/storage/v1/object/authenticated/nexus-shorts/", http.call_args.args[1])

    def test_studio_asset_download_rejects_another_jobs_storage_prefix(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{
            "asset_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "storage_key": "wsp_11111111-1111-4111-8111-111111111111/33333333-3333-4333-8333-333333333333/asset.png",
            "media_type": "image/png", "size_bytes": 1200,
        }]
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        client.download_storage_object = Mock()
        with self.assertRaises(SupabaseAdminError):
            client.get_studio_asset(
                "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                "wsp_11111111-1111-4111-8111-111111111111",
                "22222222-2222-4222-8222-222222222222",
            )
        client.download_storage_object.assert_not_called()

    def test_requires_server_side_admin_key_and_accepts_legacy_or_opaque_secret(self):
        with self.assertRaises(SupabaseAdminError):
            SupabaseAdminRestClient({"NEXUS_SUPABASE_URL": ENV["NEXUS_SUPABASE_URL"]})
        with self.assertRaises(SupabaseAdminError):
            SupabaseAdminRestClient({**ENV, "NEXUS_SUPABASE_SERVICE_ROLE_KEY": "sb_publishable_not_admin"})
        with self.assertRaises(SupabaseAdminError):
            SupabaseAdminRestClient({
                "NEXUS_SUPABASE_URL": ENV["NEXUS_SUPABASE_URL"],
                "NEXUS_SUPABASE_SECRET_KEY": "sb_publishable_not_admin",
            })
        opaque = SupabaseAdminRestClient({
            "NEXUS_SUPABASE_URL": ENV["NEXUS_SUPABASE_URL"],
            "NEXUS_SUPABASE_SECRET_KEY": "sb_secret_exampleopaquevalue",
        }, http_request=Mock())
        self.assertTrue(opaque.uses_opaque_secret_key)
        legacy = SupabaseAdminRestClient(ENV, http_request=Mock())
        self.assertFalse(legacy.uses_opaque_secret_key)

    def test_opaque_secret_key_is_sent_in_apikey_header_only(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{"user_id": "user-1"}]
        http.return_value = response
        secret = "sb_secret_exampleopaquevalue"
        client = SupabaseAdminRestClient({
            "NEXUS_SUPABASE_URL": ENV["NEXUS_SUPABASE_URL"],
            "NEXUS_SUPABASE_SECRET_KEY": secret,
        }, http_request=http)
        self.assertEqual(client.consume_oauth_state("a" * 64)["user_id"], "user-1")
        headers = http.call_args.kwargs["headers"]
        self.assertEqual(headers["apikey"], secret)
        self.assertNotIn("Authorization", headers)

    def test_rpc_uses_service_role_and_only_allowlisted_functions(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{"user_id": "user-1"}]
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        result = client.consume_oauth_state("a" * 64)
        self.assertEqual(result["user_id"], "user-1")
        self.assertEqual(http.call_args.args[0], "POST")
        self.assertEqual(http.call_args.kwargs["headers"]["Authorization"], "Bearer " + ENV["NEXUS_SUPABASE_SERVICE_ROLE_KEY"])
        with self.assertRaises(ValueError):
            client.rpc("drop_everything", {})

    def test_naver_trend_budget_reservation_uses_atomic_service_rpc(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = True
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        self.assertTrue(client.reserve_naver_search_trend_request("2026-12", 1000))
        self.assertTrue(http.call_args.args[1].endswith("/rpc/reserve_naver_search_trend_request"))
        self.assertEqual(http.call_args.kwargs["json"], {"p_month": "2026-12", "p_budget": 1000})
        self.assertEqual(http.call_args.kwargs["headers"]["Authorization"], "Bearer " + ENV["NEXUS_SUPABASE_SERVICE_ROLE_KEY"])

    def test_naver_trend_budget_reservation_rejects_invalid_inputs(self):
        client = SupabaseAdminRestClient(ENV, http_request=Mock())
        for month, budget in (("2026-13", 10), ("2026-12", 0), ("2026-12", 50001), ("2026-12", True)):
            with self.subTest(month=month, budget=budget):
                with self.assertRaises(ValueError):
                    client.reserve_naver_search_trend_request(month, budget)

    def test_upsert_credential_encodes_ciphertext_as_bytea_hex(self):
        http = Mock()
        response = Mock(status_code=204)
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        client.upsert_credential("connection-1", "wsp_1", "aabbcc", "v1", ["youtube.upload"], None)
        payload = http.call_args.kwargs["json"]
        self.assertEqual(payload["p_encrypted_refresh_token"], "\\xaabbcc")
        self.assertEqual(payload["p_provider"], "youtube")
        client.upsert_credential("connection-2", "wsp_1", "ddeeff", "v2", ["video.upload"], None, provider="tiktok")
        self.assertEqual(http.call_args.kwargs["json"]["p_provider"], "tiktok")

    def test_render_worker_rpc_and_private_storage_upload_use_service_role(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{
            "job_id": "22222222-2222-4222-8222-222222222222",
            "workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
            "lease_token": "lease-token",
        }]
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        job = client.claim_next_shorts_job("worker-1")
        self.assertEqual(job["lease_token"], "lease-token")
        self.assertIn("/rpc/claim_next_shorts_job", http.call_args.args[1])
        media_response = Mock(status_code=200)
        http.return_value = media_response
        key = "wsp_11111111-1111-4111-8111-111111111111/22222222-2222-4222-8222-222222222222/" + "a" * 32 + ".mp4"
        client.upload_storage_object(key, b"video-bytes")
        self.assertIn("/storage/v1/object/nexus-shorts/", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["data"], b"video-bytes")
        self.assertEqual(http.call_args.kwargs["headers"]["Authorization"], "Bearer " + ENV["NEXUS_SUPABASE_SERVICE_ROLE_KEY"])

    def test_job_event_insert_is_workspace_job_scoped_and_validated(self):
        http = Mock()
        response = Mock(status_code=201)
        response.json.return_value = [{"event_id": "event-1"}]
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        result = client.create_job_event(
            "wsp_11111111-1111-4111-8111-111111111111",
            "22222222-2222-4222-8222-222222222222",
            "render.qa_passed",
            {"qa_status": "passed", "qa_passed_count": 3},
        )
        self.assertEqual(result[0]["event_id"], "event-1")
        self.assertEqual(http.call_args.args[0], "POST")
        self.assertTrue(http.call_args.args[1].endswith("/rest/v1/shorts_job_events"))
        self.assertEqual(http.call_args.kwargs["json"]["event_type"], "render.qa_passed")
        self.assertEqual(http.call_args.kwargs["json"]["workspace_id"], "wsp_11111111-1111-4111-8111-111111111111")
        with self.assertRaises(ValueError):
            client.create_job_event("other-workspace", "22222222-2222-4222-8222-222222222222", "render.qa_passed", {})
        with self.assertRaises(ValueError):
            client.create_job_event("wsp_11111111-1111-4111-8111-111111111111", "bad-id", "render.qa_passed", {})

    def test_platform_variant_review_sync_is_scoped_and_only_allows_human_outcomes(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{"variant_id": "variant-1", "status": "approved"}]
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        rows = client.update_job_platform_variants_status(
            "22222222-2222-4222-8222-222222222222",
            "wsp_11111111-1111-4111-8111-111111111111",
            "review_pending",
            "approved",
        )
        self.assertEqual(rows[0]["status"], "approved")
        self.assertEqual(http.call_args.args[0], "PATCH")
        self.assertIn("/rest/v1/shorts_job_platform_variants", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["params"]["workspace_id"], "eq.wsp_11111111-1111-4111-8111-111111111111")
        self.assertEqual(http.call_args.kwargs["params"]["status"], "eq.review_pending")
        with self.assertRaises(ValueError):
            client.update_job_platform_variants_status(
                "22222222-2222-4222-8222-222222222222",
                "wsp_11111111-1111-4111-8111-111111111111",
                "queued",
                "approved",
            )

    def test_studio_cleanup_acknowledgement_uses_service_role_rpc(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = True
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        self.assertTrue(client.finish_hosted_studio_asset_cleanup(
            "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", success=False,
            error_code="storage_delete_failed",
        ))
        self.assertIn("/rpc/finish_hosted_studio_asset_cleanup", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["json"], {
            "p_cleanup_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            "p_success": False, "p_error_code": "storage_delete_failed",
        })
        self.assertEqual(http.call_args.kwargs["headers"]["Authorization"],
                         "Bearer " + ENV["NEXUS_SUPABASE_SERVICE_ROLE_KEY"])
        for bad_id, success, error in (("../../cleanup", True, None),
                                       ("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", 1, None),
                                       ("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", False, "bad error!")):
            with self.subTest(bad_id=bad_id, success=success, error=error):
                with self.assertRaises(ValueError):
                    client.finish_hosted_studio_asset_cleanup(bad_id, success, error)

    def test_studio_storage_delete_treats_missing_object_as_idempotent_success(self):
        http = Mock()
        http.return_value = Mock(status_code=404)
        client = SupabaseAdminRestClient(ENV, http_request=http)
        key = "wsp_11111111-1111-4111-8111-111111111111/22222222-2222-4222-8222-222222222222/" + "a" * 32 + "-source.mp4"
        self.assertTrue(client.delete_storage_object(key))
        self.assertEqual(http.call_args.args[0], "DELETE")
        self.assertIn("/storage/v1/object/nexus-shorts", http.call_args.args[1])

    def test_storage_object_paths_are_tenant_scoped_and_canonical(self):
        client = SupabaseAdminRestClient(ENV, http_request=Mock())
        with self.assertRaises(ValueError):
            client.upload_storage_object("../../other-workspace/video.mp4", b"bad")
        with self.assertRaises(ValueError):
            client.create_signed_url("wsp_11111111-1111-4111-8111-111111111111/other/video.mp4")

    def test_analytics_snapshot_is_persisted_with_validated_tenant_channel_and_period(self):
        http = Mock()
        response = Mock(status_code=204)
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        client.save_analytics_snapshot(
            "wsp_11111111-1111-4111-8111-111111111111",
            "22222222-2222-4222-8222-222222222222",
            {"views": 42, "period_start": "2026-10-01", "period_end": "2026-10-28"},
            period="month",
        )
        self.assertEqual(http.call_args.args[0], "POST")
        self.assertIn("/rest/v1/shorts_analytics_snapshots", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["json"]["workspace_id"], "wsp_11111111-1111-4111-8111-111111111111")
        self.assertEqual(http.call_args.kwargs["json"]["channel_id"], "22222222-2222-4222-8222-222222222222")
        self.assertEqual(http.call_args.kwargs["json"]["period"], "month")
        self.assertEqual(http.call_args.kwargs["json"]["metrics"]["views"], 42)
        self.assertEqual(http.call_args.kwargs["headers"]["Authorization"], "Bearer " + ENV["NEXUS_SUPABASE_SERVICE_ROLE_KEY"])

    def test_analytics_snapshot_rejects_invalid_ids_period_and_metrics(self):
        client = SupabaseAdminRestClient(ENV, http_request=Mock())
        valid_workspace = "wsp_11111111-1111-4111-8111-111111111111"
        valid_channel = "22222222-2222-4222-8222-222222222222"
        with self.assertRaises(ValueError):
            client.save_analytics_snapshot("other-tenant", valid_channel, {"views": 1})
        with self.assertRaises(ValueError):
            client.save_analytics_snapshot(valid_workspace, "../../channel", {"views": 1})
        with self.assertRaises(ValueError):
            client.save_analytics_snapshot(valid_workspace, valid_channel, {"views": 1}, period="year")
        with self.assertRaises(ValueError):
            client.save_analytics_snapshot(valid_workspace, valid_channel, ["not", "a", "dict"])




    def test_account_deletion_queue_rpc_methods_validate_and_use_service_role(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{"status": "pending", "phase": "queued", "attempt_count": 0}]
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        queued = client.enqueue_account_deletion(
            "11111111-1111-4111-8111-111111111111",
            {"preflight_clear": True, "workspaces": []},
        )
        self.assertEqual(queued["status"], "pending")
        self.assertIn("/rpc/enqueue_account_deletion", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["json"]["p_preflight_snapshot"]["preflight_clear"], True)
        response.json.return_value = [{
            "user_id": "11111111-1111-4111-8111-111111111111",
            "status": "running", "phase": "claimed", "attempt_count": 1,
        }]
        claimed = client.claim_next_account_deletion_request("worker-1")
        self.assertEqual(claimed["phase"], "claimed")
        self.assertIn("/rpc/claim_next_account_deletion_request", http.call_args.args[1])
        response.json.return_value = True
        self.assertTrue(client.update_account_deletion_request(
            "11111111-1111-4111-8111-111111111111", "worker-1", "retry", "storage_cleanup",
            "storage_unavailable", 120,
        ))
        self.assertIn("/rpc/update_account_deletion_request", http.call_args.args[1])
        response.json.return_value = True
        response.json.return_value = True
        self.assertTrue(client.heartbeat_account_deletion_worker("worker-1"))
        self.assertIn("/rpc/heartbeat_account_deletion_worker", http.call_args.args[1])
        self.assertTrue(client.is_account_deletion_worker_online())
        self.assertIn("/rpc/is_account_deletion_worker_online", http.call_args.args[1])
        self.assertTrue(client.mark_account_deletion_sessions_revoked("11111111-1111-4111-8111-111111111111"))
        self.assertIn("/rpc/mark_account_deletion_sessions_revoked", http.call_args.args[1])
        self.assertTrue(client.heartbeat_account_deletion_request("11111111-1111-4111-8111-111111111111", "worker-1"))
        self.assertIn("/rpc/heartbeat_account_deletion_request", http.call_args.args[1])
        with self.assertRaises(ValueError):
            client.enqueue_account_deletion("../../user", {})
        with self.assertRaises(ValueError):
            client.update_account_deletion_request(
                "11111111-1111-4111-8111-111111111111", "worker-1", "done", "complete"
            )

    def test_existing_account_deletion_request_lookup_is_service_role_only(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{
            "status": "pending", "phase": "queued", "attempt_count": 0, "sessions_revoked": False,
        }]
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        request = client.get_account_deletion_request("11111111-1111-4111-8111-111111111111")
        self.assertEqual(request["sessions_revoked"], False)
        self.assertIn("/rpc/get_account_deletion_request", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["json"]["p_user_id"], "11111111-1111-4111-8111-111111111111")
        response.json.return_value = []
        self.assertIsNone(client.get_account_deletion_request("11111111-1111-4111-8111-111111111111"))
        with self.assertRaises(ValueError):
            client.get_account_deletion_request("../../user")

    def test_youtube_disconnect_checkpoint_is_validated_and_uses_service_rpcs(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{"state": "revoked"}]
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        self.assertEqual(
            client.get_youtube_disconnect_state("11111111-1111-4111-8111-111111111111"),
            "revoked",
        )
        self.assertIn("/rpc/get_youtube_disconnect_state", http.call_args.args[1])
        response.json.return_value = [{"state": "preserved"}]
        self.assertEqual(
            client.set_youtube_disconnect_state("11111111-1111-4111-8111-111111111111", "preserved"),
            "preserved",
        )
        self.assertIn("/rpc/set_youtube_disconnect_state", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["json"]["p_state"], "preserved")
        with self.assertRaises(ValueError):
            client.get_youtube_disconnect_state("../../connection")
        with self.assertRaises(ValueError):
            client.set_youtube_disconnect_state("11111111-1111-4111-8111-111111111111", "unknown")

    def test_shared_google_grant_detection_spans_all_workspaces(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{"connection_id": "other-workspace-connection"}]
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        self.assertTrue(client.has_other_active_connections("google-subject-123", "connection-current"))
        self.assertEqual(http.call_args.args[0], "GET")
        self.assertIn("/rest/v1/youtube_connections", http.call_args.args[1])
        params = http.call_args.kwargs["params"]
        self.assertEqual(params["provider_account_id"], "eq.google-subject-123")
        self.assertEqual(params["status"], "eq.connected")
        self.assertEqual(params["connection_id"], "neq.connection-current")
        self.assertNotIn("workspace_id", params)

        response.json.return_value = []
        self.assertFalse(client.has_other_active_connections("google-subject-123", "connection-current"))

    def test_account_deletion_tombstone_uses_allowlisted_service_rpc(self):
        http = Mock()
        response = Mock(status_code=204)
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        self.assertIsNone(client.mark_account_deletion_tombstone("11111111-1111-4111-8111-111111111111"))
        self.assertIn("/rpc/mark_account_deletion_tombstone", http.call_args.args[1])
        with self.assertRaises(ValueError):
            client.rpc("remove_tombstone", {})

    def test_active_account_deletion_leases_use_service_role_rpc_and_validate_workspace_ids(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{"workspace_id": "wsp_11111111-1111-4111-8111-111111111111", "lease_kind": "render"}]
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        rows = client.list_account_deletion_active_leases(["wsp_11111111-1111-4111-8111-111111111111"])
        self.assertEqual(rows[0]["lease_kind"], "render")
        self.assertIn("/rpc/list_account_deletion_active_leases", http.call_args.args[1])
        with self.assertRaises(ValueError):
            client.list_account_deletion_active_leases(["../../other-workspace"])

    def test_provider_grant_usage_is_checked_outside_all_deletion_workspaces(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{"connection_id": "other-connection"}]
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        self.assertTrue(client.has_active_connection_outside_workspaces(
            "google-account",
            ["wsp_11111111-1111-4111-8111-111111111111"],
        ))
        params = http.call_args.kwargs["params"]
        self.assertEqual(params["workspace_id"], "not.in.(wsp_11111111-1111-4111-8111-111111111111)")
        with self.assertRaises(ValueError):
            client.has_active_connection_outside_workspaces("google-account", ["bad-id"])

    def test_latest_public_trend_signal_created_at_reads_newest_daily_row(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{"created_at": "2026-12-29T06:00:00+00:00"}]
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        self.assertEqual(client.latest_public_trend_signal_created_at("daily"), "2026-12-29T06:00:00+00:00")
        self.assertIn("/rest/v1/public_trend_signals", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["params"], {
            "period_type": "eq.daily",
            "select": "created_at",
            "order": "created_at.desc",
            "limit": "1",
        })
        response.json.return_value = []
        self.assertIsNone(client.latest_public_trend_signal_created_at("daily"))
        with self.assertRaises(ValueError):
            client.latest_public_trend_signal_created_at("hourly")

    def test_stale_public_trend_cleanup_is_limited_to_one_successful_source_and_period(self):
        http = Mock()
        http.return_value = Mock(status_code=204)
        client = SupabaseAdminRestClient(ENV, http_request=http)
        client.delete_stale_public_trend_signals(
            "daily", "Google News KR", "2026-11-28T00:00:00"
        )
        self.assertEqual(http.call_args.args[0], "DELETE")
        self.assertIn("/rest/v1/public_trend_signals", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["params"], {
            "period_type": "eq.daily",
            "source_name": "eq.Google News KR",
            "created_at": "lt.2026-11-28T00:00:00",
        })
        self.assertEqual(http.call_args.kwargs["headers"]["Prefer"], "return=minimal")
        for period, source, cutoff in (
            ("monthly", "Feed", "2026-11-28T00:00:00"),
            ("daily", "", "2026-11-28T00:00:00"),
            ("weekly", "Feed", ""),
        ):
            with self.assertRaises(ValueError):
                client.delete_stale_public_trend_signals(period, source, cutoff)

    def test_youtube_connection_inventory_is_workspace_scoped_and_excludes_tokens(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{
            "connection_id": "33333333-3333-4333-8333-333333333333",
            "workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
            "provider": "youtube",
            "provider_account_id": "google-account",
            "status": "connected",
        }]
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        rows = client.list_youtube_connections_for_workspaces(["wsp_11111111-1111-4111-8111-111111111111"])
        self.assertEqual(rows[0]["provider"], "youtube")
        self.assertNotIn("encrypted_refresh_token", rows[0])
        self.assertIn("youtube_connections", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["params"]["workspace_id"], "in.(wsp_11111111-1111-4111-8111-111111111111)")
        with self.assertRaises(ValueError):
            client.list_youtube_connections_for_workspaces(["../../workspace"])

    def test_account_storage_inventory_uses_allowlisted_service_rpc(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{
            "bucket_id": "nexus-shorts",
            "name": "wsp_11111111-1111-4111-8111-111111111111/video.mp4",
            "owner_id": "11111111-1111-4111-8111-111111111111",
            "owner": "11111111-1111-4111-8111-111111111111",
        }]
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        rows = client.list_account_deletion_storage_objects("11111111-1111-4111-8111-111111111111", limit=500, offset=0, workspace_ids=["wsp_11111111-1111-4111-8111-111111111111"])
        self.assertEqual(len(rows), 1)
        self.assertIn("/rpc/list_account_deletion_storage_objects", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["json"]["p_limit"], 500)
        self.assertEqual(http.call_args.kwargs["json"]["p_workspace_ids"], ["wsp_11111111-1111-4111-8111-111111111111"])
        rows = client.list_account_deletion_storage_objects("11111111-1111-4111-8111-111111111111", limit=500, offset=0)

    def test_global_session_revocation_accepts_documented_already_revoked_responses(self):
        for status_code in (200, 204, 401, 403, 404):
            http = Mock()
            http.return_value = Mock(status_code=status_code)
            client = SupabaseAdminRestClient(ENV, http_request=http)
            self.assertTrue(client.revoke_user_sessions("verified.user.jwt"))
            self.assertEqual(http.call_args.kwargs["params"], {"scope": "global"})
            self.assertEqual(
                http.call_args.kwargs["headers"]["Authorization"],
                "Bearer verified.user.jwt",
            )

    def test_auth_and_storage_deletes_are_idempotent_on_not_found(self):
        http = Mock()
        http.return_value = Mock(status_code=404)
        client = SupabaseAdminRestClient(ENV, http_request=http)
        self.assertTrue(client.delete_auth_user("11111111-1111-4111-8111-111111111111"))
        self.assertTrue(client.delete_storage_object_in_bucket(
            "nexus-shorts",
            "wsp_11111111-1111-4111-8111-111111111111/job/" + "a" * 32 + ".mp4",
        ))

    def test_shared_legacy_generation_job_authorship_includes_null_workspace_rows(self):
        http = Mock()
        http.return_value = Mock(status_code=204)
        client = SupabaseAdminRestClient(ENV, http_request=http)
        client.anonymize_account_authorship(
            "11111111-1111-4111-8111-111111111111",
            ["wsp_22222222-2222-4222-8222-222222222222"],
        )
        calls = [call for call in http.call_args_list if call.args[1].endswith("/generation_jobs")]
        self.assertEqual(len(calls), 1)
        self.assertEqual(
            calls[0].kwargs["params"]["or"],
            "(workspace_id.is.null,workspace_id.not.in.(wsp_22222222-2222-4222-8222-222222222222))",
        )

    def test_account_storage_delete_uses_storage_api_and_rejects_unsafe_paths(self):
        http = Mock()
        http.return_value = Mock(status_code=200)
        client = SupabaseAdminRestClient(ENV, http_request=http)
        self.assertTrue(client.delete_storage_object_in_bucket("acs-assets", "workspace/file.png"))
        self.assertIn("/storage/v1/object/acs-assets", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["json"], {"prefixes": ["workspace/file.png"]})
        for bucket, path in (
            ("unknown-bucket", "file.png"),
            ("acs-assets", "../file.png"),
            ("acs-assets", "/file.png"),
            ("acs-assets", "folder\\\\file.png"),
            ("acs-assets", "folder//file.png"),
        ):
            with self.assertRaises(ValueError):
                client.delete_storage_object_in_bucket(bucket, path)

    def test_auth_user_deletion_uses_admin_endpoint_and_server_role(self):
        http = Mock()
        http.return_value = Mock(status_code=200)
        client = SupabaseAdminRestClient(ENV, http_request=http)
        self.assertTrue(client.delete_auth_user("11111111-1111-4111-8111-111111111111"))
        self.assertIn("/auth/v1/admin/users/11111111-1111-4111-8111-111111111111", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["headers"]["Authorization"], "Bearer " + ENV["NEXUS_SUPABASE_SERVICE_ROLE_KEY"])

    def test_global_session_revocation_uses_the_user_token_not_service_role(self):
        http = Mock()
        http.return_value = Mock(status_code=204)
        client = SupabaseAdminRestClient(ENV, http_request=http)
        self.assertTrue(client.revoke_user_sessions("verified.user.jwt"))
        self.assertEqual(http.call_args.args[0], "POST")
        self.assertEqual(http.call_args.kwargs["params"], {"scope": "global"})
        self.assertEqual(http.call_args.kwargs["headers"]["Authorization"], "Bearer verified.user.jwt")

    def test_approved_upload_claim_and_private_storage_download(self):
        http = Mock()
        quarantine_response = Mock(status_code=200)
        quarantine_response.json.return_value = 0
        claim_response = Mock(status_code=200)
        claim_response.json.return_value = [{"job_id": "job-1", "provider_channel_id": "UC123"}]
        media_response = Mock(status_code=200)
        media_response.content = b"private-mp4"
        http.side_effect = [quarantine_response, claim_response, media_response]
        client = SupabaseAdminRestClient(ENV, http_request=http)
        job = client.claim_next_approved_shorts_job("upload-worker", daily_limit=3)
        self.assertEqual(job["provider_channel_id"], "UC123")
        key = "wsp_11111111-1111-4111-8111-111111111111/22222222-2222-4222-8222-222222222222/" + "c" * 32 + ".mp4"
        content = client.download_storage_object(key)
        self.assertEqual(content, b"private-mp4")
        self.assertIn("/rpc/quarantine_expired_shorts_uploads", http.call_args_list[0].args[1])
        self.assertIn("/rpc/claim_next_approved_shorts_job", http.call_args_list[1].args[1])
        self.assertIn("/storage/v1/object/authenticated/nexus-shorts/", http.call_args_list[2].args[1])

    def test_account_deletion_oauth_state_rpc_methods_are_allowlisted_and_validate_fingerprint(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{"state": "revoked"}]
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        user_id = "11111111-1111-4111-8111-111111111111"
        fingerprint = "a" * 64

        self.assertEqual(client.get_account_deletion_oauth_state(user_id, fingerprint), "revoked")
        self.assertIn("/rpc/get_account_deletion_oauth_state", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["json"]["p_provider_account_hash"], fingerprint)
        self.assertEqual(client.set_account_deletion_oauth_state(user_id, fingerprint, "revoked"), "revoked")
        self.assertIn("/rpc/set_account_deletion_oauth_state", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["json"]["p_state"], "revoked")
        with self.assertRaises(ValueError):
            client.get_account_deletion_oauth_state(user_id, "not-a-fingerprint")
        with self.assertRaises(ValueError):
            client.set_account_deletion_oauth_state(user_id, fingerprint, "refresh-token")


    def test_update_connection_is_workspace_scoped_and_sends_only_status_payload(self):
        http = Mock()
        http.return_value = Mock(status_code=204)
        client = SupabaseAdminRestClient(ENV, http_request=http)
        client.update_connection(
            "11111111-1111-4111-8111-111111111111",
            "wsp_22222222-2222-4222-8222-222222222222",
            {"status": "reauth_required"},
        )
        self.assertEqual(http.call_args.args[0], "PATCH")
        self.assertTrue(http.call_args.args[1].endswith("/rest/v1/youtube_connections"))
        self.assertEqual(http.call_args.kwargs["params"], {
            "connection_id": "eq.11111111-1111-4111-8111-111111111111",
            "workspace_id": "eq.wsp_22222222-2222-4222-8222-222222222222",
        })
        self.assertEqual(http.call_args.kwargs["json"], {"status": "reauth_required"})

    def test_analytics_snapshot_persistence_is_workspace_and_channel_validated(self):
        http = Mock()
        http.return_value = Mock(status_code=204)
        client = SupabaseAdminRestClient(ENV, http_request=http)
        workspace_id = "wsp_11111111-1111-4111-8111-111111111111"
        channel_id = "22222222-2222-4222-8222-222222222222"
        client.save_analytics_snapshot(workspace_id, channel_id, {"views": 42}, period="month")
        self.assertEqual(http.call_args.args[0], "POST")
        self.assertTrue(http.call_args.args[1].endswith("/rest/v1/shorts_analytics_snapshots"))
        self.assertEqual(http.call_args.kwargs["json"], {
            "workspace_id": workspace_id,
            "channel_id": channel_id,
            "period": "month",
            "metrics": {"views": 42},
        })
        with self.assertRaises(ValueError):
            client.save_analytics_snapshot("wsp_invalid", channel_id, {"views": 42})
        with self.assertRaises(ValueError):
            client.save_analytics_snapshot(workspace_id, "not-a-uuid", {"views": 42})


    def test_tiktok_inbox_delivery_budget_rpcs_are_allowlisted_and_validated(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = {"delivery_id": "33333333-3333-4333-8333-333333333333", "state": "initializing", "replayed": False}
        http.return_value = response
        client = SupabaseAdminRestClient(ENV, http_request=http)
        delivery = client.reserve_tiktok_inbox_init(
            "22222222-2222-4222-8222-222222222222",
            "variant-delivery-key-0001",
            "11111111-1111-4111-8111-111111111111",
            "tiktok-inbox-v1",
            "a" * 64,
        )
        self.assertEqual(delivery["state"], "initializing")
        self.assertIn("/rpc/reserve_tiktok_inbox_init_with_consent", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["json"]["p_idempotency_key"], "variant-delivery-key-0001")
        self.assertEqual(http.call_args.kwargs["json"]["p_consent_user_id"], "11111111-1111-4111-8111-111111111111")
        self.assertEqual(http.call_args.kwargs["json"]["p_consent_version"], "tiktok-inbox-v1")
        self.assertEqual(http.call_args.kwargs["json"]["p_content_sha256"], "a" * 64)

        response.json.return_value = True
        self.assertTrue(client.record_tiktok_inbox_init_result(
            "33333333-3333-4333-8333-333333333333", "v_inbox~provider-id"
        ))
        self.assertIn("/rpc/record_tiktok_inbox_init_result", http.call_args.args[1])
        self.assertTrue(client.mark_tiktok_inbox_init_unknown(
            "33333333-3333-4333-8333-333333333333"
        ))
        self.assertIn("/rpc/mark_tiktok_inbox_init_unknown", http.call_args.args[1])
        self.assertTrue(client.reserve_tiktok_inbox_status_poll(
            "33333333-3333-4333-8333-333333333333"
        ))
        self.assertIn("/rpc/reserve_tiktok_inbox_status_poll", http.call_args.args[1])
        self.assertTrue(client.record_tiktok_inbox_status(
            "33333333-3333-4333-8333-333333333333", "SEND_TO_USER_INBOX"
        ))
        self.assertIn("/rpc/record_tiktok_inbox_status", http.call_args.args[1])
        http.reset_mock()
        http.return_value.status_code = 200
        http.return_value.json.return_value = [{
            "delivery_id": "33333333-3333-4333-8333-333333333333",
            "workspace_id": "wsp_22222222-2222-4222-8222-222222222222",
            "variant_id": "44444444-4444-4444-8444-444444444444",
            "connection_id": "55555555-5555-4555-8555-555555555555",
            "state": "pending",
            "publish_id": "v_inbox_file~v2.abc",
            "provider_status": "SEND_TO_USER_INBOX",
            "failure_code": None,
            "updated_at": "2026-11-30T04:00:00Z",
        }]
        delivery = client.get_tiktok_inbox_delivery(
            "33333333-3333-4333-8333-333333333333"
        )
        self.assertEqual(delivery["state"], "pending")
        self.assertIn("/rpc/get_tiktok_inbox_delivery", http.call_args.args[1])
        http.reset_mock()
        http.return_value.status_code = 200
        http.return_value.json.return_value = [{
            "delivery_id": "33333333-3333-4333-8333-333333333333",
            "variant_id": "44444444-4444-4444-8444-444444444444",
            "state": "pending",
            "provider_status": "SEND_TO_USER_INBOX",
            "failure_code": None,
            "created_at": "2026-11-30T03:00:00Z",
            "updated_at": "2026-11-30T04:00:00Z",
        }]
        history = client.list_tiktok_inbox_deliveries(
            "wsp_22222222-2222-4222-8222-222222222222"
        )
        self.assertEqual(history[0]["state"], "pending")
        self.assertIn("/rpc/list_tiktok_inbox_deliveries", http.call_args.args[1])
        self.assertEqual(http.call_args.kwargs["json"]["p_workspace_id"], "wsp_22222222-2222-4222-8222-222222222222")
        with self.assertRaises(ValueError):
            client.list_tiktok_inbox_deliveries("not-a-workspace")

        with self.assertRaises(ValueError):
            client.get_tiktok_inbox_delivery("../../delivery")


        with self.assertRaises(ValueError):
            client.reserve_tiktok_inbox_init("../../variant", "variant-delivery-key-0001", "11111111-1111-4111-8111-111111111111", "tiktok-inbox-v1", "a" * 64)
        with self.assertRaises(ValueError):
            client.reserve_tiktok_inbox_init("22222222-2222-4222-8222-222222222222", "short", "11111111-1111-4111-8111-111111111111", "tiktok-inbox-v1", "a" * 64)
        with self.assertRaises(ValueError):
            client.reserve_tiktok_inbox_init(
                "22222222-2222-4222-8222-222222222222", "variant-delivery-key-0001",
                "11111111-1111-4111-8111-111111111111", "wrong-version", "a" * 64,
            )
        with self.assertRaises(ValueError):
            client.reserve_tiktok_inbox_init(
                "22222222-2222-4222-8222-222222222222", "variant-delivery-key-0001",
                "11111111-1111-4111-8111-111111111111", "tiktok-inbox-v1", "not-a-digest",
            )
        with self.assertRaises(ValueError):
            client.record_tiktok_inbox_status(
                "33333333-3333-4333-8333-333333333333", "PUBLIC_POST"
            )

    def test_requires_server_side_service_role_jwt(self):
        with self.assertRaises(SupabaseAdminError):
            SupabaseAdminRestClient({"NEXUS_SUPABASE_URL": ENV["NEXUS_SUPABASE_URL"]})
        with self.assertRaises(SupabaseAdminError):
            SupabaseAdminRestClient({**ENV, "NEXUS_SUPABASE_SERVICE_ROLE_KEY": "sb_publishable_not_admin"})


if __name__ == "__main__":
    unittest.main()
