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
CHANNEL_ID = "33333333-3333-4333-8333-333333333333"
IDEMPOTENCY_KEY = "platform-job-create-key-0001"


class HostedJobPlatformVariantApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env_patch = patch.dict(
            os.environ,
            {
                "NEXUS_API_PASSWORD": "unit-test-password-12",
                "NEXUS_SESSION_SECRET": "s" * 48,
                "NEXUS_HOSTED_AUTH_ENABLED": "true",
                "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
                "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key",
            },
        )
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

    def request(self):
        path = f"/api/hosted/workspaces/{WORKSPACE_ID}/jobs"
        return Request(
            {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": "POST",
                "scheme": "https",
                "path": path,
                "raw_path": path.encode(),
                "query_string": b"",
                "headers": [],
                "server": ("testserver", 443),
                "client": ("127.0.0.1", 12345),
                "state": {
                    "hosted_user": {"user_id": USER_ID, "role": "owner"},
                    "hosted_access_token": "verified.user.jwt",
                },
            }
        )

    def catalog(self):
        return [
            {"id": "youtube", "adapter_ready": True},
            {"id": "tiktok", "adapter_ready": True},
            {"id": "instagram", "adapter_ready": False},
            {"id": "facebook", "adapter_ready": False},
            {"id": "linkedin", "adapter_ready": False},
        ]

    def test_job_creation_uses_atomic_rpc_for_selected_connected_platforms(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        expected = {"job_id": "44444444-4444-4444-8444-444444444444", "topic": "topic"}
        client.rpc.return_value = expected
        req = self.api.HostedJobCreateReq(
            channel_id=CHANNEL_ID,
            idempotency_key=IDEMPOTENCY_KEY,
            topic=" topic ",
            platform_ids=["youtube", "tiktok"],
            platform_locales={"youtube": "en-US", "tiktok": "ja-JP"},
        )
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()),
        ):
            result = self.api.hosted_create_job(WORKSPACE_ID, req, self.request())
        self.assertEqual(result, {"job": expected, "idempotent_replay": False})
        client.rpc.assert_called_once_with(
            "create_hosted_shorts_job_with_studio_settings",
            {
                "p_workspace_id": WORKSPACE_ID,
                "p_idempotency_key": IDEMPOTENCY_KEY,
                "p_channel_id": CHANNEL_ID,
                "p_topic": "topic",
                "p_title": "",
                "p_script": "",
                "p_platform_ids": ["youtube", "tiktok"],
                "p_platform_locales": {"youtube": "en-US", "tiktok": "ja-JP"},
                "p_studio_settings": {},
            },
        )
        client.insert.assert_not_called()

    def test_legacy_manual_job_request_requires_approved_trend_for_editor(self):
        client = Mock()
        client.select.return_value = [{"production_approval_mode": "required"}]
        req = self.api.HostedJobCreateReq(channel_id=CHANNEL_ID, idempotency_key=IDEMPOTENCY_KEY, topic="topic")
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "_require_workspace_member", return_value="editor"),
            patch.object(self.api, "_hosted_user_has_delegated_authority", return_value=False),
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_job(WORKSPACE_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 403)
        self.assertIn("Discovery에서 승인된 트렌드를 선택하세요", raised.exception.detail)
        client.rpc.assert_not_called()

    def test_approved_trend_job_preserves_legacy_platform_defaults(self):
        client = Mock()
        client.select.side_effect = [
            [{"production_approval_mode": "required"}],
            [
                {
                    "approval_id": "55555555-5555-4555-8555-555555555555",
                    "topic": "topic",
                    "region": "KR",
                    "category": "technology",
                    "source_name": "Google News",
                    "source_url": "https://example.test/story",
                    "status": "approved",
                }
            ],
        ]
        client.rpc.return_value = {"job_id": "44444444-4444-4444-8444-444444444444", "studio_settings_saved": True}
        context = {
            "trend_approval_id": "55555555-5555-4555-8555-555555555555",
            "region": "KR",
            "category": "technology",
            "source_name": "Google News",
            "source_url": "https://example.test/story",
        }
        req = self.api.HostedJobCreateReq(
            channel_id=CHANNEL_ID,
            idempotency_key=IDEMPOTENCY_KEY,
            topic="topic",
            studio_settings={"trend_context": context},
        )
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "_require_workspace_member", return_value="editor"),
            patch.object(self.api, "_hosted_user_has_delegated_authority", return_value=False),
        ):
            self.api.hosted_create_job(WORKSPACE_ID, req, self.request())
        self.assertIsNone(client.rpc.call_args.args[1]["p_platform_ids"])
        self.assertEqual(client.rpc.call_args.args[1]["p_platform_locales"], {})

    def test_duplicate_platforms_are_rejected_before_rpc(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        req = self.api.HostedJobCreateReq(
            channel_id=CHANNEL_ID,
            idempotency_key=IDEMPOTENCY_KEY,
            topic="topic",
            platform_ids=["youtube", "youtube"],
        )
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()),
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_job(WORKSPACE_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

    def test_unready_platform_is_rejected_before_rpc(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        req = self.api.HostedJobCreateReq(
            channel_id=CHANNEL_ID, idempotency_key=IDEMPOTENCY_KEY, topic="topic", platform_ids=["instagram"]
        )
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()),
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_job(WORKSPACE_ID, req, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

    def test_platform_locale_must_be_valid_and_match_selected_platform(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        invalid = self.api.HostedJobCreateReq(
            channel_id=CHANNEL_ID,
            idempotency_key=IDEMPOTENCY_KEY,
            topic="topic",
            platform_ids=["youtube"],
            platform_locales={"youtube": "not a locale"},
        )
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()),
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_job(WORKSPACE_ID, invalid, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

        mismatch = self.api.HostedJobCreateReq(
            channel_id=CHANNEL_ID,
            idempotency_key=IDEMPOTENCY_KEY,
            topic="topic",
            platform_ids=["youtube"],
            platform_locales={"tiktok": "ja-JP"},
        )
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "get_social_platform_catalog", return_value=self.catalog()),
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_create_job(WORKSPACE_ID, mismatch, self.request())
        self.assertEqual(raised.exception.status_code, 422)
        client.rpc.assert_not_called()

    def test_variant_preview_is_workspace_authorized_and_signed(self):
        client = Mock()
        client.select.side_effect = [
            [{"job_id": "44444444-4444-4444-8444-444444444444", "workspace_id": WORKSPACE_ID}],
            [{"role": "owner"}],
            [
                {
                    "variant_id": "55555555-5555-4555-8555-555555555555",
                    "platform_id": "youtube",
                    "status": "review_pending",
                    "metadata": {"width": 1080, "height": 1920},
                    "failure_code": None,
                    "storage_key": WORKSPACE_ID + "/44444444-4444-4444-8444-444444444444/" + "a" * 32 + ".mp4",
                    "updated_at": "2026-11-30T00:00:00Z",
                }
            ],
        ]
        admin = Mock()
        admin.create_signed_url.return_value = "https://private.example/signed"
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "SupabaseAdminRestClient", return_value=admin),
        ):
            result = self.api.hosted_job_platform_variants("44444444-4444-4444-8444-444444444444", self.request())
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["platform_id"], "youtube")
        self.assertEqual(result["items"][0]["signed_url"], "https://private.example/signed")
        admin.create_signed_url.assert_called_once()

    def test_variant_preview_rejects_non_member_before_reading_variants(self):
        client = Mock()
        client.select.side_effect = [
            [{"job_id": "44444444-4444-4444-8444-444444444444", "workspace_id": WORKSPACE_ID}],
            [],
        ]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_job_platform_variants("44444444-4444-4444-8444-444444444444", self.request())
        self.assertEqual(raised.exception.status_code, 404)
        self.assertEqual(client.select.call_count, 2)

    def test_approve_and_reject_use_one_atomic_job_variant_review_rpc(self):
        job_id = "44444444-4444-4444-8444-444444444444"
        for decision, route in [
            ("approve", self.api.hosted_approve_job),
            ("reject", self.api.hosted_reject_job),
        ]:
            client = Mock()
            client.rpc.return_value = {
                "job": {"job_id": job_id, "approval_status": "approved" if decision == "approve" else "rejected"},
                "decision": decision,
                "variant_count": 2,
                "variant_status_sync": "complete",
            }
            with patch.object(self.api, "_hosted_rest_client", return_value=client):
                result = route(job_id, self.request())
            self.assertEqual(result["variant_count"], 2)
            self.assertEqual(result["variant_status_sync"], "complete")
            client.rpc.assert_called_once_with(
                "review_hosted_shorts_job",
                {
                    "p_job_id": job_id,
                    "p_decision": decision,
                },
            )
            client.select.assert_not_called()
            client.update.assert_not_called()

    def test_failed_variant_retry_uses_workspace_authorized_atomic_rpc(self):
        job_id = "44444444-4444-4444-8444-444444444444"
        variant_id = "55555555-5555-4555-8555-555555555555"
        client = Mock()
        client.select.return_value = [{"role": "editor"}]
        client.rpc.return_value = {
            "job_id": job_id,
            "variant_id": variant_id,
            "status": "queued",
            "parent_status": "queued",
        }
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            result = self.api.hosted_retry_job_platform_variant(WORKSPACE_ID, job_id, variant_id, self.request())
        self.assertEqual(result["execution_status"], "queued_for_render")
        self.assertEqual(result["variant"]["status"], "queued")
        client.rpc.assert_called_once_with(
            "retry_failed_shorts_job_platform_variant",
            {
                "p_workspace_id": WORKSPACE_ID,
                "p_job_id": job_id,
                "p_variant_id": variant_id,
            },
        )

    def test_failed_variant_retry_rejects_viewer_before_rpc(self):
        client = Mock()
        client.select.return_value = [{"role": "viewer"}]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_retry_job_platform_variant(
                    WORKSPACE_ID,
                    "44444444-4444-4444-8444-444444444444",
                    "55555555-5555-4555-8555-555555555555",
                    self.request(),
                )
        self.assertEqual(raised.exception.status_code, 403)
        client.rpc.assert_not_called()

    def test_failed_variant_retry_rejects_non_failed_state(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        client.rpc.return_value = {"error": "not_retryable"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_retry_job_platform_variant(
                    WORKSPACE_ID,
                    "44444444-4444-4444-8444-444444444444",
                    "55555555-5555-4555-8555-555555555555",
                    self.request(),
                )
        self.assertEqual(raised.exception.status_code, 409)

    def _approved_tiktok_variant(self):
        return {
            "variant_id": "55555555-5555-4555-8555-555555555555",
            "workspace_id": WORKSPACE_ID,
            "job_id": "44444444-4444-4444-8444-444444444444",
            "platform_id": "tiktok",
            "target_channel_id": CHANNEL_ID,
            "status": "approved",
            "locale": "en-US",
            "storage_key": WORKSPACE_ID + "/44444444-4444-4444-8444-444444444444/" + "a" * 32 + ".mp4",
            "metadata": {
                "content": {
                    "title": "Creator workflow",
                    "description": "A creator-first explanation.",
                    "hashtags": ["AI", "Creator"],
                }
            },
        }

    def test_tiktok_transfer_context_checks_owner_approval_destination_and_scope(self):
        variant = self._approved_tiktok_variant()
        connection_id = "66666666-6666-4666-8666-666666666666"
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [variant],
            [{"job_id": variant["job_id"], "approval_status": "approved"}],
            [{"channel_id": CHANNEL_ID, "connection_id": connection_id}],
            [
                {
                    "connection_id": connection_id,
                    "provider": "tiktok",
                    "display_name": "Creator",
                    "status": "connected",
                    "scopes": ["user.info.basic", "video.upload"],
                }
            ],
        ]
        found_variant, found_connection = self.api._hosted_tiktok_inbox_variant_context(
            client, WORKSPACE_ID, variant["variant_id"], USER_ID
        )
        self.assertEqual(found_variant["variant_id"], variant["variant_id"])
        self.assertEqual(found_connection["connection_id"], connection_id)
        self.assertEqual(client.select.call_count, 5)

    def test_tiktok_transfer_context_rejects_non_admin_before_variant_lookup(self):
        client = Mock()
        client.select.return_value = [{"role": "editor"}]
        with self.assertRaises(HTTPException) as raised:
            self.api._hosted_tiktok_inbox_variant_context(
                client, WORKSPACE_ID, "55555555-5555-4555-8555-555555555555", USER_ID
            )
        self.assertEqual(raised.exception.status_code, 403)
        self.assertEqual(client.select.call_count, 1)

    def test_tiktok_transfer_context_rejects_unapproved_parent_and_missing_scope(self):
        variant = self._approved_tiktok_variant()
        parent_client = Mock()
        parent_client.select.side_effect = [
            [{"role": "owner"}],
            [variant],
            [{"job_id": variant["job_id"], "approval_status": "pending"}],
        ]
        with self.assertRaises(HTTPException) as raised:
            self.api._hosted_tiktok_inbox_variant_context(parent_client, WORKSPACE_ID, variant["variant_id"], USER_ID)
        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(parent_client.select.call_count, 3)

        scope_client = Mock()
        scope_client.select.side_effect = [
            [{"role": "owner"}],
            [variant],
            [{"job_id": variant["job_id"], "approval_status": "approved"}],
            [{"channel_id": CHANNEL_ID, "connection_id": "66666666-6666-4666-8666-666666666666"}],
            [
                {
                    "connection_id": "66666666-6666-4666-8666-666666666666",
                    "provider": "tiktok",
                    "display_name": "Creator",
                    "status": "connected",
                    "scopes": ["user.info.basic"],
                }
            ],
        ]
        with self.assertRaises(HTTPException) as raised:
            self.api._hosted_tiktok_inbox_variant_context(scope_client, WORKSPACE_ID, variant["variant_id"], USER_ID)
        self.assertEqual(raised.exception.status_code, 409)

    def test_tiktok_approved_variant_list_is_owner_admin_scoped(self):
        variant = self._approved_tiktok_variant()
        client = Mock()
        client.select.side_effect = [[{"role": "admin"}], [variant]]
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.dict(os.environ, {"NEXUS_TIKTOK_INBOX_UPLOAD_ENABLED": "true"}),
        ):
            result = self.api.hosted_tiktok_approved_inbox_variants(WORKSPACE_ID, self.request())
        self.assertTrue(result["inbox_upload_enabled"])
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["variant_id"], variant["variant_id"])
        self.assertEqual(result["items"][0]["title"], "Creator workflow")

    def test_tiktok_verified_media_prefix_must_exactly_match_supabase_bucket_path(self):
        expected = "https://example-project.supabase.co/storage/v1/object/sign/nexus-shorts/"
        with patch.dict(
            os.environ,
            {
                "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
                "NEXUS_TIKTOK_VERIFIED_MEDIA_URL_PREFIX": expected,
            },
        ):
            self.assertEqual(self.api._tiktok_verified_media_url_prefix(), expected)
        with patch.dict(
            os.environ,
            {
                "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
                "NEXUS_TIKTOK_VERIFIED_MEDIA_URL_PREFIX": "https://attacker.example/storage/",
            },
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api._tiktok_verified_media_url_prefix()
        self.assertEqual(raised.exception.status_code, 503)

    def test_tiktok_inbox_preview_returns_exact_copy_hash_and_private_media(self):
        from tiktok_inbox_consent import build_tiktok_inbox_consent_snapshot

        variant = self._approved_tiktok_variant()
        connection = {
            "connection_id": "66666666-6666-4666-8666-666666666666",
            "display_name": "NEXUS Creator",
            "status": "connected",
            "scopes": ["user.info.basic", "video.upload"],
        }
        admin = Mock()
        admin.create_signed_url.return_value = (
            "https://project.supabase.co/storage/v1/object/sign/nexus-shorts/private.mp4?token=redacted"
        )
        config = Mock(inbox_upload_enabled=True)
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=Mock()),
            patch.object(self.api, "_hosted_tiktok_inbox_variant_context", return_value=(variant, connection)),
            patch.object(self.api, "SupabaseAdminRestClient", return_value=admin),
            patch.object(self.api.TikTokOAuthConfig, "from_env", return_value=config),
            patch.object(
                self.api,
                "_tiktok_verified_media_url_prefix",
                return_value="https://project.supabase.co/storage/v1/object/sign/nexus-shorts/",
            ),
        ):
            result = self.api.hosted_tiktok_inbox_preview(WORKSPACE_ID, variant["variant_id"], self.request())
        snapshot = build_tiktok_inbox_consent_snapshot(variant, connection["connection_id"])
        self.assertEqual(result["content_sha256"], snapshot["content_sha256"])
        self.assertEqual(result["title"], "Creator workflow")
        self.assertEqual(result["destination_account"], "NEXUS Creator")
        self.assertTrue(result["consent_required"])
        self.assertFalse(result["publicly_published"])
        admin.create_signed_url.assert_called_once_with(variant["storage_key"], 900)

    def test_tiktok_inbox_delivery_requires_explicit_consent_before_any_side_effect(self):
        req = self.api.HostedTikTokInboxDeliveryReq(
            consent_confirmed=False,
            preview_sha256="a" * 64,
            title="Creator workflow",
            description="A creator-first explanation.",
            hashtags=["AI", "Creator"],
            idempotency_key="nexus-delivery-key-0001",
        )
        with patch.object(self.api, "_hosted_rest_client") as client_factory:
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_tiktok_inbox_delivery(
                    WORKSPACE_ID, "55555555-5555-4555-8555-555555555555", req, self.request()
                )
        self.assertEqual(raised.exception.status_code, 400)
        client_factory.assert_not_called()

    def test_tiktok_inbox_delivery_rejects_stale_review_hash_before_token_refresh(self):
        variant = self._approved_tiktok_variant()
        connection = {
            "connection_id": "66666666-6666-4666-8666-666666666666",
            "display_name": "NEXUS Creator",
            "status": "connected",
            "scopes": ["user.info.basic", "video.upload"],
        }
        req = self.api.HostedTikTokInboxDeliveryReq(
            consent_confirmed=True,
            preview_sha256="b" * 64,
            title="Creator workflow",
            description="A creator-first explanation.",
            hashtags=["AI", "Creator"],
            idempotency_key="nexus-delivery-key-0001",
        )
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=Mock()),
            patch.object(self.api, "_hosted_tiktok_inbox_variant_context", return_value=(variant, connection)),
            patch.object(self.api, "resolve_tiktok_inbox_access_token") as resolve,
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_tiktok_inbox_delivery(WORKSPACE_ID, variant["variant_id"], req, self.request())
        self.assertEqual(raised.exception.status_code, 409)
        resolve.assert_not_called()

    def test_tiktok_inbox_delivery_persists_consent_before_provider_transfer(self):
        from tiktok_inbox_consent import build_tiktok_inbox_consent_snapshot, TIKTOK_INBOX_CONSENT_VERSION

        variant = self._approved_tiktok_variant()
        connection = {
            "connection_id": "66666666-6666-4666-8666-666666666666",
            "display_name": "NEXUS Creator",
            "status": "connected",
            "scopes": ["user.info.basic", "video.upload"],
        }
        snapshot = build_tiktok_inbox_consent_snapshot(variant, connection["connection_id"])
        req = self.api.HostedTikTokInboxDeliveryReq(
            consent_confirmed=True,
            preview_sha256=snapshot["content_sha256"],
            title="Edited creator title",
            description="Edited creator description.",
            hashtags=["NewTag"],
            idempotency_key="nexus-delivery-key-0001",
        )
        admin = Mock()
        admin.create_signed_url.return_value = (
            "https://project.supabase.co/storage/v1/object/sign/nexus-shorts/private.mp4?token=redacted"
        )
        config = Mock(inbox_upload_enabled=True)
        resolved = {"access_token": "ephemeral", "granted_scopes": ["video.upload"]}
        delivered = {"delivery_id": "77777777-7777-4777-8777-777777777777", "status": "upload_initiated"}
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=Mock()),
            patch.object(self.api, "_hosted_tiktok_inbox_variant_context", return_value=(variant, connection)),
            patch.object(self.api, "SupabaseAdminRestClient", return_value=admin),
            patch.object(self.api.TikTokOAuthConfig, "from_env", return_value=config),
            patch.object(
                self.api,
                "_tiktok_verified_media_url_prefix",
                return_value="https://project.supabase.co/storage/v1/object/sign/nexus-shorts/",
            ),
            patch.object(self.api, "resolve_tiktok_inbox_access_token", return_value=resolved) as resolve,
            patch.object(self.api, "deliver_approved_variant_to_tiktok_inbox", return_value=delivered) as deliver,
        ):
            result = self.api.hosted_tiktok_inbox_delivery(WORKSPACE_ID, variant["variant_id"], req, self.request())
        resolve.assert_called_once()
        self.assertEqual(deliver.call_args.kwargs["consent_user_id"], USER_ID)
        self.assertEqual(deliver.call_args.kwargs["consent_version"], TIKTOK_INBOX_CONSENT_VERSION)
        from tiktok_inbox_consent import build_tiktok_inbox_consent_snapshot

        reviewed = build_tiktok_inbox_consent_snapshot(
            variant,
            connection["connection_id"],
            reviewed_copy={
                "title": "Edited creator title",
                "description": "Edited creator description.",
                "hashtags": ["NewTag"],
            },
        )
        self.assertEqual(deliver.call_args.kwargs["content_sha256"], reviewed["content_sha256"])
        self.assertEqual(result["reviewed_copy"]["title"], "Edited creator title")
        self.assertEqual(result["delivery_id"], delivered["delivery_id"])
        self.assertFalse(result["publicly_published"])

    def test_tiktok_delivery_history_is_workspace_admin_scoped_and_hides_publish_id(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        admin = Mock()
        admin.list_tiktok_inbox_deliveries.return_value = [
            {
                "delivery_id": "77777777-7777-4777-8777-777777777777",
                "variant_id": "55555555-5555-4555-8555-555555555555",
                "state": "pending",
                "provider_status": "SEND_TO_USER_INBOX",
                "failure_code": None,
                "created_at": "2026-11-30T03:00:00Z",
                "updated_at": "2026-11-30T04:00:00Z",
            }
        ]
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "SupabaseAdminRestClient", return_value=admin),
        ):
            result = self.api.hosted_tiktok_inbox_delivery_history(WORKSPACE_ID, self.request())
        admin.list_tiktok_inbox_deliveries.assert_called_once_with(WORKSPACE_ID)
        self.assertEqual(len(result["items"]), 1)
        self.assertTrue(result["items"][0]["can_reconcile"])
        self.assertNotIn("publish_id", result["items"][0])

    def test_tiktok_delivery_history_rejects_non_admin(self):
        client = Mock()
        client.select.return_value = [{"role": "editor"}]
        admin = Mock()
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "SupabaseAdminRestClient", return_value=admin),
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_tiktok_inbox_delivery_history(WORKSPACE_ID, self.request())
        self.assertEqual(raised.exception.status_code, 403)
        admin.list_tiktok_inbox_deliveries.assert_not_called()

    def test_tiktok_delivery_reconcile_requires_workspace_admin(self):
        client = Mock()
        client.select.return_value = [{"role": "editor"}]
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_tiktok_inbox_delivery_reconcile(
                    WORKSPACE_ID,
                    "77777777-7777-4777-8777-777777777777",
                    self.request(),
                )
        self.assertEqual(raised.exception.status_code, 403)
        client.select.assert_called_once()

    def test_tiktok_delivery_reconcile_rejects_cross_workspace_record(self):
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        admin = Mock()
        admin.get_tiktok_inbox_delivery.return_value = {
            "delivery_id": "77777777-7777-4777-8777-777777777777",
            "workspace_id": "wsp_99999999-9999-4999-8999-999999999999",
            "state": "pending",
            "publish_id": "v_inbox_file~v2.abc",
        }
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "SupabaseAdminRestClient", return_value=admin),
        ):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_tiktok_inbox_delivery_reconcile(
                    WORKSPACE_ID,
                    "77777777-7777-4777-8777-777777777777",
                    self.request(),
                )
        self.assertEqual(raised.exception.status_code, 404)
        client.select.assert_called_once()

    def test_tiktok_delivery_reconcile_polls_and_persists_provider_status(self):
        delivery_id = "77777777-7777-4777-8777-777777777777"
        connection_id = "66666666-6666-4666-8666-666666666666"
        client = Mock()
        client.select.side_effect = [
            [{"role": "owner"}],
            [{"connection_id": connection_id, "provider": "tiktok", "status": "connected", "scopes": ["video.upload"]}],
        ]
        admin = Mock()
        admin.get_tiktok_inbox_delivery.return_value = {
            "delivery_id": delivery_id,
            "workspace_id": WORKSPACE_ID,
            "connection_id": connection_id,
            "state": "pending",
            "publish_id": "v_inbox_file~v2.abc",
        }
        config = Mock()
        resolved = {"access_token": "ephemeral", "granted_scopes": ["video.upload"]}
        reconciled = {
            "delivery_id": delivery_id,
            "status": "PUBLISH_COMPLETE",
            "status_persisted": True,
            "creator_action_required": False,
            "publicly_published": True,
        }
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "SupabaseAdminRestClient", return_value=admin),
            patch.object(self.api.TikTokOAuthConfig, "from_env", return_value=config),
            patch.object(self.api, "resolve_tiktok_inbox_access_token", return_value=resolved) as resolve,
            patch.object(self.api, "reconcile_tiktok_inbox_delivery", return_value=reconciled) as reconcile,
        ):
            result = self.api.hosted_tiktok_inbox_delivery_reconcile(WORKSPACE_ID, delivery_id, self.request())
        resolve.assert_called_once()
        reconcile.assert_called_once_with(
            admin,
            delivery_id=delivery_id,
            publish_id="v_inbox_file~v2.abc",
            access_token="ephemeral",
            granted_scopes=["video.upload"],
        )
        self.assertEqual(result["status"], "PUBLISH_COMPLETE")
        self.assertTrue(result["publicly_published"])
        self.assertFalse(result["requires_creator_action"])

    def test_tiktok_delivery_reconcile_does_not_poll_quarantined_unknown_init(self):
        delivery_id = "77777777-7777-4777-8777-777777777777"
        client = Mock()
        client.select.return_value = [{"role": "owner"}]
        admin = Mock()
        admin.get_tiktok_inbox_delivery.return_value = {
            "delivery_id": delivery_id,
            "workspace_id": WORKSPACE_ID,
            "state": "outcome_unknown",
            "publish_id": None,
        }
        with (
            patch.object(self.api, "_hosted_rest_client", return_value=client),
            patch.object(self.api, "SupabaseAdminRestClient", return_value=admin),
        ):
            result = self.api.hosted_tiktok_inbox_delivery_reconcile(WORKSPACE_ID, delivery_id, self.request())
        self.assertTrue(result["reconciliation_required"])
        self.assertFalse(result["status_persisted"])
        client.select.assert_called_once()

    def test_atomic_review_rpc_conflict_is_reported_as_409(self):
        client = Mock()
        client.rpc.return_value = {"error": "not_reviewable"}
        with patch.object(self.api, "_hosted_rest_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                self.api.hosted_approve_job("44444444-4444-4444-8444-444444444444", self.request())
        self.assertEqual(raised.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
