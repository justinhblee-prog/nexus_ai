import importlib
import os
import sqlite3
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

api_server = None


class PlatformDeliveryApiSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global api_server
        stubs = {
            "video_maker": types.ModuleType("video_maker"),
            "yt_uploader": types.ModuleType("yt_uploader"),
            "trend_radar": types.ModuleType("trend_radar"),
        }
        cls.module_patch = patch.dict(sys.modules, stubs)
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        api_server = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        sys.modules.pop("api_server", None)

    def test_delivery_plan_api_persists_idempotent_local_plan_without_provider_authority(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_cwd = os.getcwd()
            os.chdir(directory)
            try:
                os.makedirs("output", exist_ok=True)
                media_path = os.path.join("output", "sample.mp4")
                with open(media_path, "wb") as media:
                    media.write(b"synthetic-mp4-fixture")
                database_path = os.path.join(directory, "studio_data.db")

                def connect_database():
                    connection = sqlite3.connect(database_path, timeout=30)
                    connection.row_factory = sqlite3.Row
                    connection.execute("PRAGMA foreign_keys=ON")
                    return connection

                with (
                    patch.object(api_server, "get_db", side_effect=connect_database),
                    patch.object(api_server, "record_event"),
                ):
                    api_server.init_app_db()
                    db = connect_database()
                    try:
                        db.execute(
                            "INSERT INTO pipeline_jobs (channel_name,title,script,video_path,stage,created_at) "
                            "VALUES (?,?,?,?,?,?)",
                            ("Test Channel", "Test", "Script", media_path, "최종컨펌 대기", "2026-12-01"),
                        )
                        db.commit()
                    finally:
                        db.close()

                    request = api_server.DeliverySessionCreateReq(
                        job_id=1, platform="YouTube Shorts", destination_id="test-channel"
                    )
                    first = api_server.create_platform_delivery_session(request)
                    second = api_server.create_platform_delivery_session(request)
                    session = first["session"]
                    self.assertEqual(session["state"], "planned")
                    self.assertEqual(session["idempotency_key"], second["session"]["idempotency_key"])
                    self.assertFalse(first["network_request_performed"])
                    self.assertFalse(first["upload_authorized"])
                    self.assertFalse(first["publish_authorized"])

                    loaded = api_server.read_platform_delivery_session(session["idempotency_key"])
                    self.assertEqual(loaded["session"]["media_sha256"], session["media_sha256"])
                    self.assertEqual(loaded["session"]["state"], "planned")
                    self.assertFalse(loaded["network_request_performed"])
                    self.assertFalse(loaded["upload_authorized"])
                    self.assertFalse(loaded["publish_authorized"])
            finally:
                os.chdir(previous_cwd)

    def test_delivery_plan_api_rejects_jobs_outside_final_review_stage(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_cwd = os.getcwd()
            os.chdir(directory)
            try:
                os.makedirs("output", exist_ok=True)
                media_path = os.path.join("output", "sample.mp4")
                with open(media_path, "wb") as media:
                    media.write(b"fixture")
                database_path = os.path.join(directory, "studio_data.db")

                def connect_database():
                    connection = sqlite3.connect(database_path, timeout=30)
                    connection.row_factory = sqlite3.Row
                    return connection

                with patch.object(api_server, "get_db", side_effect=connect_database):
                    api_server.init_app_db()
                    db = connect_database()
                    try:
                        db.execute(
                            "INSERT INTO pipeline_jobs (channel_name,title,script,video_path,stage,created_at) "
                            "VALUES (?,?,?,?,?,?)",
                            ("Test Channel", "Test", "Script", media_path, "업로드 완료", "2026-12-01"),
                        )
                        db.commit()
                    finally:
                        db.close()
                    request = api_server.DeliverySessionCreateReq(
                        job_id=1, platform="YouTube Shorts", destination_id="test-channel"
                    )
                    with self.assertRaises(api_server.HTTPException) as raised:
                        api_server.create_platform_delivery_session(request)
                    self.assertEqual(raised.exception.status_code, 409)
            finally:
                os.chdir(previous_cwd)

    def test_startup_reconciliation_preserves_valid_plan_and_invalidates_changed_media(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_cwd = os.getcwd()
            os.chdir(directory)
            try:
                os.makedirs("output", exist_ok=True)
                media_paths = [
                    os.path.join("output", "valid.mp4"),
                    os.path.join("output", "changed.mp4"),
                ]
                for path in media_paths:
                    with open(path, "wb") as media:
                        media.write(b"original-video-bytes")
                database_path = os.path.join(directory, "studio_data.db")

                def connect_database():
                    connection = sqlite3.connect(database_path, timeout=30)
                    connection.row_factory = sqlite3.Row
                    connection.execute("PRAGMA foreign_keys=ON")
                    return connection

                with (
                    patch.object(api_server, "get_db", side_effect=connect_database),
                    patch.object(api_server, "record_event"),
                ):
                    api_server.init_app_db()
                    db = connect_database()
                    try:
                        for index, path in enumerate(media_paths, start=1):
                            db.execute(
                                "INSERT INTO pipeline_jobs (channel_name,title,script,video_path,stage,created_at) "
                                "VALUES (?,?,?,?,?,?)",
                                ("Test Channel", f"Test {index}", "Script", path, "최종컨펌 대기", "2026-12-01"),
                            )
                        db.commit()
                    finally:
                        db.close()

                    valid = api_server.create_platform_delivery_session(
                        api_server.DeliverySessionCreateReq(
                            job_id=1, platform="YouTube Shorts", destination_id="test-channel"
                        )
                    )["session"]
                    changed = api_server.create_platform_delivery_session(
                        api_server.DeliverySessionCreateReq(job_id=2, platform="TikTok", destination_id="test-creator")
                    )["session"]
                    with open(media_paths[1], "wb") as media:
                        media.write(b"replaced-video-bytes")

                    result = api_server.reconcile_pending_delivery_sessions()
                    self.assertEqual(result, {"checked": 2, "invalidated": 1})
                    valid_after = api_server.read_platform_delivery_session(valid["idempotency_key"])["session"]
                    changed_after = api_server.read_platform_delivery_session(changed["idempotency_key"])["session"]
                    self.assertEqual(valid_after["state"], "planned")
                    self.assertEqual(changed_after["state"], "failed")
                    self.assertEqual(changed_after["last_error_code"], "media_missing_or_changed")
                    self.assertFalse(changed_after["retry_permitted"])
            finally:
                os.chdir(previous_cwd)

    def test_startup_reconciliation_processes_more_than_one_page(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_cwd = os.getcwd()
            os.chdir(directory)
            try:
                os.makedirs("output", exist_ok=True)
                media_path = os.path.join("output", "many-plans.mp4")
                with open(media_path, "wb") as media:
                    media.write(b"original-video-bytes")
                database_path = os.path.join(directory, "studio_data.db")

                def connect_database():
                    connection = sqlite3.connect(database_path, timeout=30)
                    connection.row_factory = sqlite3.Row
                    connection.execute("PRAGMA foreign_keys=ON")
                    return connection

                with (
                    patch.object(api_server, "get_db", side_effect=connect_database),
                    patch.object(api_server, "record_event"),
                ):
                    api_server.init_app_db()
                    db = connect_database()
                    try:
                        db.execute(
                            "INSERT INTO pipeline_jobs (channel_name,title,script,video_path,stage,created_at) "
                            "VALUES (?,?,?,?,?,?)",
                            ("Test Channel", "Many plans", "Script", media_path, "최종컨펌 대기", "2026-12-01"),
                        )
                        db.commit()
                    finally:
                        db.close()

                    for index in range(105):
                        api_server.create_platform_delivery_session(
                            api_server.DeliverySessionCreateReq(
                                job_id=1,
                                platform="YouTube Shorts",
                                destination_id=f"test-channel-{index}",
                            )
                        )
                    with open(media_path, "wb") as media:
                        media.write(b"replaced-video-bytes")

                    result = api_server.reconcile_pending_delivery_sessions()
                    self.assertEqual(result, {"checked": 105, "invalidated": 105})
                    summary = api_server.summarize_platform_delivery_sessions()
                    self.assertEqual(summary["counts_by_state"]["failed"], 105)
                    self.assertEqual(summary["counts_by_state"]["planned"], 0)
            finally:
                os.chdir(previous_cwd)

    def test_delivery_queue_api_returns_bounded_state_filtered_items(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_cwd = os.getcwd()
            os.chdir(directory)
            try:
                os.makedirs("output", exist_ok=True)
                media_path = os.path.join("output", "queue.mp4")
                with open(media_path, "wb") as media:
                    media.write(b"queue-fixture")
                database_path = os.path.join(directory, "studio_data.db")

                def connect_database():
                    connection = sqlite3.connect(database_path, timeout=30)
                    connection.row_factory = sqlite3.Row
                    return connection

                with (
                    patch.object(api_server, "get_db", side_effect=connect_database),
                    patch.object(api_server, "record_event"),
                ):
                    api_server.init_app_db()
                    db = connect_database()
                    try:
                        db.execute(
                            "INSERT INTO pipeline_jobs (channel_name,title,script,video_path,stage,created_at) "
                            "VALUES (?,?,?,?,?,?)",
                            ("Test", "Queue", "Script", media_path, "최종컨펌 대기", "2026-12-01"),
                        )
                        db.commit()
                    finally:
                        db.close()
                    api_server.create_platform_delivery_session(
                        api_server.DeliverySessionCreateReq(
                            job_id=1, platform="YouTube Shorts", destination_id="queue-channel"
                        )
                    )
                    api_server.create_platform_delivery_session(
                        api_server.DeliverySessionCreateReq(job_id=1, platform="TikTok", destination_id="queue-creator")
                    )
                    summary = api_server.summarize_platform_delivery_sessions()
                    self.assertEqual(summary["total"], 2)
                    self.assertEqual(summary["counts_by_state"]["planned"], 2)
                    self.assertEqual(summary["counts_by_state"]["published"], 0)
                    self.assertFalse(summary["network_request_performed"])
                    self.assertFalse(summary["upload_authorized"])
                    self.assertFalse(summary["publish_authorized"])
                    response = api_server.list_platform_delivery_sessions(state="planned", limit=1)
                    self.assertEqual(response["count"], 1)
                    self.assertEqual(response["items"][0]["state"], "planned")
                    self.assertIsNotNone(response["next_cursor"])
                    self.assertFalse(response["network_request_performed"])
                    next_page = api_server.list_platform_delivery_sessions(
                        state="planned", limit=1, cursor=response["next_cursor"]
                    )
                    self.assertEqual(next_page["count"], 1)
                    self.assertIsNone(next_page["next_cursor"])
                    self.assertNotEqual(
                        response["items"][0]["idempotency_key"],
                        next_page["items"][0]["idempotency_key"],
                    )
                    with self.assertRaises(api_server.HTTPException) as invalid_cursor:
                        api_server.list_platform_delivery_sessions(
                            state="planned", limit=1, cursor="not-a-valid-cursor"
                        )
                    self.assertEqual(invalid_cursor.exception.status_code, 400)
                    with self.assertRaises(api_server.HTTPException) as invalid_state:
                        api_server.list_platform_delivery_sessions(state="not-a-state")
                    self.assertEqual(invalid_state.exception.status_code, 400)
                    with self.assertRaises(api_server.HTTPException) as invalid_limit:
                        api_server.list_platform_delivery_sessions(limit=101)
                    self.assertEqual(invalid_limit.exception.status_code, 400)
            finally:
                os.chdir(previous_cwd)

    def test_application_database_initialization_creates_delivery_session_schema(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = os.path.join(directory, "studio_data.db")

            def connect_database():
                connection = sqlite3.connect(database_path, timeout=30)
                connection.row_factory = sqlite3.Row
                connection.execute("PRAGMA foreign_keys=ON")
                connection.execute("PRAGMA busy_timeout=30000")
                return connection

            with patch.object(api_server, "get_db", side_effect=connect_database):
                api_server.init_app_db()

            reopened = sqlite3.connect(database_path)
            try:
                columns = {
                    row[1] for row in reopened.execute("PRAGMA table_info(platform_delivery_sessions)").fetchall()
                }
                self.assertTrue(
                    {
                        "idempotency_key",
                        "job_id",
                        "platform",
                        "destination_id",
                        "media_sha256",
                        "state",
                        "session_json",
                        "created_at",
                        "updated_at",
                    }.issubset(columns)
                )
                indexes = {
                    row[1] for row in reopened.execute("PRAGMA index_list(platform_delivery_sessions)").fetchall()
                }
                self.assertIn("sqlite_autoindex_platform_delivery_sessions_1", indexes)
                self.assertIn("idx_delivery_sessions_job", indexes)
            finally:
                reopened.close()


if __name__ == "__main__":
    unittest.main()
