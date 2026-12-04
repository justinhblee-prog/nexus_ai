import unittest

from platform_delivery_state import (
    advance_delivery_session,
    build_idempotency_key,
    new_delivery_session,
)


class PlatformDeliveryStateTests(unittest.TestCase):
    def setUp(self):
        self.identity = {
            "job_id": "job-123",
            "platform": "Instagram Reels",
            "destination_id": "ig-user-1",
            "media_sha256": "a" * 64,
        }

    def test_idempotency_key_is_stable_and_scoped_to_media_and_destination(self):
        first = build_idempotency_key(**self.identity)
        self.assertEqual(first, build_idempotency_key(**self.identity))
        changed_media = dict(self.identity, media_sha256="b" * 64)
        changed_destination = dict(self.identity, destination_id="ig-user-2")
        self.assertNotEqual(first, build_idempotency_key(**changed_media))
        self.assertNotEqual(first, build_idempotency_key(**changed_destination))

    def test_rejects_invalid_media_digest_and_missing_identity(self):
        with self.assertRaisesRegex(ValueError, "media_sha256_must_be_64_hex_characters"):
            build_idempotency_key(**dict(self.identity, media_sha256="bad"))
        with self.assertRaisesRegex(ValueError, "delivery_identity_fields_required"):
            build_idempotency_key(**dict(self.identity, job_id=" "))

    def test_session_starts_planned_and_never_authorizes_network_delivery(self):
        session = new_delivery_session(**self.identity)
        self.assertEqual(session["state"], "planned")
        self.assertTrue(session["retry_permitted"])
        self.assertFalse(session["network_request_performed"])
        self.assertFalse(session["upload_authorized"])
        self.assertFalse(session["publish_authorized"])

    def test_happy_path_requires_ordered_evidence_and_preserves_provider_ids(self):
        session = new_delivery_session(**self.identity)
        steps = [
            ("permission_verified", "provider permission check passed"),
            ("destination_verified", "provider destination lookup passed"),
            ("upload_initialized", "provider upload session created"),
            ("transferring", "provider accepted transfer chunk 1"),
            ("uploaded", "provider confirmed complete media transfer"),
            ("finalized", "provider confirmed media processing complete"),
            ("published", "provider confirmed owner-approved publication"),
        ]
        for state, evidence in steps:
            session = advance_delivery_session(
                session,
                state,
                evidence=evidence,
                provider_session_id="session-1",
                provider_asset_id="asset-1",
            )
            self.assertFalse(session["network_request_performed"])
            self.assertFalse(session["upload_authorized"])
            self.assertFalse(session["publish_authorized"])
        self.assertEqual(session["state"], "published")
        self.assertFalse(session["retry_permitted"])
        self.assertEqual(session["provider_session_id"], "session-1")
        self.assertEqual(session["provider_asset_id"], "asset-1")
        self.assertEqual(len(session["history"]), 8)

    def test_ambiguous_provider_outcome_blocks_automatic_retry(self):
        session = new_delivery_session(**self.identity)
        session = advance_delivery_session(
            session,
            "permission_verified",
            evidence="provider permission response",
        )
        session = advance_delivery_session(
            session,
            "destination_verified",
            evidence="provider destination response",
        )
        session = advance_delivery_session(
            session,
            "upload_initialized",
            evidence="provider returned upload session",
            provider_session_id="session-ambiguous",
        )
        session = advance_delivery_session(
            session,
            "unknown",
            evidence="connection lost after transfer request",
            error_code="provider_outcome_ambiguous",
        )
        self.assertEqual(session["state"], "unknown")
        self.assertFalse(session["retry_permitted"])
        self.assertTrue(session["provider_confirmation_required"])
        with self.assertRaisesRegex(ValueError, "invalid_delivery_transition"):
            advance_delivery_session(session, "transferring", evidence="retry")

    def test_invalid_order_and_missing_evidence_are_rejected(self):
        session = new_delivery_session(**self.identity)
        with self.assertRaisesRegex(ValueError, "invalid_delivery_transition"):
            advance_delivery_session(session, "uploaded", evidence="uploaded")
        with self.assertRaisesRegex(ValueError, "transition_evidence_required"):
            advance_delivery_session(session, "permission_verified", evidence=" ")

    def test_failed_session_is_terminal_and_not_retryable(self):
        session = new_delivery_session(**self.identity)
        session = advance_delivery_session(
            session,
            "failed",
            evidence="preflight validation failed",
            error_code="missing_scope",
        )
        self.assertFalse(session["retry_permitted"])
        self.assertEqual(session["last_error_code"], "missing_scope")
        with self.assertRaisesRegex(ValueError, "invalid_delivery_transition"):
            advance_delivery_session(session, "planned", evidence="restart")


if __name__ == "__main__":
    unittest.main()
