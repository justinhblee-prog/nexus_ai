import json
import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import trend_radar


class TrendRadarSmokeTests(unittest.TestCase):
    def setUp(self):
        # These source-count tests isolate the legacy RSS/HN feed inventory.
        # The KR 검색·쇼핑 source (live Google Trends KR + curated fallback) has
        # its own dedicated coverage in tests/test_kr_search_shopping.py.
        kr_patch = patch.object(
            trend_radar, "fetch_kr_search_shopping_snapshot",
            return_value={"items": [], "sources": {}},
        )
        kr_patch.start()
        self.addCleanup(kr_patch.stop)
        # 2026-12-19: keep legacy RSS/HN source-count tests offline from the new
        # public SNS/community and YouTube Shorts search adapters.
        social_patch = patch.object(
            trend_radar, "fetch_social_viral_snapshot",
            return_value={"items": [], "sources": {}},
        )
        social_patch.start()
        self.addCleanup(social_patch.stop)
        viral_patch = patch.object(
            trend_radar, "fetch_market_viral_search",
            return_value=([], None),
        )
        viral_patch.start()
        self.addCleanup(viral_patch.stop)
        # 2026-12-29: KR category charts are part of the same opt-in YouTube
        # block; keep the legacy RSS/HN source-count tests offline from them.
        chart_patch = patch.object(
            trend_radar, "fetch_market_category_chart",
            return_value=([], None),
        )
        chart_patch.start()
        self.addCleanup(chart_patch.stop)

    def test_on_demand_snapshot_uses_free_sources_and_caches_without_database_writes(self):
        trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()
        calls = []
        def fake_parse(geo, label, url):
            calls.append(label)
            score = 120000 if label.startswith("Google Trends") else None
            return ([(geo, label + " topic", label, "https://example.test/" + label.lower().replace(" ", "-"), score)], None)
        try:
            with patch.object(trend_radar, "_parse_rss_safe", side_effect=fake_parse), \
                 patch.object(trend_radar, "_fetch_hn", return_value=([("US", "HN top story", "Hacker News", "https://news.ycombinator.com/item?id=1", 42)], None)), \
                 patch.object(trend_radar, "init_radar_db", side_effect=AssertionError("on-demand snapshot must not write SQLite")):
                result = trend_radar.fetch_public_trend_snapshot("daily")
                cached = trend_radar.fetch_public_trend_snapshot("daily")
        finally:
            trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()
        self.assertEqual(result["scope"], "on_demand_public_feeds")
        self.assertEqual(result["scan"]["status"], "success")
        self.assertEqual(result["scan"]["successful_sources"], len(trend_radar.RSS_FEEDS) + 1)
        self.assertEqual(result["market_summary"]["KR"]["source_count"], 2)
        self.assertEqual(result["market_summary"]["KR"]["fresh_signal_count"], 2)
        self.assertEqual(result["market_summary"]["US"]["fresh_signal_count"], 2)
        self.assertEqual(result["market_summary"]["US"]["source_count"], 2)
        hn_item = next(item for item in result["items"] if item["source_name"] == "Hacker News")
        self.assertEqual(hn_item["region"], "GLOBAL")
        google_trends = next(item for item in result["items"] if item["source_name"] == "Google Trends KR")
        self.assertEqual(google_trends["source_score"], 120000)
        self.assertEqual(google_trends["source_score_label"], "Google Trends approximate search traffic")
        self.assertFalse(result["growth_series_available"])
        self.assertEqual(cached["items"], result["items"])
        self.assertEqual(len(calls), len(trend_radar.RSS_FEEDS))

    def test_successful_empty_on_demand_feeds_are_not_reported_as_source_failures(self):
        trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()
        feeds = (
            ("KR", "Google News KR", "https://example.test/kr"),
            ("US", "Google News US", "https://example.test/us"),
        )
        parse_calls = []
        try:
            with patch.object(trend_radar, "RSS_FEEDS", feeds), \
                 patch.object(trend_radar, "_parse_rss_safe", side_effect=lambda *args: (parse_calls.append(args[1]) or ([], None))), \
                 patch.object(trend_radar, "_fetch_hn", return_value=([], None)) as hn_fetch:
                result = trend_radar.fetch_public_trend_snapshot("weekly")
                cached = trend_radar.fetch_public_trend_snapshot("weekly")
        finally:
            trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()

        self.assertEqual(result["scan"]["status"], "success")
        self.assertEqual(result["scan"]["successful_sources"], 3)
        self.assertEqual(result["scan"]["failed_sources"], 0)
        self.assertFalse(result["available"])
        self.assertEqual(cached["scan"], result["scan"])
        self.assertEqual(parse_calls, ["Google News KR", "Google News US"])
        hn_fetch.assert_called_once_with()
        self.assertEqual(result["market_summary"]["KR"]["coverage_status"], "scanned_no_signals")
        self.assertEqual(result["market_summary"]["US"]["coverage_status"], "scanned_no_signals")
        self.assertEqual(result["market_summary"]["KR"]["failed_source_count"], 0)
        self.assertTrue(all(
            source["status"] == "success"
            for source in result["scan"]["source_summary"].values()
        ))

    def test_failed_on_demand_snapshot_is_not_cached(self):
        trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()
        try:
            with patch.object(trend_radar, "_parse_rss_safe", return_value=([], "timeout")), \
                 patch.object(trend_radar, "_fetch_hn", return_value=([], "timeout")):
                result = trend_radar.fetch_public_trend_snapshot("weekly")
            self.assertEqual(result["scan"]["status"], "failed")
            self.assertFalse(result["available"])
            self.assertNotIn("weekly", trend_radar._PUBLIC_SNAPSHOT_CACHE)
        finally:
            trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()

    def test_database_initializes_required_tables(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            nested_database_dir = os.path.join(directory, "mounted-volume", "nexus")
            trend_radar.DB_PATH = os.path.join(nested_database_dir, "studio_data.db")
            try:
                self.assertFalse(os.path.exists(nested_database_dir))
                connection = trend_radar.init_radar_db()
                try:
                    self.assertTrue(os.path.isdir(nested_database_dir))
                    tables = {
                        row[0]
                        for row in connection.execute(
                            "SELECT name FROM sqlite_master WHERE type='table'"
                        )
                    }
                    self.assertIn("trend_recommendations", tables)
                    self.assertIn("auto_produced_topics", tables)
                    self.assertIn("source_health", tables)
                    self.assertIn("radar_scans", tables)
                    columns = {row[1] for row in connection.execute("PRAGMA table_info(trend_recommendations)")}
                    self.assertIn("canonical_topic_id", columns)
                    self.assertIn("canonical_topic_evidence_url", columns)
                finally:
                    connection.close()
            finally:
                trend_radar.DB_PATH = previous_path

    def test_source_health_tracks_success_and_consecutive_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            try:
                connection = trend_radar.init_radar_db()
                try:
                    trend_radar.record_source_health(
                        connection, "KR", "Google News KR", "https://example.test/rss",
                        success=True, item_count=5, now="2026-11-26T10:00:00",
                    )
                    trend_radar.record_source_health(
                        connection, "KR", "Google News KR", "https://example.test/rss",
                        success=False, item_count=0, error="timeout", now="2026-11-26T10:05:00",
                    )
                    trend_radar.record_source_health(
                        connection, "KR", "Google News KR", "https://example.test/rss",
                        success=False, item_count=0, error="timeout", now="2026-11-26T10:10:00",
                    )
                    row = connection.execute(
                        "SELECT last_status, last_success_at, consecutive_failures, last_error FROM source_health WHERE source_name=?",
                        ("Google News KR",),
                    ).fetchone()
                finally:
                    connection.close()
            finally:
                trend_radar.DB_PATH = previous_path
        self.assertEqual(row[0], "failed")
        self.assertEqual(row[1], "2026-11-26T10:00:00")
        self.assertEqual(row[2], 2)
        self.assertEqual(row[3], "timeout")

    def test_source_health_and_scan_status_redact_inline_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            try:
                connection = trend_radar.init_radar_db()
                try:
                    secret_error = (
                        "provider failed Authorization: Bearer source-health-secret "
                        "access_token=scan-token-secret"
                    )
                    trend_radar.record_source_health(
                        connection, "KR", "Google News KR", "https://example.test/rss",
                        success=False, item_count=0, error=secret_error,
                        now="2026-11-26T10:00:00",
                    )
                    connection.execute(
                        """INSERT INTO radar_scans
                           (period_type, started_at, status, source_summary_json)
                           VALUES (?, ?, ?, ?)""",
                        (
                            "daily", "2026-11-26T10:00:00", "partial",
                            json.dumps({"Google News KR": {"status": "failed", "error": secret_error}}),
                        ),
                    )
                    connection.commit()
                finally:
                    connection.close()
                health = trend_radar.get_source_health()
                scan = trend_radar.get_scan_status("daily")
            finally:
                trend_radar.DB_PATH = previous_path

        self.assertEqual(len(health), 1)
        for exposed in (health[0]["last_error"], scan["source_summary"]["Google News KR"]["error"]):
            self.assertNotIn("source-health-secret", exposed)
            self.assertNotIn("scan-token-secret", exposed)
            self.assertTrue("[REDACTED]" in exposed)

    def test_channel_matching_is_deterministic(self):
        self.assertEqual(trend_radar.match_ch("an ordinary story"), "Brain Glitch")
        self.assertEqual(
            trend_radar.match_ch("AI chip breakthrough"),
            trend_radar.match_ch("AI chip breakthrough"),
        )

    def test_scan_persists_per_source_health_even_when_one_feed_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            try:
                def fake_parse(geo, label, url):
                    if label == "Google News JP":
                        return [], "timeout"
                    item = (geo, f"{label} headline", label, f"https://example.test/{geo.lower()}", None)
                    return [item], None

                with patch.object(trend_radar, "_fetch_hn", return_value=(
                    [("US", "HN headline", "Hacker News", "https://news.ycombinator.com/", 25)], None
                )), patch.object(trend_radar, "_parse_rss_safe", side_effect=fake_parse):
                    items = trend_radar.scan_global_trends("daily")

                connection = trend_radar.init_radar_db()
                try:
                    health = {
                        row[0]: (row[1], row[2], row[3])
                        for row in connection.execute(
                            "SELECT source_name, last_status, item_count, consecutive_failures FROM source_health"
                        )
                    }
                    scan = trend_radar.get_scan_status("daily")
                finally:
                    connection.close()
            finally:
                trend_radar.DB_PATH = previous_path
        self.assertEqual(len(items), len(trend_radar.RSS_FEEDS))
        self.assertEqual(len(health), len(trend_radar.RSS_FEEDS) + 1)
        self.assertEqual(health["Google News JP"], ("failed", 0, 1))
        self.assertEqual(health["Google News KR"], ("success", 1, 0))
        self.assertEqual(health["Hacker News"], ("success", 1, 0))
        self.assertEqual(scan["status"], "partial")
        self.assertEqual(scan["successful_sources"], len(trend_radar.RSS_FEEDS))
        self.assertEqual(scan["failed_sources"], 1)

    def test_opt_in_youtube_shorts_signals_are_persisted_with_interest_and_safety_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            videos = [
                {"region": "US", "topic": "Funny cat video", "source_name": "YouTube mostPopular",
                 "source_url": "https://www.youtube.com/watch?v=short123", "source_rank": 1,
                 "source_score": 1200, "source_score_label": "YouTube public video views",
                 "video_performance_evidence": True, "video_format_verified": False},
                {"region": "US", "topic": "Murder investigation update", "source_name": "YouTube mostPopular",
                 "source_url": "https://www.youtube.com/watch?v=crime123", "source_rank": 2,
                 "source_score": 900, "source_score_label": "YouTube public video views",
                 "video_performance_evidence": True, "video_format_verified": False},
            ]
            feeds = (("US", "Google News US", "https://example.test/us"),)
            try:
                with patch.dict(os.environ, {
                    "NEXUS_YOUTUBE_SHORTS_DISCOVERY_ENABLED": "true",
                    "NEXUS_YOUTUBE_DATA_API_KEY": "test-key",
                    "NEXUS_YOUTUBE_SHORTS_DISCOVERY_MARKETS": "US",
                    "NEXUS_YOUTUBE_SHORTS_MARKETS_PER_SCAN": "1",
                }), \
                     patch.object(trend_radar, "RSS_FEEDS", feeds), \
                     patch.object(trend_radar, "_fetch_hn", return_value=([], None)), \
                     patch.object(trend_radar, "_parse_rss_safe", return_value=([], None)), \
                     patch.object(trend_radar, "fetch_market_shorts", return_value=(videos, None)) as fetch:
                    items = trend_radar.scan_global_trends("daily")
                connection = trend_radar.init_radar_db()
                try:
                    stored = connection.execute(
                        "SELECT topic, matched_channel, ai_reason, source_name FROM trend_recommendations WHERE source_name LIKE ? ORDER BY rank_no",
                        ("YouTube mostPopular%",),
                    ).fetchall()
                    health = connection.execute(
                        "SELECT last_status, item_count FROM source_health WHERE source_name=?",
                        ("YouTube mostPopular US",),
                    ).fetchone()
                    scan = trend_radar.get_scan_status("daily")
                finally:
                    connection.close()
            finally:
                trend_radar.DB_PATH = previous_path
        fetch.assert_called_once_with("US")
        self.assertEqual(len([item for item in items if item["source_name"].startswith("YouTube mostPopular")]), 2)
        self.assertEqual([(row[0], row[1]) for row in stored], [
            ("Funny cat video", "animals_nature"),
            ("Murder investigation update", "public_interest"),
        ])
        self.assertIn("Shorts 형식 검증", stored[0][2])
        self.assertIn("일반 Shorts 소재 추천에서 제외", stored[1][2])
        self.assertEqual(tuple(health), ("success", 2))
        self.assertEqual(scan["status"], "success")
        self.assertEqual(scan["source_summary"]["YouTube mostPopular US"]["item_count"], 2)

    def test_google_trends_rss_traffic_is_preserved_as_native_source_metric(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            try:
                xml = b'''<rss xmlns:ht="https://trends.google.com/trending/rss"><channel><item><title>AI Agents</title><link>https://trends.google.com/trends/explore?q=AI</link><ht:approx_traffic>100K+</ht:approx_traffic></item></channel></rss>'''
                class Response:
                    content = xml
                    def raise_for_status(self):
                        return None
                with patch.object(trend_radar.requests, "get", return_value=Response()):
                    items, error = trend_radar._parse_rss_safe("US", "Google Trends US", "https://trends.google.com/trending/rss?geo=US")
            finally:
                trend_radar.DB_PATH = previous_path
        self.assertIsNone(error)
        self.assertEqual(items[0][1], "AI Agents")
        self.assertEqual(items[0][4], 100000)

    def test_rss_parser_rejects_credentialed_or_malformed_article_links(self):
        xml = b"""<rss><channel>
          <item><title>Safe story</title><link>https://example.test/safe</link></item>
          <item><title>Credentialed story</title><link>https://user:pass@example.test/story</link></item>
          <item><title>Malformed story</title><link>https://example.test:99999/story</link></item>
        </channel></rss>"""
        class Response:
            content = xml
            def raise_for_status(self):
                return None
        with patch.object(trend_radar.requests, "get", return_value=Response()):
            items, error = trend_radar._parse_rss_safe(
                "KR", "Google News KR", "https://news.google.com/rss?hl=ko-KR"
            )
        self.assertIsNone(error)
        self.assertEqual([item[1] for item in items], ["Safe story", "Credentialed story", "Malformed story"])
        self.assertEqual(items[0][3], "https://example.test/safe")
        self.assertIsNone(items[1][3])
        self.assertIsNone(items[2][3])

    def test_hacker_news_story_url_falls_back_when_provider_url_is_unsafe(self):
        class Response:
            def __init__(self, payload):
                self.payload = payload
            def raise_for_status(self):
                return None
            def json(self):
                return self.payload
        def fake_get(url, **kwargs):
            if url == trend_radar.HN_TOP_STORIES_URL:
                return Response([123])
            return Response({
                "title": "Unsafe HN story",
                "url": "https://user:pass@attacker.test/story",
                "score": 17,
            })
        with patch.object(trend_radar.requests, "get", side_effect=fake_get):
            items, error = trend_radar._fetch_hn()
        self.assertIsNone(error)
        self.assertEqual(items[0][0], "GLOBAL")
        self.assertEqual(items[0][3], "https://news.ycombinator.com/item?id=123")

    def test_source_scores_keep_native_units_and_never_create_global_viral_rank(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            try:
                with patch.object(trend_radar, "_fetch_hn", return_value=(
                    [("US", "HN story", "Hacker News", "https://news.ycombinator.com/item?id=1", 37)], None
                )), patch.object(trend_radar, "_parse_rss_safe", return_value=(
                    [("KR", "RSS story", "Google News KR", "https://example.test/rss", None)], None
                )):
                    trend_radar.scan_global_trends("daily")
                conn = trend_radar.init_radar_db()
                conn.row_factory = sqlite3.Row
                try:
                    rows = [dict(row) for row in conn.execute(
                        """SELECT source_name, region, source_score, source_score_label, viral_score,
                                  is_global_top10, source_rank
                           FROM trend_recommendations WHERE period_type='daily'"""
                    )]
                finally:
                    conn.close()
            finally:
                trend_radar.DB_PATH = previous_path
        hn = next(row for row in rows if row["source_name"] == "Hacker News")
        rss = next(row for row in rows if row["source_name"] == "Google News KR")
        self.assertEqual(hn["region"], "GLOBAL")
        self.assertEqual(hn["source_score"], 37)
        self.assertEqual(hn["source_score_label"], "Hacker News points")
        self.assertIsNone(hn["viral_score"])
        self.assertIsNone(rss["source_score"])
        self.assertIsNone(rss["source_score_label"])
        self.assertTrue(all(row["viral_score"] is None for row in rows))
        self.assertTrue(all(row["is_global_top10"] == 0 for row in rows))

    def test_valid_empty_feeds_are_successful_observations_not_source_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            try:
                with patch.object(trend_radar, "_fetch_hn", return_value=([], None)), \
                     patch.object(trend_radar, "_parse_rss_safe", return_value=([], None)):
                    result = trend_radar.scan_global_trends("daily")
                scan = trend_radar.get_scan_status("daily")
                health = trend_radar.get_source_health()
            finally:
                trend_radar.DB_PATH = previous_path
        self.assertEqual(result, [])
        self.assertEqual(scan["status"], "success")
        self.assertEqual(scan["item_count"], 0)
        self.assertEqual(scan["successful_sources"], len(trend_radar.RSS_FEEDS) + 1)
        self.assertEqual(scan["failed_sources"], 0)
        de_health = next(row for row in health if row["source_name"] == "Google News DE")
        self.assertEqual(de_health["last_status"], "success")
        self.assertEqual(de_health["item_count"], 0)
        self.assertEqual(de_health["consecutive_failures"], 0)

    def test_successful_empty_scan_removes_prior_rows_for_checked_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            try:
                def first_parse(geo, label, url):
                    if label == "Google News DE":
                        return [(geo, "Old DE topic", label, "https://example.test/old-de", None)], None
                    return [], None

                with patch.object(trend_radar, "_fetch_hn", return_value=(
                    [("US", "Old HN topic", "Hacker News", "https://news.ycombinator.com/item?id=9", 9)], None
                )), patch.object(trend_radar, "_parse_rss_safe", side_effect=first_parse):
                    trend_radar.scan_global_trends("daily")

                with patch.object(trend_radar, "_fetch_hn", return_value=([], None)), \
                     patch.object(trend_radar, "_parse_rss_safe", return_value=([], None)):
                    result = trend_radar.scan_global_trends("daily")

                conn = trend_radar.init_radar_db()
                try:
                    remaining = conn.execute(
                        "SELECT topic FROM trend_recommendations WHERE period_type='daily'"
                    ).fetchall()
                finally:
                    conn.close()
                scan = trend_radar.get_scan_status("daily")
            finally:
                trend_radar.DB_PATH = previous_path

        self.assertEqual(result, [])
        self.assertEqual(remaining, [])
        self.assertEqual(scan["status"], "success")
        self.assertEqual(scan["item_count"], 0)

    def test_empty_failed_scan_keeps_last_good_data_and_marks_it_stale(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            try:
                with patch.object(trend_radar, "_fetch_hn", return_value=(
                    [("US", "Existing HN story", "Hacker News", "https://news.ycombinator.com/item?id=2", 12)], None
                )), patch.object(trend_radar, "_parse_rss_safe", return_value=([], None)):
                    trend_radar.scan_global_trends("daily")
                with patch.object(trend_radar, "_fetch_hn", return_value=([], "network unavailable")), \
                     patch.object(trend_radar, "_parse_rss_safe", return_value=([], "feed unavailable")):
                    result = trend_radar.scan_global_trends("daily")
                conn = trend_radar.init_radar_db()
                try:
                    rows = conn.execute(
                        "SELECT topic FROM trend_recommendations WHERE period_type='daily'"
                    ).fetchall()
                finally:
                    conn.close()
                scan = trend_radar.get_scan_status("daily")
            finally:
                trend_radar.DB_PATH = previous_path
        self.assertEqual(result, [])
        self.assertEqual([row[0] for row in rows], ["Existing HN story"])
        self.assertEqual(scan["status"], "failed")
        self.assertEqual(scan["item_count"], 0)

    def test_partial_scan_updates_successful_sources_and_preserves_failed_source_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            try:
                with patch.object(trend_radar, "_fetch_hn", return_value=(
                    [("US", "Old HN story", "Hacker News", "https://news.ycombinator.com/item?id=3", 10)], None
                )), patch.object(trend_radar, "_parse_rss_safe", side_effect=lambda geo, label, url: (
                    [(geo, f"Old {label}", label, f"https://example.test/{geo}", None)], None
                )):
                    trend_radar.scan_global_trends("daily")
                def second_parse(geo, label, url):
                    if label == "Google News KR":
                        return [(geo, "New KR story", label, "https://example.test/new-kr", None)], None
                    return [], "feed timeout"
                with patch.object(trend_radar, "_fetch_hn", return_value=([], "HN timeout")), \
                     patch.object(trend_radar, "_parse_rss_safe", side_effect=second_parse):
                    items = trend_radar.scan_global_trends("daily")
                conn = trend_radar.init_radar_db()
                try:
                    topics = {
                        row[0] for row in conn.execute(
                            "SELECT topic FROM trend_recommendations WHERE period_type='daily'"
                        )
                    }
                finally:
                    conn.close()
                scan = trend_radar.get_scan_status("daily")
            finally:
                trend_radar.DB_PATH = previous_path
        self.assertEqual([item["topic"] for item in items], ["New KR story"])
        self.assertIn("New KR story", topics)
        self.assertIn("Old HN story", topics)
        self.assertIn("Old Google News US", topics)
        self.assertEqual(scan["status"], "partial")

    def test_legacy_recommendation_table_migrates_source_score_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            try:
                os.makedirs(directory, exist_ok=True)
                conn = sqlite3.connect(trend_radar.DB_PATH)
                conn.execute("""CREATE TABLE trend_recommendations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, period_type TEXT, region TEXT,
                    rank_no INTEGER, is_global_top10 INTEGER, topic TEXT, matched_channel TEXT,
                    source_name TEXT, source_url TEXT, est_views INTEGER, avg_cat_views INTEGER,
                    growth_pct INTEGER, viral_score INTEGER, ai_reason TEXT, created_at TEXT
                )""")
                conn.commit()
                conn.close()
                conn = trend_radar.init_radar_db()
                try:
                    columns = {row[1] for row in conn.execute("PRAGMA table_info(trend_recommendations)")}
                finally:
                    conn.close()
            finally:
                trend_radar.DB_PATH = previous_path
        self.assertIn("source_rank", columns)
        self.assertIn("source_score", columns)
        self.assertIn("source_score_label", columns)

    def test_unknown_period_is_rejected(self):
        with self.assertRaises(ValueError):
            trend_radar.scan_global_trends("monthly")



    def test_on_demand_snapshot_keeps_same_topic_from_distinct_sources(self):
        trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()
        def fake_parse(geo, label, url):
            if label in {"Google News KR", "Google Trends KR"}:
                return ([(geo, "Shared AI topic", label, f"https://example.test/{label}", None)], None)
            return ([], "no fixture data")
        try:
            with patch.object(trend_radar, "_parse_rss_safe", side_effect=fake_parse):
                with patch.object(trend_radar, "_fetch_hn", return_value=([], "no fixture data")):
                    with patch.object(trend_radar, "init_radar_db", side_effect=AssertionError("snapshot must not write SQLite")):
                        result = trend_radar.fetch_public_trend_snapshot("daily")
        finally:
            trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()
        kr_items = [item for item in result["items"] if item["region"] == "KR"]
        self.assertEqual(len(kr_items), 2)
        self.assertEqual({item["source_name"] for item in kr_items}, {"Google News KR", "Google Trends KR"})
        self.assertEqual(result["market_summary"]["KR"]["signal_count"], 2)
        self.assertEqual(result["market_summary"]["KR"]["source_count"], 2)

    def test_scan_persists_cross_language_candidates_for_manual_review_only(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            feeds = (
                ("KR", "Google News KR", "https://example.test/kr"),
                ("JP", "Google News JP", "https://example.test/jp"),
            )
            def fake_parse(region, label, url):
                localized = {
                    "KR": "OpenAI 신형 모델 발표",
                    "JP": "OpenAI が新モデルを発表",
                }
                return ([(region, localized[region], label, f"https://source.example/{region.lower()}", None)], None)
            try:
                with patch.object(trend_radar, "RSS_FEEDS", feeds), \
                     patch.object(trend_radar, "_parse_rss_safe", side_effect=fake_parse), \
                     patch.object(trend_radar, "_fetch_hn", return_value=([], None)):
                    trend_radar.scan_global_trends("daily")
                connection = trend_radar.init_radar_db()
                try:
                    rows = connection.execute(
                        "SELECT candidate_status,regions_json,languages_json,evidence_json "
                        "FROM trend_identity_candidates"
                    ).fetchall()
                finally:
                    connection.close()
            finally:
                trend_radar.DB_PATH = previous_path
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], "pending_human_review")
        self.assertEqual(json.loads(rows[0][1]), ["JP", "KR"])
        self.assertEqual(json.loads(rows[0][2]), ["ja", "ko"])
        self.assertEqual(len(json.loads(rows[0][3])), 2)


    # Cross-market overlap is lexical evidence, not semantic topic clustering.
    def test_cross_market_overlap_discloses_normalized_exact_title_matching(self):
        trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()
        feeds = (
            ("KR", "Google News KR", "https://example.test/kr"),
            ("US", "Google News US", "https://example.test/us"),
            ("JP", "Google News JP", "https://example.test/jp"),
        )
        topics = {
            "Google News KR": "  AI   Creator Tools ",
            "Google News US": "ai creator tools",
            "Google News JP": "AI creator tool",
        }
        try:
            with (
                patch.object(trend_radar, "RSS_FEEDS", feeds),
                patch.object(trend_radar, "_parse_rss_safe", side_effect=lambda geo, label, url: ([(geo, topics[label], label, url, None)], None)),
                patch.object(trend_radar, "_fetch_hn", return_value=([], None)),
            ):
                result = trend_radar.fetch_public_trend_snapshot("daily")
        finally:
            trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()

        self.assertEqual(len(result["cross_market_topics"]), 1)
        overlap = result["cross_market_topics"][0]
        self.assertEqual(overlap["regions"], ["KR", "US"])
        self.assertEqual(overlap["match_method"], "normalized_exact_title")
        self.assertNotIn("AI creator tool", [item["topic"] for item in result["cross_market_topics"]])


    def test_opt_in_youtube_short_duration_candidates_are_added_without_claiming_verified_shorts(self):
        trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()
        feeds = (("KR", "Google Trends KR", "https://example.test/kr"),)
        video = {
            "region": "KR", "topic": "Funny cat short",
            "source_name": "YouTube mostPopular", "source_url": "https://www.youtube.com/shorts/abc123",
            "source_rank": 1, "source_score": 50000,
            "views": 50000, "likes": 2000, "comments": 100,
            "duration_seconds": 45, "video_performance_evidence": True,
            "video_format": "short_duration_candidate", "video_format_verified": False,
            "source_status": "success", "stale": False,
        }
        try:
            with (
                patch.object(trend_radar, "RSS_FEEDS", feeds),
                patch.object(trend_radar, "_parse_rss_safe", return_value=([], None)),
                patch.object(trend_radar, "_fetch_hn", return_value=([], None)),
                patch.object(trend_radar, "youtube_shorts_discovery_enabled", return_value=True),
                patch.object(trend_radar, "fetch_market_shorts", return_value=([dict(video)], None)),
                patch.dict(os.environ, {"NEXUS_YOUTUBE_SHORTS_DISCOVERY_MARKETS": "KR"}),
            ):
                result = trend_radar.fetch_public_trend_snapshot("daily")
        finally:
            trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()

        item = next(row for row in result["items"] if row["source_name"] == "YouTube mostPopular")
        self.assertEqual(item["content_category"], "animals_nature")
        self.assertEqual(item["shorts_recommendation_status"], "short_form_candidate_format_unverified")
        self.assertFalse(item["shorts_recommendation_eligible"])
        self.assertEqual(item["views"], 50000)
        self.assertEqual(result["scan"]["source_summary"]["YouTube mostPopular KR"]["status"], "success")


    def test_radar_api_exposes_interest_and_shorts_evidence_gates_for_persisted_rows(self):
        try:
            import api_server
        except ModuleNotFoundError as exc:  # lightweight CI installs omit provider deps
            self.skipTest(f"api_server runtime dependency missing: {exc}")

        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            try:
                connection = trend_radar.init_radar_db()
                try:
                    rows = (
                        ("Funny cat video", "animals_nature", "YouTube mostPopular KR"),
                        ("Murder investigation update", "public_interest", "YouTube mostPopular KR"),
                    )
                    for index, (topic, category, source_name) in enumerate(rows, start=1):
                        connection.execute(
                            """INSERT INTO trend_recommendations
                               (period_type, region, rank_no, source_rank, is_global_top10,
                                topic, matched_channel, source_name, source_url, source_score,
                                source_score_label, ai_reason, created_at)
                               VALUES ('daily', 'KR', ?, ?, 0, ?, ?, ?, ?, 1000,
                                       'YouTube public video views', ?, '2026-12-16T00:00:00')""",
                            (index, index, topic, category, source_name,
                             "https://www.youtube.com/watch?v=video" + str(index),
                             "test discovery evidence"),
                        )
                    connection.commit()
                finally:
                    connection.close()

                with patch.object(api_server.trend_radar, "get_scan_status", return_value={
                    "status": "success",
                    "source_summary": {"YouTube mostPopular KR": {"status": "success"}},
                }), patch.object(api_server.trend_radar, "get_source_health", return_value=[]):
                    result = api_server.get_radar("daily")
            finally:
                trend_radar.DB_PATH = previous_path

        self.assertEqual(result["items"][0]["content_category"], "animals_nature")
        self.assertEqual(
            result["items"][0]["shorts_recommendation_status"],
            "short_form_candidate_format_unverified",
        )
        self.assertTrue(result["items"][0]["video_performance_evidence"])
        self.assertFalse(result["items"][0]["video_format_verified"])
        self.assertFalse(result["items"][0]["shorts_recommendation_eligible"])
        self.assertEqual(result["items"][1]["content_category"], "public_interest")
        self.assertEqual(result["items"][1]["shorts_recommendation_status"], "excluded_public_interest")
        self.assertFalse(result["items"][1]["shorts_recommendation_eligible"])

    def test_on_demand_snapshot_redacts_credentials_from_source_errors(self):
        trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()
        feeds = (("KR", "Google News KR", "https://example.test/kr"),)
        try:
            with patch.object(trend_radar, "RSS_FEEDS", feeds), \
                 patch.object(trend_radar, "_parse_rss_safe", return_value=(
                     [], "provider failed Authorization: Bearer on-demand-secret access_token=scan-secret"
                 )), \
                 patch.object(trend_radar, "_fetch_hn", return_value=([], None)):
                result = trend_radar.fetch_public_trend_snapshot("daily")
        finally:
            trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()
        exposed = result["scan"]["source_summary"]["Google News KR"]["error"]
        self.assertNotIn("on-demand-secret", exposed)
        self.assertNotIn("scan-secret", exposed)
        self.assertIn("[REDACTED]", exposed)


class YouTubeSearchPlanAndKRChartTests(unittest.TestCase):
    """2026-12-29: uncapped rotation, KR pinned daily, KR category charts."""

    def _patch_env(self):
        return patch.dict(os.environ, {
            "NEXUS_YOUTUBE_SHORTS_DISCOVERY_ENABLED": "true",
            "NEXUS_YOUTUBE_DATA_API_KEY": "test-key",
            "NEXUS_YOUTUBE_SHORTS_SEARCH_ENABLED": "true",
        })

    def _fixed_datetime(self, moment):
        class FixedDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return moment
        return patch.object(trend_radar, "datetime", FixedDateTime)

    def test_daily_plan_pins_kr_and_rotates_uncapped_steps(self):
        moment = datetime(2026, 12, 29, 21, 5, tzinfo=timezone.utc)
        with self._patch_env(), self._fixed_datetime(moment):
            plan = trend_radar._youtube_viral_search_plan("daily")
        slot = moment.toordinal() * 4 + moment.hour // 6
        self.assertEqual([code for code, _ in plan].count("KR"), trend_radar.KR_SEARCH_QUERIES_PER_RUN)
        pinned = trend_radar.KR_SEARCH_QUERIES_PER_RUN
        self.assertEqual(plan[:pinned], [("KR", slot + step) for step in range(pinned)])
        non_kr = [code for code, _ in plan if code != "KR"]
        self.assertEqual(len(non_kr), trend_radar.GLOBAL_SEARCH_MARKETS_PER_RUN)
        self.assertEqual(len(set(non_kr)), len(non_kr))
        # Old % 4 cap gone: rotation steps are the real slot integers.
        self.assertTrue(all(rotation >= slot for _, rotation in plan))
        self.assertTrue(any(rotation >= 4 for _, rotation in plan))

    def test_kr_is_present_on_every_daily_slot(self):
        env = {
            "NEXUS_YOUTUBE_SHORTS_DISCOVERY_ENABLED": "true",
            "NEXUS_YOUTUBE_DATA_API_KEY": "test-key",
            "NEXUS_YOUTUBE_SHORTS_SEARCH_ENABLED": "true",
        }
        probes = [
            datetime(2026, 12, 29, 21, 5, tzinfo=timezone.utc),
            datetime(2026, 12, 29, 21, 35, tzinfo=timezone.utc),
            datetime(2026, 12, 30, 0, 17, tzinfo=timezone.utc),
            datetime(2026, 12, 30, 6, 17, tzinfo=timezone.utc),
            datetime(2026, 12, 30, 12, 17, tzinfo=timezone.utc),
            datetime(2026, 12, 30, 18, 17, tzinfo=timezone.utc),
        ]
        with patch.dict(os.environ, env):
            for moment in probes:
                with self.subTest(moment=moment.isoformat()), self._fixed_datetime(moment):
                    plan = trend_radar._youtube_viral_search_plan("daily")
                    self.assertIn("KR", [code for code, _ in plan])

    def test_weekly_plan_has_no_search(self):
        with self._patch_env():
            self.assertEqual(trend_radar._youtube_viral_search_plan("weekly"), [])

    def test_kr_queries_reached_through_real_plan_slots(self):
        import youtube_shorts_discovery as discovery

        env = {
            "NEXUS_YOUTUBE_SHORTS_DISCOVERY_ENABLED": "true",
            "NEXUS_YOUTUBE_DATA_API_KEY": "test-key",
            "NEXUS_YOUTUBE_SHORTS_SEARCH_ENABLED": "true",
        }
        seen = set()
        base = datetime(2026, 12, 20, 0, 0, tzinfo=timezone.utc)
        with patch.dict(os.environ, env):
            for hour_offset in range(0, 24 * 10, 6):  # one KR query a run since 2027-01-01
                moment = base + timedelta(hours=hour_offset)
                with self._fixed_datetime(moment):
                    plan = trend_radar._youtube_viral_search_plan("daily")
                for code, rotation in plan:
                    if code == "KR":
                        seen.add(discovery.viral_search_query_with_track("KR", rotation))
        by_track = discovery.VIRAL_SEARCH_QUERIES_BY_TRACK["KR"]
        expected = {
            (query, track) for track in discovery.SEARCH_TRACKS for query in by_track[track]
        }
        self.assertEqual(seen, expected)

    def test_daily_snapshot_adds_kr_category_chart_rows_and_sources(self):
        trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()
        chart_row = {
            "region": "KR", "topic": "직장인 공감 쇼츠",
            "source_name": "YouTube KR차트 Comedy",
            "source_url": "https://www.youtube.com/watch?v=comedy001",
            "source_rank": 1, "source_score": 500000,
            "source_score_label": "YouTube public video views",
            "views": 500000, "duration_seconds": 40,
            "video_performance_evidence": True, "video_format": "short_duration_candidate",
            "video_format_verified": False, "source_status": "success", "stale": False,
        }
        calls = []
        def fake_chart(region, category_id, **_kwargs):
            calls.append((region, category_id))
            return [dict(chart_row, topic=f"KR차트 {category_id} 쇼츠")], None

        try:
            with (
                patch.object(trend_radar, "RSS_FEEDS", (("KR", "Google News KR", "https://example.test/kr"),)),
                patch.object(trend_radar, "_parse_rss_safe", return_value=([], None)),
                patch.object(trend_radar, "_fetch_hn", return_value=([], None)),
                patch.object(trend_radar, "fetch_kr_search_shopping_snapshot", return_value={"items": [], "sources": {}}),
                patch.object(trend_radar, "fetch_social_viral_snapshot", return_value={"items": [], "sources": {}}),
                patch.object(trend_radar, "youtube_shorts_discovery_enabled", return_value=True),
                patch.object(trend_radar, "youtube_viral_search_enabled", return_value=False),
                patch.object(trend_radar, "fetch_market_shorts", return_value=([], None)),
                patch.object(trend_radar, "fetch_market_category_chart", side_effect=fake_chart),
                patch.dict(os.environ, {"NEXUS_YOUTUBE_SHORTS_DISCOVERY_MARKETS": "KR"}),
            ):
                result = trend_radar.fetch_public_trend_snapshot("daily")
        finally:
            trend_radar._PUBLIC_SNAPSHOT_CACHE.clear()

        self.assertEqual(calls, [("KR", cid) for cid in ("23", "24", "28", "15", "26")])
        summary = result["scan"]["source_summary"]
        for label in ("Comedy", "Entertainment", "Science & Technology", "Pets & Animals", "Howto & Style"):
            self.assertEqual(summary[f"YouTube KR차트 {label}"]["status"], "success")
            self.assertEqual(summary[f"YouTube KR차트 {label}"]["region"], "KR")
        chart_items = [i for i in result["items"] if i["source_name"].startswith("YouTube KR차트")]
        self.assertEqual(len(chart_items), 5)
        self.assertEqual(chart_items[0]["source_name"], "YouTube KR차트 Comedy")
        self.assertEqual(chart_items[0]["content_category"], "unclassified")

    def test_scan_persists_kr_category_chart_rows_for_daily_only(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            chart_row = {
                "region": "KR", "topic": "고양이 일상 쇼츠",
                "source_name": "YouTube KR차트 Pets & Animals",
                "source_url": "https://www.youtube.com/watch?v=cat00001",
                "source_rank": 1, "source_score": 900000,
                "source_score_label": "YouTube public video views",
                "views": 900000, "duration_seconds": 45,
                "video_performance_evidence": True, "video_format": "short_duration_candidate",
                "video_format_verified": False, "source_status": "success", "stale": False,
            }
            try:
                with (
                    patch.object(trend_radar, "RSS_FEEDS", (("KR", "Google News KR", "https://example.test/kr"),)),
                    patch.object(trend_radar, "_parse_rss_safe", return_value=([], None)),
                    patch.object(trend_radar, "_fetch_hn", return_value=([], None)),
                    patch.object(trend_radar, "fetch_kr_search_shopping_snapshot", return_value={"items": [], "sources": {}}),
                    patch.object(trend_radar, "fetch_social_viral_snapshot", return_value={"items": [], "sources": {}}),
                    patch.object(trend_radar, "youtube_shorts_discovery_enabled", return_value=True),
                    patch.object(trend_radar, "youtube_viral_search_enabled", return_value=False),
                    patch.object(trend_radar, "fetch_market_shorts", return_value=([], None)),
                    patch.object(trend_radar, "fetch_market_category_chart", return_value=([dict(chart_row)], None)) as chart,
                    patch.dict(os.environ, {"NEXUS_YOUTUBE_SHORTS_DISCOVERY_MARKETS": "KR"}),
                ):
                    trend_radar.scan_global_trends("daily")
                    daily_calls = chart.call_count
                    trend_radar.scan_global_trends("weekly")
                    weekly_calls = chart.call_count
                connection = trend_radar.init_radar_db()
                try:
                    stored = connection.execute(
                        "SELECT topic, source_name, region FROM trend_recommendations WHERE source_name LIKE 'YouTube KR차트%'"
                    ).fetchall()
                    health = connection.execute(
                        "SELECT last_status, item_count FROM source_health WHERE source_name=?",
                        ("YouTube KR차트 Pets & Animals",),
                    ).fetchone()
                finally:
                    connection.close()
            finally:
                trend_radar.DB_PATH = previous_path
        self.assertEqual(daily_calls, 5)
        self.assertEqual(weekly_calls, 5)  # weekly re-scan does not fetch charts
        self.assertIn(("고양이 일상 쇼츠", "YouTube KR차트 Pets & Animals", "KR"), stored)
        self.assertEqual(tuple(health), ("success", 1))


if __name__ == "__main__":
    unittest.main()
