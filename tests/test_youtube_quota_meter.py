import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import youtube_shorts_discovery as yt


class _Resp:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


def _fake_get(url, params=None, timeout=None):
    if url == yt.SEARCH_URL:
        return _Resp({"items": [{"id": {"kind": "youtube#video", "videoId": "abcDEF12345"}, "snippet": {"title": "t"}}]})
    if url == yt.API_URL:
        return _Resp({"items": []})
    return _Resp({"items": []})


class QuotaMeterTests(unittest.TestCase):
    def setUp(self):
        yt.quota_reset()

    def test_report_levels_follow_projected_daily_percentage(self):
        env = {"NEXUS_YOUTUBE_DAILY_QUOTA_UNITS": "10000", "NEXUS_TREND_RUNS_PER_DAY": "4"}
        yt._quota_add(100)
        self.assertEqual(yt.quota_report(env)["level"], "ok")  # 400 / 10000
        yt.quota_reset()
        for _ in range(20):
            yt._quota_add(100)  # 2000 * 4 = 8000 -> 80%
        report = yt.quota_report(env)
        self.assertEqual(report["projected_daily_units"], 8000)
        self.assertEqual(report["projected_daily_pct"], 80.0)
        self.assertEqual(report["level"], "warn")
        for _ in range(5):
            yt._quota_add(100)  # 2500 * 4 = 10000 -> 100%
        self.assertEqual(yt.quota_report(env)["level"], "over")

    def test_bad_env_values_fall_back_to_defaults(self):
        yt._quota_add(100)
        report = yt.quota_report({"NEXUS_YOUTUBE_DAILY_QUOTA_UNITS": "abc", "NEXUS_TREND_RUNS_PER_DAY": "-3"})
        self.assertEqual(report["daily_limit_units"], 10000)
        self.assertEqual(report["runs_per_day"], 4)

    def test_search_and_video_lookup_are_counted_as_101_units(self):
        with mock.patch.object(yt.requests, "get", side_effect=_fake_get):
            yt.fetch_market_viral_search(
                "KR", query="리뷰", track=yt.TRACK_SHOPPING_REVIEW, api_key="k",
                now=datetime(2026, 12, 27, tzinfo=timezone.utc),
            )
        report = yt.quota_report({})
        self.assertEqual(report["units_this_run"], 101)
        self.assertEqual(report["calls_this_run"], 2)

    def test_most_popular_chart_is_counted_as_one_unit(self):
        with mock.patch.object(yt.requests, "get", side_effect=_fake_get):
            yt.fetch_market_shorts("US", api_key="k")
        self.assertEqual(yt.quota_report({})["units_this_run"], 1)

    def test_missing_key_makes_no_calls_and_prints_nothing(self):
        lines = []
        yt.fetch_market_viral_search("KR", query="x", api_key="")
        self.assertIsNone(yt.emit_quota_report({}, out=lines.append))
        self.assertEqual(lines, [])

    def test_emit_prints_annotation_and_writes_step_summary(self):
        for _ in range(25):
            yt._quota_add(100)
        with tempfile.TemporaryDirectory() as tmp:
            summary = os.path.join(tmp, "summary.md")
            env = {"GITHUB_STEP_SUMMARY": summary}
            lines = []
            report = yt.emit_quota_report(env, out=lines.append)
            self.assertEqual(report["level"], "over")
            self.assertTrue(any(line.startswith("::error") for line in lines))
            with open(summary, encoding="utf-8") as handle:
                self.assertIn("YouTube quota meter", handle.read())


if __name__ == "__main__":
    unittest.main()
