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
