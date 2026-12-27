import unittest
from datetime import date
from unittest.mock import patch

import hosted_history as hh


def _row(day, source="YouTube", region="KR", topic="t"):
    return {"observed_at": f"{day}T03:00:00Z", "source_name": source, "region": region, "topic": topic}


class HostedHistoryAggregationTests(unittest.TestCase):
    def test_empty_bucket_is_unknown_not_zero(self):
        out = hh.aggregate_history([_row("2026-12-01"), _row("2026-12-03")], date(2026, 12, 1), date(2026, 12, 3), "day")
        self.assertEqual([p["total"] for p in out["series"]], [1, None, 1])
        self.assertEqual(out["observed_bucket_count"], 2)
        self.assertEqual(out["average_per_bucket"], 1.0)

    def test_week_and_month_buckets_and_peak(self):
        rows = [_row("2026-12-01"), _row("2026-12-02"), _row("2026-12-02"), _row("2026-12-10")]
        week = hh.aggregate_history(rows, date(2026, 12, 1), date(2026, 12, 13), "week")
        self.assertEqual([p["bucket"] for p in week["series"]], ["2026-11-30", "2026-12-07"])
        self.assertEqual(week["peak"], {"bucket": "2026-11-30", "total": 3})
        month = hh.aggregate_history(rows, date(2026, 11, 20), date(2026, 12, 31), "month")
        self.assertEqual([p["bucket"] for p in month["series"]], ["2026-11-01", "2026-12-01"])
        self.assertIsNone(month["series"][0]["total"])
        self.assertEqual(month["series"][1]["total"], 4)

    def test_sources_are_kept_separate_and_top_source(self):
        rows = [_row("2026-12-01", "A"), _row("2026-12-01", "A"), _row("2026-12-01", "B", "US")]
        out = hh.aggregate_history(rows, date(2026, 12, 1), date(2026, 12, 1), "day")
        self.assertEqual(out["series"][0]["by_source"], {"A": 2, "B": 1})
        self.assertEqual(out["top_source"], {"name": "A", "count": 2})
        self.assertEqual(out["region_totals"], {"KR": 2, "US": 1})


class HostedHistoryLoadTests(unittest.TestCase):
    def test_load_history_builds_query_and_validates(self):
        seen = {}

        def fake(client, table, params, max_rows, page_size):
            seen.update(params)
            return [_row("2026-12-02")]

        with patch("hosted_trend_store._select_bounded_pages", fake):
            out = hh.load_history(object(), date(2026, 12, 1), date(2026, 12, 3), "day", region="KR", q="k*pop,(x)")
            self.assertEqual(seen["region"], "eq.KR")
            self.assertEqual(seen["topic"], "ilike.*kpopx*")
            self.assertNotIn("or", seen)
            self.assertTrue(seen["and"].startswith("(observed_at.gte."))
            self.assertEqual(out["unit"], "collected_observations")
            self.assertFalse(out["truncated"])
            with self.assertRaises(ValueError):
                hh.load_history(object(), date(2026, 12, 1), date(2026, 12, 3), "hour")
            with self.assertRaises(ValueError):
                hh.load_history(object(), date(2026, 1, 1), date(2026, 12, 3), "day")


if __name__ == "__main__":
    unittest.main()
