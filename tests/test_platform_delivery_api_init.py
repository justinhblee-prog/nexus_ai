import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import api_server


class PlatformDeliveryApiSchemaTests(unittest.TestCase):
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
