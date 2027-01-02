"""Spread velocity: speed (not size) orders the seeds, the search stays inside its budget, and only
fast-spreading videos become production candidates. Songs reach production only as guarded explainers."""
from datetime import datetime, timedelta, timezone

import auto_make as auto
import spread_velocity as sv

NOW = datetime(2027, 1, 2, 12, tzinfo=timezone.utc)


def iso(hours_ago):
    return (NOW - timedelta(hours=hours_ago)).isoformat()


def seed(vid, history, markets=("KR",), kind="video", category="연예·방송", title=None, age=10, fresh=()):
    return {"id": vid, "title": title or f"Someone's {vid} thing goes around", "url": f"https://www.youtube.com/watch?v={vid:0>11}",
            "kind": kind, "category": category, "age_hours": age, "views": history[-1][1], "rate_per_hour": 100,
            "history": [[iso(h), v] for h, v in history], "charts": [],
            "markets": [{"code": c, "active": True, "first": iso(2 if c in fresh else 30)} for c in markets],
            "route": [{"markets": list(markets)}], "found_by_search": []}


def related_rows(recent, previous):
    rows = {}
    for n in range(recent):
        rows[f"r{n}"] = {"published_at": NOW - timedelta(hours=3), "title": "dance challenge", "duration_seconds": 30, "views": 10, "channel_id": f"c{n}"}
    for n in range(previous):
        rows[f"p{n}"] = {"published_at": NOW - timedelta(hours=30), "title": "cover", "duration_seconds": 200, "views": 5, "channel_id": f"d{n}"}
    return rows


def test_acceleration_compares_the_last_interval_with_the_one_before():
    assert sv.acceleration([[iso(4), 0], [iso(2), 100], [iso(0), 500]]) == 4.0
    assert sv.acceleration([[iso(2), 100], [iso(0), 500]]) is None  # two readings are not a trend yet
    assert sv.acceleration([[iso(4), 0], [iso(2), 100], [iso(0), 100]]) == 0.0


def test_seeds_are_ordered_by_speed_not_size_and_the_budget_stops_the_search():
    big_slow = seed("big", [(4, 1_000_000), (2, 1_100_000), (0, 1_150_000)], markets=("US", "JP", "KR"))
    small_fast = seed("small", [(4, 100), (2, 200), (0, 2_000)], fresh=("KR",))
    calls = []

    def search(params):
        calls.append(params)
        return [{"id": {"videoId": f"x{len(calls)}"}}], None

    results, spent = sv.spread_search([big_slow, small_fast], key="k", now=NOW, budget=150,
                                      search=search, details=lambda ids: related_rows(1, 0))
    assert list(results) == ["small"] and len(calls) == 1 and spent == 101  # one search + one details unit fit in 150
    assert "videoDuration" not in calls[0]  # every kind of video, not only Shorts
    assert sv.spread_search([small_fast], key="", now=NOW, budget=3000) == ({}, 0)


def test_run_budget_splits_the_daily_units_over_the_runs():
    assert sv.run_budget({"NEXUS_SPREAD_DAILY_UNITS": "3000", "NEXUS_TREND_RUNS_PER_DAY": "6"}) == 500
    assert sv.DEFAULT_DAILY_UNITS == 2000
    assert sv.run_budget({}) == 2000 // sv.DEFAULT_RUNS_PER_DAY == 333
    assert sv.enabled({}) and not sv.enabled({"NEXUS_SPREAD_SEARCH_ENABLED": "false"})


def test_only_fast_spreading_seeds_with_enough_uploads_and_countries_are_candidates():
    two = seed("a", [(4, 0), (2, 100), (0, 200)], markets=("KR", "JP"))
    growing = {"related": 12, "growth": 3.0, "acceleration": 1.0}
    assert sv.is_candidate(two, growing)
    assert not sv.is_candidate(two, {**growing, "growth": 1.0})  # neither faster nor more uploads
    assert not sv.is_candidate(two, {**growing, "related": 3})
    assert not sv.is_candidate(seed("b", [(0, 1)]), growing)  # one country only
    assert not sv.is_candidate(two, {**growing, "error": "quotaExceeded"})


def test_related_uploads_are_split_by_day_and_kind():
    result, units = sv.search_related(seed("c", [(0, 1)], title="ILLIT (아일릿) '체포하겠어' Official MV"), key="k", now=NOW,
                                      search=lambda params: ([{"id": {"videoId": "z"}}], None), details=lambda ids: related_rows(6, 2))
    assert result["query"] == "ILLIT 체포하겠어"
    assert (result["recent"], result["previous"], result["growth"], result["related"]) == (6, 2, 3.0, 8)
    assert result["kinds"] == {"dance": 6, "cover": 2} and units == 101


def test_a_song_reaches_production_only_as_a_flagged_explainer_of_a_fast_spreading_seed():
    song = seed("s", [(4, 0), (2, 100), (0, 900)], markets=("KR", "JP"), kind="music", category="음악",
                title="Idol group new song goes viral everywhere")
    compilation = {**seed("t", [(0, 1)], markets=("KR", "JP"), kind="music", category="음악"),
                   "title": "Idol songs playlist 1 hour nonstop"}
    fast = {"related": 20, "recent": 15, "previous": 5, "growth": 3.0, "acceleration": 9.0, "kinds": {"dance": 10}}
    assert auto.choose([song], {}) == []  # no expert pick and no spread: never
    assert auto.choose([compilation], {}, spread={"t": fast}) == []  # a compilation cannot be explained
    picked = auto.choose([song], {}, spread={"s": fast})
    assert [i["id"] for i, _ in picked] == ["s"]
    order = auto.order_item(picked[0][0], picked[0][1], "", auto.NAMES)["auto"]
    assert order["review_flag"] is True and order["clip_rules"] == list(auto.SONG_RULES) and order["category"] == "음악"
    assert any("원곡 재업로드" in r for r in order["clip_rules"]) and any("비공개 선테스트" in r for r in order["clip_rules"])
    assert order["why"][0].startswith("확산 속도") and len(order["why"]) <= 6 and len(order["clip_rules"]) <= 8


def test_a_fast_spreading_video_is_chosen_without_the_experts_but_safety_rules_stay():
    plain = seed("v", [(4, 0), (2, 100), (0, 900)], markets=("KR", "JP"), category="테크·AI",
                 title="New phone trick everybody copies today")
    fast = {"related": 20, "recent": 15, "previous": 5, "growth": 3.0, "acceleration": 9.0, "kinds": {}}
    assert [i["id"] for i, _ in auto.choose([plain], {}, spread={"v": fast})] == ["v"]
    accident = {**plain, "id": "w", "title": "Terrible road accident caught on camera today"}
    old = {**plain, "id": "o", "age_hours": 60}
    assert auto.choose([accident, old], {}, spread={"w": fast, "o": fast}) == []


def test_fast_spreading_is_off_without_a_key_or_when_switched_off():
    items = [seed("v", [(0, 1)])]
    assert auto.fast_spreading(items, NOW, env={}) == {}
    assert auto.fast_spreading(items, NOW, env={"NEXUS_YOUTUBE_DATA_API_KEY": "k", "NEXUS_SPREAD_SEARCH_ENABLED": "false"}) == {}
