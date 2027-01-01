"""Start the public trend collector on GitHub Actions when a person presses "지금 수집".

The collector itself, its credentials and its Supabase writes stay in the existing workflow;
this module only starts it and reads whether it is running. Limits protect the free YouTube
quota: one live run per hour, and at most six manual runs in 24 hours.
Without a repository token nothing is sent and the state is "unconfigured". The token is
never returned or logged.
"""
import json
import logging
import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)

_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_WORKFLOW_FILE = "nexus-public-trend-collector.yml"
COOLDOWN = timedelta(minutes=60)
RETRY_AFTER_FAILURE = timedelta(minutes=10)
MANUAL_RUNS_PER_DAY = 6
# push runs only validate the collector and never write, so they are not collections
_LIVE_EVENTS = ("schedule", "workflow_dispatch")


def _target(environ):
    env = os.environ if environ is None else environ
    token = str(env.get("NEXUS_TREND_DISPATCH_TOKEN") or env.get("NEXUS_RENDER_DISPATCH_TOKEN") or "").strip()
    repo = str(env.get("NEXUS_RENDER_DISPATCH_REPO") or "justinhblee-prog/nexus_ai").strip()
    return (token, repo) if token and _REPO_RE.match(repo) else ("", "")


def _call(opener, token, url, body=None):
    request = urllib.request.Request(url, data=body, method="POST" if body else "GET", headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
        "User-Agent": "nexus-trend-dispatch",
    })
    with opener(request, timeout=8) as response:
        return response.read()


def _ts(value):
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _iso(value):
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def collection_status(opener=urllib.request.urlopen, environ=None, now=None):
    """state: unconfigured | unavailable | running | cooldown | daily_limit | ready. Never raises."""
    now = now or datetime.now(timezone.utc)
    token, repo = _target(environ)
    if not token:
        return {"state": "unconfigured"}
    try:
        runs = []
        for event in _LIVE_EVENTS:
            url = f"https://api.github.com/repos/{repo}/actions/workflows/{_WORKFLOW_FILE}/runs?event={event}&per_page=20"
            runs += json.loads(_call(opener, token, url)).get("workflow_runs") or []
    except Exception as exc:  # noqa: BLE001 - the page must still open
        logger.warning("trend_collect_status_failed: %s", type(exc).__name__)
        return {"state": "unavailable"}
    runs = sorted(((at, run) for run in runs if run.get("event") in _LIVE_EVENTS and (at := _ts(run.get("created_at")))),
                  key=lambda pair: pair[0], reverse=True)
    if not runs:
        return {"state": "ready"}
    at, last = runs[0]
    done = last.get("status") == "completed"
    out = {"last_started_at": _iso(at), "last_result": str(last.get("conclusion") or "") if done else ""}
    if not done:
        return {"state": "running", **out}
    free_at = at + (COOLDOWN if last.get("conclusion") == "success" else RETRY_AFTER_FAILURE)
    if free_at > now:
        return {"state": "cooldown", "next_at": _iso(free_at), **out}
    manual = [when for when, run in runs if run.get("event") == "workflow_dispatch" and when > now - timedelta(hours=24)]
    if len(manual) >= MANUAL_RUNS_PER_DAY:
        return {"state": "daily_limit", "next_at": _iso(manual[MANUAL_RUNS_PER_DAY - 1] + timedelta(hours=24)), **out}
    return {"state": "ready", **out}


def start_collection(opener=urllib.request.urlopen, environ=None, now=None):
    """Start one live collection if the limits allow it. Never raises."""
    now = now or datetime.now(timezone.utc)
    status = collection_status(opener, environ, now)
    if status["state"] != "ready":
        return {**status, "started": False}
    token, repo = _target(environ)
    url = f"https://api.github.com/repos/{repo}/actions/workflows/{_WORKFLOW_FILE}/dispatches"
    body = json.dumps({"ref": "main", "inputs": {"confirm_live_write": "true"}}).encode("utf-8")
    try:
        _call(opener, token, url, body)
    except Exception as exc:  # noqa: BLE001
        logger.warning("trend_collect_start_failed: %s", type(exc).__name__)
        return {"state": "unavailable", "started": False}
    return {"state": "running", "started": True, "requested_at": _iso(now)}


_TICKET_RE = re.compile(r"^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$")


def claim_ticket(ticket, opener=urllib.request.urlopen, environ=None):
    """True when the database issued this one-time ticket within five minutes and nobody used it. Never raises."""
    if not isinstance(ticket, str) or not _TICKET_RE.match(ticket):
        return False
    try:
        from hosted_auth import public_auth_config
        config = public_auth_config(os.environ if environ is None else environ)
        request = urllib.request.Request(
            config["supabase_url"].rstrip("/") + "/rest/v1/rpc/claim_trend_collection_ticket",
            data=json.dumps({"p_ticket": ticket}).encode("utf-8"), method="POST",
            headers={"apikey": config["publishable_key"], "Content-Type": "application/json", "Accept": "application/json"})
        with opener(request, timeout=8) as response:
            return json.loads(response.read()) is True
    except Exception as exc:  # noqa: BLE001 - an unanswered check is a refusal
        logger.warning("trend_collect_ticket_failed: %s", type(exc).__name__)
        return False


def wake_collection(ticket, claim=claim_ticket, start=start_collection):
    """Start a missed collection for the database schedule. The manual limits still apply. None = refused."""
    if not claim(ticket):
        return None
    result = start()
    return {"started": bool(result.get("started")), "state": str(result.get("state") or "")}
