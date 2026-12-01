import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import api_server


class PlatformDeliveryApiSchemaTests(unittest.TestCase):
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

                with patch.object(api_server, "get_db", side_effect=connect_database), \
                     patch.object(api_server, "record_event"):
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
                    row[1]
                    for row in reopened.execute(
                        "PRAGMA table_info(platform_delivery_sessions)"
                    ).fetchall()
                }
                self.assertTrue({
                    "idempotency_key", "job_id", "platform", "destination_id",
                    "media_sha256", "state", "session_json", "created_at", "updated_at",
                }.issubset(columns))
                indexes = {
                    row[1]
                    for row in reopened.execute(
                        "PRAGMA index_list(platform_delivery_sessions)"
                    ).fetchall()
                }
                self.assertIn("sqlite_autoindex_platform_delivery_sessions_1", indexes)
                self.assertIn("idx_delivery_sessions_job", indexes)
            finally:
                reopened.close()


if __name__ == "__main__":
    unittest.main()
