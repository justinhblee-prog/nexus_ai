import unittest
from pathlib import Path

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

    def test_scenes_news_greetings_and_bare_hashtags_are_left_out(self):
        titles = ["Best scene of this great film ever", "Man dies in terrible road accident", "Happy New Year 2027 to everyone", "wow #a #b #c #shorts", "Husband respect above everything #southmovie"]
        assert chosen([item(n, title=t) for n, t in enumerate(titles)]) == []
        assert chosen([item(1, category="영화·애니"), item(2, category="뉴스"), item(3, kind="music"), item(4, age_hours=60), item(5, markets=[{"code": "US", "active": False}])]) == []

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

    def test_the_switch_is_off_first_and_the_functions_are_for_the_collector_only(self):
        sql = (ROOT / "supabase/migrations/20270102150000_nexus_auto_make.sql").read_text(encoding="utf-8")
        assert "enabled boolean NOT NULL DEFAULT false" in sql and "TO anon" not in sql
        assert "place_auto_make_orders(text, jsonb) FROM PUBLIC, anon, authenticated" in sql and "'approved'" not in sql
