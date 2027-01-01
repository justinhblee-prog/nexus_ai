import importlib
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import auto_make as auto

ROOT = Path(__file__).resolve().parents[1]


def item(n, **extra):
    base = {"id": f"v{n}", "title": f"Unusual harbour machine number{n} lifts stones", "url": f"https://www.youtube.com/watch?v={n:011d}", "kind": "video",
            "category": "테크·AI", "age_hours": 10, "views": 1000 * n, "rate_per_hour": 1000 * n, "charts": [],
            "markets": [{"code": "US", "active": True}], "route": [{"markets": ["US"]}]}
    return {**base, "title": f"Word{n}a thing{n}b builds{n}c", **extra}


def opinion(result="pick", votes=("yes", "yes", "mixed", "mixed")):
    return {"result": result, "votes": list(votes), "facts": {"ratio": 1.5, "reach": 250.0, "spread": 4, "channels": 0, "make": "x"}}


def chosen(items, opinions=None, **kw):
    return [i["id"] for i, _ in auto.choose(items, opinions or {i["id"]: opinion() for i in items}, **kw)]


class AutoMakeTests(unittest.TestCase):
    def test_nothing_with_an_objection_or_without_evidence_is_ordered(self):
        items = [item(1), item(2), item(3), item(4)]
        opinions = {"v1": opinion("split", ("yes", "no", "mixed", "mixed")), "v2": opinion("thin", ("unknown", "yes", "mixed", "mixed")),
                    "v3": opinion("pick", ("yes", "yes", "no", "mixed"))}
        assert chosen(items, opinions) == []

    def test_film_entertainment_and_comedy_are_kept_only_as_flagged_short_clips(self):
        # film, variety/entertainment and comedy (category or title) are no longer dropped outright
        items = [item(1, title="Best scene of this great film ever", category="영화·애니"),
                 item(2, title="Legendary variety show moment nobody expected", category="연예·방송"),
                 item(3, title="Husband respect above everything #southmovie"),
                 item(4, title="웃긴 몸개그 모음 예능 레전드 장면", category="테크·AI")]
        picked = auto.choose(items, {i["id"]: opinion() for i in items}, limit=4)
        assert {i["id"] for i, _ in picked} == {"v1", "v2", "v3", "v4"}
        for i, op in picked:
            order = auto.order_item(i, op, "", auto.NAMES)
            assert order["auto"]["review_flag"] is True, i["id"]
            assert order["auto"]["clip_rules"] == list(auto.CLIP_RULES), i["id"]
        assert any("3~7초" in rule for rule in auto.CLIP_RULES) and any("비공개 선테스트" in rule for rule in auto.CLIP_RULES)
        ordinary = auto.order_item(item(9), opinion(), "", auto.NAMES)["auto"]
        assert "review_flag" not in ordinary and "clip_rules" not in ordinary

    def test_accidents_disasters_greetings_and_bare_hashtags_are_still_left_out(self):
        titles = ["Man dies in terrible road accident", "Woman rescued from flood disaster scene", "Big wildfire scene from the film",
                  "Happy New Year 2027 to everyone", "wow #a #b #c #shorts", "Best scene of this great film ever accident"]
        assert chosen([item(n, title=t) for n, t in enumerate(titles)]) == []
        assert chosen([item(1, category="뉴스"), item(2, category="음악"), item(3, category="스포츠"), item(4, category="공익"),
                       item(5, kind="music"), item(6, age_hours=60), item(7, markets=[{"code": "US", "active": False}])]) == []
        assert chosen([item(8, category=""), item(9, category="연예·방송", title="x")]) == []

    def test_recent_orders_and_one_category_do_not_fill_the_day(self):
        items = [item(9), item(8), item(7, category="동물"), item(6, category="여행")]
        assert chosen(items) == ["v9", "v7", "v6"]
        assert "v9" not in chosen(items, taken=[items[0]["url"]]) and "v9" not in chosen(items, taken=[items[0]["title"]])

    def test_an_order_says_who_chose_it_and_asks_only_for_a_video(self):
        order = auto.order_item(item(1), opinion(), "한국어 제목", auto.NAMES)
        assert order["title"] == "한국어 제목" and order["auto"]["by"] == "ai" and order["auto"]["markets"] == ["미국"] and order["auto"]["why"]

        class Admin:
            calls = []

            def rpc(self, name, payload):
                self.calls.append(name)
                return [{"workspace_id": "w", "remaining": 0}]
        assert auto.run(Admin()) == 0 and Admin.calls == ["list_auto_make_plans"]  # a full day reads nothing more
        source = (ROOT / "auto_make.py").read_text(encoding="utf-8")
        assert "approve" not in source and "publish" not in source

    def test_the_approval_screen_shows_the_clip_flag_and_rules(self):
        screen = (ROOT / "frontend/nexus-lipsync-orders.js").read_text(encoding="utf-8")
        assert "au.review_flag" in screen and "짧은 클립 검토 필요" in screen and "au.clip_rules" in screen
        assert "비공개 선테스트" in screen
        api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        assert "review_flag: bool = False" in api and "clip_rules: list[str]" in api and "needs_clip_review(self.category, self.title)" in api

    def test_the_switch_is_off_first_and_the_functions_are_for_the_collector_only(self):
        sql = (ROOT / "supabase/migrations/20270102150000_nexus_auto_make.sql").read_text(encoding="utf-8")
        assert "enabled boolean NOT NULL DEFAULT false" in sql and "TO anon" not in sql
        assert "place_auto_make_orders(text, jsonb) FROM PUBLIC, anon, authenticated" in sql and "'approved'" not in sql


class ClipOrderApiTests(unittest.TestCase):
    """The order API model accepts the clip tag and adds it to clip topics it is handed by hand."""

    @classmethod
    def setUpClass(cls):
        cls.env_patch = patch.dict(os.environ, {
            "NEXUS_API_PASSWORD": "unit-test-password-12",
            "NEXUS_SESSION_SECRET": "s" * 48,
            "NEXUS_HOSTED_AUTH_ENABLED": "true",
            "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
            "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key",
        })
        cls.env_patch.start()
        cls.stubs = {name: types.ModuleType(name) for name in ("video_maker", "yt_uploader", "trend_radar")}
        cls.module_patch = patch.dict(sys.modules, cls.stubs)
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def test_review_flag_round_trips_and_clip_topics_are_flagged(self):
        spec = {"announcer": "cg10_front", "rights_confirmed": True,
                "auto": {"title": "Best film scene", "category": "영화·애니", "review_flag": True, "clip_rules": list(auto.CLIP_RULES)}}
        made = self.api.LipsyncOrderCreateReq(title="영화 명장면", spec=spec).spec.model_dump(exclude_none=True)
        assert made["auto"]["review_flag"] is True and made["auto"]["clip_rules"] == list(auto.CLIP_RULES)  # 다시 자동 제작 round trip
        hand = self.api.LipsyncOrderCreateReq(title="예능", spec={"announcer": "cg10_front", "rights_confirmed": True,
                                                                   "auto": {"title": "레전드 예능 장면", "category": "테크·AI"}}).spec.model_dump(exclude_none=True)
        assert hand["auto"]["review_flag"] is True and hand["auto"]["clip_rules"] == list(auto.CLIP_RULES)  # 손으로 고른 클립도 표시
        plain = self.api.LipsyncOrderCreateReq(title="코끼리", spec={"announcer": "cg10_front", "rights_confirmed": True,
                                                                    "auto": {"title": "Elephant saves tourist", "category": "동물"}}).spec.model_dump(exclude_none=True)
        assert plain["auto"]["review_flag"] is False and plain["auto"]["clip_rules"] == []
