import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from hosted_trend_store import read_shared_trends
from hosted_trend_worker import OBSERVATION_REGIONS, persist_period
from trend_fallback_limits import trend_fallback_region_limits as _trend_fallback_region_limits


class SharedTrendStoreTests(unittest.TestCase):
    def test_fallback_response_budget_is_bounded_and_fair_across_46_markets(self):
        four_market_limits = _trend_fallback_region_limits(["KR", "US", "JP", "GB"])
        self.assertEqual(sum(four_market_limits.values()), 100)
        self.assertEqual(set(four_market_limits.values()), {25})

        all_market_limits = _trend_fallback_region_limits([f"M{i:02d}" for i in range(46)])
        self.assertEqual(sum(all_market_limits.values()), 100)
        self.assertLessEqual(max(all_market_limits.values()), 3)
        self.assertGreaterEqual(min(all_market_limits.values()), 2)

    def test_reader_preserves_same_topic_from_distinct_sources_in_one_market(self):
        client = Mock()
        client.select.side_effect = [
            [
                {"region": "KR", "topic": "AI agents", "source_name": "Google News KR", "rank_no": 1},
                {"region": "KR", "topic": "AI agents", "source_name": "Google Trends KR", "rank_no": 1},
                {"region": "KR", "topic": " AI   AGENTS ", "source_name": "Google News KR", "rank_no": 2},
            ],
            [{"status": "success", "source_summary": {}}],
            [],
        ]
        result = read_shared_trends(client)
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(
            {item["source_name"] for item in result["items"]},
            {"Google News KR", "Google Trends KR"},
        )
        self.assertEqual(result["market_summary"]["KR"]["signal_count"], 2)
        self.assertEqual(result["market_summary"]["KR"]["source_count"], 2)

    def test_unknown_source_health_is_stale_and_never_reports_growth(self):
        client = Mock()
        client.select.side_effect = [
            [{"region": "KR", "topic": "AI agents", "source_name": "Google Trends KR", "rank_no": 1,
              "source_score": 100, "source_score_label": "Google Trends approximate search traffic"}],
            [{"status": "success", "completed_at": "2026-12-02T10:00:00+00:00", "source_summary": {}}],
            [
                {"region": "KR", "topic": "AI agents", "source_name": "Google Trends KR", "source_score": 100,
                 "source_score_label": "Google Trends approximate search traffic", "observed_at": "2026-12-02T10:00:00+00:00"},
                {"region": "KR", "topic": "AI agents", "source_name": "Google Trends KR", "source_score": 50,
                 "source_score_label": "Google Trends approximate search traffic", "observed_at": "2026-12-01T10:00:00+00:00"},
            ],
        ]
        result = read_shared_trends(client)
        item = result["items"][0]
        self.assertEqual(item["source_status"], "unknown")
        self.assertTrue(item["stale"])
        self.assertIsNone(item["growth_pct"])
        self.assertEqual(result["market_summary"]["KR"]["fresh_signal_count"], 0)
        self.assertEqual(result["market_summary"]["KR"]["stale_signal_count"], 1)

    def test_reader_returns_deduplicated_safe_shared_feed_and_scan_status(self):
        client = Mock()
        client.select.side_effect = [
            [
                {"region": "KR", "topic": "AI News", "source_url": "https://example.test/a", "rank_no": 1},
                {"region": "KR", "topic": " ai   news ", "source_url": "javascript:alert(1)", "rank_no": 2},
                {"region": "US", "topic": "AI News", "source_url": "https://example.test/us", "rank_no": 1},
                {"region": "JP", "topic": "Robotics", "source_url": "http://example.test/b", "rank_no": 3},
            ],
            [{"status": "partial", "item_count": 3, "source_summary": {"Feed": {"status": "failed"}}}],
            [],
        ]
        result = read_shared_trends(client)
        self.assertEqual([item["topic"] for item in result["items"]], ["AI News", "AI News", "Robotics"])
        self.assertEqual(result["items"][0]["source_url"], "https://example.test/a")
        self.assertEqual(result["items"][1]["region"], "US")
        self.assertEqual(result["items"][1]["source_url"], "https://example.test/us")
        self.assertIsNone(result["items"][2]["source_url"])
        self.assertEqual(result["scan"]["status"], "partial")
        self.assertTrue(result["available"])

    def test_reader_returns_real_market_aggregates_and_declares_missing_growth(self):
        client = Mock()
        client.select.side_effect = [
            [
                {"region": "KR", "topic": "AI one", "source_name": "Feed A", "rank_no": 1, "source_rank": 1, "growth_pct": None},
                {"region": "KR", "topic": "AI two", "source_name": "Feed B", "rank_no": 2, "source_rank": 2, "growth_pct": None},
                {"region": "US", "topic": "AI one", "source_name": "Feed C", "rank_no": 1, "source_rank": 1},
            ],
            [{"status": "partial", "item_count": 3, "source_summary": {}}],
            [],
        ]
        result = read_shared_trends(client, period_type="weekly")
        self.assertEqual(result["period_type"], "weekly")
        self.assertEqual(result["market_summary"]["KR"]["signal_count"], 2)
        self.assertEqual(result["market_summary"]["KR"]["source_count"], 2)
        self.assertEqual(result["market_summary"]["KR"]["top_signal"], "AI one")
        self.assertFalse(result["global_ranking_available"])
        self.assertFalse(result["growth_series_available"])
        self.assertEqual(result["ranking_basis"], "source_local_rank")
        self.assertEqual(result["items"][0]["rank_scope"], "same_region_and_source")
        self.assertIsNone(result["items"][0]["source_rank_percentile"])
        self.assertEqual(client.select.call_args_list[0].args[0], "public_trend_signals")
        self.assertEqual(client.select.call_args_list[0].args[1]["period_type"], "eq.weekly")

    def test_market_aggregates_count_all_signals_even_when_items_are_paginated(self):
        client = Mock()
        rows = [
            {"region": "KR", "topic": f"Trend {index}", "source_name": "Google Trends KR", "rank_no": index + 1}
            for index in range(101)
        ]
        rows.append({"region": "US", "topic": "US Trend", "source_name": "Google Trends US", "rank_no": 1})
        client.select.side_effect = [rows, [{"status": "success", "completed_at": "2026-12-02T10:00:00+00:00", "source_summary": {}}], []]
        result = read_shared_trends(client, limit=100)
        self.assertEqual(len(result["items"]), 100)
        self.assertEqual(result["market_summary"]["KR"]["signal_count"], 101)
        self.assertTrue(result["available"])
        self.assertEqual(result["market_summary"]["US"]["signal_count"], 1)
        self.assertEqual(result["market_summary"]["KR"]["source_count"], 1)

    def test_reader_pages_all_signals_and_observations_for_complete_aggregates(self):
        signals = [
            {
                "region": "KR", "topic": f"Trend {index:04d}",
                "source_name": "Google Trends KR", "rank_no": index + 1,
                "source_rank": index + 1, "created_at": "2026-12-02T10:00:00+00:00",
            }
            for index in range(1001)
        ]
        observations = [
            {
                "region": "KR", "topic": f"Trend {index:04d}",
                "source_name": "Google Trends KR", "source_rank": index + 1,
                "observed_at": "2026-12-02T10:00:00+00:00",
            }
            for index in range(1001)
        ]
        client = Mock()
        client.select.side_effect = [
            signals[:1000], signals[1000:],
            [{
                "status": "success",
                "completed_at": "2026-12-02T10:00:00+00:00",
                "source_summary": {"Google Trends KR": {"status": "success", "region": "KR"}},
            }],
            observations[:1000], observations[1000:],
        ]

        result = read_shared_trends(client, limit=30)

        self.assertEqual(len(result["items"]), 30)
        self.assertEqual(result["market_summary"]["KR"]["signal_count"], 1001)
        self.assertEqual(result["global_summary"]["observed_signal_count"], 1001)
        self.assertEqual(sum(point["observation_count"] for point in result["global_timeseries"]), 1001)
        calls = client.select.call_args_list
        self.assertEqual(calls[0].args[1]["offset"], "0")
        self.assertEqual(calls[1].args[1]["offset"], "1000")
        self.assertEqual(calls[3].args[1]["offset"], "0")
        self.assertEqual(calls[4].args[1]["offset"], "1000")

    def test_source_rank_percentile_is_scoped_to_region_and_source(self):
        client = Mock()
        client.select.side_effect = [
            [
                {"region": "KR", "topic": "A", "source_name": "Feed A", "rank_no": 1, "source_rank": 1},
                {"region": "KR", "topic": "B", "source_name": "Feed A", "rank_no": 2, "source_rank": 2},
                {"region": "KR", "topic": "C", "source_name": "Feed A", "rank_no": 3, "source_rank": 3},
                {"region": "US", "topic": "D", "source_name": "Feed A", "rank_no": 1, "source_rank": 1},
                {"region": "KR", "topic": "E", "source_name": "Feed B", "rank_no": 1, "source_rank": 1},
            ],
            [{"status": "success", "source_summary": {}}],
            [],
        ]
        items = read_shared_trends(client)["items"]
        by_topic = {item["topic"]: item for item in items}
        self.assertEqual(by_topic["A"]["source_rank_percentile"], 100.0)
        self.assertEqual(by_topic["B"]["source_rank_percentile"], 50.0)
        self.assertEqual(by_topic["C"]["source_rank_percentile"], 0.0)
        self.assertIsNone(by_topic["D"]["source_rank_percentile"])
        self.assertIsNone(by_topic["E"]["source_rank_percentile"])
        self.assertTrue(all(item["rank_scope"] == "same_region_and_source" for item in items))

    def test_reader_computes_growth_only_from_comparable_historical_observations(self):
        client = Mock()
        client.select.side_effect = [
            [{"region": "US", "topic": "AI agents", "source_name": "Google Trends US", "rank_no": 1,
              "source_score": 100, "source_score_label": "Google Trends approximate search traffic", "created_at": "2026-12-02T10:00:00+00:00"}],
            [{"status": "success", "completed_at": "2026-12-02T10:00:00+00:00", "source_summary": {"Google Trends US": {"status": "success"}}}],
            [
                {"region": "US", "topic": "AI agents", "source_name": "Google Trends US", "source_score": 100,
                 "source_score_label": "Google Trends approximate search traffic", "source_rank": 1, "observed_at": "2026-12-02T10:00:00+00:00"},
                {"region": "US", "topic": "AI agents", "source_name": "Google Trends US", "source_score": 50,
                 "source_score_label": "Google Trends approximate search traffic", "source_rank": 3, "observed_at": "2026-12-01T10:00:00+00:00"},
            ],
        ]
        result = read_shared_trends(client)
        item = result["items"][0]
        self.assertEqual(item["growth_pct"], 100.0)
        self.assertEqual(len(item["history"]), 2)
        self.assertTrue(result["growth_series_available"])
        self.assertEqual(result["market_summary"]["US"]["growth_signal_count"], 1)

    def test_failed_source_is_marked_stale_and_has_no_growth_rate(self):
        client = Mock()
        client.select.side_effect = [
            [{"region": "KR", "topic": "Old signal", "source_name": "Google Trends KR", "rank_no": 1,
              "source_score": 90, "source_score_label": "Google Trends approximate search traffic"}],
            [{"status": "partial", "completed_at": "2026-12-02T10:00:00+00:00", "source_summary": {"Google Trends KR": {"status": "failed"}}}],
            [{"region": "KR", "topic": "Old signal", "source_name": "Google Trends KR", "source_score": 45,
              "source_score_label": "Google Trends approximate search traffic", "observed_at": "2026-12-01T10:00:00+00:00"}],
        ]
        item = read_shared_trends(client)["items"][0]
        self.assertTrue(item["stale"])
        self.assertIsNone(item["growth_pct"])

    def test_reader_rejects_unsupported_period(self):
        with self.assertRaises(ValueError):
            read_shared_trends(Mock(), period_type="monthly")

    def test_reader_reports_unavailable_when_store_has_no_scan_or_items(self):
        client = Mock()
        client.select.side_effect = [[], [], []]
        result = read_shared_trends(client)
        self.assertEqual(result["items"], [])
        self.assertFalse(result["available"])
        self.assertEqual(result["scan"]["status"], "not_scanned")


class SharedTrendPersistenceTests(unittest.TestCase):
    def test_observation_migration_region_constraint_matches_all_collector_markets(self):
        migration = Path("supabase/migrations/20261202020000_nexus_public_trend_observations.sql").read_text(encoding="utf-8")
        constraint = migration.split("region text NOT NULL CHECK (region IN (", 1)[1].split("))", 1)[0]
        allowed_regions = {part.strip().strip("'") for part in constraint.split(",")}
        self.assertEqual(allowed_regions, set(OBSERVATION_REGIONS))
        self.assertEqual(len(allowed_regions), 46)

    def test_persist_period_skips_observations_outside_supported_markets(self):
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
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    period_type TEXT, status TEXT, started_at TEXT, completed_at TEXT,
                    item_count INTEGER, successful_sources INTEGER, failed_sources INTEGER,
                    source_summary_json TEXT
                );
            """)
            rows = [
                ("daily", "KR", 1, "Korea topic", "Feed KR", None, 10, "points", None, None, None, "2026-11-28T00:00:00"),
                ("daily", "CA", 2, "Canada topic", "Feed CA", None, 15, "points", None, None, None, "2026-11-28T00:00:00"),
                ("daily", "KE", 3, "Kenya topic", "Feed KE", None, 18, "points", None, None, None, "2026-11-28T00:00:00"),
                ("daily", "GLOBAL", 4, "Global topic", "Feed Global", None, 20, "points", None, None, None, "2026-11-28T00:00:00"),
            ]
            conn.executemany("INSERT INTO trend_recommendations VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", rows)
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,
                    successful_sources,failed_sources,source_summary_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                ("daily", "success", "2026-11-28T00:00:00", "2026-11-28T00:01:00",
                 4, 4, 0, json.dumps({"Feed KR": {"status": "success"}, "Feed CA": {"status": "success"}, "Feed KE": {"status": "success"}, "Feed Global": {"status": "success"}})),
            )
            conn.commit()
            conn.close()

            admin = Mock()
            self.assertEqual(persist_period(admin, "daily", str(path)), 4)
            signal_rows = admin.upsert_public_trend_signals.call_args.args[0]
            self.assertEqual({item["region"] for item in signal_rows}, {"KR", "CA", "KE", "GLOBAL"})
            observation_rows = admin.insert_public_trend_observations.call_args.args[0]
            self.assertEqual([item["region"] for item in observation_rows], ["KR", "CA", "KE"])

    def test_persist_period_does_not_truncate_successful_scan_before_stale_cleanup(self):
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
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    period_type TEXT, status TEXT, started_at TEXT, completed_at TEXT,
                    item_count INTEGER, successful_sources INTEGER, failed_sources INTEGER,
                    source_summary_json TEXT
                );
            """)
            rows = [
                ("daily", "KR", index + 1, f"Topic {index}", f"Feed {index:03d}",
                 f"https://example.test/{index}", index, "source points", None, None,
                 "source rank", "2026-12-02T00:00:00")
                for index in range(620)
            ]
            conn.executemany(
                "INSERT INTO trend_recommendations VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                rows,
            )
            source_summary = {
                f"Feed {index:03d}": {"status": "success"}
                for index in range(620)
            }
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,
                    successful_sources,failed_sources,source_summary_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                ("daily", "success", "2026-12-02T00:00:00",
                 "2026-12-02T00:01:00", 620, 620, 0,
                 json.dumps(source_summary)),
            )
            conn.commit()
            conn.close()

            admin = Mock()
            self.assertEqual(persist_period(admin, "daily", str(path)), 620)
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
            self.assertEqual(len(signal_rows), 620)
            self.assertEqual(len(observation_rows), 620)
            self.assertEqual({row["source_name"] for row in signal_rows}, set(source_summary))
            self.assertEqual(len(admin.delete_stale_public_trend_signals.call_args_list), 620)

    def test_persist_period_redacts_credentials_from_scan_metadata(self):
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
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    period_type TEXT, status TEXT, started_at TEXT, completed_at TEXT,
                    item_count INTEGER, successful_sources INTEGER, failed_sources INTEGER,
                    source_summary_json TEXT
                );
            """)
            unsafe_summary = {
                "Feed": {
                    "status": "failed",
                    "error": "Authorization: Bearer trend-secret access_token=feed-token",
                },
                "access_token": "top-level-secret",
            }
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,
                    successful_sources,failed_sources,source_summary_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                ("daily", "failed", "2026-12-02T00:00:00",
                 "2026-12-02T00:01:00", 0, 0, 1,
                 json.dumps(unsafe_summary)),
            )
            conn.commit()
            conn.close()

            admin = Mock()
            self.assertEqual(persist_period(admin, "daily", str(path)), 0)
            persisted = admin.upsert_public_trend_scan.call_args.args[0]["source_summary"]
            encoded = json.dumps(persisted)
            self.assertNotIn("trend-secret", encoded)
            self.assertNotIn("feed-token", encoded)
            self.assertNotIn("top-level-secret", encoded)
            self.assertIn("[REDACTED]", encoded)

    def test_persist_period_upserts_source_rows_and_scan_metadata(self):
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
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    period_type TEXT, status TEXT, started_at TEXT, completed_at TEXT,
                    item_count INTEGER, successful_sources INTEGER, failed_sources INTEGER,
                    source_summary_json TEXT
                );
            """)
            conn.execute(
                "INSERT INTO trend_recommendations VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                ("daily", "KR", 1, "Topic", "Feed", "https://example.test", 10,
                 "source points", None, None, "source rank", "2026-11-28T00:00:00"),
            )
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,
                    successful_sources,failed_sources,source_summary_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                ("daily", "partial", "2026-11-28T00:00:00", "2026-11-28T00:01:00",
                 1, 1, 1, json.dumps({"Feed": {"status": "success"}, "Broken Feed": {"status": "failed"}})),
            )
            conn.commit()
            conn.close()
            admin = Mock()
            count = persist_period(admin, "daily", str(path))
            self.assertEqual(count, 1)
            payload = admin.upsert_public_trend_signals.call_args.args[0]
            self.assertEqual(payload[0]["topic"], "Topic")
            self.assertEqual(payload[0]["source_url"], "https://example.test")
            scan = admin.upsert_public_trend_scan.call_args.args[0]
            self.assertEqual(scan["status"], "partial")
            self.assertEqual(scan["source_summary"]["Feed"]["status"], "success")
            observations = admin.insert_public_trend_observations.call_args.args[0]
            self.assertEqual(observations[0]["source_name"], "Feed")
            self.assertEqual(observations[0]["source_rank"], 1)
            self.assertEqual(observations[0]["observed_at"], "2026-11-28T00:01:00")
            admin.delete_stale_public_trend_signals.assert_called_once_with(
                "daily", "Feed", "2026-11-28T00:00:00"
            )

    def test_run_once_honors_configured_persistent_database_path(self):
        import os
        from unittest.mock import patch
        import hosted_trend_worker as worker

        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "persistent" / "radar.db")
            scanner = Mock()
            admin = Mock()
            with patch.dict(os.environ, {"NEXUS_TREND_RADAR_DB_PATH": path}), \
                 patch.object(worker.trend_radar, "DB_PATH", "default.db"), \
                 patch.object(worker, "persist_period", return_value=4) as persist:
                result = worker.run_once(admin=admin, scanner=scanner)
                self.assertEqual(worker.trend_radar.DB_PATH, path)
                self.assertEqual(result, {"daily": 4, "weekly": 4})
                self.assertEqual([call.args[0] for call in scanner.call_args_list], ["daily", "weekly"])
                self.assertEqual(persist.call_args_list[0].args, (admin, "daily", path))
                self.assertTrue(Path(path).parent.is_dir())

    def test_run_once_publishes_failed_scan_health_and_continues_other_period(self):
        import os
        import hosted_trend_worker as worker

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
                "INSERT INTO radar_scans (period_type,status,started_at,source_summary_json) VALUES (?,?,?,?)",
                ("daily", "running", "2026-11-28T00:00:00", "{}"),
            )
            conn.commit()
            conn.close()

            def scanner(period):
                conn = sqlite3.connect(path)
                try:
                    if period == "daily":
                        conn.execute(
                            """INSERT INTO radar_scans
                               (period_type,status,started_at,completed_at,item_count,
                                successful_sources,failed_sources,source_summary_json)
                               VALUES (?,?,?,?,?,?,?,?)""",
                            ("daily", "failed", "2026-11-28T00:00:00", "2026-11-28T00:01:00",
                             0, 0, 5, json.dumps({"scan_error": "TimeoutError"})),
                        )
                        conn.commit()
                        raise TimeoutError("temporary feed failure")
                    conn.execute(
                        """INSERT INTO radar_scans
                           (period_type,status,started_at,completed_at,item_count,
                            successful_sources,failed_sources,source_summary_json)
                           VALUES (?,?,?,?,?,?,?,?)""",
                        ("weekly", "success", "2026-11-28T00:02:00", "2026-11-28T00:03:00",
                         2, 5, 0, "{}"),
                    )
                    conn.commit()
                finally:
                    conn.close()

            admin = Mock()
            with patch.dict(os.environ, {}, clear=True), \
                 patch.object(worker.trend_radar, "DB_PATH", str(path)):
                with self.assertRaisesRegex(RuntimeError, "daily scan"):
                    worker.run_once(admin=admin, scanner=scanner, db_path=str(path))

            self.assertEqual(
                [call.args[0]["status"] for call in admin.upsert_public_trend_scan.call_args_list],
                ["failed", "success"],
            )
            self.assertEqual(admin.upsert_public_trend_scan.call_args_list[0].args[0]["failed_sources"], 5)

    def test_persist_period_rejects_unknown_period(self):
        with self.assertRaises(ValueError):
            persist_period(Mock(), "monthly", "unused.db")


if __name__ == "__main__":
    unittest.main()
