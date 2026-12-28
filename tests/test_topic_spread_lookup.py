from datetime import datetime, timezone

import topic_spread_lookup as t

NOW = datetime(2026, 12, 28, 6, 0, tzinfo=timezone.utc)


class Clock:
    def __init__(self, start=1_800_000_000.0):
        self.now = start

    def __call__(self):
        return self.now


def make(cooldown=3600, daily=1000):
    clock = Clock()
    return clock, t.LookupGuard(cooldown, daily, clock=clock)


def fake_search(table, calls=None):
    def run(topic, market, published_after, key):
        if calls is not None:
            calls.append((topic, market, published_after))
        value = table.get(market)
        if isinstance(value, str):
            return None, value
        return value, None
    return run


def test_reports_earliest_upload_per_country_and_unknown_as_none():
    _, guard = make()
    table = {
        "KR": ["2026-12-28T03:00:00Z", "2026-12-28T01:30:00Z"],
        "US": ["2026-12-28T02:00:00Z"],
        "JP": [],
    }
    out = t.lookup_topic_spread("Beau Greaves", ["kr", "US", "JP"], api_key="k", now=NOW,
                                search=fake_search(table), guard=guard)
    assert out["status"] == "ok"
    by = {m["code"]: m for m in out["markets"]}
    assert by["KR"]["first_seen_at"] == "2026-12-28T01:30:00Z"
    assert by["US"]["first_seen_at"] == "2026-12-28T02:00:00Z"
    assert by["JP"]["first_seen_at"] is None  # unknown, never 0
    assert by["JP"]["sampled"] == 0
    assert out["units_used"] == 300
    assert "인과가 아닙니다" in out["note"]


def test_window_and_query_are_sent_to_the_search():
    calls = []
    _, guard = make()
    t.lookup_topic_spread("x topic", ["KR"], api_key="k", now=NOW,
                          search=fake_search({"KR": ["2026-12-28T01:00:00Z"]}, calls), guard=guard)
    assert calls == [("x topic", "KR", "2026-12-25T06:00:00Z")]


def test_second_click_within_cooldown_returns_message_data_without_new_calls():
    clock, guard = make(cooldown=3600)
    calls = []
    search = fake_search({"KR": ["2026-12-28T01:00:00Z"]}, calls)
    first = t.lookup_topic_spread("Same Topic", ["KR"], api_key="k", now=NOW, search=search, guard=guard)
    clock.now += 600
    second = t.lookup_topic_spread("same   topic!", ["KR"], api_key="k", now=NOW, search=search, guard=guard)
    assert first["status"] == "ok" and second["status"] == "cooldown"
    assert second["retry_after_seconds"] == 3000
    assert second["result"]["markets"][0]["first_seen_at"] == "2026-12-28T01:00:00Z"
    assert len(calls) == 1
    clock.now += 3000
    third = t.lookup_topic_spread("Same Topic", ["KR"], api_key="k", now=NOW, search=search, guard=guard)
    assert third["status"] == "ok" and len(calls) == 2


def test_daily_cap_stops_new_lookups_and_resets_next_utc_day():
    clock, guard = make(cooldown=1, daily=300)
    search = fake_search({"KR": ["2026-12-28T01:00:00Z"], "US": ["2026-12-28T01:00:00Z"]})
    a = t.lookup_topic_spread("topic a", ["KR", "US"], api_key="k", now=NOW, search=search, guard=guard)
    b = t.lookup_topic_spread("topic b", ["KR", "US"], api_key="k", now=NOW, search=search, guard=guard)
    assert a["status"] == "ok"
    assert b == {"status": "daily_limit", "daily_units": 300, "units_today": 200}
    clock.now += 86400
    c = t.lookup_topic_spread("topic b", ["KR", "US"], api_key="k", now=NOW, search=search, guard=guard)
    assert c["status"] == "ok"


def test_failed_country_is_reported_and_all_failed_does_not_start_cooldown():
    _, guard = make()
    mixed = t.lookup_topic_spread("topic", ["KR", "US"], api_key="k", now=NOW, guard=guard,
                                  search=fake_search({"KR": "HTTPError", "US": ["2026-12-28T02:00:00Z"]}))
    by = {m["code"]: m for m in mixed["markets"]}
    assert mixed["status"] == "ok" and by["KR"]["error"] == "HTTPError" and by["KR"]["first_seen_at"] is None

    _, guard2 = make()
    bad = t.lookup_topic_spread("topic", ["KR"], api_key="k", now=NOW, guard=guard2,
                                search=fake_search({"KR": "Timeout"}))
    assert bad["status"] == "error"
    again = t.lookup_topic_spread("topic", ["KR"], api_key="k", now=NOW, guard=guard2,
                                  search=fake_search({"KR": ["2026-12-28T02:00:00Z"]}))
    assert again["status"] == "ok"


def test_validation_and_missing_key():
    _, guard = make()
    assert t.lookup_topic_spread("a", ["KR"], api_key="k", guard=guard)["status"] == "invalid"
    assert t.lookup_topic_spread("topic", ["KOR", "1", ""], api_key="k", guard=guard)["status"] == "invalid"
    assert t.lookup_topic_spread("topic", ["KR"], api_key="", guard=guard) == {
        "status": "unavailable", "reason": "api_key_missing"}
    assert t.clean_markets(["kr", "KR", "us", "jp", "de", "fr", "it", "gb"]) == ["KR", "US", "JP", "DE", "FR", "IT"]
