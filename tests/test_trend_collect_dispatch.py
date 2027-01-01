import io
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import trend_collect_dispatch as dispatch

NOW = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
ENV = {"NEXUS_TREND_DISPATCH_TOKEN": "tok"}


def run(minutes_ago, event="schedule", status="completed", conclusion="success"):
    at = (NOW - timedelta(minutes=minutes_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"event": event, "status": status, "conclusion": conclusion, "created_at": at}


def github(runs, sent=None):
    def opener(request, timeout=0):
        if request.get_method() == "POST":
            sent.append((request.full_url, json.loads(request.data.decode())))
            return io.BytesIO(b"")
        event = request.full_url.split("event=")[1].split("&")[0]
        return io.BytesIO(json.dumps({"workflow_runs": [r for r in runs if r["event"] == event]}).encode())
    return opener


def start(runs):
    sent = []
    return dispatch.start_collection(github(runs, sent), ENV, NOW), sent


def test_without_a_token_nothing_is_sent():
    calls = []
    out = dispatch.start_collection(lambda *a, **k: calls.append(a), {}, NOW)
    assert out == {"state": "unconfigured", "started": False} and calls == []


def test_starts_one_live_run():
    out, sent = start([run(200)])
    assert out["started"] and out["state"] == "running" and out["requested_at"] == "2027-01-01T12:00:00Z"
    assert len(sent) == 1 and sent[0][0].endswith("/nexus-public-trend-collector.yml/dispatches")
    assert sent[0][1] == {"ref": "main", "inputs": {"confirm_live_write": "true"}}


def test_limits_block_a_second_run():
    for runs, state in (
        ([run(3, status="in_progress", conclusion=None)], "running"),
        ([run(30)], "cooldown"),
        ([run(5, conclusion="failure")], "cooldown"),
        ([run(70 + n * 60, "workflow_dispatch") for n in range(6)], "daily_limit"),
    ):
        out, sent = start(runs)
        assert out["state"] == state and out["started"] is False and sent == []


def test_a_failed_run_can_be_retried_after_ten_minutes():
    out, sent = start([run(11, conclusion="failure")])
    assert out["started"] and len(sent) == 1


def test_github_error_never_raises_or_leaks_the_token():
    def opener(*a, **k):
        raise OSError("tok")
    assert dispatch.start_collection(opener, ENV, NOW) == {"state": "unavailable", "started": False}


def test_only_an_owner_can_start_and_the_map_never_calls_the_network():
    root = Path(__file__).resolve().parents[1]
    api = (root / "api_server.py").read_text(encoding="utf-8")
    block = api.split("def hosted_trend_collection_start")[1].split("@app.")[0]
    assert "_require_workspace_member(" in block and 'role != "owner"' in block
    script = (root / "frontend" / "nexus-flow-map.js").read_text(encoding="utf-8")
    assert "nexus:trend-collect-request" in script and "fetch(" not in script


TICKET = "0b7f3c1e-1111-4222-8333-444455556666"


def test_a_missed_collection_needs_a_ticket_the_database_confirms():
    import trend_collect_dispatch as d
    started = []
    start = lambda: started.append(1) or {"state": "running", "started": True, "requested_at": "x"}  # noqa: E731
    assert d.wake_collection(TICKET, claim=lambda t: False, start=start) is None and not started
    assert d.wake_collection(TICKET, claim=lambda t: True, start=start) == {"started": True, "state": "running"}


def test_a_ticket_check_that_fails_is_a_refusal():
    import io
    import trend_collect_dispatch as d
    env = {"NEXUS_HOSTED_AUTH_ENABLED": "true", "NEXUS_SUPABASE_URL": "https://abcdefghijklmnopqrst.supabase.co", "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test"}
    seen = []

    def answer(text):
        def opener(request, timeout):
            seen.append(request)
            return io.BytesIO(text)
        return opener

    def broken(request, timeout):
        raise OSError("down")
    assert d.claim_ticket(TICKET, answer(b"true"), env) is True
    assert seen[0].full_url.endswith("/rpc/claim_trend_collection_ticket") and "Authorization" not in seen[0].headers
    assert d.claim_ticket(TICKET, answer(b"false"), env) is False and d.claim_ticket(TICKET, broken, env) is False
    count = len(seen)
    assert d.claim_ticket("not-a-ticket", answer(b"true"), env) is False and len(seen) == count


def test_the_watchdog_is_delivered_off_and_closed_to_everyone():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    sql = (root / "supabase/migrations/20270101210000_nexus_trend_collection_watchdog.sql").read_text(encoding="utf-8")
    assert "enabled boolean NOT NULL DEFAULT false" in sql
    assert "trend_collection_tickets FROM PUBLIC, anon, authenticated, service_role" in sql
    assert "wake_trend_collection_if_stale() FROM PUBLIC, anon, authenticated, service_role" in sql
