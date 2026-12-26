"""scripts/trending_top10.py: rank collected rows into a fast-rising Top 10."""
from __future__ import annotations

import importlib.util
import io
import json
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "trending_top10.py"
_spec = importlib.util.spec_from_file_location("trending_top10", _SCRIPT)
top10 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(top10)

NOW = datetime(2026, 12, 26, 10, 0, tzinfo=timezone.utc)


def _row(topic, url, views, published, **extra):
    return {
        "topic": topic,
        "source_url": url,
        "views": views,
        "published_at": published,
        "duration_seconds": 240,
        "track": "viral_entertainment",
        "format": "viral_clip",
        "region": "KR",
        "source_name": "YouTube mostPopular",
        **extra,
    }


ROWS = [
    _row("Old but huge", "https://www.youtube.com/watch?v=old", 1_000_000,
         "2026-12-16T10:00:00Z"),
    _row("New and fast", "https://www.youtube.com/watch?v=new", 50_000,
         "2026-12-26T09:00:00Z"),
    _row("Mid velocity", "https://www.youtube.com/watch?v=mid", 48_000,
         "2026-12-25T10:00:00Z", track="shopping_review", format="short_duration_candidate"),
    # Duplicate URL with a weaker copy must not appear twice.
    _row("New and fast (dup)", "https://www.youtube.com/watch?v=new", 10,
         "2026-12-26T09:00:00Z"),
]


class BuildTop10Tests(unittest.TestCase):
    def test_ranks_by_velocity_and_carries_required_fields(self):
        result = top10.build_top10(ROWS, now=NOW)
        self.assertEqual(
            [entry["title"] for entry in result],
            ["New and fast", "Old but huge", "Mid velocity"],
        )
        first = result[0]
        self.assertEqual(first["rank"], 1)
        self.assertEqual(first["url"], "https://www.youtube.com/watch?v=new")
        self.assertEqual(first["duration_seconds"], 240)
        self.assertEqual(first["published_at"], "2026-12-26T09:00:00Z")
        self.assertEqual(first["views"], 50_000)
        self.assertEqual(first["velocity_score"], 50_000.0)
        self.assertEqual(first["track"], "viral_entertainment")
        self.assertEqual(result[2]["track"], "shopping_review")

    def test_accepts_snapshot_shape_and_limit(self):
        result = top10.trending_top10({"items": ROWS, "sources": {}}, limit=2, now=NOW)
        self.assertEqual(len(result), 2)
        self.assertEqual(top10.build_top10({"nope": []}, now=NOW), [])
        self.assertEqual(top10.build_top10([], now=NOW), [])

    def test_uses_stored_velocity_score_when_present(self):
        rows = [
            _row("Stored score", "https://example.com/a", 1,
                 "2026-12-26T09:00:00Z", velocity_score=999999.0),
            _row("Computed", "https://example.com/b", 5000,
                 "2026-12-26T09:00:00Z"),
        ]
        result = top10.build_top10(rows, now=NOW)
        self.assertEqual(result[0]["title"], "Stored score")
        self.assertEqual(result[0]["velocity_score"], 999999.0)

    def test_outlier_sort_ranks_by_ratio_and_excludes_auto_music_topic(self):
        rows = [
            _row("Big channel moderate outlier", "https://www.youtube.com/watch?v=big", 1_000_000,
                 "2026-12-26T09:00:00Z", subscriber_count=5_000, outlier_ratio=200.0,
                 is_auto_music_topic=False, outlier_eligible=True),
            _row("Small channel real outlier", "https://www.youtube.com/watch?v=small", 300_000,
                 "2026-12-26T09:00:00Z", subscriber_count=1_000, outlier_ratio=300.0,
                 is_auto_music_topic=False, outlier_eligible=True),
            # Auto-generated Music Topic channel: huge ratio, but noise.
            _row("MINAMI - Topic track", "https://www.youtube.com/watch?v=topic", 830_000,
                 "2026-12-26T09:00:00Z", subscriber_count=422, outlier_ratio=1966.82,
                 is_auto_music_topic=True, outlier_eligible=False),
            # No honest subscriber count -> no ratio, cannot enter the outlier ranking.
            _row("Hidden subscriber count", "https://www.youtube.com/watch?v=hidden", 50_000,
                 "2026-12-26T09:00:00Z", subscriber_count=None, outlier_ratio=None,
                 is_auto_music_topic=False, outlier_eligible=False),
        ]
        result = top10.build_top10(rows, now=NOW, sort="outlier")
        self.assertEqual(
            [entry["title"] for entry in result],
            ["Small channel real outlier", "Big channel moderate outlier"],
        )
        first = result[0]
        self.assertEqual(first["rank"], 1)
        self.assertEqual(first["subscriber_count"], 1_000)
        self.assertEqual(first["outlier_ratio"], 300.0)
        self.assertTrue(first["outlier_eligible"])
        self.assertFalse(first["is_auto_music_topic"])
        # Opting in exposes the noise row with its raw ratio still preserved.
        with_noise = top10.build_top10(rows, now=NOW, sort="outlier", include_auto_music_topic=True)
        self.assertEqual(with_noise[0]["title"], "MINAMI - Topic track")
        self.assertEqual(with_noise[0]["outlier_ratio"], 1966.82)
        self.assertEqual(with_noise[0]["subscriber_count"], 422)
        self.assertTrue(with_noise[0]["is_auto_music_topic"])
        self.assertFalse(with_noise[0]["outlier_eligible"])
        # A row without any ratio is never placed in the outlier ranking.
        self.assertNotIn("Hidden subscriber count", [entry["title"] for entry in with_noise])

    def test_default_velocity_sort_excludes_auto_music_topic_unless_included(self):
        rows = [
            _row("Regular viral clip", "https://www.youtube.com/watch?v=regular", 40_000,
                 "2026-12-26T09:00:00Z", subscriber_count=2_000, outlier_ratio=20.0,
                 is_auto_music_topic=False, outlier_eligible=True),
            _row("Topic channel fast upload", "https://www.youtube.com/watch?v=topicfast", 500_000,
                 "2026-12-26T09:30:00Z", subscriber_count=200, outlier_ratio=2500.0,
                 is_auto_music_topic=True, outlier_eligible=False),
        ]
        default = top10.build_top10(rows, now=NOW)
        self.assertEqual([entry["title"] for entry in default], ["Regular viral clip"])
        self.assertEqual(default[0]["outlier_ratio"], 20.0)
        self.assertEqual(default[0]["subscriber_count"], 2_000)
        included = top10.build_top10(rows, now=NOW, include_auto_music_topic=True)
        self.assertEqual(
            [entry["title"] for entry in included],
            ["Topic channel fast upload", "Regular viral clip"],
        )
        self.assertTrue(included[0]["is_auto_music_topic"])
        self.assertEqual(included[0]["outlier_ratio"], 2500.0)
        self.assertEqual(included[0]["subscriber_count"], 200)

    def test_auto_music_topic_detected_from_channel_title_or_category_when_flag_absent(self):
        rows = [
            _row("Topic by channel name", "https://www.youtube.com/watch?v=a", 10_000,
                 "2026-12-26T09:00:00Z", channel_title="Joo Woojae - Topic", category_id="24",
                 subscriber_count=170, outlier_ratio=58.82),
            _row("Music category video", "https://www.youtube.com/watch?v=b", 20_000,
                 "2026-12-26T09:00:00Z", channel_title="Regular Channel", category_id="10",
                 subscriber_count=1_000, outlier_ratio=20.0),
            _row("Keep me", "https://www.youtube.com/watch?v=c", 30_000,
                 "2026-12-26T09:00:00Z", channel_title="Regular Channel", category_id="24",
                 subscriber_count=1_000, outlier_ratio=30.0),
        ]
        result = top10.build_top10(rows, now=NOW, sort="outlier")
        self.assertEqual([entry["title"] for entry in result], ["Keep me"])
        self.assertFalse(result[0]["is_auto_music_topic"])
        self.assertTrue(result[0]["outlier_eligible"])

    def test_outlier_sort_keeps_velocity_and_publish_time_tiebreakers(self):
        rows = [
            _row("Same ratio slow", "https://www.youtube.com/watch?v=s1", 10_000,
                 "2026-12-25T09:00:00Z", subscriber_count=100, outlier_ratio=100.0,
                 is_auto_music_topic=False, outlier_eligible=True),
            _row("Same ratio fast", "https://www.youtube.com/watch?v=s2", 90_000,
                 "2026-12-26T09:00:00Z", subscriber_count=900, outlier_ratio=100.0,
                 is_auto_music_topic=False, outlier_eligible=True),
        ]
        result = top10.build_top10(rows, now=NOW, sort="outlier")
        self.assertEqual(
            [entry["title"] for entry in result],
            ["Same ratio fast", "Same ratio slow"],
        )

    def test_invalid_sort_raises(self):
        with self.assertRaises(ValueError):
            top10.build_top10(ROWS, now=NOW, sort="bogus")

    def test_cli_outlier_sort_and_include_flag(self):
        rows = [
            _row("Regular", "https://www.youtube.com/watch?v=regular", 10_000,
                 "2026-12-26T09:00:00Z", subscriber_count=100, outlier_ratio=100.0,
                 is_auto_music_topic=False, outlier_eligible=True),
            _row("Topic", "https://www.youtube.com/watch?v=topic", 50_000,
                 "2026-12-26T09:00:00Z", subscriber_count=50, outlier_ratio=1000.0,
                 is_auto_music_topic=True, outlier_eligible=False),
        ]
        stdout = io.StringIO()
        with patch("sys.stdin", io.StringIO(json.dumps({"items": rows}))), redirect_stdout(stdout):
            exit_code = top10.main(["--sort", "outlier"])
        self.assertEqual(exit_code, 0)
        printed = json.loads(stdout.getvalue())
        self.assertEqual([entry["title"] for entry in printed], ["Regular"])
        self.assertIn("outlier_ratio", printed[0])
        self.assertIn("subscriber_count", printed[0])
        self.assertIn("is_auto_music_topic", printed[0])
        stdout = io.StringIO()
        with patch("sys.stdin", io.StringIO(json.dumps({"items": rows}))), redirect_stdout(stdout):
            exit_code = top10.main(["--sort", "outlier", "--include-auto-music-topic"])
        self.assertEqual(exit_code, 0)
        printed = json.loads(stdout.getvalue())
        self.assertEqual([entry["title"] for entry in printed], ["Topic", "Regular"])

    def test_cli_reads_stdin_and_prints_json(self):
        stdin = io.StringIO(json.dumps({"items": ROWS}))
        stdout = io.StringIO()
        with patch("sys.stdin", stdin), redirect_stdout(stdout):
            exit_code = top10.main(["--limit", "2"])
        self.assertEqual(exit_code, 0)
        printed = json.loads(stdout.getvalue())
        self.assertEqual(len(printed), 2)
        self.assertIn("velocity_score", printed[0])
        self.assertIn("track", printed[0])

    def test_cli_rejects_invalid_json(self):
        with patch("sys.stdin", io.StringIO("not json")):
            self.assertEqual(top10.main([]), 2)


if __name__ == "__main__":
    unittest.main()
