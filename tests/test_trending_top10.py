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
