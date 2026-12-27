from datetime import date

import pytest

import hosted_history as hh


def _row(day, source="YouTube", region="KR", topic="t"):
    return {"observed_at": f"{day}T03:00:00Z", "source_name": source, "region": region, "topic": topic}


def test_empty_bucket_is_unknown_not_zero():
    out = hh.aggregate_history([_row("2026-12-01"), _row("2026-12-03")], date(2026, 12, 1), date(2026, 12, 3), "day")
    assert [p["total"] for p in out["series"]] == [1, None, 1]
    assert out["observed_bucket_count"] == 2
    assert out["average_per_bucket"] == 1.0


def test_week_and_month_buckets_and_peak():
    rows = [_row("2026-12-01"), _row("2026-12-02"), _row("2026-12-02"), _row("2026-12-10")]
    week = hh.aggregate_history(rows, date(2026, 12, 1), date(2026, 12, 13), "week")
    assert [p["bucket"] for p in week["series"]] == ["2026-11-30", "2026-12-07"]
    assert week["peak"] == {"bucket": "2026-11-30", "total": 3}
    month = hh.aggregate_history(rows, date(2026, 11, 20), date(2026, 12, 31), "month")
    assert [p["bucket"] for p in month["series"]] == ["2026-11-01", "2026-12-01"]
    assert month["series"][0]["total"] is None and month["series"][1]["total"] == 4


def test_sources_are_kept_separate_and_top_source():
    rows = [_row("2026-12-01", "A"), _row("2026-12-01", "A"), _row("2026-12-01", "B", "US")]
    out = hh.aggregate_history(rows, date(2026, 12, 1), date(2026, 12, 1), "day")
    assert out["series"][0]["by_source"] == {"A": 2, "B": 1}
    assert out["top_source"] == {"name": "A", "count": 2}
    assert out["region_totals"] == {"KR": 2, "US": 1}


def test_load_history_validates_and_builds_query(monkeypatch):
    seen = {}

    def fake(client, table, params, max_rows, page_size):
        seen.update(params)
        return [_row("2026-12-02")]

    import hosted_trend_store
    monkeypatch.setattr(hosted_trend_store, "_select_bounded_pages", fake)
    out = hh.load_history(object(), date(2026, 12, 1), date(2026, 12, 3), "day", region="KR", q="k*pop,(x)")
    assert seen["region"] == "eq.KR" and seen["topic"] == "ilike.*kpopx*"
    assert "or" not in seen and seen["and"].startswith("(observed_at.gte.")
    assert out["unit"] == "collected_observations" and out["truncated"] is False
    with pytest.raises(ValueError):
        hh.load_history(object(), date(2026, 12, 1), date(2026, 12, 3), "hour")
    with pytest.raises(ValueError):
        hh.load_history(object(), date(2026, 1, 1), date(2026, 12, 3), "day")
