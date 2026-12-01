import sqlite3
import unittest

from platform_delivery_state import advance_delivery_session, new_delivery_session
from platform_delivery_store import (
    DeliverySessionConflict,
    create_delivery_session,
    get_delivery_session,
    initialize_delivery_session_schema,
    update_delivery_session,
)


class PlatformDeliveryStoreTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        initialize_delivery_session_schema(self.db)
        self.session = new_delivery_session(
            job_id="job-42",
            platform="YouTube",
            destination_id="channel-7",
            media_sha256="c" * 64,
        )

    def tearDown(self):
        self.db.close()

    def test_create_and_read_session_survives_new_connection(self):
        created = create_delivery_session(self.db, self.session)
        self.assertEqual(created["state"], "planned")
        # A second connection to a temporary on-disk DB is covered by file-backed
        # restart test below; this assertion verifies the persisted row is readable.
        loaded = get_delivery_session(self.db, self.session["idempotency_key"])
        self.assertEqual(loaded, created)

    def test_duplicate_create_is_idempotent(self):
        first = create_delivery_session(self.db, self.session)
        second = create_delivery_session(self.db, self.session)
        self.assertEqual(first, second)
        count = self.db.execute(
            "SELECT COUNT(*) FROM platform_delivery_sessions"
        ).fetchone()[0]
        self.assertEqual(count, 1)

    def test_duplicate_key_with_different_identity_is_rejected(self):
        create_delivery_session(self.db, self.session)
        altered = dict(self.session, destination_id="other-channel")
        with self.assertRaisesRegex(DeliverySessionConflict, "identity_mismatch"):
            create_delivery_session(self.db, altered)

    def test_compare_and_swap_prevents_stale_worker_overwrite(self):
        create_delivery_session(self.db, self.session)
        advanced = advance_delivery_session(
            self.session, "failed", evidence="preflight blocked", error_code="blocked"
        )
        stored = update_delivery_session(
            self.db, advanced, expected_state="planned"
        )
        self.assertEqual(stored["state"], "failed")
        stale = dict(advanced, state="unknown")
        with self.assertRaisesRegex(DeliverySessionConflict, "state_conflict"):
            update_delivery_session(self.db, stale, expected_state="planned")
        self.assertEqual(
            get_delivery_session(self.db, self.session["idempotency_key"])["state"],
            "failed",
        )

    def test_missing_session_and_invalid_expected_state_are_rejected(self):
        changed = dict(self.session, state="failed")
        with self.assertRaisesRegex(DeliverySessionConflict, "state_conflict"):
            update_delivery_session(self.db, changed, expected_state="planned")
        with self.assertRaisesRegex(ValueError, "expected_delivery_state_invalid"):
            update_delivery_session(self.db, changed, expected_state="bogus")

    def test_file_backed_session_can_be_reopened_after_process_restart(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "delivery.sqlite3")
            first_connection = sqlite3.connect(path)
            first_connection.row_factory = sqlite3.Row
            initialize_delivery_session_schema(first_connection)
            create_delivery_session(first_connection, self.session)
            first_connection.close()

            restarted_connection = sqlite3.connect(path)
            restarted_connection.row_factory = sqlite3.Row
            restored = get_delivery_session(
                restarted_connection, self.session["idempotency_key"]
            )
            self.assertEqual(restored["state"], "planned")
            self.assertEqual(restored["media_sha256"], "c" * 64)
            restarted_connection.close()


if __name__ == "__main__":
    unittest.main()
