"""Unit tests for the Instagram OAuth, Reels publish adapter, consent, credentials, and delivery ledger flow."""
import pathlib
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

from instagram_hosted_credentials import InstagramHostedCredentialError, resolve_instagram_access_token
from instagram_oauth import InstagramOAuthConfig, InstagramOAuthError, InstagramOAuthReauthRequired
from instagram_reels_consent import InstagramReelsConsentError, build_instagram_reels_consent_snapshot
from instagram_reels_delivery import (
    InstagramReelsDeliveryError, advance_instagram_reels_delivery, start_instagram_reels_delivery,
)
from instagram_reels_publish import (
    InstagramPublishError, build_reels_caption, create_reels_container, fetch_container_status,
    publish_reels_container, validate_verified_media_url,
)
from social_platforms import get_social_platform_catalog

ROOT = pathlib.Path(__file__).resolve().parents[1]
ENV = {
    "NEXUS_INSTAGRAM_APP_ID": "1234567890",
    "NEXUS_INSTAGRAM_APP_SECRET": "secret",
    "NEXUS_INSTAGRAM_OAUTH_REDIRECT_URI": "https://app.example.test/api/hosted/instagram/callback",
    "NEXUS_HOSTED_APP_URL": "https://app.example.test",
}
PREFIX = "https://proj.supabase.co/storage/v1/object/sign/nexus-shorts/"
SIGNED = PREFIX + "wsp/clip.mp4?token=t"
SCOPES = ["instagram_business_basic", "instagram_business_content_publish"]
DELIVERY = "11111111-2222-4333-8444-555555555555"


def resp(status=200, payload=None):
    r = Mock()
    r.status_code = status
    r.json.return_value = payload if payload is not None else {}
    return r


def variant(**overrides):
    v = {
        "variant_id": "44444444-4444-4444-8444-444444444444",
        "platform_id": "instagram",
        "status": "approved",
        "storage_key": "wsp_x/job/abc.mp4",
        "locale": "ko-KR",
        "metadata": {"content": {"title": "제목", "description": "설명", "hashtags": ["#Nexus", "nexus", "릴스"]}},
    }
    v.update(overrides)
    return v


class InstagramOAuthTests(unittest.TestCase):
    def test_config_requires_exact_https_callback(self):
        self.assertFalse(InstagramOAuthConfig.from_env(ENV).publish_enabled)
        bad = {**ENV, "NEXUS_INSTAGRAM_OAUTH_REDIRECT_URI": "https://app.example.test/other"}
        with self.assertRaises(InstagramOAuthError):
            InstagramOAuthConfig.from_env(bad)
        with self.assertRaises(InstagramOAuthError):
            InstagramOAuthConfig.from_env({**ENV, "NEXUS_INSTAGRAM_APP_SECRET": ""})

    def test_authorization_url_requests_business_publish_scopes(self):
        url = InstagramOAuthConfig.from_env(ENV).authorization_url("state123")
        self.assertTrue(url.startswith("https://www.instagram.com/oauth/authorize?"))
        self.assertIn("instagram_business_content_publish", url)
        self.assertIn("state=state123", url)

    def test_exchange_code_accepts_data_envelope(self):
        config = InstagramOAuthConfig.from_env(ENV)
        post = Mock(return_value=resp(200, {"data": [{"access_token": "short", "user_id": 42, "permissions": "instagram_business_basic,instagram_business_content_publish"}]}))
        result = config.exchange_code("code#_", http_post=post)
        self.assertEqual(result["user_id"], "42")
        self.assertEqual(result["scopes"], SCOPES)

    def test_expired_code_requires_reauth(self):
        config = InstagramOAuthConfig.from_env(ENV)
        post = Mock(return_value=resp(400, {"error_type": "OAuthException", "error_message": "x"}))
        with self.assertRaises(InstagramOAuthReauthRequired):
            config.exchange_code("code", http_post=post)

    def test_fetch_account_rejects_personal_accounts(self):
        config = InstagramOAuthConfig.from_env(ENV)
        ok = config.fetch_account("t", http_get=Mock(return_value=resp(200, {"user_id": "1789", "username": "nexus", "account_type": "BUSINESS"})))
        self.assertEqual(ok["account_id"], "1789")
        self.assertEqual(ok["display_name"], "@nexus")
        with self.assertRaises(InstagramOAuthError):
            config.fetch_account("t", http_get=Mock(return_value=resp(200, {"user_id": "1", "account_type": "PERSONAL"})))


class InstagramPublishAdapterTests(unittest.TestCase):
    def test_media_url_must_stay_under_signed_prefix(self):
        self.assertEqual(validate_verified_media_url(SIGNED, PREFIX), SIGNED)
        for url in ("http://proj.supabase.co/storage/v1/object/sign/nexus-shorts/a.mp4",
                    "https://evil.test/storage/v1/object/sign/nexus-shorts/a.mp4",
                    "https://proj.supabase.co/storage/v1/object/public/a.mp4"):
            with self.assertRaises(InstagramPublishError):
                validate_verified_media_url(url, PREFIX)

    def test_caption_dedupes_hashtags_and_enforces_limits(self):
        self.assertEqual(build_reels_caption("hi", ["#a", "A", "b"]), "hi\n\n#a #b")
        with self.assertRaises(InstagramPublishError):
            build_reels_caption("x", [f"t{i}" for i in range(31)])
        with self.assertRaises(InstagramPublishError):
            build_reels_caption("x" * 2201, [])

    def test_container_creation_posts_reels_payload(self):
        post = Mock(return_value=resp(200, {"id": "17890"}))
        result = create_reels_container("tok", "1789", SIGNED, "cap", verified_url_prefix=PREFIX,
                                        granted_scopes=SCOPES, http_post=post)
        self.assertEqual(result, {"container_id": "17890", "publicly_published": False})
        url = post.call_args.args[0]
        data = post.call_args.kwargs["data"]
        self.assertEqual(url, "https://graph.instagram.com/v25.0/1789/media")
        self.assertEqual(data["media_type"], "REELS")
        self.assertEqual(data["video_url"], SIGNED)
        self.assertFalse(post.call_args.kwargs["allow_redirects"])

    def test_publish_requires_scope_and_reports_provider_error_code(self):
        with self.assertRaises(InstagramPublishError):
            publish_reels_container("tok", "1789", "17890", granted_scopes=["instagram_business_basic"], http_post=Mock())
        post = Mock(return_value=resp(400, {"error": {"code": 9, "error_subcode": 2207042}}))
        with self.assertRaisesRegex(InstagramPublishError, "9.2207042"):
            publish_reels_container("tok", "1789", "17890", granted_scopes=SCOPES, http_post=post)

    def test_unknown_container_status_is_rejected(self):
        with self.assertRaises(InstagramPublishError):
            fetch_container_status("tok", "17890", http_get=Mock(return_value=resp(200, {"status_code": "WHAT"})))


class InstagramConsentTests(unittest.TestCase):
    def test_snapshot_is_bound_to_reviewed_caption_and_destination(self):
        a = build_instagram_reels_consent_snapshot(variant(), "conn-1")
        self.assertEqual(a["caption"], "설명\n\n#Nexus #릴스")
        self.assertEqual(a["visibility"], "public")
        b = build_instagram_reels_consent_snapshot(variant(), "conn-2")
        c = build_instagram_reels_consent_snapshot(variant(), "conn-1", reviewed_copy={"description": "수정", "hashtags": []})
        self.assertNotEqual(a["content_sha256"], b["content_sha256"])
        self.assertNotEqual(a["content_sha256"], c["content_sha256"])
        self.assertEqual(c["caption"], "수정")

    def test_unapproved_or_non_mp4_variants_are_refused(self):
        for bad in (variant(status="pending"), variant(platform_id="tiktok"), variant(storage_key="wsp/x/a-source.png")):
            with self.assertRaises(InstagramReelsConsentError):
                build_instagram_reels_consent_snapshot(bad)


class InstagramCredentialTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 20, tzinfo=timezone.utc)
        self.admin = Mock()
        self.config = Mock()
        self.decrypt = Mock(return_value="stored-token")
        self.encrypt = Mock(return_value={"ciphertext_hex": "ab", "key_version": "v1"})

    def credential(self, days_left):
        return {"workspace_id": "wsp", "encryption_provider": "instagram", "scopes": SCOPES,
                "encrypted_refresh_token_hex": "aa", "encryption_key_version": "v1",
                "token_expires_at": (self.now + timedelta(days=days_left)).isoformat()}

    def resolve(self):
        return resolve_instagram_access_token(self.admin, "conn", "wsp", self.config,
                                              decrypt_token=self.decrypt, encrypt_token=self.encrypt, now=self.now)

    def test_fresh_token_is_used_without_refresh(self):
        self.admin.get_credential.return_value = self.credential(59)
        self.assertEqual(self.resolve()["access_token"], "stored-token")
        self.config.refresh_long_lived_token.assert_not_called()

    def test_aging_token_is_refreshed_and_persisted(self):
        self.admin.get_credential.return_value = self.credential(20)
        self.config.refresh_long_lived_token.return_value = {"access_token": "new", "expires_in": 5184000}
        self.admin.upsert_credential.return_value = [{}]
        self.assertEqual(self.resolve()["access_token"], "new")
        self.assertEqual(self.admin.upsert_credential.call_args.kwargs["provider"], "instagram")

    def test_refresh_failure_keeps_valid_token(self):
        self.admin.get_credential.return_value = self.credential(20)
        self.config.refresh_long_lived_token.side_effect = InstagramOAuthError("down")
        self.assertEqual(self.resolve()["access_token"], "stored-token")

    def test_expired_token_marks_reauth(self):
        self.admin.get_credential.return_value = self.credential(-1)
        with self.assertRaises(InstagramHostedCredentialError):
            self.resolve()
        self.admin.update_connection.assert_called_once_with("conn", "wsp", {"status": "reauth_required"})


class InstagramDeliveryTests(unittest.TestCase):
    def start(self, admin, post):
        return start_instagram_reels_delivery(
            admin, variant_id="v", idempotency_key="k" * 16, consent_user_id="u",
            consent_version="instagram-reels-v1", content_sha256="a" * 64, access_token="tok",
            granted_scopes=SCOPES, ig_user_id="1789", video_url=SIGNED, verified_url_prefix=PREFIX,
            caption="cap", http_post=post,
        )

    def test_start_records_container_and_never_publishes(self):
        admin = Mock()
        admin.reserve_instagram_reels_publish.return_value = {"delivery_id": DELIVERY, "state": "reserved", "replayed": False}
        admin.record_instagram_reels_container.return_value = True
        post = Mock(return_value=resp(200, {"id": "17890"}))
        result = self.start(admin, post)
        self.assertEqual(result["status"], "container_created")
        self.assertFalse(result["publicly_published"])
        self.assertEqual(post.call_count, 1)
        self.assertTrue(post.call_args.args[0].endswith("/1789/media"))

    def test_replay_never_calls_provider(self):
        admin = Mock()
        admin.reserve_instagram_reels_publish.return_value = {"delivery_id": DELIVERY, "state": "published", "replayed": True}
        post = Mock()
        result = self.start(admin, post)
        self.assertTrue(result["replayed"])
        post.assert_not_called()

    def test_container_failure_is_marked_failed(self):
        admin = Mock()
        admin.reserve_instagram_reels_publish.return_value = {"delivery_id": DELIVERY, "state": "reserved", "replayed": False}
        with self.assertRaises(InstagramReelsDeliveryError):
            self.start(admin, Mock(return_value=resp(400, {"error": {"code": 100}})))
        admin.mark_instagram_reels_failed.assert_called_once()

    def advance(self, admin, status_payload, post=None):
        return advance_instagram_reels_delivery(
            admin, delivery={"delivery_id": DELIVERY, "state": "container_created", "container_id": "17890"},
            access_token="tok", granted_scopes=SCOPES, ig_user_id="1789",
            http_get=Mock(side_effect=[resp(200, status_payload), resp(200, {"permalink": "https://www.instagram.com/reel/x/"})]),
            http_post=post or Mock(),
        )

    def test_in_progress_does_not_publish(self):
        admin, post = Mock(), Mock()
        self.assertEqual(self.advance(admin, {"status_code": "IN_PROGRESS"}, post)["status"], "container_created")
        post.assert_not_called()
        admin.begin_instagram_reels_media_publish.assert_not_called()

    def test_finished_publishes_once_after_atomic_claim(self):
        admin = Mock()
        admin.begin_instagram_reels_media_publish.return_value = True
        admin.record_instagram_reels_published.return_value = True
        post = Mock(return_value=resp(200, {"id": "999"}))
        result = self.advance(admin, {"status_code": "FINISHED"}, post)
        self.assertEqual(result["status"], "published")
        self.assertEqual(result["permalink"], "https://www.instagram.com/reel/x/")
        post.assert_called_once()
        admin.record_instagram_reels_published.assert_called_once_with(DELIVERY, "999", "https://www.instagram.com/reel/x/")

    def test_lost_claim_never_publishes(self):
        admin = Mock()
        admin.begin_instagram_reels_media_publish.return_value = False
        post = Mock()
        self.assertTrue(self.advance(admin, {"status_code": "FINISHED"}, post)["reconciliation_required"])
        post.assert_not_called()

    def test_publish_error_is_quarantined_not_failed(self):
        admin = Mock()
        admin.begin_instagram_reels_media_publish.return_value = True
        with self.assertRaises(InstagramReelsDeliveryError):
            self.advance(admin, {"status_code": "FINISHED"}, Mock(return_value=resp(500, {"error": {"code": 2}})))
        admin.mark_instagram_reels_outcome_unknown.assert_called_once()
        admin.mark_instagram_reels_failed.assert_not_called()

    def test_container_error_fails_without_publishing(self):
        admin, post = Mock(), Mock()
        self.assertEqual(self.advance(admin, {"status_code": "ERROR"}, post)["status"], "failed")
        admin.mark_instagram_reels_failed.assert_called_once_with(DELIVERY, "container_error")
        post.assert_not_called()


class InstagramCatalogAndMigrationTests(unittest.TestCase):
    def test_instagram_is_connectable_only_when_configured(self):
        items = {i["id"]: i for i in get_social_platform_catalog({})}
        self.assertEqual(items["instagram"]["status"], "setup_required")
        self.assertFalse(items["instagram"]["connectable"])
        items = {i["id"]: i for i in get_social_platform_catalog(ENV)}
        self.assertTrue(items["instagram"]["connectable"])
        self.assertTrue(items["instagram"]["publish_adapter_ready"])

    def test_migration_is_service_role_only_and_single_publish(self):
        sql = (ROOT / "supabase/migrations/20261220120000_nexus_instagram_reels_publish.sql").read_text().lower()
        self.assertIn("create table private.instagram_reels_deliveries", sql)
        self.assertIn("from public, anon, authenticated", sql)
        self.assertEqual(sql.count("coalesce(auth.jwt() ->> 'role', '') <> 'service_role'"), sql.count("create or replace function"))
        self.assertIn("variant.status = 'approved'", sql)
        self.assertIn("job.approval_status = 'approved'", sql)
        self.assertIn("member.role in ('owner','admin')", sql)
        self.assertIn("instagram_reels_deliveries_one_live_variant_idx", sql)
        self.assertIn("where delivery_id = p_delivery_id\n     and state = 'container_created'", sql)


if __name__ == "__main__":
    unittest.main()
