from datetime import datetime, timedelta, timezone
from pathlib import Path

import hosted_spread_map as sm

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 31, 9, 0, tzinfo=timezone.utc)


def row(vid, region, hours_ago, views, *, source=None, published=20, title="고양이 영상", rank=5, subs=1000):
    return {
        "observation_id": f"{vid}-{region}-{hours_ago}-{source}",
        "region": region, "topic": title, "source_name": source or f"YouTube mostPopular {region}",
        "source_url": f"https://www.youtube.com/watch?v={vid}", "source_rank": rank,
        "observed_at": (NOW - timedelta(hours=hours_ago)).isoformat(),
        "published_at": (NOW - timedelta(hours=published)).isoformat(),
        "views": views, "subscriber_count": subs, "duration_seconds": 30, "is_auto_music_topic": False,
    }


BASE = [row("zzzzzzzzzzz", "US", 50, 10, published=55)]  # oldest run of the window


def one(rows, vid="aaaaaaaaaaa"):
    return next(i for i in sm.build_spread_map(BASE + rows, NOW)["items"] if i["id"] == vid)


def test_route_is_ordered_by_first_run_and_same_run_countries_share_a_step():
    item = one([row("aaaaaaaaaaa", "US", 15, 100), row("aaaaaaaaaaa", "CA", 15, 100),
                row("aaaaaaaaaaa", "KR", 9, 400), row("aaaaaaaaaaa", "US", 9, 400)])
    assert [(s["markets"], s["after_hours"]) for s in item["route"]] == [(["CA", "US"], 0.0), (["KR"], 6.0)]
    assert item["started_before_window"] is False


def test_rate_uses_two_measurements_and_marks_a_single_one_as_average():
    measured = one([row("aaaaaaaaaaa", "US", 10, 1000), row("aaaaaaaaaaa", "US", 5, 6000)])
    assert (measured["rate_per_hour"], measured["rate_basis"]) == (1000, "measured")
    single = one([row("aaaaaaaaaaa", "US", 10, 1000)])
    assert (single["rate_per_hour"], single["rate_basis"]) == (100, "average")


def test_country_that_left_the_chart_is_not_active():
    item = one([row("aaaaaaaaaaa", "US", 10, 100), row("bbbbbbbbbbb", "US", 3, 100),
                row("aaaaaaaaaaa", "GB", 3, 200)])
    assert {m["code"]: m["active"] for m in item["markets"]} == {"US": False, "GB": True}


def test_search_hits_never_become_a_country_on_the_route():
    item = one([row("aaaaaaaaaaa", "CA", 5, 100, source="YouTube shortsSearch CA")])
    assert item["markets"] == [] and item["route"] == [] and item["found_by_search"] == ["CA"]


def test_already_present_in_oldest_run_is_flagged_and_old_videos_are_dropped():
    item = one([row("aaaaaaaaaaa", "US", 50, 10, published=40), row("aaaaaaaaaaa", "US", 5, 20, published=40)])
    assert item["started_before_window"] is True
    ids = {i["id"] for i in sm.build_spread_map(BASE, NOW)["items"]}
    assert "zzzzzzzzzzz" not in ids


def test_bands_kinds_and_empty_input():
    assert one([row("aaaaaaaaaaa", "US", 2, 5, published=6)])["band"] == "now"
    assert one([row("aaaaaaaaaaa", "US", 2, 5, published=30)])["band"] == "late"
    assert sm.content_kind("SZA - Low (Official Video) ft. Travis Scott") == "music"
    assert sm.content_kind("Star Wars Ahsoka Season 2 | Official Trailer 3") == "trailer"
    assert sm.content_kind("말귀 못 알아듣는 집사가 답답한 고양이") == "video"
    empty = sm.build_spread_map([], NOW)
    assert empty["items"] == [] and empty["collected_at"] is None


def test_api_route_requires_membership_and_page_uses_the_new_module():
    api = (ROOT / "api_server.py").read_text(encoding="utf-8")
    block = api.split('"/api/hosted/workspaces/{workspace_id}/spread-map"')[1][:900]
    assert "_require_workspace_member(" in block and "load_spread_map" in block
    page = (ROOT / "workspace.html").read_text(encoding="utf-8")
    assert '<script src="/frontend/nexus-spread-map.js"></script>' in page
    assert "nexus-spread-replay.js" not in page
    assert "nexus:spread-map-request" in page
    script = (ROOT / "frontend" / "nexus-spread-map.js").read_text(encoding="utf-8")
    for forbidden in ("fetch(", "XMLHttpRequest", "WebSocket"):
        assert forbidden not in script
    assert "prefers-reduced-motion" in script and "처음 발견된 순서" in script
    # publishing stays behind the existing human approval screens
    assert "nexus:studio-queue" in script and "/approve" not in script and "/publish" not in script
