import unittest
from unittest.mock import Mock

from tiktok_inbox_upload import TikTokPublishError

from tiktok_inbox_delivery import (
    TikTokInboxDeliveryError,
    deliver_approved_variant_to_tiktok_inbox,
    reconcile_tiktok_inbox_delivery,
)


class TikTokInboxDeliveryOrchestrationTests(unittest.TestCase):
    def setUp(self):
        self.admin = Mock()
        self.admin.reserve_tiktok_inbox_init.return_value = {
            "delivery_id": "8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22",
            "state": "initializing",
            "publish_id": None,
            "replayed": False,
        }
        self.admin.record_tiktok_inbox_init_result.return_value = True
        self.admin.reserve_tiktok_inbox_status_poll.return_value = True
        self.admin.record_tiktok_inbox_status.return_value = True

    def test_first_delivery_persists_publish_id_and_remains_inbox_only(self):
        post = Mock()
        post.return_value.status_code = 200
        post.return_value.json.return_value = {
            "data": {"publish_id": "v_inbox_file~v2.abc"},
            "error": {"code": "ok"},
        }
        result = deliver_approved_variant_to_tiktok_inbox(
            self.admin,
            variant_id="8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22",
            idempotency_key="nexus-delivery-key-0001",
            access_token="access-token",
            granted_scopes=["video.upload"],
            video_url="https://media.example.test/nexus/clip.mp4",
            verified_url_prefix="https://media.example.test/nexus/",
            consent_user_id="11111111-1111-4111-8111-111111111111",
            consent_version="tiktok-inbox-v1",
            content_sha256="a" * 64,
            http_post=post,
        )
        self.assertEqual(result["status"], "upload_initiated")
        self.assertEqual(result["publish_id"], "v_inbox_file~v2.abc")
        self.assertTrue(result["requires_creator_action"])
        self.assertFalse(result["publicly_published"])
        self.admin.reserve_tiktok_inbox_init.assert_called_once_with(
            "8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22",
            "nexus-delivery-key-0001",
            "11111111-1111-4111-8111-111111111111",
            "tiktok-inbox-v1",
            "a" * 64,
        )
        self.admin.record_tiktok_inbox_init_result.assert_called_once_with(
            "8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22", "v_inbox_file~v2.abc"
        )
        self.admin.mark_tiktok_inbox_init_unknown.assert_not_called()

    def test_replayed_initializing_reservation_never_repeats_provider_init(self):
        self.admin.reserve_tiktok_inbox_init.return_value = {
            "delivery_id": "8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22",
            "state": "initializing",
            "publish_id": None,
            "replayed": True,
        }
        post = Mock()
        result = deliver_approved_variant_to_tiktok_inbox(
            self.admin,
            variant_id="8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22",
            idempotency_key="nexus-delivery-key-0001",
            access_token="access-token",
            granted_scopes=["video.upload"],
            video_url="https://media.example.test/nexus/clip.mp4",
            verified_url_prefix="https://media.example.test/nexus/",
            consent_user_id="11111111-1111-4111-8111-111111111111",
            consent_version="tiktok-inbox-v1",
            content_sha256="a" * 64,
            http_post=post,
        )
        post.assert_not_called()
        self.assertTrue(result["reconciliation_required"])
        self.assertEqual(result["status"], "initializing")

    def test_replayed_delivery_returns_persisted_publish_id_without_reinit(self):
        self.admin.reserve_tiktok_inbox_init.return_value = {
            "delivery_id": "8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22",
            "state": "pending",
            "publish_id": "v_inbox_file~v2.persisted",
            "replayed": True,
        }
        post = Mock()
        result = deliver_approved_variant_to_tiktok_inbox(
            self.admin,
            variant_id="8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22",
            idempotency_key="nexus-delivery-key-0001",
            access_token="access-token",
            granted_scopes=["video.upload"],
            video_url="https://media.example.test/nexus/clip.mp4",
            verified_url_prefix="https://media.example.test/nexus/",
            consent_user_id="11111111-1111-4111-8111-111111111111",
            consent_version="tiktok-inbox-v1",
            content_sha256="a" * 64,
            http_post=post,
        )
        post.assert_not_called()
        self.assertEqual(result["publish_id"], "v_inbox_file~v2.persisted")
        self.assertFalse(result["reconciliation_required"])

    def test_provider_init_exception_is_quarantined_and_not_retried(self):
        post = Mock(side_effect=TimeoutError("network timeout"))
        with self.assertRaisesRegex(TikTokInboxDeliveryError, "uncertain"):
            deliver_approved_variant_to_tiktok_inbox(
                self.admin,
                variant_id="8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22",
                idempotency_key="nexus-delivery-key-0001",
                access_token="access-token",
                granted_scopes=["video.upload"],
                video_url="https://media.example.test/nexus/clip.mp4",
                verified_url_prefix="https://media.example.test/nexus/",
                consent_user_id="11111111-1111-4111-8111-111111111111",
                consent_version="tiktok-inbox-v1",
                content_sha256="a" * 64,
                http_post=post,
            )
        self.admin.mark_tiktok_inbox_init_unknown.assert_called_once()
        self.admin.record_tiktok_inbox_init_result.assert_not_called()

    def test_publish_id_persistence_failure_is_quarantined(self):
        self.admin.record_tiktok_inbox_init_result.return_value = False
        post = Mock()
        post.return_value.status_code = 200
        post.return_value.json.return_value = {
            "data": {"publish_id": "v_inbox_file~v2.abc"},
            "error": {"code": "ok"},
        }
        with self.assertRaisesRegex(TikTokInboxDeliveryError, "persistence"):
            deliver_approved_variant_to_tiktok_inbox(
                self.admin,
                variant_id="8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22",
                idempotency_key="nexus-delivery-key-0001",
                access_token="access-token",
                granted_scopes=["video.upload"],
                video_url="https://media.example.test/nexus/clip.mp4",
                verified_url_prefix="https://media.example.test/nexus/",
                consent_user_id="11111111-1111-4111-8111-111111111111",
                consent_version="tiktok-inbox-v1",
                content_sha256="a" * 64,
                http_post=post,
            )
        self.admin.mark_tiktok_inbox_init_unknown.assert_called_once()

    def test_blank_delivery_id_is_rejected_before_budget_reservation(self):
        with self.assertRaisesRegex(TikTokInboxDeliveryError, "delivery identity"):
            reconcile_tiktok_inbox_delivery(
                self.admin,
                delivery_id=" ",
                publish_id="v_inbox_file~v2.abc",
                access_token="access-token",
                granted_scopes=["video.upload"],
            )
        self.admin.reserve_tiktok_inbox_status_poll.assert_not_called()

    def test_invalid_publish_id_is_rejected_before_budget_reservation(self):
        with self.assertRaisesRegex(TikTokInboxDeliveryError, "publish_id"):
            reconcile_tiktok_inbox_delivery(
                self.admin,
                delivery_id="8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22",
                publish_id="x" * 65,
                access_token="access-token",
                granted_scopes=["video.upload"],
            )
        self.admin.reserve_tiktok_inbox_status_poll.assert_not_called()

    def test_blank_access_token_is_rejected_before_budget_reservation(self):
        with self.assertRaisesRegex(TikTokInboxDeliveryError, "access token"):
            reconcile_tiktok_inbox_delivery(
                self.admin,
                delivery_id="8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22",
                publish_id="v_inbox_file~v2.abc",
                access_token=" ",
                granted_scopes=["video.upload"],
            )
        self.admin.reserve_tiktok_inbox_status_poll.assert_not_called()

    def test_missing_video_upload_scope_is_rejected_before_budget_reservation(self):
        with self.assertRaisesRegex(TikTokInboxDeliveryError, "video.upload scope"):
            reconcile_tiktok_inbox_delivery(
                self.admin,
                delivery_id="8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22",
                publish_id="v_inbox_file~v2.abc",
                access_token="access-token",
                granted_scopes=["user.info.basic"],
            )
        self.admin.reserve_tiktok_inbox_status_poll.assert_not_called()

    def test_status_reconciliation_persists_provider_status(self):
        post = Mock()
        post.return_value.status_code = 200
        post.return_value.json.return_value = {
            "data": {"status": "SEND_TO_USER_INBOX"},
            "error": {"code": "ok"},
        }
        result = reconcile_tiktok_inbox_delivery(
            self.admin,
            delivery_id="8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22",
            publish_id="v_inbox_file~v2.abc",
            access_token="access-token",
            granted_scopes=["video.upload"],
            http_post=post,
        )
        self.assertEqual(result["status"], "SEND_TO_USER_INBOX")
        self.assertTrue(result["creator_action_required"])
        self.assertTrue(result["status_persisted"])
        self.admin.record_tiktok_inbox_status.assert_called_once_with(
            "8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22", "SEND_TO_USER_INBOX", None
        )

    def test_status_poll_budget_exhaustion_defers_without_network(self):
        self.admin.reserve_tiktok_inbox_status_poll.return_value = False
        post = Mock()
        result = reconcile_tiktok_inbox_delivery(
            self.admin,
            delivery_id="8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22",
            publish_id="v_inbox_file~v2.abc",
            access_token="access-token",
            granted_scopes=["video.upload"],
            http_post=post,
        )
        post.assert_not_called()
        self.admin.record_tiktok_inbox_status.assert_not_called()
        self.assertEqual(result["status"], "poll_deferred")

    def test_provider_status_fetch_failure_returns_safe_retryable_error(self):
        post = Mock(side_effect=TikTokPublishError("TikTok status fetch is temporarily unavailable"))
        with self.assertRaisesRegex(TikTokInboxDeliveryError, "status reconciliation"):
            reconcile_tiktok_inbox_delivery(
                self.admin,
                delivery_id="8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22",
                publish_id="v_inbox_file~v2.abc",
                access_token="access-token",
                granted_scopes=["video.upload"],
                http_post=post,
            )
        self.admin.reserve_tiktok_inbox_status_poll.assert_called_once_with("8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22")
        self.admin.record_tiktok_inbox_status.assert_not_called()
        self.admin.mark_tiktok_inbox_init_unknown.assert_not_called()

    def test_provider_status_persistence_failure_is_reported_without_reinit(self):
        self.admin.record_tiktok_inbox_status.return_value = False
        post = Mock()
        post.return_value.status_code = 200
        post.return_value.json.return_value = {
            "data": {"status": "SEND_TO_USER_INBOX"},
            "error": {"code": "ok"},
        }
        with self.assertRaisesRegex(TikTokInboxDeliveryError, "persistence"):
            reconcile_tiktok_inbox_delivery(
                self.admin,
                delivery_id="8d0b2d40-07a1-4b7d-a1c5-36c88a7a4c22",
                publish_id="v_inbox_file~v2.abc",
                access_token="access-token",
                granted_scopes=["video.upload"],
                http_post=post,
            )
        self.admin.mark_tiktok_inbox_init_unknown.assert_not_called()


if __name__ == "__main__":
    unittest.main()
