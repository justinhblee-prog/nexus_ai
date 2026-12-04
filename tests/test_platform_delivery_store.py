import sqlite3
import unittest

from platform_delivery_state import advance_delivery_session, new_delivery_session
from platform_delivery_store import (
    DeliverySessionConflict,
    create_delivery_session,
    count_delivery_sessions_by_state,
    get_delivery_session,
    initialize_delivery_session_schema,
    list_delivery_sessions,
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

    def test_list_sessions_filters_by_state_and_rejects_invalid_state(self):
        create_delivery_session(self.db, self.session)
        failed = advance_delivery_session(
            new_delivery_session(
                job_id="job-43",
                platform="TikTok",
                destination_id="creator-2",
                media_sha256="d" * 64,
            ),
            "failed",
            evidence="local integrity check failed",
            error_code="media_changed",
        )
        create_delivery_session(self.db, failed)
        self.assertEqual(len(list_delivery_sessions(self.db)["items"]), 2)
        self.assertEqual(
            [item["state"] for item in list_delivery_sessions(self.db, state="planned")["items"]],
            ["planned"],
        )
        self.assertEqual(
            [item["state"] for item in list_delivery_sessions(self.db, state="failed")["items"]],
            ["failed"],
        )
        with self.assertRaisesRegex(ValueError, "delivery_session_state_invalid"):
            list_delivery_sessions(self.db, state="unknown-state")
        with self.assertRaisesRegex(ValueError, "delivery_session_limit_invalid"):
            list_delivery_sessions(self.db, limit=0)
        with self.assertRaisesRegex(ValueError, "delivery_session_limit_invalid"):
            list_delivery_sessions(self.db, limit=101)
        self.assertEqual(len(list_delivery_sessions(self.db, limit=1)["items"]), 1)

    def test_list_sessions_prioritizes_newest_created_rows(self):
        create_delivery_session(self.db, self.session)
        newer = new_delivery_session(
            job_id="job-44",
            platform="Instagram Reels",
            destination_id="account-4",
            media_sha256="e" * 64,
        )
        create_delivery_session(self.db, newer)
        self.db.execute(
            "UPDATE platform_delivery_sessions SET created_at=? WHERE idempotency_key=?",
            ("2026-12-01T12:00:00+00:00", self.session["idempotency_key"]),
        )
        self.db.execute(
            "UPDATE platform_delivery_sessions SET created_at=? WHERE idempotency_key=?",
            ("2026-12-02T12:00:00+00:00", newer["idempotency_key"]),
        )
        self.db.commit()
        listed = list_delivery_sessions(self.db, limit=2)
        self.assertEqual(listed["items"][0]["idempotency_key"], newer["idempotency_key"])
        self.assertEqual(listed["items"][1]["idempotency_key"], self.session["idempotency_key"])

    def test_keyset_pagination_has_no_duplicates_and_returns_next_cursor(self):
        sessions = []
        for index in range(5):
            session = new_delivery_session(
                job_id=f"page-{index}",
                platform="YouTube",
                destination_id="channel",
                media_sha256=str(index) * 64,
            )
            create_delivery_session(self.db, session)
            sessions.append(session)
            self.db.execute(
                "UPDATE platform_delivery_sessions SET created_at=? WHERE idempotency_key=?",
                (f"2026-12-0{index + 1}T12:00:00+00:00", session["idempotency_key"]),
            )
        self.db.commit()
        first = list_delivery_sessions(self.db, limit=2)
        second = list_delivery_sessions(self.db, limit=2, cursor=first["next_cursor"])
        third = list_delivery_sessions(self.db, limit=2, cursor=second["next_cursor"])
        self.assertEqual([x["job_id"] for x in first["items"]], ["page-4", "page-3"])
        self.assertEqual([x["job_id"] for x in second["items"]], ["page-2", "page-1"])
        self.assertEqual([x["job_id"] for x in third["items"]], ["page-0"])
        self.assertIsNone(third["next_cursor"])
        all_ids = [x["idempotency_key"] for page in (first, second, third) for x in page["items"]]
        self.assertEqual(len(all_ids), len(set(all_ids)))
        self.assertEqual(len(all_ids), 5)

    def test_cursor_rejects_tampering_and_filter_mismatch(self):
        for index in range(2):
            session = new_delivery_session(
                job_id=f"filtered-{index}",
                platform="YouTube",
                destination_id="channel",
                media_sha256=str(index + 1) * 64,
            )
            create_delivery_session(self.db, session)
        first = list_delivery_sessions(self.db, state="planned", limit=1)
        with self.assertRaisesRegex(ValueError, "delivery_session_cursor_invalid"):
            list_delivery_sessions(self.db, state="failed", limit=1, cursor=first["next_cursor"])
        with self.assertRaisesRegex(ValueError, "delivery_session_cursor_invalid"):
            list_delivery_sessions(self.db, limit=1, cursor=first["next_cursor"] + "tampered")

    def test_state_filtered_list_prioritizes_newest_created_rows(self):
        older = self.session
        newer = new_delivery_session(
            job_id="job-45",
            platform="TikTok",
            destination_id="creator-5",
            media_sha256="f" * 64,
        )
        create_delivery_session(self.db, older)
        create_delivery_session(self.db, newer)
        self.db.execute(
            "UPDATE platform_delivery_sessions SET created_at=? WHERE idempotency_key=?",
            ("2026-12-01T12:00:00+00:00", older["idempotency_key"]),
        )
        self.db.execute(
            "UPDATE platform_delivery_sessions SET created_at=? WHERE idempotency_key=?",
            ("2026-12-02T12:00:00+00:00", newer["idempotency_key"]),
        )
        self.db.commit()
        listed = list_delivery_sessions(self.db, state="planned", limit=2)
        self.assertEqual(
            [item["idempotency_key"] for item in listed["items"]],
            [newer["idempotency_key"], older["idempotency_key"]],
        )

    def test_state_aggregate_returns_all_states_including_zero_counts(self):
        create_delivery_session(self.db, self.session)
        failed = advance_delivery_session(
            new_delivery_session(
                job_id="job-43",
                platform="TikTok",
                destination_id="creator-2",
                media_sha256="d" * 64,
            ),
            "failed",
            evidence="local integrity check failed",
            error_code="media_changed",
        )
        create_delivery_session(self.db, failed)
        counts = count_delivery_sessions_by_state(self.db)
        self.assertEqual(counts["planned"], 1)
        self.assertEqual(counts["failed"], 1)
        self.assertEqual(counts["published"], 0)
        self.assertEqual(sum(counts.values()), 2)

    def test_duplicate_create_is_idempotent(self):
        first = create_delivery_session(self.db, self.session)
        second = create_delivery_session(self.db, self.session)
        self.assertEqual(first, second)
        count = self.db.execute("SELECT COUNT(*) FROM platform_delivery_sessions").fetchone()[0]
        self.assertEqual(count, 1)

    def test_duplicate_key_with_different_identity_is_rejected(self):
        create_delivery_session(self.db, self.session)
        altered = dict(self.session, destination_id="other-channel")
        with self.assertRaisesRegex(DeliverySessionConflict, "identity_mismatch"):
            create_delivery_session(self.db, altered)

    def test_compare_and_swap_prevents_stale_worker_overwrite(self):
        create_delivery_session(self.db, self.session)
        advanced = advance_delivery_session(self.session, "failed", evidence="preflight blocked", error_code="blocked")
        stored = update_delivery_session(self.db, advanced, expected_state="planned")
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
            restored = get_delivery_session(restarted_connection, self.session["idempotency_key"])
            self.assertEqual(restored["state"], "planned")
            self.assertEqual(restored["media_sha256"], "c" * 64)
            restarted_connection.close()


if __name__ == "__main__":
    unittest.main()
