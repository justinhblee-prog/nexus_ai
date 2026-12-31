from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import hosted_spread_map as spread
import hosted_trend_worker
import youtube_category_discovery as wide

NOW = datetime(2027, 1, 3, tzinfo=timezone.utc)


def video(market, vid, speed=1000.0, age=5.0, category="24"):
    return {"region": market, "source_url": "https://www.youtube.com/watch?v=" + vid, "topic": vid, "views": int(speed * age),
            "velocity_score": speed, "video_age_hours": age, "chart_category_id": category, "category_id": category,
            "channel_id": "c", "channel_title": "t", "source_name": wide.source_name(market)}


def collect(answer, markets=("KR", "US")):
    with patch.object(wide, "fetch_market_shorts", side_effect=answer) as fetch, \
            patch.object(wide, "attach_outlier_scores", side_effect=lambda rows, api_key=None: rows) as channels:
        out = wide.collect_wide_charts(markets, api_key="k")
    assert channels.call_count == 1  # one channel lookup for every chart together
    return (*out, fetch)


def test_reads_every_category_in_every_country_and_drops_old_uploads():
    def answer(market, category_id=None, **_):
        return [video(market, "shared00000", category=category_id), video(market, "old" + category_id, age=200)], None
    rows, sources, funnel, fetch = collect(answer)
    assert fetch.call_count == 2 * len(wide.WIDE_CATEGORIES)
    assert [r["region"] for r in rows] == ["KR", "US"]  # once per country, both countries kept
    assert funnel["in_two_or_more_countries"] == 1 and funnel["saved_videos"] == 1
    assert all(s["status"] == "success" for s in sources.values())


def test_a_missing_chart_is_not_a_failed_country():
    def answer(market, category_id=None, **_):
        return ([], "HTTPError_404") if market == "US" or category_id == "20" else ([video(market, "k" + category_id)], None)
    _, sources, funnel, _ = collect(answer)
    assert sources[wide.source_name("KR")]["status"] == "success" and sources[wide.source_name("KR")]["missing_categories"] == ["20"]
    assert sources[wide.source_name("US")]["status"] == "failed" and funnel["charts_missing"] == 8


def test_the_cap_keeps_all_countries_of_a_shared_video_and_every_category():
    rows = [video("KR", "both", 10), video("US", "both", 10)]
    rows += [video("KR", f"fast{n}", 9000 - n) for n in range(20)] + [video("KR", "pet", 5, category="15")]
    kept = wide.select_rows(rows, max_rows=4)
    assert [r["topic"] for r in kept].count("both") == 2 and "pet" in [r["topic"] for r in kept] and len(kept) == 4


def test_wide_rows_go_to_history_only():
    assert hosted_trend_worker.HISTORY_ONLY_PREFIX == wide.SOURCE_PREFIX == spread.WIDE_PREFIX


def seen(region, vid, hours_ago, age, source=None):
    return {"region": region, "topic": vid, "source_name": source or f"YouTube mostPopular {region}", "source_rank": 1,
            "source_url": "https://www.youtube.com/watch?v=" + vid, "views": 50000, "category_id": "24",
            "observed_at": (NOW - timedelta(hours=hours_ago)).isoformat(), "published_at": (NOW - timedelta(hours=age)).isoformat()}


def by_id(rows):
    return {i["id"]: i for i in spread.build_spread_map(rows, NOW)["items"]}


def test_an_older_upload_that_enters_a_chart_now_is_in_range():
    rows = [seen("KR", "always00000", h, 150) for h in (50, 26, 2)] + [seen("KR", "newhit00000", 2, 120)]
    items = by_id(rows)
    assert items["newhit00000"]["range_hours"] == 2 and items["newhit00000"]["age_hours"] == 120
    assert "always00000" not in items  # listed since the first run and uploaded long ago: not new


def test_the_first_reading_of_a_new_chart_never_invents_a_flow():
    wide_source = wide.source_name("BR")
    rows = [seen("US", "aaaaaaaaaaa", h, 30) for h in (28, 2)] + [seen("BR", "aaaaaaaaaaa", 2, 30, wide_source)]
    assert len(by_id(rows)["aaaaaaaaaaa"]["route"]) == 1
    # once that chart has been read before, a later arrival is a real one
    rows += [seen("BR", "bbbbbbbbbbb", 20, 40, wide_source)]
    route = by_id(rows)["aaaaaaaaaaa"]["route"]
    assert [step["markets"] for step in route] == [["US"], ["BR"]]
