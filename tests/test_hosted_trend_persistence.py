import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from hosted_trend_store import read_shared_trends
from hosted_trend_worker import OBSERVATION_REGIONS, persist_period
from supabase_admin import SupabaseAdminError
from supabase_rest import SupabaseRestError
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
        # 2027-01-02: the weekly view reads the daily snapshot (the separate weekly copy was removed)
        self.assertEqual(client.select.call_args_list[0].args[1]["period_type"], "eq.daily")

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
        self.assertEqual(result["global_summary"]["configured_market_count"], 46)
        self.assertEqual(len(result["country_coverage"]), 46)
        self.assertEqual(
            {item["region"] for item in result["country_coverage"]},
            set(result["global_summary"]["configured_region_codes"]),
        )
        self.assertTrue(all(item["coverage_status"] == "not_observed" for item in result["country_coverage"]))


    def test_reader_falls_back_to_legacy_projection_only_for_missing_identity_columns(self):
        client = Mock()
        client.select.side_effect = [
            SupabaseRestError(400, "column canonical_topic_id does not exist", provider_code="42703"),
            [],
            [],
            SupabaseRestError(400, "column canonical_topic_id does not exist", provider_code="PGRST204"),
            [],
        ]
        result = read_shared_trends(client)
        self.assertEqual(result["items"], [])
        self.assertFalse(result["canonical_identity_metadata_available"])
        self.assertEqual(client.select.call_count, 5)
        signal_fallback = client.select.call_args_list[1].args[1]
        observation_fallback = client.select.call_args_list[4].args[1]
        self.assertNotIn("canonical_topic_id", signal_fallback["select"])
        self.assertNotIn("canonical_topic_id", observation_fallback["select"])

    def test_reader_does_not_hide_unrelated_postgrest_bad_request(self):
        client = Mock()
        error = SupabaseRestError(
            400, "invalid filter syntax", provider_code="PGRST100"
        )
        client.select.side_effect = error
        with self.assertRaises(SupabaseRestError) as raised:
            read_shared_trends(client)
        self.assertIs(raised.exception, error)
        client.select.assert_called_once()


class SharedTrendPersistenceTests(unittest.TestCase):
    def test_free_collector_workflow_is_scheduled_and_secret_guarded(self):
        workflow = Path(".github/workflows/nexus-public-trend-collector.yml").read_text(encoding="utf-8")
        self.assertIn('cron: "17 */6 * * *"', workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("NEXUS_SUPABASE_URL", workflow)
        self.assertIn("NEXUS_SUPABASE_SECRET_KEY", workflow)
        self.assertIn("NEXUS_SUPABASE_SERVICE_ROLE_KEY", workflow)
        self.assertIn("from hosted_trend_worker import run_once", workflow)
        self.assertIn("No Supabase writes were made", workflow)

    def test_free_collector_workflow_runs_current_main_with_youtube_discovery(self):
        workflow = Path(".github/workflows/nexus-public-trend-collector.yml").read_text(encoding="utf-8")
        self.assertIn("ref: main", workflow)
        self.assertNotIn("7c163046ff00d874b681ac923f2f78d5dae6184f", workflow)
        self.assertIn('NEXUS_YOUTUBE_SHORTS_DISCOVERY_ENABLED: "true"', workflow)
        self.assertIn("secrets.NEXUS_YOUTUBE_DATA_API_KEY", workflow)

    def _workflow_step(self, workflow: str, name: str) -> str:
        start = workflow.index("      - name: " + name)
        next_step = workflow.find("\n      - name: ", start + 1)
        return workflow[start:next_step if next_step != -1 else len(workflow)]

    def test_free_collector_workflow_adds_morning_slots_and_runs_per_day(self):
        workflow = Path(".github/workflows/nexus-public-trend-collector.yml").read_text(encoding="utf-8")
        # 06:05 KST first pass + 06:35 KST retry before the 07:00 morning radar.
        self.assertIn('cron: "5 21 * * *"', workflow)
        self.assertIn('cron: "35 21 * * *"', workflow)
        self.assertIn('cron: "17 */6 * * *"', workflow)
        self.assertIn('NEXUS_TREND_RUNS_PER_DAY: "6"', workflow)

    def test_push_dry_run_never_enables_youtube_quota(self):
        workflow = Path(".github/workflows/nexus-public-trend-collector.yml").read_text(encoding="utf-8")
        # The job-level flag stays true for scheduled/workflow_dispatch collection...
        self.assertIn('      NEXUS_YOUTUBE_SHORTS_DISCOVERY_ENABLED: "true"', workflow)
        # ...but the push validation dry-run overrides it and clears the API key so
        # a push can never spend search.list (100 units) or chart (1 unit) quota.
        dry_run = self._workflow_step(workflow, "Dry-run public feed scan without Supabase writes")
        self.assertIn('NEXUS_YOUTUBE_SHORTS_DISCOVERY_ENABLED: "false"', dry_run)
        self.assertIn('NEXUS_YOUTUBE_DATA_API_KEY: ""', dry_run)
        self.assertEqual(dry_run.count("NEXUS_YOUTUBE_SHORTS_DISCOVERY_ENABLED"), 1)

    def test_schedule_run_skips_collection_when_daily_data_is_fresh(self):
        workflow = Path(".github/workflows/nexus-public-trend-collector.yml").read_text(encoding="utf-8")
        freshness = self._workflow_step(workflow, "Check latest daily trend freshness")
        self.assertIn("id: freshness", freshness)
        self.assertIn("github.event_name == 'schedule'", freshness)
        self.assertIn('NEXUS_TREND_FRESHNESS_MINUTES: "75"', freshness)
        self.assertIn("is_daily_collection_fresh", freshness)
        collect = self._workflow_step(workflow, "Collect and publish daily and weekly public trends")
        self.assertIn("steps.config.outputs.configured == 'true'", collect)
        self.assertIn("steps.freshness.outputs.fresh != 'true'", collect)

    def test_freshness_guard_window_is_75_minutes(self):
        import os
        from datetime import datetime, timezone
        import hosted_trend_worker as worker

        now = datetime(2026, 12, 29, 6, 35, tzinfo=timezone.utc)
        admin = Mock()
        with patch.dict(os.environ, {}, clear=True):
            admin.latest_public_trend_signal_created_at.return_value = "2026-12-29T06:00:00+00:00"  # 35m
            self.assertTrue(worker.is_daily_collection_fresh(admin, now=now))
            admin.latest_public_trend_signal_created_at.return_value = "2026-12-29T05:00:00+00:00"  # 95m
            self.assertFalse(worker.is_daily_collection_fresh(admin, now=now))
            admin.latest_public_trend_signal_created_at.return_value = None
            self.assertFalse(worker.is_daily_collection_fresh(admin, now=now))
            admin.latest_public_trend_signal_created_at.side_effect = RuntimeError("db down")
            self.assertFalse(worker.is_daily_collection_fresh(admin, now=now))

    def test_run_once_warns_failed_source_names(self):
        import contextlib
        import io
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
            summary = {
                "Google News KR": {"status": "success"},
                "YouTube shortsSearch KR": {"status": "failed", "error": "HTTPError_403"},
                "YouTube KR차트 Comedy": {"status": "failed", "error": "HTTPError_500"},
            }
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,
                    successful_sources,failed_sources,source_summary_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                ("daily", "partial", "2026-12-29T06:05:00", "2026-12-29T06:06:00",
                 10, 1, 2, json.dumps(summary)),
            )
            conn.commit()
            conn.close()

            admin = Mock()
            out = io.StringIO()
            with patch.dict(os.environ, {}, clear=True), \
                 patch.object(worker, "persist_period", return_value=0), \
                 contextlib.redirect_stdout(out):
                worker.run_once(admin=admin, scanner=Mock(), db_path=str(path))
        printed = out.getvalue()
        self.assertIn("::warning title=NEXUS collector source failures::", printed)
        self.assertIn("YouTube shortsSearch KR", printed)
        self.assertIn("YouTube KR차트 Comedy", printed)
        self.assertNotIn("Google News KR", printed)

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
                ("daily", "CA", 2, "Canada topic", "Feed CA", "http://example.test/ca", 15, "points", None, None, None, "2026-11-28T00:00:00"),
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
            self.assertIsNone(next(item for item in signal_rows if item["region"] == "CA")["source_url"])
            observation_rows = admin.insert_public_trend_observations.call_args.args[0]
            self.assertEqual([item["region"] for item in observation_rows], ["KR", "CA", "KE"])
            self.assertIsNone(next(item for item in observation_rows if item["region"] == "CA")["source_url"])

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
            self.assertRegex(scan["updated_at"], r"^\d{4}-\d{2}-\d{2}T")
            self.assertEqual(scan["source_summary"]["Feed"]["status"], "success")
            observations = admin.insert_public_trend_observations.call_args.args[0]
            self.assertEqual(observations[0]["source_name"], "Feed")
            self.assertEqual(observations[0]["source_rank"], 1)
            self.assertEqual(observations[0]["observed_at"], "2026-11-28T00:01:00")
            admin.delete_stale_public_trend_signals.assert_called_once_with(
                "daily", "Feed", "2026-11-28T00:00:00"
            )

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
            conn.execute(
                "INSERT INTO trend_recommendations VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                ("daily", "KR", 1, "AI agents", "Google Trends KR", "https://example.test",
                 80, "interest index", None, None, "source rank", "2026-12-03T00:00:00"),
            )
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,
                    successful_sources,failed_sources,source_summary_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                ("daily", "success", "2026-12-03T00:00:00", "2026-12-03T00:01:00",
                 1, 1, 0, json.dumps({"Google Trends KR": {"status": "success"}})),
            )
            conn.commit()
            conn.close()

            admin = Mock()
            admin.insert_public_trend_observations.side_effect = SupabaseAdminError("not found", 404)
            self.assertEqual(persist_period(admin, "daily", str(path)), 1)
            admin.upsert_public_trend_signals.assert_called_once()
            admin.upsert_public_trend_scan.assert_called_once()
            admin.delete_stale_public_trend_signals.assert_called_once_with(
                "daily", "Google Trends KR", "2026-12-03T00:00:00"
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
                # Only the daily snapshot is collected now; the weekly pass duplicated it 1:1.
                self.assertEqual(result, {"daily": 4})
                self.assertEqual([call.args[0] for call in scanner.call_args_list], ["daily"])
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
                ["failed"],
            )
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
            source_summary = {
                name: {"status": "success"}
                for name in ("Feed Safe", "Feed Credentials", "Feed Malformed")
            }
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,
                    successful_sources,failed_sources,source_summary_json)
                   VALUES (?,?,?,?,?,?,?,?)""",
                ("daily", "success", "2026-12-03T00:00:00", "2026-12-03T00:01:00",
                 3, 3, 0, json.dumps(source_summary)),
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

    def test_persist_period_syncs_only_human_verified_identity_to_signal_and_history(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "radar.db"
            conn = sqlite3.connect(path)
            conn.executescript("""
                CREATE TABLE trend_recommendations (
                    period_type TEXT, region TEXT, rank_no INTEGER, topic TEXT,
                    source_name TEXT, source_url TEXT, source_score INTEGER,
                    source_score_label TEXT, growth_pct INTEGER, viral_score INTEGER,
                    ai_reason TEXT, created_at TEXT, canonical_topic_id TEXT,
                    canonical_topic_label TEXT, canonical_topic_language TEXT,
                    canonical_topic_match_method TEXT, canonical_topic_evidence TEXT,
                    canonical_topic_evidence_url TEXT
                );
                CREATE TABLE radar_scans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, period_type TEXT, status TEXT,
                    started_at TEXT, completed_at TEXT, item_count INTEGER,
                    successful_sources INTEGER, failed_sources INTEGER, source_summary_json TEXT
                );
            """)
            conn.execute(
                """INSERT INTO trend_recommendations
                   (period_type,region,rank_no,topic,source_name,source_url,created_at,
                    canonical_topic_id,canonical_topic_label,canonical_topic_language,
                    canonical_topic_match_method,canonical_topic_evidence,canonical_topic_evidence_url)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                ("daily","KR",1,"인공지능 에이전트","Feed KR","https://example.kr/story",
                 "2026-12-09T00:00:00","nexus:ai-agent","AI agent","ko","human_verified",
                 "Human checked both localized source contexts","https://example.kr/story"),
            )
            conn.execute(
                """INSERT INTO radar_scans
                   (period_type,status,started_at,completed_at,item_count,successful_sources,
                    failed_sources,source_summary_json) VALUES (?,?,?,?,?,?,?,?)""",
                ("daily","success","2026-12-09T00:00:00","2026-12-09T00:01:00",
                 1,1,0,json.dumps({"Feed KR":{"status":"success"}})),
            )
            conn.commit()
            conn.close()
            admin = Mock()
            self.assertEqual(persist_period(admin,"daily",str(path)),1)
            signal = admin.upsert_public_trend_signals.call_args.args[0][0]
            observation = admin.insert_public_trend_observations.call_args.args[0][0]
            self.assertEqual(signal["canonical_topic_id"],"nexus:ai-agent")
            self.assertEqual(signal["canonical_topic_match_method"],"human_verified")
            self.assertEqual(observation["canonical_topic_language"],"ko")
            self.assertEqual(observation["canonical_topic_evidence_url"],"https://example.kr/story")

    def test_persist_period_rejects_unknown_period(self):
        with self.assertRaises(ValueError):
            persist_period(Mock(), "monthly", "unused.db")


class HostedTrendWorkerStorageTests(unittest.TestCase):
    def test_enabled_worker_refuses_unmounted_ephemeral_storage_before_connecting(self):
        import os
        import hosted_trend_worker as worker

        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "studio_data.db")
            with patch.dict(os.environ, {
                "NEXUS_TREND_WORKER_ENABLED": "true",
                "NEXUS_TREND_RADAR_DB_PATH": path,
            }, clear=True), patch.object(os.path, "ismount", return_value=False), patch.object(worker, "SupabaseAdminRestClient") as admin_factory:
                with self.assertRaisesRegex(RuntimeError, "not a mounted volume"):
                    worker.run_worker()
            admin_factory.assert_not_called()

    def test_enabled_worker_requires_absolute_database_path(self):
        import os
        import hosted_trend_worker as worker

        with patch.dict(os.environ, {
            "NEXUS_TREND_WORKER_ENABLED": "true",
            "NEXUS_TREND_RADAR_DB_PATH": "data/studio_data.db",
        }, clear=True):
            with self.assertRaisesRegex(RuntimeError, "absolute NEXUS_TREND_RADAR_DB_PATH"):
                worker._require_persistent_storage()

    def test_disabled_worker_does_not_require_storage_or_connect_supabase(self):
        import os
        import hosted_trend_worker as worker

        with patch.dict(os.environ, {"NEXUS_TREND_WORKER_ENABLED": "false"}, clear=True), patch.object(worker, "SupabaseAdminRestClient") as admin_factory:
            worker.run_worker()
        admin_factory.assert_not_called()

    def test_storage_preflight_accepts_existing_mounted_writable_volume(self):
        import os
        import hosted_trend_worker as worker

        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "studio_data.db")
            with patch.dict(os.environ, {"NEXUS_TREND_RADAR_DB_PATH": path}, clear=True), patch.object(os.path, "ismount", return_value=True):
                self.assertEqual(worker._require_persistent_storage(), path)

if __name__ == "__main__":
    unittest.main()
