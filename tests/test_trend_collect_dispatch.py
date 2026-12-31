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
