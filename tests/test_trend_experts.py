from pathlib import Path

import trend_experts as te

ROOT = Path(__file__).resolve().parents[1]
NONE = (0, 0, 0)


def point(**extra):
    base = {"id": "a" * 11, "t": "robot folds laundry", "c": "28", "m": False, "p": "2027-01-01T00:00:00Z", "s": 1000, "d": 40, "n": 1,
            "r": "US", "t0": "2027-01-01T10:00:00Z", "v0": 10000, "t1": "2027-01-01T16:00:00Z", "v1": 40000}
    return {**base, **extra}


def votes(p, topic=NONE):
    return te.judge(p, te._ts(p["t1"]), p["v1"], te._ts(p["t0"]), p["v0"], topic)[0]


def test_each_expert_answers_from_its_own_evidence():
    assert votes(point())["spread"] == "yes"  # 1,000 an hour before, 5,000 an hour since
    assert votes(point(v1=11000))["spread"] == "no"
    assert votes(point())["channel"] == "yes" and votes(point(s=10_000_000))["channel"] == "no"
    assert votes(point(s=10_000_000), (4, 3, 0))["channel"] == "yes"  # three other channels make it work too
    assert votes(point(n=5))["korea"] == "yes" and votes(point(n=5), (1, 1, 1))["korea"] == "mixed"
    assert votes(point(kr="2027-01-01T12:00:00Z"))["korea"] == "no" and votes(point(t="로봇이 빨래를 갠다"))["korea"] == "no"
    assert votes(point())["make"] == "yes" and votes(point(c="17"))["make"] == "no"


def test_missing_evidence_is_unknown_and_never_a_recommendation():
    once = point(t0=None, v0=None, s=None, c=None)
    v = te.judge(once, te._ts(once["t1"]), once["v1"], None, None, NONE)[0]
    assert v == {"spread": "unknown", "channel": "unknown", "korea": "mixed", "make": "unknown"} and te.conclude(v) == "thin"


def test_votes_are_not_averaged():
    good = {"spread": "yes", "channel": "yes", "korea": "yes", "make": "yes"}
    assert te.conclude(good) == "pick" and te.conclude({**good, "make": "no"}) == "drop"
    assert te.conclude({**good, "channel": "no"}) == "split" and te.conclude({**good, "channel": "mixed"}) == "near"


def test_topics_need_two_rare_words_from_another_channel():
    titles = ["ceramic teapot restoration", "old ceramic teapot repaired", "ceramic floor", "ceramic teapot by the same maker"]
    points = [point(id=str(n), t=t, ch="c0" if n in (0, 3) else f"c{n}") for n, t in enumerate(titles)]
    assert te.Topics(points).others(0)[:2] == (1, 1)
    # words that are ordinary in one country do not make a topic
    german = [point(id=f"g{n}", t=f"mein hund {n}x{n}", r="DE") for n in range(60)]
    assert te.Topics(german).others(0)[0] == 0


def test_scores_count_unmeasured_videos_apart_and_judge_only_what_can_be_checked():
    good = {"spread": "yes", "channel": "yes", "korea": "yes", "make": "yes"}
    board = te.scoreboard([(good, 100, 250), (good, 100, 150), (good, 100, None)])
    assert board["x2"]["spread:yes"] == [1, 2, 3] and board["x2"]["all"] == [1, 2, 3]
    assert not any(key.startswith(("korea", "make")) for key in board["x2"])


def test_analyse_leaves_out_music_and_survives_an_empty_answer():
    out = te.analyse({"last_run": "2027-01-01T16:00:00Z", "points": [point(tl="2027-01-01T16:00:00Z", vl=40000, tp="2027-01-01T10:00:00Z", vp=10000, later=90000),
                                                                   point(id="b" * 11, c="10")]})
    assert list(out["now"]) == ["a" * 11] and out["now"]["a" * 11]["result"] == "pick" and out["measured"] == 1
    assert te.analyse(None)["now"] == {}


def test_route_page_and_migration():
    block = (ROOT / "api_server.py").read_text(encoding="utf-8").split("def hosted_trend_experts(")[1].split("@app.")[0]
    assert "_require_workspace_member(" in block
    script = (ROOT / "frontend/nexus-experts.js").read_text(encoding="utf-8")
    assert "fetch(" not in script and "표본 부족" in script and "채점할 수 없어" in script
    page = (ROOT / "workspace.html").read_text(encoding="utf-8")
    assert page.index("nexus-experts.js") < page.index("nexus-flow-map.js")
    sql = (ROOT / "supabase/migrations/20270101150000_nexus_trend_experts.sql").read_text(encoding="utf-8")
    assert "get_public_trend_expert_points(text, integer) FROM PUBLIC, anon" in sql and "SECURITY DEFINER" not in sql and "DROP" not in sql
