import unittest
from pathlib import Path
from unittest.mock import patch

import youtube_category_discovery as wide

ROOT = Path(__file__).resolve().parents[1]


def test_recheck_asks_fifty_ids_per_unit_and_skips_unusable_answers():
    class Answer:
        def raise_for_status(self):
            return None

        def json(self):
            good = {"id": "a" * 11, "snippet": {"title": "t", "publishedAt": "2027-01-01T00:00:00Z", "categoryId": "20"}, "statistics": {"viewCount": "12"}}
            return {"items": [good, {"id": "b" * 11, "snippet": {"title": "hidden", "publishedAt": "x"}, "statistics": {}}]}
    with patch.object(wide.requests, "get", return_value=Answer()) as get:
        rows = wide.recheck_videos([f"{n:011d}" for n in range(60)] + ["bad id"], api_key="k")
    assert get.call_count == 2 and [r["views"] for r in rows] == [12, 12] and rows[0]["regions"] == []
    assert wide.recheck_videos(["a" * 11], api_key="") == []


def test_the_screen_never_calls_the_network_and_never_approves():
    script = (ROOT / "frontend/nexus-simulation.js").read_text(encoding="utf-8")
    for word in ("fetch(", "XMLHttpRequest", "/approve", "/publish"):
        assert word not in script
    assert "nexus:studio-queue" in script and "nexus:simulation-request" in script
    # unknown results are shown as unknown, and a rule is checked on days it was not chosen from
    assert "모두 실패로 보면" in script and "!p.check && fits(r, p)" in script
    page = (ROOT / "workspace.html").read_text(encoding="utf-8")
    assert "/frontend/nexus-simulation.js" in page and "/frontend/nexus-simulation.css" in page


def test_the_route_needs_membership_and_the_functions_are_not_public():
    block = (ROOT / "api_server.py").read_text(encoding="utf-8").split("def hosted_trend_simulation(")[1].split("@app.")[0]
    assert "_require_workspace_member(" in block
    sql = (ROOT / "supabase/migrations/20270101120000_nexus_trend_simulation.sql").read_text(encoding="utf-8")
    assert "list_public_trend_videos_to_recheck(timestamptz, integer) FROM PUBLIC, anon, authenticated" in sql
    assert "get_public_trend_simulation(text, integer) FROM PUBLIC, anon" in sql and "SECURITY DEFINER" not in sql


def test_music_trailers_and_matches_are_left_out_like_on_the_map():
    import hosted_spread_map as spread
    points = [["a", "고양이 일상", "15", False], ["b", "Movie | Official Trailer", "1", False], ["c", "song", "10", False], ["d", "A vs B highlights", "17", False]]
    assert [p[0] for p in spread.makeable_points(points)] == ["a"] and spread.makeable_points(None) == []


def test_the_curve_adds_values_at_the_end_and_keeps_the_function_private():
    sql = (ROOT / "supabase/migrations/20270101180000_nexus_simulation_curve.sql").read_text(encoding="utf-8")
    assert "p.regions, later.views, round(later.hours::numeric, 1), p.subs, curve.steps" in sql
    assert "FROM PUBLIC, anon" in sql and "SECURITY DEFINER" not in sql and "ALTER TABLE" not in sql


def test_graphs_use_the_choosing_period_and_every_try_raises_the_bar():
    script = (ROOT / "frontend/nexus-simulation.js").read_text(encoding="utf-8")
    assert "!p.check && fits(S.rule, p, d.key)" in script
    assert "luck() * Math.sqrt" in script and "fragile(s)" in script
    assert "비슷한 과거 영상이 부족해 예상 범위를 그리지 않습니다" in script


def test_graphs_without_an_outcome_still_show_the_collected_videos():
    script = (ROOT / "frontend/nexus-simulation.js").read_text(encoding="utf-8")
    for view in ("영상 분포", "성장 곡선", "올린 시각", "발견 흐름", "분야 비교"):
        assert view in script
    # a graph of upload hours shows when charting videos went up, never that the hour makes a video succeed
    assert "이 시각에 올리면 뜬다는 뜻은 아닙니다" in script
    assert "S.data[S.src].every.filter" in script

def test_candidates_include_the_ones_that_never_rise_and_respect_day_limits():
    sql = (ROOT / "supabase/migrations/20270102090000_nexus_trend_candidates.sql").read_text(encoding="utf-8")
    assert "80 - used.searches" in sql and "1800 - used.channels" in sql and "SECURITY DEFINER" not in sql
    assert "get_public_trend_candidates(integer) FROM PUBLIC, anon" in sql
    script = (ROOT / "frontend/nexus-simulation.js").read_text(encoding="utf-8")
    assert "p.done = last - p.at >= 48 * 3600000;" in script  # a hit is not counted earlier than a miss
    assert '["rising", "뜰 후보"]' in script and "이틀 안에 차트 진입" in script


def test_a_candidate_is_new_makeable_and_not_on_a_chart():
    from datetime import datetime, timedelta, timezone
    import rising_candidates as rising
    now = datetime(2027, 1, 2, tzinfo=timezone.utc)
    ago = lambda h: (now - timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    channel = "UC" + "a" * 22

    def video(vid, hours, views, category="24"):
        return {"id": vid, "snippet": {"title": vid, "publishedAt": ago(hours), "categoryId": category, "channelId": channel},
                "statistics": {"viewCount": str(views)}, "contentDetails": {"duration": "PT45S"}}
    store = {v["id"]: v for v in (video("new00000000", 1, 5), video("oncharts000", 1, 9), video("music000000", 1, 9, "10"),
                                  video("fresh000000", 3, 700), video("old10000000", 60, 100), video("old20000000", 70, 300), video("old30000000", 90, 200))}

    def get(url, params, key):
        if url.endswith("/search"):
            return [{"id": {"videoId": v}} for v in ("new00000000", "oncharts000", "music000000", "deleted0000")], None
        if url.endswith("/playlistItems"):
            return [{"contentDetails": {"videoId": v}} for v in ("fresh000000", "old10000000", "old20000000", "old30000000")], None
        return [store[v] for v in params["id"].split(",") if v in store], None
    with patch.object(rising, "_get", get), patch.object(rising.yt, "fetch_channel_subscriber_counts", lambda ids, api_key: {channel: 50}):
        rows, baselines, counts = rising.collect(["KR"], [channel, "bad"], known={"oncharts000"}, searches=1, api_key="k", now=now)
    found = {row["video_id"]: row for row in rows}
    assert set(found) == {"new00000000", "fresh000000"} and baselines == {channel: 200}
    assert found["fresh000000"]["source"] == "channel_watch" and found["fresh000000"]["channel_median"] == 200
    assert found["new00000000"]["region"] == "KR" and counts["skipped"] == {"known": 1, "music_or_news": 1, "gone": 1}


def test_searching_stops_when_the_free_bucket_is_empty():
    import rising_candidates as rising
    from datetime import datetime, timezone
    with patch.object(rising, "_get", return_value=([], "HTTPError_403")) as get:
        found, calls, errors = rising.newest_uploads([("KR", "24")] * 9, key="k", now=datetime.now(timezone.utc))
    assert not found and calls == 1 == get.call_count and errors == {"HTTPError_403": 1}
    jobs = rising.search_jobs([f"C{n}" for n in range(46)], 0, 322)
    assert len(set(jobs)) == 322


def test_a_failed_sample_never_loses_the_charts():
    import hosted_trend_worker as worker
    with patch.object(worker.rising_candidates, "enabled", return_value=True):
        assert worker.persist_candidates(object(), "x", []) == 0


def test_each_part_of_the_screen_is_found_by_a_name_no_control_uses():
    import re
    script = (ROOT / "frontend/nexus-simulation.js").read_text(encoding="utf-8")
    parts = re.findall(r'swap\(h\.querySelector\("\[(data-nsim-[a-z]+)\]"\)', script)
    assert len(parts) == 4  # tiles, experts, more, today
    for name in parts:  # a slider once shared the experts' name, so an open condition box swallowed the verdicts
        assert name + '="' not in script, name


def test_drawings_follow_the_real_size_and_text_keeps_the_size_the_reader_chose():
    script = (ROOT / "frontend/nexus-simulation.js").read_text(encoding="utf-8")
    style = (ROOT / "frontend/nexus-simulation.css").read_text(encoding="utf-8")
    assert 'room("curve")' in script and 'room("flow")' in script
    assert "c.clientWidth / (b.width || 1)" in script  # a dot is found where it is seen, also when enlarged
    assert "zoom:" not in style and "min-width:2200px" in style


def test_a_condition_can_be_chosen_by_its_bars_not_only_by_the_small_handles():
    script = (ROOT / "frontend/nexus-simulation.js").read_text(encoding="utf-8")
    assert "[data-nsim-box] .nsim-bars,#nexus-simulation [data-nsim-box] .nsim-two" in script
    assert "막대를 누르거나 끌어 고릅니다" in script


def test_foreign_titles_use_the_page_translation_and_orders_keep_the_original():
    script = (ROOT / "frontend/nexus-simulation.js").read_text(encoding="utf-8")
    shared = (ROOT / "frontend/nexus-content-translate.js").read_text(encoding="utf-8")
    assert "NexusContentTranslate" in script and "NexusContentTranslate" in (ROOT / "frontend/nexus-flow-map.js").read_text(encoding="utf-8")
    assert "< 6000" in shared and "nexus:titles-translated" in shared  # the address of one request stays short
    assert "/\\p{L}/u.test(text)" in shared  # Thai, Japanese or Arabic titles have no Latin letter
    assert "topic: x.title" in script  # a request is made with the real title, not a machine reading


def test_map_and_simulation_text_has_one_size_setting_like_the_other_pages():
    import re
    for name in ("nexus-flow-map", "nexus-simulation"):
        style = (ROOT / f"frontend/{name}.css").read_text(encoding="utf-8")
        assert not re.search(r"font-size:[0-9.]+px", style), name  # every size follows --nx-fs
    assert ":root{--nx-fs:.875}" in (ROOT / "frontend/nexus-flow-map.css").read_text(encoding="utf-8")


def test_a_video_can_be_left_for_the_next_one_without_the_list():
    script = (ROOT / "frontend/nexus-flow-map.js").read_text(encoding="utf-8")
    assert script.count("pager(i)") == 3 and "data-nfm-step" in script  # above and below the video, and its own definition


def test_automatic_production_orders_carry_measured_facts_and_never_approve():
    import pytest
    from pydantic import ValidationError
    from api_server import LipsyncOrderCreateReq
    spec = {"announcer": "cg10_front", "rights_confirmed": True, "auto": {"title": "Elephant", "views": 20400000, "first": ["인도"]}}
    made = LipsyncOrderCreateReq(title="코끼리", spec=spec).spec.model_dump(exclude_none=True)
    assert made["script"] == "" and made["auto"]["views"] == 20400000 and "in_korea" not in made["auto"]
    with pytest.raises(ValidationError):
        LipsyncOrderCreateReq(title="x", spec={**spec, "auto": {"title": "x", "url": "javascript:alert(1)"}})
    with pytest.raises(ValidationError):
        LipsyncOrderCreateReq(title="x", spec={**spec, "auto": {"title": "x", "approve": True}})
    block = (ROOT / "api_server.py").read_text(encoding="utf-8").split("def hosted_lipsync_order_create(")[1].split("@app.")[0]
    assert "Script required" in block  # an order with neither a script nor facts is refused
    script = (ROOT / "frontend/nexus-auto-make.js").read_text(encoding="utf-8")
    for word in ("/approve", "/publish", "fetch("):
        assert word not in script


def test_a_menu_click_does_not_read_the_same_list_again():
    page = (ROOT / "workspace.html").read_text(encoding="utf-8")
    assert "loadReviewBlogQueue(300000)" in page and "reviewBlogRead.at<maxAgeMs" in page
    assert "if (due()) load(el)" in (ROOT / "frontend/nexus-lipsync-orders.js").read_text(encoding="utf-8")


def test_rising_candidates_run_even_when_the_wide_save_or_purge_fails():
    import hosted_trend_worker as worker
    calls = []

    class Admin:
        def list_public_trend_videos_to_recheck(self, stamp):
            return []

        def insert_public_trend_video_run(self, scan, videos):
            raise RuntimeError("insert failed")

        def purge_public_trend_video_runs(self, days):
            raise AssertionError("purge must not run after a failed insert")

    videos = [{"video_id": "a" * 11}]
    with patch.object(worker.youtube_category_discovery, "wide_discovery_enabled", return_value=True), \
            patch.object(worker.youtube_category_discovery, "collect_wide_videos", return_value=(videos, ["KR"], {})), \
            patch.object(worker, "persist_candidates", side_effect=lambda *a: calls.append(a) or 3):
        assert worker.persist_wide_videos(Admin()) == 0
    assert len(calls) == 1 and calls[0][2] == videos

    class PurgeFails(Admin):
        def insert_public_trend_video_run(self, scan, videos):
            return None

        def purge_public_trend_video_runs(self, days):
            raise RuntimeError("purge timed out")

    calls.clear()
    with patch.object(worker.youtube_category_discovery, "wide_discovery_enabled", return_value=True), \
            patch.object(worker.youtube_category_discovery, "collect_wide_videos", return_value=(videos, ["KR"], {})), \
            patch.object(worker, "persist_candidates", side_effect=lambda *a: calls.append(a) or 3):
        assert worker.persist_wide_videos(PurgeFails()) == 1
    assert len(calls) == 1

    calls.clear()
    with patch.object(worker.youtube_category_discovery, "wide_discovery_enabled", return_value=False), \
            patch.object(worker, "persist_candidates", side_effect=lambda *a: calls.append(a) or 3):
        assert worker.persist_wide_videos(Admin()) == 0
    assert len(calls) == 1 and calls[0][2] == []


def test_a_candidate_failure_names_its_stage():
    import contextlib
    import io

    import hosted_trend_worker as worker

    class Admin:
        def plan_public_trend_candidates(self, stamp):
            return {"channels": [], "measure": [], "searches": 0, "rotation": 0}

        def save_public_trend_candidates(self, *args):
            raise RuntimeError("save failed")

    out = io.StringIO()
    with contextlib.redirect_stdout(out), \
            patch.object(worker.rising_candidates, "enabled", return_value=True), \
            patch.object(worker.rising_candidates, "collect",
                         return_value=([], {}, {"candidates": 0, "search_errors": {}})):
        assert worker.persist_candidates(Admin(), "2027-01-02T00:00:00+00:00", []) == 0
    out = out.getvalue()
    assert "stage=save" in out and "Rising candidates collected:" in out


def test_candidate_rows_are_validated_before_the_save_transaction():
    import rising_candidates as rising
    item = {"id": "a" * 11,
            "snippet": {"title": "bad\x00title", "publishedAt": "2027-01-02T00:00:00Z",
                        "categoryId": "12345", "channelId": "not a channel!"},
            "statistics": {"viewCount": "7"}, "contentDetails": {"duration": "PT30S"}}
    with patch.object(rising, "_get", return_value=([item], None)):
        rows = rising.video_details(["a" * 11], key="k")
    row = rows["a" * 11]
    assert row["title"] == "badtitle" and row["category_id"] is None and row["channel_id"] is None


def test_the_rising_fix_migration_indexes_and_filters_instead_of_rolling_back():
    sql = (ROOT / "supabase/migrations/20270103120000_nexus_rising_candidates_fix.sql").read_text(encoding="utf-8")
    assert "public_trend_video_runs_video_idx" in sql and "public_trend_video_runs_channel_idx" in sql
    assert "x.source IN ('new_upload', 'channel_watch')" in sql
    assert "'last_run', (SELECT max(run_at) FROM public.public_trend_candidate_scans)" in sql
    assert "SECURITY DEFINER" not in sql


class TrendSimulationMusicContractTests(unittest.TestCase):
    """2027-01-02: the route used to run makeable_points() and drop every music video, so on production
    searching "체포하겠어" (BACYGuQjvNQ, p[3]=true) could never reach the browser. The route now sends the
    data-flagged music through; the screen (PR #407) keeps it out of the default counts and adds it when
    a search word is applied. Trailers and match footage stay out as on the flow map."""

    MUSIC = ["BACYGuQjvNQ", "ILLIT (아일릿) '체포하겠어 (You’re Under Arrest)' | PRESS START♥︎ ENCORE in JAPAN",
             None, True, "2026-12-31T12:00:00+00:00", "2027-01-01T03:00:00+00:00", 152000, ["KR", "JP"],
             240000, 24.0, 1200, [1.0, 152000]]

    def test_simulation_keeps_music_flagged_by_the_data_and_still_drops_trailers_and_matches(self):
        import hosted_spread_map as spread
        plain = ["a", "고양이 일상", "15", False]
        category_music = ["c", "song", "10", False]
        trailer = ["b", "Movie | Official Trailer", "1", False]
        sports = ["d", "A vs B highlights", "17", False]
        title_only_music = ["e", "SZA - Low (Official Video) ft. Travis Scott", "24", False]
        kept = spread.simulation_points([plain, trailer, self.MUSIC, category_music, sports, title_only_music])
        self.assertEqual([p[0] for p in kept], ["a", "BACYGuQjvNQ", "c"])
        self.assertIs(kept[1], self.MUSIC)  # the stored point goes through untouched
        self.assertEqual(kept[1][1:4], self.MUSIC[1:4])
        self.assertEqual(spread.simulation_points(None), [])
        # title-only music has no p.music flag on the screen, so keeping it would change the default counts
        self.assertNotIn("e", [p[0] for p in kept])
        # the flow map keeps its own exclusion of music unchanged
        self.assertEqual([p[0] for p in spread.makeable_points([plain, self.MUSIC, trailer, category_music, sports])], ["a"])

    def test_the_route_returns_the_music_point_in_the_response_json(self):
        import importlib
        import sys
        import types
        from types import SimpleNamespace
        calls = []
        music = self.MUSIC

        class Client:
            def rpc(self, name, args):
                calls.append((name, args))
                return {"first_run": "2026-12-30T00:00:00Z", "last_run": "2027-01-02T06:00:00Z",
                        "points": [["b", "Movie | Official Trailer", "1", False], music]}

        request = SimpleNamespace(state=SimpleNamespace(hosted_user={"user_id": "user-1"}))
        # CI's lightweight python-checks installs no media/LLM extras, so stub what api_server imports at load
        stubs = {name: types.ModuleType(name) for name in ("video_maker", "yt_uploader", "trend_radar")}
        with patch.dict(sys.modules, stubs):
            sys.modules.pop("api_server", None)
            try:
                api_server = importlib.import_module("api_server")
                with patch.object(api_server, "_hosted_rest_client", return_value=Client()), \
                        patch.object(api_server, "_require_workspace_member", return_value="owner"):
                    result = api_server.hosted_trend_simulation("wsp_d32a2b5b-2feb-4324-9c4e-4e2ea8c235f5", request, source="wide")
                    rising = api_server.hosted_trend_simulation("wsp_d32a2b5b-2feb-4324-9c4e-4e2ea8c235f5", request, source="rising")
            finally:
                sys.modules.pop("api_server", None)
        self.assertEqual(calls[0], ("get_public_trend_simulation", {"p_source": "wide", "p_days": 14}))
        self.assertEqual(calls[1], ("get_public_trend_candidates", {"p_days": 7}))
        self.assertEqual(result["points"], [music])
        self.assertEqual(result["points"][0][3], True)
        self.assertEqual(result["source"], "wide")
        self.assertEqual(result["categories"]["10"], "음악")
        self.assertEqual(rising["points"], [music])

    def test_the_route_no_longer_filters_points_with_makeable_points(self):
        block = (ROOT / "api_server.py").read_text(encoding="utf-8").split("def hosted_trend_simulation(")[1].split("@app.")[0]
        self.assertNotIn('"points": makeable_points(', block)
        self.assertIn('"points": simulation_points(data.get("points"))', block)
        self.assertIn("makeable_points", (ROOT / "hosted_spread_map.py").read_text(encoding="utf-8"))
