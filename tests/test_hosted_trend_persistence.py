import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from hosted_trend_store import read_shared_trends
from hosted_trend_worker import OBSERVATION_REGIONS, persist_period
from supabase_admin import SupabaseAdminError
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

    def test_reader_respects_250_item_display_limit(self):
        client = Mock()
        rows = [{"region": "KR", "topic": f"Trend {index}", "source_name": "Feed KR", "rank_no": index + 1} for index in range(260)]
        client.select.side_effect = [rows, [{"status": "success", "completed_at": "2026-12-05T10:00:00+00:00", "source_summary": {}}], []]
        result = read_shared_trends(client, limit=250, region="KR")
        self.assertEqual(len(result["items"]), 250)
        self.assertEqual(result["market_summary"]["KR"]["signal_count"], 260)

    def test_region_filtered_reader_returns_market_rows_beyond_global_first_page(self):
        client = Mock()
        first_page = [
            {"region": "KR", "topic": f"Korea Trend {index}", "source_name": "Google News KR", "rank_no": index + 1}
            for index in range(500)
        ]
        second_page = [
            {"region": "KE", "topic": "Kenya-only trend", "source_name": "Google News KE", "rank_no": 1}
        ]
        client.select.side_effect = [
            first_page,
            second_page,
            [{"status": "success", "completed_at": "2026-12-05T10:00:00+00:00", "source_summary": {}}],
            [],
        ]

        result = read_shared_trends(client, limit=100, region="ke")

        self.assertEqual([item["topic"] for item in result["items"]], ["Kenya-only trend"])
        self.assertEqual(result["market_summary"]["KR"]["signal_count"], 500)
        self.assertEqual(result["market_summary"]["KE"]["signal_count"], 1)
        self.assertEqual(result["global_summary"]["observed_signal_count"], 501)
        self.assertEqual(client.select.call_args_list[1].args[1]["offset"], "500")
        self.assertEqual(client.select.call_args_list[2].args[0], "public_trend_scans")

    def test_region_filtered_reader_rejects_unknown_market(self):
        with self.assertRaisesRegex(ValueError, "configured market"):
            read_shared_trends(Mock(), region="ZZ")

    def test_reader_preserves_same_topic_from_distinct_sources_in_one_market(self):
        client = Mock()
        client.select.side_effect = [
            [{"region": "KR", "topic": "AI agents", "source_name": "Google News KR", "rank_no": 1}, {"region": "KR", "topic": "AI agents", "source_name": "Google Trends KR", "rank_no": 1}, {"region": "KR", "topic": " AI   AGENTS ", "source_name": "Google News KR", "rank_no": 2}],
            [{"status": "success", "source_summary": {}}],
            [],
        ]
        result = read_shared_trends(client)
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual({item["source_name"] for item in result["items"]}, {"Google News KR", "Google Trends KR"})
        self.assertEqual(result["market_summary"]["KR"]["signal_count"], 2)
        self.assertEqual(result["market_summary"]["KR"]["source_count"], 2)

    def test_unknown_source_health_is_stale_and_never_reports_growth(self):
        client = Mock()
        client.select.side_effect = [
            [{"region": "KR", "topic": "AI agents", "source_name": "Google Trends KR", "rank_no": 1, "source_score": 100, "source_score_label": "Google Trends approximate search traffic"}],
            [{"status": "success", "completed_at": "2026-12-02T10:00:00+00:00", "source_summary": {}}],
            [
                {"region": "KR", "topic": "AI agents", "source_name": "Google Trends KR", "source_score": 100, "source_score_label": "Google Trends approximate search traffic", "observed_at": "2026-12-02T10:00:00+00:00"},
                {"region": "KR", "topic": "AI agents", "source_name": "Google Trends KR", "source_score": 50, "source_score_label": "Google Trends approximate search traffic", "observed_at": "2026-12-01T10:00:00+00:00"},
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
                {"region": "FR", "topic": "Credential leak", "source_url": "https://user:pass@example.test/story", "rank_no": 1},
            ],
            [{"status": "partial", "item_count": 4, "source_summary": {"Feed": {"status": "failed"}}}],
            [],
        ]
        result = read_shared_trends(client)
        self.assertEqual([item["topic"] for item in result["items"]], ["AI News", "AI News", "Robotics", "Credential leak"])
        self.assertEqual(result["items"][0]["source_url"], "https://example.test/a")
        self.assertEqual(result["items"][1]["region"], "US")
        self.assertEqual(result["items"][1]["source_url"], "https://example.test/us")
        self.assertEqual(result["items"][2]["source_url"], "http://example.test/b")
        self.assertIsNone(result["items"][3]["source_url"])
        self.assertEqual(result["scan"]["status"], "partial")
        self.assertEqual(result["data_quality"]["raw_valid_signal_count"], 5)
        self.assertEqual(result["data_quality"]["unique_signal_count"], 4)
        self.assertEqual(result["data_quality"]["duplicate_signal_count"], 1)
        self.assertEqual(result["data_quality"]["dedupe_key"], "region + source_name + normalized_topic")
        self.assertEqual(client.select.call_args_list[1].args[1]["order"], "updated_at.desc")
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

    def test_reader_paginates_complete_signal_inventory_for_market_aggregates(self):
        client = Mock()
        first_page = [
            {"region": "KR", "topic": f"Korea Trend {index}", "source_name": "Google News KR", "rank_no": index + 1}
            for index in range(500)
        ]
        second_page = [
            {"region": "US", "topic": f"US Trend {index}", "source_name": "Google News US", "rank_no": index + 1}
            for index in range(175)
        ]
        client.select.side_effect = [
            first_page,
            second_page,
            [{"status": "success", "completed_at": "2026-12-05T10:00:00+00:00", "source_summary": {}}],
            [],
        ]

        result = read_shared_trends(client, limit=100)

        self.assertEqual(len(result["items"]), 100)
        self.assertEqual(result["market_summary"]["KR"]["signal_count"], 500)
        self.assertEqual(result["market_summary"]["US"]["signal_count"], 175)
        self.assertFalse(result["inventory_truncated"])
        self.assertEqual(client.select.call_args_list[0].args[1]["offset"], "0")
        self.assertEqual(client.select.call_args_list[1].args[1]["offset"], "500")
        self.assertEqual(client.select.call_args_list[2].args[0], "public_trend_scans")

    def test_inventory_cap_does_not_mark_exactly_5000_rows_as_truncated(self):
        client = Mock()
        pages = [
            [
                {"region": "KR", "topic": f"Exact cap trend {offset + index}", "source_name": "Google News KR", "rank_no": offset + index + 1}
                for index in range(500)
            ]
            for offset in range(0, 5000, 500)
        ]
        client.select.side_effect = [*pages, [], [], []]

        result = read_shared_trends(client, limit=1)

        self.assertEqual(result["global_summary"]["observed_signal_count"], 5000)
        self.assertFalse(result["inventory_truncated"])
        self.assertEqual(client.select.call_args_list[10].args[1]["limit"], "1")
        self.assertEqual(client.select.call_args_list[10].args[1]["offset"], "5000")

    def test_inventory_cap_reports_truncation_only_when_sentinel_row_exists(self):
        client = Mock()
        pages = [
            [
                {"region": "KR", "topic": f"Capped trend {offset + index}", "source_name": "Google News KR", "rank_no": offset + index + 1}
                for index in range(500)
            ]
            for offset in range(0, 5000, 500)
        ]
        client.select.side_effect = [
            *pages,
            [{"region": "US", "topic": "Beyond inventory cap", "source_name": "Google News US", "rank_no": 1}],
            [],
            [],
        ]

        result = read_shared_trends(client, limit=1)

        self.assertEqual(result["global_summary"]["observed_signal_count"], 5000)
        self.assertTrue(result["inventory_truncated"])
        self.assertEqual(client.select.call_args_list[10].args[1]["limit"], "1")
        self.assertEqual(client.select.call_args_list[10].args[1]["offset"], "5000")

    def test_market_aggregates_count_all_signals_even_when_items_are_paginated(self):
        client = Mock()
        rows = [{"region": "KR", "topic": f"Trend {index}", "source_name": "Google Trends KR", "rank_no": index + 1} for index in range(101)]
        rows.append({"region": "US", "topic": "US Trend", "source_name": "Google Trends US", "rank_no": 1})
        client.select.side_effect = [rows, [{"status": "success", "completed_at": "2026-12-02T10:00:00+00:00", "source_summary": {}}], []]
        result = read_shared_trends(client, limit=100)
        self.assertEqual(len(result["items"]), 100)
        self.assertEqual(result["market_summary"]["KR"]["signal_count"], 101)
        self.assertTrue(result["available"])
        self.assertEqual(result["market_summary"]["US"]["signal_count"], 1)
        self.assertEqual(result["market_summary"]["KR"]["source_count"], 1)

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
            [{"region": "US", "topic": "AI agents", "source_name": "Google Trends US", "rank_no": 1, "source_rank": 1, "source_score": 100, "source_score_label": "Google Trends approximate search traffic", "created_at": "2026-12-02T10:00:00+00:00"}],
            [{"status": "success", "completed_at": "2026-12-02T10:00:00+00:00", "source_summary": {"Google Trends US": {"status": "success"}}}],
            [
                {"region": "US", "topic": "AI agents", "source_name": "Google Trends US", "source_score": 100, "source_score_label": "Google Trends approximate search traffic", "source_rank": 1, "observed_at": "2026-12-02T10:00:00+00:00"},
                {"region": "US", "topic": "AI agents", "source_name": "Google Trends US", "source_score": 50, "source_score_label": "Google Trends approximate search traffic", "source_rank": 3, "observed_at": "2026-12-01T10:00:00+00:00"},
            ],
        ]
        result = read_shared_trends(client)
        item = result["items"][0]
        self.assertEqual(item["growth_pct"], 100.0)
        self.assertEqual(item["rank_change"], 2)
        self.assertEqual(item["previous_source_rank"], 3)
        self.assertEqual(len(item["history"]), 2)
        self.assertTrue(result["growth_series_available"])
        self.assertTrue(result["rank_movement_available"])
        self.assertEqual(result["market_summary"]["US"]["growth_signal_count"], 1)
        self.assertEqual(result["market_summary"]["US"]["rank_movement_signal_count"], 1)

    def test_failed_source_is_marked_stale_and_has_no_growth_rate(self):
        client = Mock()
        client.select.side_effect = [
            [{"region": "KR", "topic": "Old signal", "source_name": "Google Trends KR", "rank_no": 1, "source_score": 90, "source_score_label": "Google Trends approximate search traffic"}],
            [{"status": "partial", "completed_at": "2026-12-02T10:00:00+00:00", "source_summary": {"Google Trends KR": {"status": "failed"}}}],
            [{"region": "KR", "topic": "Old signal", "source_name": "Google Trends KR", "source_score": 45, "source_score_label": "Google Trends approximate search traffic", "observed_at": "2026-12-01T10:00:00+00:00"}],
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
        self.assertEqual(result["global_summary"]["configured_market_count"], 46)
        self.assertEqual(len(result["country_coverage"]), 46)
        self.assertEqual({item["region"] for item in result["country_coverage"]}, set(result["global_summary"]["configured_region_codes"]))
        self.assertTrue(all(item["coverage_status"] == "not_observed" for item in result["country_coverage"]))


class SharedTrendPersistenceTests(unittest.TestCase):
    def test_free_collector_workflow_is_scheduled_and_secret_guarded(self):
        workflow = Path(".github/workflows/nexus-public-trend-collector.yml").read_text(encoding="utf-8")
        self.assertIn('cron: "17 */6 * * *"', workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("NEXUS_SUPABASE_URL", workflow)
        self.assertIn("NEXUS_SUPABASE_SECRET_KEY", workflow)
        self.assertIn("NEXUS_SUPABASE_SERVICE_ROLE_KEY", workflow)
        self.assertIn("from hosted_trend_worker import run_once", workflow)
        self.assertIn("ref: 4ca4f2582852eb2a74728e9cf69f1251b5ae8f51", workflow)
        self.assertIn("No Supabase writes were made", workflow)

    def test_observation_migration_region_constraint_matches_all_collector_markets(self):
        migration = Path("supabase/migrations/20261204142005_nexus_public_trend_observations.sql").read_text(encoding="utf-8")
        constraint = migration.split("region text NOT NULL CHECK (region IN (", 1)[1].split("))", 1)[0]
        allowed_regions = {part.strip().strip("'") for part in constraint.split(",")}
        self.assertEqual(allowed_regions, set(OBSERVATION_REGIONS))
        self.assertEqual(len(allowed_regions), 46)


    def test_persist_period_preserves_provider_rank_in_signals_and_observations(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "radar.db"
            conn = sqlite3.connect(path)
            conn.executescript("""
                CREATE TABLE trend_recommendations (
                    period_type TEXT, region TEXT, rank_no INTEGER, source_rank INTEGER,
                    topic TEXT, matched_channel TEXT, source_name TEXT, source_url TEXT,
                    source_score INTEGER, source_score_label TEXT, growth_pct INTEGER,
                    viral_score INTEGER, ai_reason TEXT, created_at TEXT
                );
                CREATE TABLE radar_scans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    period_type TEXT, status TEXT, started_at TEXT, completed_at TEXT,
                    item_count INTEGER, successful_sources INTEGER, failed_sources INTEGER,
                    source_summary_json TEXT
                );
            """)
            conn.executemany(
                "INSERT INTO trend_recommendations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [
                    ("daily", "KR", 10, 2, "Topic A", "Tech", "Feed KR", None, 80, "points", None, None, None, "2026-12-08T00:00:00"),
                    ("daily", "KR", 20, 1, "Topic B", "Tech", "Feed KR", None, 90, "points", None, None, None, "2026-12-08T00:00:00"),
                ],
            )
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,
                    successful_sources,failed_sources,source_summary_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                ("daily", "success", "2026-12-08T00:00:00", "2026-12-08T00:01:00",
                 2, 1, 0, json.dumps({"Feed KR": {"status": "success"}})),
            )
            conn.commit()
            conn.close()

            admin = Mock()
            self.assertEqual(persist_period(admin, "daily", str(path)), 2)
            signals = admin.upsert_public_trend_signals.call_args.args[0]
            observations = admin.insert_public_trend_observations.call_args.args[0]
            by_topic = {row["topic"]: row for row in signals}
            observation_by_topic = {row["topic"]: row for row in observations}
            self.assertEqual(by_topic["Topic A"]["rank_no"], 10)
            self.assertEqual(by_topic["Topic A"]["source_rank"], 2)
            self.assertEqual(by_topic["Topic B"]["source_rank"], 1)
            self.assertEqual(observation_by_topic["Topic A"]["source_rank"], 2)
            self.assertEqual(observation_by_topic["Topic B"]["source_rank"], 1)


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
                ("daily", "success", "2026-11-28T00:00:00", "2026-11-28T00:01:00", 4, 4, 0, json.dumps({"Feed KR": {"status": "success"}, "Feed CA": {"status": "success"}, "Feed KE": {"status": "success"}, "Feed Global": {"status": "success"}})),
            )
            conn.commit()
            conn.close()

            admin = Mock()
            self.assertEqual(persist_period(admin, "daily", str(path)), 4)
            signal_rows = admin.upsert_public_trend_signals.call_args.args[0]
            self.assertEqual({item["region"] for item in signal_rows}, {"KR", "CA", "KE", "GLOBAL"})
            observation_rows = admin.insert_public_trend_observations.call_args.args[0]
            self.assertEqual([item["region"] for item in observation_rows], ["KR", "CA", "KE"])

    def test_persist_period_publishes_all_rows_beyond_previous_500_row_cap(self):
        total_rows = 750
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
            regions = sorted(OBSERVATION_REGIONS)
            rows = [
                ("daily", regions[index % len(regions)], index + 1, f"Trend {index:04d}",
                 "Feed", None, index, "source points", None, None, None,
                 "2026-12-05T00:00:00")
                for index in range(total_rows)
            ]
            conn.executemany("INSERT INTO trend_recommendations VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", rows)
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,
                    successful_sources,failed_sources,source_summary_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                ("daily", "success", "2026-12-05T00:00:00", "2026-12-05T00:01:00",
                 total_rows, 1, 0, json.dumps({"Feed": {"status": "success"}})),
            )
            conn.commit()
            conn.close()

            admin = Mock()
            self.assertEqual(persist_period(admin, "daily", str(path)), total_rows)
            signal_rows = [
                row
                for call_args in admin.upsert_public_trend_signals.call_args_list
                for row in call_args.args[0]
            ]
            observation_rows = [
                row
                for call_args in admin.insert_public_trend_observations.call_args_list
                for row in call_args.args[0]
            ]
            self.assertEqual(len(signal_rows), total_rows)
            self.assertEqual(len(observation_rows), total_rows)
            self.assertEqual(len({row["topic"] for row in signal_rows}), total_rows)
            self.assertTrue(all(len(call_args.args[0]) <= 50 for call_args in admin.upsert_public_trend_signals.call_args_list))
            self.assertTrue(all(len(call_args.args[0]) <= 50 for call_args in admin.insert_public_trend_observations.call_args_list))

    def test_persist_period_preserves_matched_channel_for_hosted_category_breakdown(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "radar.db"
            conn = sqlite3.connect(path)
            conn.executescript("""
                CREATE TABLE trend_recommendations (
                    period_type TEXT, region TEXT, rank_no INTEGER, topic TEXT,
                    matched_channel TEXT, source_name TEXT, source_url TEXT,
                    source_score INTEGER, source_score_label TEXT, growth_pct INTEGER,
                    viral_score INTEGER, ai_reason TEXT, created_at TEXT
                );
                CREATE TABLE radar_scans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    period_type TEXT, status TEXT, started_at TEXT, completed_at TEXT,
                    item_count INTEGER, successful_sources INTEGER, failed_sources INTEGER,
                    source_summary_json TEXT
                );
            """)
            conn.execute(
                """INSERT INTO trend_recommendations
                   (period_type,region,rank_no,topic,matched_channel,source_name,
                    source_url,source_score,source_score_label,growth_pct,viral_score,
                    ai_reason,created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                ("daily","KR",1,"AI workflow automation","Technology","Feed KR",
                 "https://example.test/ai",88,"source points",None,None,None,
                 "2026-12-06T00:00:00"),
            )
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,
                    successful_sources,failed_sources,source_summary_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                ("daily","success","2026-12-06T00:00:00","2026-12-06T00:01:00",
                 1,1,0,json.dumps({"Feed KR":{"status":"success"}})),
            )
            conn.commit()
            conn.close()

            admin = Mock()
            self.assertEqual(persist_period(admin,"daily",str(path)),1)
            signal = admin.upsert_public_trend_signals.call_args.args[0][0]
            self.assertEqual(signal["matched_channel"],"Technology")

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
            conn.execute("INSERT INTO trend_recommendations VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", ("daily", "KR", 1, "Topic", "Feed", "https://example.test", 10, "source points", None, None, "source rank", "2026-11-28T00:00:00"))
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,
                    successful_sources,failed_sources,source_summary_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                ("daily", "partial", "2026-11-28T00:00:00", "2026-11-28T00:01:00", 1, 1, 1, json.dumps({"Feed": {"status": "success"}, "Broken Feed": {"status": "failed"}})),
            )
            conn.commit()
            conn.close()
            admin = Mock()
            count = persist_period(admin, "daily", str(path))
            self.assertEqual(count, 1)
            payload = admin.upsert_public_trend_signals.call_args.args[0]
            self.assertEqual(payload[0]["topic"], "Topic")
            self.assertEqual(payload[0]["source_url"], "https://example.test/")
            scan = admin.upsert_public_trend_scan.call_args.args[0]
            self.assertEqual(scan["status"], "partial")
            self.assertEqual(scan["source_summary"]["Feed"]["status"], "success")
            observations = admin.insert_public_trend_observations.call_args.args[0]
            self.assertEqual(observations[0]["source_name"], "Feed")
            self.assertIsNone(observations[0]["source_rank"])
            self.assertEqual(observations[0]["observed_at"], "2026-11-28T00:01:00")
            admin.delete_stale_public_trend_signals.assert_called_once_with("daily", "Feed", "2026-11-28T00:00:00")

    def test_persist_period_keeps_current_signals_when_history_table_is_not_deployed(self):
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
            conn.execute("INSERT INTO trend_recommendations VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", ("daily", "KR", 1, "AI agents", "Google Trends KR", "https://example.test", 80, "interest index", None, None, "source rank", "2026-12-03T00:00:00"))
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,
                    successful_sources,failed_sources,source_summary_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                ("daily", "success", "2026-12-03T00:00:00", "2026-12-03T00:01:00", 1, 1, 0, json.dumps({"Google Trends KR": {"status": "success"}})),
            )
            conn.commit()
            conn.close()

            admin = Mock()
            admin.insert_public_trend_observations.side_effect = SupabaseAdminError("not found", 404)
            self.assertEqual(persist_period(admin, "daily", str(path)), 1)
            admin.upsert_public_trend_signals.assert_called_once()
            admin.upsert_public_trend_scan.assert_called_once()
            admin.delete_stale_public_trend_signals.assert_called_once_with("daily", "Google Trends KR", "2026-12-03T00:00:00")

    def test_run_once_honors_configured_persistent_database_path(self):
        import os
        from unittest.mock import patch
        import hosted_trend_worker as worker

        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "persistent" / "radar.db")
            scanner = Mock()
            admin = Mock()
            with patch.dict(os.environ, {"NEXUS_TREND_RADAR_DB_PATH": path}), patch.object(worker.trend_radar, "DB_PATH", "default.db"), patch.object(worker, "persist_period", return_value=4) as persist:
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
            conn.execute("INSERT INTO radar_scans (period_type,status,started_at,source_summary_json) VALUES (?,?,?,?)", ("daily", "running", "2026-11-28T00:00:00", "{}"))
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
                            ("daily", "failed", "2026-11-28T00:00:00", "2026-11-28T00:01:00", 0, 0, 5, json.dumps({"scan_error": "TimeoutError"})),
                        )
                        conn.commit()
                        raise TimeoutError("temporary feed failure")
                    conn.execute(
                        """INSERT INTO radar_scans
                           (period_type,status,started_at,completed_at,item_count,
                            successful_sources,failed_sources,source_summary_json)
                           VALUES (?,?,?,?,?,?,?,?)""",
                        ("weekly", "success", "2026-11-28T00:02:00", "2026-11-28T00:03:00", 2, 5, 0, "{}"),
                    )
                    conn.commit()
                finally:
                    conn.close()

            admin = Mock()
            with patch.dict(os.environ, {}, clear=True), patch.object(worker.trend_radar, "DB_PATH", str(path)):
                with self.assertRaisesRegex(RuntimeError, "daily scan"):
                    worker.run_once(admin=admin, scanner=scanner, db_path=str(path))

            self.assertEqual([call.args[0]["status"] for call in admin.upsert_public_trend_scan.call_args_list], ["failed", "success"])
            self.assertEqual(admin.upsert_public_trend_scan.call_args_list[0].args[0]["failed_sources"], 5)

    def test_persist_period_sanitizes_source_urls_before_upsert_and_history(self):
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
                ("daily", "KR", 1, "Safe", "Feed Safe", "https://example.test/safe", 10, "points", None, None, None, "2026-12-03T00:00:00"),
                ("daily", "KR", 2, "Credentialed", "Feed Credentials", "https://user:pass@example.test/story", 9, "points", None, None, None, "2026-12-03T00:00:00"),
                ("daily", "KR", 3, "Malformed", "Feed Malformed", "https://example.test/story ", 8, "points", None, None, None, "2026-12-03T00:00:00"),
            ]
            conn.executemany("INSERT INTO trend_recommendations VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", rows)
            source_summary = {name: {"status": "success"} for name in ("Feed Safe", "Feed Credentials", "Feed Malformed")}
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,
                    successful_sources,failed_sources,source_summary_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                ("daily", "success", "2026-12-03T00:00:00", "2026-12-03T00:01:00", 3, 3, 0, json.dumps(source_summary)),
            )
            conn.commit()
            conn.close()

            admin = Mock()
            self.assertEqual(persist_period(admin, "daily", str(path)), 3)
            signals = admin.upsert_public_trend_signals.call_args.args[0]
            by_topic = {item["topic"]: item["source_url"] for item in signals}
            self.assertEqual(by_topic["Safe"], "https://example.test/safe")
            self.assertIsNone(by_topic["Credentialed"])
            self.assertIsNone(by_topic["Malformed"])
            observations = admin.insert_public_trend_observations.call_args.args[0]
            history_by_topic = {item["topic"]: item["source_url"] for item in observations}
            self.assertEqual(history_by_topic, by_topic)

    def test_persist_period_rejects_unknown_period(self):
        with self.assertRaises(ValueError):
            persist_period(Mock(), "monthly", "unused.db")


    def test_reader_preserves_persisted_category_for_global_intelligence(self):
        client = Mock()
        client.select.side_effect = [
            [{
                "region": "KR", "rank_no": 1, "topic": "AI agent launch",
                "matched_channel": "Future Leak", "source_name": "Google Trends KR",
                "source_url": "https://example.test/trend", "source_score": 81,
                "source_score_label": "Google Trends index", "created_at": "2026-12-06T00:00:00",
            }],
            [{
                "status": "success", "completed_at": "2026-12-06T00:01:00",
                "source_summary": {"Google Trends KR": {"region": "KR", "status": "success"}},
            }],
            [],
        ]

        result = read_shared_trends(client, limit=10)

        projection = client.select.call_args_list[0].args[1]["select"].split(",")
        self.assertIn("matched_channel", projection)
        self.assertEqual(result["items"][0]["matched_channel"], "Future Leak")
        self.assertEqual(result["category_summary"], [{
            "category": "Future Leak", "signal_count": 1, "market_count": 1,
            "source_count": 1, "regions": ["KR"],
        }])


if __name__ == "__main__":
    unittest.main()
