import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from hosted_trend_worker import MAX_SCAN_ROWS, persist_period


class HostedTrendWorkerCapacityTests(unittest.TestCase):
    def test_persist_period_keeps_more_than_500_rows_from_one_full_scan(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "radar.db"
            conn = sqlite3.connect(path)
            conn.executescript("""
                CREATE TABLE trend_recommendations (
                    period_type TEXT, region TEXT, rank_no INTEGER, topic TEXT,
                    source_name TEXT, source_url TEXT, source_score INTEGER,
                    source_score_label TEXT, growth_pct INTEGER, viral_score INTEGER,
                    ai_reason TEXT, created_at TEXT
                );
                CREATE TABLE radar_scans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, period_type TEXT,
                    status TEXT, started_at TEXT, completed_at TEXT, item_count INTEGER,
                    successful_sources INTEGER, failed_sources INTEGER, source_summary_json TEXT
                );
            """)
            total = 620
            conn.executemany(
                """INSERT INTO trend_recommendations
                   (period_type,region,rank_no,topic,source_name,created_at)
                   VALUES (?,?,?,?,?,?)""",
                [
                    ("daily", "KR", index + 1, f"Trend {index}", "Google News KR",
                     "2026-12-09T00:00:00")
                    for index in range(total)
                ],
            )
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,
                    successful_sources,failed_sources,source_summary_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                ("daily", "success", "2026-12-09T00:00:00", "2026-12-09T00:01:00",
                 total, 1, 0, json.dumps({"Google News KR": {"region": "KR", "status": "success"}})),
            )
            conn.commit()
            conn.close()

            admin = Mock()
            self.assertGreater(MAX_SCAN_ROWS, 500)
            self.assertEqual(persist_period(admin, "daily", str(path)), total)

            signal_rows = [
                row
                for call in admin.upsert_public_trend_signals.call_args_list
                for row in call.args[0]
            ]
            observation_rows = [
                row
                for call in admin.insert_public_trend_observations.call_args_list
                for row in call.args[0]
            ]
            self.assertEqual(len(signal_rows), total)
            self.assertEqual(len(observation_rows), total)
            self.assertEqual(
                {row["topic"] for row in signal_rows},
                {f"Trend {index}" for index in range(total)},
            )



    def test_non_https_source_url_is_stored_as_null_instead_of_rejecting_batch(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "radar.db"
            conn = sqlite3.connect(path)
            conn.executescript("""
                CREATE TABLE trend_recommendations (
                    period_type TEXT, region TEXT, rank_no INTEGER, topic TEXT,
                    source_name TEXT, source_url TEXT, source_score INTEGER,
                    source_score_label TEXT, growth_pct INTEGER, viral_score INTEGER,
                    ai_reason TEXT, created_at TEXT
                );
                CREATE TABLE radar_scans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, period_type TEXT,
                    status TEXT, started_at TEXT, completed_at TEXT, item_count INTEGER,
                    successful_sources INTEGER, failed_sources INTEGER, source_summary_json TEXT
                );
            """)
            conn.execute(
                """INSERT INTO trend_recommendations
                   (period_type,region,rank_no,topic,source_name,source_url,created_at)
                   VALUES (?,?,?,?,?,?,?)""",
                ("daily", "KR", 1, "Example story", "Hacker News",
                 "http://example.test/story", "2026-12-10T22:47:00+00:00"),
            )
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,
                    successful_sources,failed_sources,source_summary_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                ("daily", "success", "2026-12-10T22:46:00+00:00",
                 "2026-12-10T22:47:00+00:00", 1, 1, 0,
                 json.dumps({"Hacker News": {"region": "KR", "status": "success"}})),
            )
            conn.commit()
            conn.close()

            admin = Mock()
            self.assertEqual(persist_period(admin, "daily", str(path)), 1)

            signal_rows = admin.upsert_public_trend_signals.call_args.args[0]
            observation_rows = admin.insert_public_trend_observations.call_args.args[0]
            self.assertIsNone(signal_rows[0]["source_url"])
            self.assertIsNone(observation_rows[0]["source_url"])


    def test_successful_source_with_zero_rows_still_retires_its_stale_signals(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "radar.db"
            conn = sqlite3.connect(path)
            conn.executescript("""
                CREATE TABLE trend_recommendations (
                    period_type TEXT, region TEXT, rank_no INTEGER, topic TEXT,
                    source_name TEXT, source_url TEXT, source_score INTEGER,
                    source_score_label TEXT, growth_pct INTEGER, viral_score INTEGER,
                    ai_reason TEXT, created_at TEXT
                );
                CREATE TABLE radar_scans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, period_type TEXT,
                    status TEXT, started_at TEXT, completed_at TEXT, item_count INTEGER,
                    successful_sources INTEGER, failed_sources INTEGER, source_summary_json TEXT
                );
            """)
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,
                    successful_sources,failed_sources,source_summary_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                ("daily", "success", "2026-12-15T00:00:00+00:00",
                 "2026-12-15T00:01:00+00:00", 0, 1, 0,
                 json.dumps({"Google Trends KR": {"region": "KR", "status": "success"}})),
            )
            conn.commit()
            conn.close()

            admin = Mock()
            self.assertEqual(persist_period(admin, "daily", str(path)), 0)
            admin.delete_stale_public_trend_signals.assert_called_once_with(
                "daily", "KR", "Google Trends KR", "2026-12-15T00:00:00+00:00"
            )



class HostedTrendWorkerPersistentStorageTests(unittest.TestCase):
    def test_nested_database_directory_is_accepted_when_ancestor_is_mounted(self):
        import os
        from unittest.mock import patch
        import hosted_trend_worker as worker

        with tempfile.TemporaryDirectory() as temp:
            mount_root = Path(temp) / "volume"
            database_dir = mount_root / "nexus" / "data"
            database_dir.mkdir(parents=True)
            database_path = database_dir / "studio_data.db"
            with patch.dict(os.environ, {"NEXUS_TREND_RADAR_DB_PATH": str(database_path)}), patch.object(worker.os.path, "ismount", side_effect=lambda value: os.path.realpath(value) == os.path.realpath(mount_root)):
                self.assertEqual(worker._require_persistent_storage(), str(database_path))

    def test_container_root_filesystem_is_rejected_without_a_mounted_ancestor(self):
        import os
        from unittest.mock import patch
        import hosted_trend_worker as worker

        with tempfile.TemporaryDirectory() as temp:
            database_path = Path(temp) / "nexus" / "data" / "studio_data.db"
            database_path.parent.mkdir(parents=True)
            with patch.dict(os.environ, {"NEXUS_TREND_RADAR_DB_PATH": str(database_path)}), patch.object(worker.os.path, "ismount", return_value=False):
                with self.assertRaisesRegex(RuntimeError, "not inside a mounted volume"):
                    worker._require_persistent_storage()

    def test_relative_database_path_is_rejected(self):
        import os
        from unittest.mock import patch
        import hosted_trend_worker as worker

        with patch.dict(os.environ, {"NEXUS_TREND_RADAR_DB_PATH": "data/studio_data.db"}):
            with self.assertRaisesRegex(RuntimeError, "requires an absolute"):
                worker._require_persistent_storage()


    def test_database_symlink_cannot_escape_mounted_volume(self):
        import os
        from unittest.mock import patch
        import hosted_trend_worker as worker

        with tempfile.TemporaryDirectory() as temp:
            mount_root = Path(temp) / "volume"
            mount_root.mkdir()
            ephemeral_dir = Path(temp) / "container-root"
            ephemeral_dir.mkdir()
            ephemeral_database = ephemeral_dir / "studio_data.db"
            ephemeral_database.write_text("ephemeral", encoding="utf-8")
            database_link = mount_root / "studio_data.db"
            database_link.symlink_to(ephemeral_database)
            with patch.dict(os.environ, {"NEXUS_TREND_RADAR_DB_PATH": str(database_link)}), patch.object(worker.os.path, "ismount", side_effect=lambda value: os.path.realpath(value) == os.path.realpath(mount_root)):
                with self.assertRaisesRegex(RuntimeError, "not inside a mounted volume"):
                    worker._require_persistent_storage()


if __name__ == "__main__":
    unittest.main()
