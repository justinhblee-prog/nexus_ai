from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import hosted_spread_map as spread
import hosted_trend_worker
import youtube_category_discovery as wide

NOW = datetime(2027, 1, 3, tzinfo=timezone.utc)


def video(market, vid, speed=1000.0, age=5.0, category="24"):
    return {"region": market, "source_url": "https://www.youtube.com/watch?v=" + vid, "topic": vid, "views": int(speed * age),
            "velocity_score": speed, "video_age_hours": age, "category_id": category, "published_at": "2027-01-02T00:00:00Z",
            "channel_id": "c", "channel_title": "t", "duration_seconds": 30}


def collect(answer, markets=("KR", "US")):
    with patch.object(wide, "fetch_market_shorts", side_effect=answer) as fetch, \
            patch.object(wide, "attach_outlier_scores", side_effect=lambda rows, api_key=None: rows) as channels:
        out = wide.collect_wide_videos(markets, api_key="k")
    assert channels.call_count == 1  # one channel lookup for every chart together
    return (*out, fetch)


def test_one_row_per_video_with_all_its_countries():
    def answer(market, category_id=None, **_):
        return [video(market, "shared00000"), video(market, "only" + market + "00000"), video(market, "old" + category_id + "000000", age=200)], None
    videos, regions, funnel, fetch = collect(answer)
    assert fetch.call_count == 2 * len(wide.COLLECT_CATEGORIES) and regions == ["KR", "US"]
    assert {v["video_id"]: v["regions"] for v in videos} == {"shared00000": ["KR", "US"], "onlyKR00000": ["KR"], "onlyUS00000": ["US"]}
    assert funnel["videos"] == 3 and funnel["in_two_or_more_countries"] == 1


def test_a_country_with_no_readable_chart_is_not_listed_as_read():
    def answer(market, category_id=None, **_):
        return ([], "HTTPError_404") if market == "US" or category_id == "20" else ([video(market, "k" + category_id + "00000000")], None)
    _, regions, funnel, _ = collect(answer)
    assert regions == ["KR"] and funnel["charts_missing"] == len(wide.COLLECT_CATEGORIES) + 1


class Admin:
    def __init__(self, error=None):
        self.error, self.saved, self.purged = error, None, None

    def insert_public_trend_video_run(self, scan, videos):
        if self.error:
            raise self.error
        self.saved = (scan, videos)

    def purge_public_trend_video_runs(self, days):
        self.purged = days

    def list_public_trend_videos_to_recheck(self, run_at):
        return ["aaaaaaaaaaa", "gone0000000"]


def persist(admin):
    row = {"video_id": "aaaaaaaaaaa", "regions": ["KR"]}
    with patch.object(wide, "wide_discovery_enabled", return_value=True), \
            patch.object(wide, "recheck_videos", side_effect=lambda ids: [{"video_id": i, "regions": []} for i in ids]), \
            patch.object(wide, "collect_wide_videos", return_value=([row], ["KR"], {"videos": 1})):
        return hosted_trend_worker.persist_wide_videos(admin, now=NOW)


def test_a_run_is_saved_then_old_runs_are_removed():
    admin = Admin()
    assert persist(admin) == 1 and admin.purged == 7
    scan, videos = admin.saved
    assert videos[0]["run_at"] == scan["run_at"] == NOW.isoformat() and scan["regions"] == ["KR"]
    # the video that left the charts is measured again without a country; the one still listed is not asked twice
    assert [(v["video_id"], v["regions"]) for v in videos] == [("aaaaaaaaaaa", ["KR"]), ("gone0000000", [])]
    assert scan["funnel"]["rechecked"] == 1


def test_a_missing_table_does_not_fail_the_collection(capsys):
    assert persist(Admin(RuntimeError("no table"))) == 0
    assert "not saved (RuntimeError" in capsys.readouterr().out


def test_it_is_off_unless_the_workflow_turns_it_on(monkeypatch):
    monkeypatch.delenv("NEXUS_YOUTUBE_WIDE_DISCOVERY_ENABLED", raising=False)
    assert hosted_trend_worker.persist_wide_videos(None) == 0


def test_the_map_reads_the_stored_runs_and_survives_a_missing_function():
    early, late = (NOW - timedelta(hours=h) for h in (20, 2))
    runs = [[early.isoformat(), 1000, ["KR"]], [late.isoformat(), 90000, ["KR", "BR"]]]
    payload = {"scans": [[early.isoformat(), ["KR", "BR"]], [late.isoformat(), ["KR", "BR"]]],
               "videos": [{"id": "aaaaaaaaaaa", "title": "t", "category_id": "28", "auto_music": False,
                           "published_at": (NOW - timedelta(hours=30)).isoformat(), "runs": runs}]}

    class Client:
        def select(self, *_):
            return []

        def rpc(self, name, _):
            assert name == "get_public_trend_video_map"
            return payload
    item = spread.load_spread_map(Client(), NOW)["items"][0]
    assert item["category"] == "테크·AI" and [s["markets"] for s in item["route"]] == [["KR"], ["BR"]]
    Client.rpc = lambda *_: (_ for _ in ()).throw(RuntimeError("missing"))
    assert spread.load_spread_map(Client(), NOW)["items"] == []


def test_migration_is_additive_private_and_limited_to_thirty_days():
    sql = (Path(__file__).resolve().parents[1] / "supabase/migrations/20270101090000_nexus_trend_video_runs.sql").read_text(encoding="utf-8")
    assert "DROP TABLE" not in sql and "ALTER TABLE public.public_trend_signal" not in sql
    assert sql.count("ENABLE ROW LEVEL SECURITY") == 2 and "NOT BETWEEN 3 AND 30" in sql
    assert "purge_public_trend_video_runs(integer) TO service_role" in sql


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
    wide_source = wide.SOURCE_PREFIX + " BR"
    rows = [seen("US", "aaaaaaaaaaa", h, 30) for h in (28, 2)] + [seen("BR", "aaaaaaaaaaa", 2, 30, wide_source)]
    assert len(by_id(rows)["aaaaaaaaaaa"]["route"]) == 1
    # once that chart has been read before, a later arrival is a real one
    rows += [seen("BR", "bbbbbbbbbbb", 20, 40, wide_source)]
    route = by_id(rows)["aaaaaaaaaaa"]["route"]
    assert [step["markets"] for step in route] == [["US"], ["BR"]]
