"""End-to-end propagation of gathering-overhaul collection fields.

velocity_score / search_track / track / format(viral_clip) — plus the Top-10
supporting duration_seconds / published_at / views — must survive every
boundary: collector -> SQLite -> hosted worker payload -> Supabase schema ->
shared-trend read -> dashboard normalization / slot allocation -> generation
seeds -> scripts/trending_top10.py. Legacy (pre-migration) shapes must keep
working with the fields simply absent/None.
"""
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import trend_radar
from hosted_intelligence import normalize_trend
from hosted_trend_store import read_shared_trends
from hosted_trend_worker import COLLECTION_FIELDS, persist_period
from local_ollama import generate_short_content_batch
from revenue_taxonomy import creator_priority_score
from supabase_admin import SupabaseAdminError
from supabase_rest import SupabaseRestError
from trending_top10 import build_top10

VIRAL_CLIP = {
    "region": "US", "topic": "Flash mob live performance",
    "source_name": "YouTube mostPopular",
    "source_url": "https://www.youtube.com/watch?v=viralclip1",
    "source_rank": 3, "source_score": 900_000,
    "source_score_label": "YouTube public video views",
    "velocity_score": 45000.0, "search_track": None,
    "track": "viral_entertainment", "format": "viral_clip",
    "video_format": "viral_clip", "duration_seconds": 420,
    "published_at": "2026-12-26T00:00:00Z", "views": 900_000,
    "subscriber_count": 12_000, "outlier_ratio": 75.0,
    "is_auto_music_topic": False, "outlier_eligible": True,
    "video_performance_evidence": True, "video_format_verified": False,
}
SHOPPING = {
    "region": "KR", "topic": "가성비 추천 리뷰",
    "source_name": "YouTube shortsSearch",
    "source_url": "https://www.youtube.com/watch?v=shopping01",
    "source_rank": 1, "source_score": 50_000,
    "source_score_label": "YouTube public video views",
    "velocity_score": 2500.5, "search_track": "shopping_review",
    "track": "shopping_review", "format": "short_duration_candidate",
    "video_format": "short_duration_candidate", "duration_seconds": 45,
    "published_at": "2026-12-25T12:00:00Z", "views": 50_000,
    "subscriber_count": 2_500, "outlier_ratio": 20.0,
    "is_auto_music_topic": False, "outlier_eligible": True,
    "video_performance_evidence": True, "video_format_verified": False,
}
MUSIC_TOPIC = {
    **VIRAL_CLIP,
    "topic": "MINAMI - Topic track",
    "source_url": "https://www.youtube.com/watch?v=musictopic1",
    "subscriber_count": 422, "outlier_ratio": 1972.64,
    "is_auto_music_topic": True, "outlier_eligible": False,
}


def _radar_db(directory, with_collection_columns=True):
    path = Path(directory) / "radar.db"
    extra = (
        ", velocity_score REAL, search_track TEXT, track TEXT, format TEXT,"
        " duration_seconds INTEGER, published_at TEXT, views INTEGER,"
        " subscriber_count INTEGER, outlier_ratio REAL,"
        " is_auto_music_topic INTEGER, outlier_eligible INTEGER"
        if with_collection_columns else ""
    )
    conn = sqlite3.connect(path)
    conn.executescript(f"""
        CREATE TABLE trend_recommendations (
            period_type TEXT, region TEXT, rank_no INTEGER, topic TEXT,
            source_name TEXT, source_url TEXT, source_score INTEGER,
            source_score_label TEXT, growth_pct INTEGER, viral_score INTEGER,
            ai_reason TEXT, created_at TEXT{extra}
        );
        CREATE TABLE radar_scans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            period_type TEXT, status TEXT, started_at TEXT, completed_at TEXT,
            item_count INTEGER, successful_sources INTEGER, failed_sources INTEGER,
            source_summary_json TEXT
        );
    """)
    base = ("daily", "US", 3, VIRAL_CLIP["topic"], "YouTube mostPopular US",
            VIRAL_CLIP["source_url"], 900_000, "YouTube public video views",
            None, None, "reason", "2026-12-26T01:00:00")
    if with_collection_columns:
        conn.execute(
            "INSERT INTO trend_recommendations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            base + (45000.0, None, "viral_entertainment", "viral_clip", 420,
                    "2026-12-26T00:00:00Z", 900_000,
                    12_000, 75.0, 0, 1),
        )
    else:
        conn.execute(
            "INSERT INTO trend_recommendations VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", base,
        )
    conn.execute(
        """INSERT INTO radar_scans
           (period_type,status,started_at,completed_at,item_count,
            successful_sources,failed_sources,source_summary_json)
           VALUES (?,?,?,?,?,?,?,?)""",
        ("daily", "success", "2026-12-26T01:00:00", "2026-12-26T01:01:00",
         1, 1, 0, json.dumps({"YouTube mostPopular US": {"status": "success"}})),
    )
    conn.commit()
    conn.close()
    return str(path)


class RadarStorageTests(unittest.TestCase):
    def test_collection_field_values_sanitizes_and_falls_back(self):
        values = trend_radar.collection_field_values({
            "velocity_score": "fast", "search_track": " shopping_review ",
            "video_format": "viral_clip", "duration_seconds": -5,
            "published_at": "2026-12-26 00:00:00", "views": True,
            "subscriber_count": "1200", "outlier_ratio": "12.5",
            "is_auto_music_topic": True, "outlier_eligible": False,
        })
        self.assertIsNone(values["velocity_score"])
        self.assertEqual(values["search_track"], "shopping_review")
        self.assertEqual(values["track"], "shopping_review")
        self.assertEqual(values["format"], "viral_clip")
        self.assertIsNone(values["duration_seconds"])
        self.assertIsNone(values["published_at"])  # naive timestamp dropped
        self.assertIsNone(values["views"])
        self.assertEqual(values["subscriber_count"], 1200)
        self.assertEqual(values["outlier_ratio"], 12.5)
        self.assertIs(values["is_auto_music_topic"], True)
        self.assertIs(values["outlier_eligible"], False)
        self.assertEqual(
            trend_radar.collection_field_values(None),
            {column: None for column in trend_radar.COLLECTION_FIELD_COLUMNS},
        )
        # Malformed outlier values are dropped, and the eligibility gate is
        # derived honestly: a missing/hidden ratio or auto-music noise is never eligible.
        malformed = trend_radar.collection_field_values({
            "subscriber_count": "many", "outlier_ratio": "x",
            "is_auto_music_topic": "yes",
        })
        self.assertIsNone(malformed["subscriber_count"])
        self.assertIsNone(malformed["outlier_ratio"])
        self.assertIsNone(malformed["is_auto_music_topic"])
        self.assertIsNone(malformed["outlier_eligible"])
        derived_noise = trend_radar.collection_field_values({
            "outlier_ratio": 1972.64, "is_auto_music_topic": True,
        })
        self.assertIs(derived_noise["outlier_eligible"], False)
        derived_clean = trend_radar.collection_field_values({
            "outlier_ratio": 75.0, "is_auto_music_topic": False,
        })
        self.assertIs(derived_clean["outlier_eligible"], True)

    def test_scan_persists_collection_fields_to_sqlite(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            feeds = (("US", "Google News US", "https://example.test/us"),)
            try:
                with patch.dict(os.environ, {
                    "NEXUS_YOUTUBE_SHORTS_DISCOVERY_ENABLED": "true",
                    "NEXUS_YOUTUBE_DATA_API_KEY": "test-key",
                    "NEXUS_YOUTUBE_SHORTS_DISCOVERY_MARKETS": "US",
                    "NEXUS_YOUTUBE_SHORTS_MARKETS_PER_SCAN": "1",
                }), \
                     patch.object(trend_radar, "RSS_FEEDS", feeds), \
                     patch.object(trend_radar, "fetch_kr_search_shopping_snapshot",
                                  return_value={"items": [], "sources": {}}), \
                     patch.object(trend_radar, "fetch_social_viral_snapshot",
                                  return_value={"items": [], "sources": {}}), \
                     patch.object(trend_radar, "_fetch_hn", return_value=([], None)), \
                     patch.object(trend_radar, "_parse_rss_safe", return_value=([], None)), \
                     patch.object(trend_radar, "fetch_market_shorts",
                                  return_value=([dict(VIRAL_CLIP)], None)), \
                     patch.object(trend_radar, "fetch_market_viral_search",
                                  return_value=([dict(SHOPPING)], None)), \
                     patch.object(trend_radar, "fetch_market_category_chart",
                                  return_value=([], None)):
                    trend_radar.scan_global_trends("daily")
                connection = trend_radar.init_radar_db()
                connection.row_factory = sqlite3.Row
                try:
                    stored = {
                        row["topic"]: dict(row)
                        for row in connection.execute(
                            "SELECT * FROM trend_recommendations WHERE source_name LIKE 'YouTube%'"
                        )
                    }
                finally:
                    connection.close()
            finally:
                trend_radar.DB_PATH = previous_path
        clip = stored[VIRAL_CLIP["topic"]]
        self.assertEqual(clip["velocity_score"], 45000.0)
        self.assertEqual(clip["track"], "viral_entertainment")
        self.assertIsNone(clip["search_track"])
        self.assertEqual(clip["format"], "viral_clip")
        self.assertEqual(clip["duration_seconds"], 420)
        self.assertEqual(clip["published_at"], "2026-12-26T00:00:00Z")
        self.assertEqual(clip["views"], 900_000)
        self.assertEqual(clip["subscriber_count"], 12_000)
        self.assertEqual(clip["outlier_ratio"], 75.0)
        self.assertEqual(clip["is_auto_music_topic"], 0)
        self.assertEqual(clip["outlier_eligible"], 1)
        shopping = stored[SHOPPING["topic"]]
        self.assertEqual(shopping["velocity_score"], 2500.5)
        self.assertEqual(shopping["search_track"], "shopping_review")
        self.assertEqual(shopping["track"], "shopping_review")
        self.assertEqual(shopping["format"], "short_duration_candidate")

    def test_legacy_database_gains_columns_without_losing_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            previous_path = trend_radar.DB_PATH
            trend_radar.DB_PATH = os.path.join(directory, "studio_data.db")
            try:
                conn = sqlite3.connect(trend_radar.DB_PATH)
                conn.execute(
                    "CREATE TABLE trend_recommendations (id INTEGER PRIMARY KEY,"
                    " period_type TEXT, region TEXT, topic TEXT, source_name TEXT)"
                )
                conn.execute(
                    "INSERT INTO trend_recommendations VALUES (1,'daily','KR','old','Feed')"
                )
                conn.commit()
                conn.close()
                connection = trend_radar.init_radar_db()
                try:
                    columns = {row[1] for row in connection.execute(
                        "PRAGMA table_info(trend_recommendations)")}
                    row = connection.execute(
                        "SELECT topic, velocity_score, format FROM trend_recommendations"
                    ).fetchone()
                finally:
                    connection.close()
            finally:
                trend_radar.DB_PATH = previous_path
        self.assertTrue(set(trend_radar.COLLECTION_FIELD_COLUMNS) <= columns)
        self.assertEqual(row, ("old", None, None))


class HostedWorkerTests(unittest.TestCase):
    def test_persist_period_forwards_fields_to_signals_and_observations(self):
        with tempfile.TemporaryDirectory() as directory:
            admin = Mock()
            self.assertEqual(persist_period(admin, "daily", _radar_db(directory)), 1)
        signal = admin.upsert_public_trend_signals.call_args.args[0][0]
        observation = admin.insert_public_trend_observations.call_args.args[0][0]
        for row in (signal, observation):
            self.assertEqual(row["velocity_score"], 45000.0)
            self.assertEqual(row["track"], "viral_entertainment")
            self.assertEqual(row["format"], "viral_clip")
            self.assertEqual(row["duration_seconds"], 420)
            self.assertEqual(row["published_at"], "2026-12-26T00:00:00Z")
            self.assertEqual(row["views"], 900_000)
            self.assertEqual(row["subscriber_count"], 12_000)
            self.assertEqual(row["outlier_ratio"], 75.0)
            # SQLite 0/1 round-trips back to a real boolean for Supabase.
            self.assertIs(row["is_auto_music_topic"], False)
            self.assertIs(row["outlier_eligible"], True)

    def test_persist_period_tolerates_legacy_sqlite_without_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            admin = Mock()
            path = _radar_db(directory, with_collection_columns=False)
            self.assertEqual(persist_period(admin, "daily", path), 1)
        signal = admin.upsert_public_trend_signals.call_args.args[0][0]
        for field in COLLECTION_FIELDS:
            self.assertIsNone(signal[field])

    def test_persist_period_retries_without_fields_on_pre_migration_supabase(self):
        with tempfile.TemporaryDirectory() as directory:
            admin = Mock()
            admin.upsert_public_trend_signals.side_effect = [
                SupabaseAdminError("missing column", 400),
                SupabaseAdminError("missing column", 400), None,
            ]
            admin.insert_public_trend_observations.side_effect = [
                SupabaseAdminError("missing column", 400),
                SupabaseAdminError("missing column", 400), None,
            ]
            self.assertEqual(persist_period(admin, "daily", _radar_db(directory)), 1)
        retried_signal = admin.upsert_public_trend_signals.call_args.args[0][0]
        retried_observation = admin.insert_public_trend_observations.call_args.args[0][0]
        for row in (retried_signal, retried_observation):
            for field in COLLECTION_FIELDS:
                self.assertNotIn(field, row)
            self.assertEqual(row["topic"], VIRAL_CLIP["topic"])


class SharedStoreAndDashboardTests(unittest.TestCase):
    def _client(self, signal_rows):
        client = Mock()
        client.select.side_effect = [
            signal_rows,
            [{"status": "success", "source_summary": {}}],
            [],
        ]
        return client

    def test_read_shared_trends_selects_and_returns_collection_fields(self):
        row = {
            "region": "US", "topic": VIRAL_CLIP["topic"],
            "source_name": "YouTube mostPopular US", "rank_no": 3,
            "source_url": VIRAL_CLIP["source_url"], "source_score": 900_000,
            "velocity_score": 45000.0, "search_track": None,
            "track": "viral_entertainment", "format": "viral_clip",
            "duration_seconds": 420, "published_at": "2026-12-26T00:00:00Z",
            "views": 900_000,
            "subscriber_count": 12_000, "outlier_ratio": 75.0,
            "is_auto_music_topic": False, "outlier_eligible": True,
        }
        client = self._client([row])
        result = read_shared_trends(client)
        select = client.select.call_args_list[0].args[1]["select"]
        # The dashboard does not read category_id: asking for it before the
        # migration would make the fallback drop every collection column.
        self.assertNotIn("category_id", select.split(","))
        for field in set(COLLECTION_FIELDS) - {"category_id"}:
            self.assertIn(field, select.split(","))
        item = result["items"][0]
        self.assertEqual(item["velocity_score"], 45000.0)
        self.assertEqual(item["track"], "viral_entertainment")
        self.assertEqual(item["format"], "viral_clip")
        self.assertEqual(item["duration_seconds"], 420)
        self.assertEqual(item["views"], 900_000)
        self.assertEqual(item["subscriber_count"], 12_000)
        self.assertEqual(item["outlier_ratio"], 75.0)
        self.assertIs(item["is_auto_music_topic"], False)
        self.assertIs(item["outlier_eligible"], True)

    def test_read_shared_trends_legacy_projection_strips_collection_fields(self):
        client = Mock()
        missing = SupabaseRestError(400, "missing column", provider_code="42703")
        client.select.side_effect = [
            missing,
            [{"region": "US", "topic": "Legacy", "source_name": "Feed", "rank_no": 1}],
            [{"status": "success", "source_summary": {}}],
            [],
        ]
        result = read_shared_trends(client)
        fallback_select = client.select.call_args_list[1].args[1]["select"]
        for field in COLLECTION_FIELDS:
            self.assertNotIn(field, fallback_select.split(","))
        self.assertEqual(result["items"][0]["topic"], "Legacy")

    def test_normalize_trend_keeps_fields_for_dashboard_and_allocation(self):
        item = normalize_trend(dict(VIRAL_CLIP))
        self.assertEqual(item["velocity_score"], 45000.0)
        self.assertEqual(item["track"], "viral_entertainment")
        self.assertEqual(item["format"], "viral_clip")
        self.assertEqual(item["video_format"], "viral_clip")
        self.assertEqual(item["subscriber_count"], 12_000)
        self.assertEqual(item["outlier_ratio"], 75.0)
        self.assertIs(item["is_auto_music_topic"], False)
        self.assertIs(item["outlier_eligible"], True)
        noise = normalize_trend(dict(MUSIC_TOPIC))
        self.assertEqual(noise["subscriber_count"], 422)
        self.assertEqual(noise["outlier_ratio"], 1972.64)
        self.assertIs(noise["is_auto_music_topic"], True)
        self.assertIs(noise["outlier_eligible"], False)
        legacy = normalize_trend({"topic": "Plain headline", "region": "KR"})
        self.assertIsNone(legacy["velocity_score"])
        self.assertEqual(legacy["track"], "")
        self.assertEqual(legacy["format"], "")
        self.assertIsNone(legacy["subscriber_count"])
        self.assertIsNone(legacy["outlier_ratio"])
        self.assertIs(legacy["is_auto_music_topic"], False)
        self.assertIs(legacy["outlier_eligible"], False)

    def test_creator_priority_rewards_velocity_track_and_format_bounded(self):
        base = {"topic": "Flash mob live performance", "source_name": "YouTube mostPopular US"}
        plain = creator_priority_score(base)
        rising = creator_priority_score({**base, "velocity_score": 45000.0,
                                         "track": "viral_entertainment",
                                         "format": "viral_clip"})
        self.assertGreater(rising, plain)
        huge = creator_priority_score({**base, "velocity_score": 10**12})
        self.assertLessEqual(huge - plain, 20.0)
        self.assertEqual(
            creator_priority_score({**base, "velocity_score": "bad"}), plain
        )


class GenerationAndTop10Tests(unittest.TestCase):
    def test_generation_seeds_forward_collection_fields(self):
        http = Mock()
        response = Mock()
        response.json.return_value = {
            "message": {"content": json.dumps({"items": [
                {"topic": "A fresh angle", "title": "Title", "script": "S" * 220},
            ]})}
        }
        http.return_value = response
        generate_short_content_batch(
            trend_seeds=[{**VIRAL_CLIP, "ai_reason": "rising"}],
            count=1, language="ko-KR",
            env={"NEXUS_OLLAMA_BASE_URL": "http://host.docker.internal:11434",
                 "NEXUS_OLLAMA_MODEL": "qwen2.5:7b"},
            http_request=http,
        )
        payload = json.loads(http.call_args.kwargs["json"]["messages"][1]["content"])
        seed = payload["trend_seeds"][0]
        self.assertEqual(seed["velocity_score"], 45000.0)
        self.assertEqual(seed["track"], "viral_entertainment")
        self.assertEqual(seed["format"], "viral_clip")
        self.assertEqual(seed["duration_seconds"], 420)
        self.assertEqual(seed["views"], 900_000)
        self.assertEqual(seed["subscriber_count"], 12_000)
        self.assertEqual(seed["outlier_ratio"], 75.0)
        self.assertIs(seed["is_auto_music_topic"], False)
        self.assertIs(seed["outlier_eligible"], True)

    def test_top10_ranks_stored_rows_and_snapshot_shapes(self):
        stored = [dict(SHOPPING), {**VIRAL_CLIP, "velocity_score": "45000.0"}]
        top = build_top10(stored)
        self.assertEqual(top[0]["title"], VIRAL_CLIP["topic"])
        self.assertEqual(top[0]["velocity_score"], 45000.0)
        self.assertEqual(top[0]["track"], "viral_entertainment")
        self.assertEqual(top[0]["format"], "viral_clip")
        self.assertEqual(top[0]["duration_seconds"], 420)
        self.assertEqual(top[0]["views"], 900_000)
        self.assertEqual(top[0]["subscriber_count"], 12_000)
        self.assertEqual(top[0]["outlier_ratio"], 75.0)
        self.assertIs(top[0]["is_auto_music_topic"], False)
        self.assertIs(top[0]["outlier_eligible"], True)
        snapshot = build_top10({"trends": stored})
        self.assertEqual(snapshot[0]["url"], VIRAL_CLIP["source_url"])
        self.assertEqual(snapshot[1]["track"], "shopping_review")
        # Outlier ranking excludes the auto-music noise row (flagged) and keeps
        # the honest ratio rows ordered by views / subscribers.
        outlier_top = build_top10(
            [dict(SHOPPING), dict(VIRAL_CLIP), dict(MUSIC_TOPIC)], sort="outlier"
        )
        self.assertEqual(
            [entry["title"] for entry in outlier_top],
            [VIRAL_CLIP["topic"], SHOPPING["topic"]],
        )
        self.assertEqual(outlier_top[0]["outlier_ratio"], 75.0)
        with_noise = build_top10(
            [dict(SHOPPING), dict(VIRAL_CLIP), dict(MUSIC_TOPIC)],
            sort="outlier", include_auto_music_topic=True,
        )
        self.assertEqual(with_noise[0]["title"], MUSIC_TOPIC["topic"])
        self.assertEqual(with_noise[0]["outlier_ratio"], 1972.64)
        self.assertIs(with_noise[0]["is_auto_music_topic"], True)


class MigrationTests(unittest.TestCase):
    LEGACY_COLLECTION_FIELDS = (
        "velocity_score", "search_track", "track", "format",
        "duration_seconds", "published_at", "views",
    )
    OUTLIER_COLLECTION_FIELDS = (
        "subscriber_count", "outlier_ratio", "is_auto_music_topic", "outlier_eligible",
    )

    def _migration_sql(self, filename):
        return (ROOT / "supabase" / "migrations" / filename).read_text(
            encoding="utf-8").lower()

    def test_new_migration_adds_columns_to_both_tables(self):
        sql = self._migration_sql("20261226140000_nexus_trend_collection_fields.sql")
        self.assertIn("alter table public.public_trend_signals", sql)
        self.assertIn("alter table public.public_trend_signal_observations", sql)
        for field in self.LEGACY_COLLECTION_FIELDS:
            self.assertEqual(sql.count(f"add column if not exists {field}"), 2, field)

    def test_outlier_migration_adds_nullable_columns_to_both_tables(self):
        sql = self._migration_sql("20261227010000_nexus_trend_outlier_scores.sql")
        self.assertIn("alter table public.public_trend_signals", sql)
        self.assertIn("alter table public.public_trend_signal_observations", sql)
        for field in self.OUTLIER_COLLECTION_FIELDS:
            self.assertEqual(sql.count(f"add column if not exists {field}"), 2, field)
        # Existing rows stay compatible: every new column is nullable (no NOT NULL/DEFAULT).
        for statement in sql.split(";"):
            if "add column" not in statement:
                continue
            self.assertNotIn("not null", statement)
        self.assertEqual(
            set(self.LEGACY_COLLECTION_FIELDS) | set(self.OUTLIER_COLLECTION_FIELDS)
            | {"category_id"},
            set(COLLECTION_FIELDS),
        )
        self.assertEqual(
            set(trend_radar.COLLECTION_FIELD_COLUMNS), set(COLLECTION_FIELDS),
        )


if __name__ == "__main__":
    unittest.main()
