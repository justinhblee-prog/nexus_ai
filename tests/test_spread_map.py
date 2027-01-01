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


def test_korean_category_chart_gives_a_category_but_is_not_a_country_chart():
    item = one([row("aaaaaaaaaaa", "KR", 5, 100, source="YouTube KR차트 Pets & Animals")])
    assert item["markets"] == [] and item["charts"] == ["KR"] and item["category"] == "동물"


def test_search_terms_are_grouped_by_first_run_and_routine_terms_are_marked():
    def term(topic, region, hours_ago):
        return {"topic": topic, "region": region, "observed_at": (NOW - timedelta(hours=hours_ago)).isoformat()}
    data = sm.build_search_spread([term("Roblox Replay", "US", 9), term("roblox replay", "KR", 3), term("Arsenal vs Chelsea", "GB", 3),
                                   term("wetter morgen", "DE", 3), term("gone", "FR", 20)], NOW)
    by = {i["title"]: i for i in data["items"]}
    assert [(s["markets"], s["after_hours"]) for s in by["Roblox Replay"]["route"]] == [(["US"], 0.0), (["KR"], 6.0)]
    assert (by["Arsenal vs Chelsea"]["kind"], by["wetter morgen"]["kind"], by["Roblox Replay"]["kind"]) == ("sports", "routine", "topic")
    assert "gone" not in by and data["markets"] == ["DE", "FR", "GB", "KR", "US"]
    assert sm.build_search_spread([], NOW)["items"] == []


def test_already_present_in_oldest_run_is_flagged_and_old_videos_are_dropped():
    item = one([row("aaaaaaaaaaa", "US", 50, 10, published=40), row("aaaaaaaaaaa", "US", 5, 20, published=40)])
    assert item["started_before_window"] is True
    ids = {i["id"] for i in sm.build_spread_map(BASE, NOW)["items"]}
    assert "zzzzzzzzzzz" not in ids


def test_bands_kinds_and_empty_input():
    assert one([row("aaaaaaaaaaa", "US", 2, 5, published=6)])["band"] == "now"
    assert one([row("aaaaaaaaaaa", "US", 2, 5, published=30)])["band"] == "now"  # older upload, new on the chart 5 hours ago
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
    assert '<script src="/frontend/nexus-flow-map.js"></script>' in page and "nexus-spread-map.js" not in page
    assert "nexus-spread-replay.js" not in page
    assert "nexus:spread-map-request" in page
    script = (ROOT / "frontend" / "nexus-flow-map.js").read_text(encoding="utf-8")
    for forbidden in ("fetch(", "XMLHttpRequest", "WebSocket"):
        assert forbidden not in script
    assert "처음 발견된 순서" in script and "증명하지는 않습니다" in script
    # one map: the flow lens draws through the existing flat map and globe, never a second map
    engine = (ROOT / "frontend" / "nexus-command-map.js").read_text(encoding="utf-8")
    assert engine.count("setFlows(flows)") == 2 and "<svg viewBox=\"0 0 360" not in script
    # the tap handler has a local "state" (the drag); it must not read flows from it
    tap = engine.split("const onStagePointerUpPan")[1].split("const nameOf")[0]
    assert "flowsOn()" in tap and "state.flows" not in tap
    # one basis: page-wide totals are hidden on the flow map, and an empty range says why
    css = (ROOT / "frontend" / "nexus-flow-map.css").read_bytes().decode("utf-8", "replace")
    assert ".ngi-market-map.nfm-on) :is(.ngi-kpis,#ngi-kpi-panel)" in css and "function whyEmpty()" in script
    # in/out can be opened by category, and the saved category number reaches the map
    assert "function matrix(c)" in script and "data-nfm-cell" in script
    # several topics can be requested at once
    assert "data-nfm-pick" in script and 'choices("bulk")' in script and 'has("bulk")' in script
    # publishing stays behind the existing human approval screens
    assert "nexus:studio-queue" in script and "/approve" not in script and "/publish" not in script


def test_saved_category_number_names_the_video_and_marks_music():
    from datetime import datetime, timezone
    import hosted_spread_map as spread

    def row(video, category):
        return {"observation_id": video, "region": "US", "topic": "clip " + video, "source_name": "YouTube US",
                "source_url": "https://www.youtube.com/watch?v=" + video, "source_rank": 1, "views": 90000,
                "observed_at": "2027-01-01T06:00:00Z", "published_at": "2027-01-01T01:00:00Z", "category_id": category}

    now = datetime(2027, 1, 1, 7, tzinfo=timezone.utc)
    rows = [row("aaaaaaaaaaa", "20"), row("bbbbbbbbbbb", "10"), row("ccccccccccc", None)]
    found = {item["id"]: item for item in spread.build_spread_map(rows, now)["items"]}
    assert found["aaaaaaaaaaa"]["category"] == "게임"
    assert found["bbbbbbbbbbb"]["kind"] == "music"
    assert found["ccccccccccc"]["category"] == ""  # unknown stays unknown
    assert "category_id" in spread._SELECT
