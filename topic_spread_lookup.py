"""Click-triggered, per-country "earliest upload seen" lookup for ONE trend topic.

The collector scans in batches, so the stored per-country times are identical.  When the
user presses the lookup button on a 화제 topic we ask YouTube (search.list, newest first,
last 72 h, one call per country) and report, per country, the earliest upload we saw.

Rules (docs/NEXUS_TREND_SOURCE_COMPLIANCE.md):
- Public YouTube Data API only, never merged across sources; a missing value means
  "unknown", never 0.
- The result is an OBSERVATION ORDER of the sampled uploads, not proof of where a topic
  started and not causation.
- Cost guard: one search.list call = 100 quota units.  A topic can be looked up again only
  after a cool-down (default 6 h, the cached result is returned with a message instead), and
  the whole process stops at a daily unit cap (default 3,000 of the free 10,000).
- State is in memory (per server process): a restart resets the cool-down and the daily
  counter.  Nothing is written to the database.
"""
from __future__ import annotations

import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import requests

SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
UNITS_PER_MARKET = 100
MAX_MARKETS = 6
WINDOW_HOURS = 72
SAMPLE_SIZE = 50
REQUEST_TIMEOUT = 15
DEFAULT_COOLDOWN_MIN = 360
DEFAULT_DAILY_UNITS = 3000
NOTE = "관측 순서이며 인과가 아닙니다. 나라별 최근 업로드 최대 50편 중 가장 이른 시각입니다."

SearchFn = Callable[[str, str, str, str], "tuple[list[str] | None, str | None]"]


def _int_env(name: str, default: int, env: Any = None) -> int:
    raw = (env if env is not None else os.environ).get(name, "")
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


def normalize_topic(topic: Any) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w]+", " ", str(topic or "").casefold())).strip()


def clean_markets(markets: Any) -> list[str]:
    out: list[str] = []
    for item in markets if isinstance(markets, (list, tuple)) else []:
        code = str(item or "").strip().upper()
        if re.fullmatch(r"[A-Z]{2}", code) and code not in out:
            out.append(code)
        if len(out) >= MAX_MARKETS:
            break
    return out


class LookupGuard:
    """Per-topic cool-down and a daily quota cap (UTC day), thread safe."""

    def __init__(self, cooldown_s: int, daily_units: int, clock: Callable[[], float] = time.time):
        self.cooldown_s = int(cooldown_s)
        self.daily_units = int(daily_units)
        self._clock = clock
        self._lock = threading.Lock()
        self._results: dict[str, tuple[float, dict[str, Any]]] = {}
        self._day = ""
        self._units = 0

    def _roll(self, now: float) -> None:
        day = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d")
        if day != self._day:
            self._day, self._units = day, 0

    def check(self, key: str, cost: int) -> "tuple[str, Any]":
        now = self._clock()
        with self._lock:
            self._roll(now)
            cached = self._results.get(key)
            if cached and now - cached[0] < self.cooldown_s:
                return "cooldown", (int(self.cooldown_s - (now - cached[0])), cached[1])
            if self._units + cost > self.daily_units:
                return "daily_limit", (self.daily_units, self._units)
            return "ok", None

    def spend(self, units: int) -> None:
        with self._lock:
            self._roll(self._clock())
            self._units += int(units)

    def remember(self, key: str, result: dict[str, Any]) -> None:
        with self._lock:
            self._results[key] = (self._clock(), result)
            if len(self._results) > 200:
                oldest = sorted(self._results.items(), key=lambda kv: kv[1][0])[:50]
                for k, _ in oldest:
                    self._results.pop(k, None)

    def units_today(self) -> int:
        with self._lock:
            self._roll(self._clock())
            return self._units


_GUARD: LookupGuard | None = None


def default_guard() -> LookupGuard:
    global _GUARD
    if _GUARD is None:
        _GUARD = LookupGuard(
            _int_env("NEXUS_SPREAD_LOOKUP_COOLDOWN_MIN", DEFAULT_COOLDOWN_MIN) * 60,
            _int_env("NEXUS_SPREAD_LOOKUP_DAILY_UNITS", DEFAULT_DAILY_UNITS),
        )
    return _GUARD


def _youtube_search(topic: str, market: str, published_after: str, key: str) -> "tuple[list[str] | None, str | None]":
    try:
        response = requests.get(
            SEARCH_URL,
            params={
                "part": "snippet", "type": "video", "order": "date", "q": topic,
                "regionCode": market, "publishedAfter": published_after,
                "maxResults": SAMPLE_SIZE, "key": key,
            },
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError, TypeError) as exc:
        return None, type(exc).__name__
    items = payload.get("items") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        return None, "bad_response"
    stamps = []
    for item in items:
        snippet = item.get("snippet") if isinstance(item, dict) else None
        value = snippet.get("publishedAt") if isinstance(snippet, dict) else None
        if isinstance(value, str) and value:
            stamps.append(value)
    return stamps, None


def _earliest(stamps: list[str]) -> str | None:
    best: datetime | None = None
    for value in stamps:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            continue
        if parsed.tzinfo is None:
            continue
        if best is None or parsed < best:
            best = parsed
    return best.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if best else None


def lookup_topic_spread(
    topic: Any, markets: Any, *, api_key: str | None = None, now: datetime | None = None,
    search: SearchFn | None = None, guard: LookupGuard | None = None,
) -> dict[str, Any]:
    title = re.sub(r"\s+", " ", str(topic or "")).strip()
    codes = clean_markets(markets)
    if not (2 <= len(title) <= 120) or not codes:
        return {"status": "invalid", "detail": "topic and at least one 2-letter market are required"}
    key = api_key if api_key is not None else os.getenv("NEXUS_YOUTUBE_DATA_API_KEY", "")
    if not isinstance(key, str) or not key.strip():
        return {"status": "unavailable", "reason": "api_key_missing"}
    guard = guard or default_guard()
    topic_key = normalize_topic(title)
    cost = UNITS_PER_MARKET * len(codes)

    state, info = guard.check(topic_key, cost)
    if state == "cooldown":
        retry_after, cached = info
        return {
            "status": "cooldown", "retry_after_seconds": retry_after,
            "looked_up_at": cached.get("looked_up_at"), "result": cached,
        }
    if state == "daily_limit":
        limit, used = info
        return {"status": "daily_limit", "daily_units": limit, "units_today": used}

    instant = now or datetime.now(timezone.utc)
    published_after = (instant - timedelta(hours=WINDOW_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    run = search or _youtube_search
    rows: list[dict[str, Any]] = []
    spent = 0
    for code in codes:
        spent += UNITS_PER_MARKET
        stamps, error = run(title, code, published_after, key.strip())
        rows.append({
            "code": code,
            "first_seen_at": _earliest(stamps) if stamps else None,
            "sampled": len(stamps) if stamps is not None else None,
            "error": error,
        })
    guard.spend(spent)
    if all(row["error"] for row in rows):
        return {"status": "error", "markets": rows, "units_used": spent}
    result = {
        "status": "ok", "topic": title,
        "looked_up_at": instant.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "window_hours": WINDOW_HOURS, "sample_per_market": SAMPLE_SIZE,
        "basis": "search_earliest_upload", "note": NOTE,
        "markets": rows, "units_used": spent,
    }
    guard.remember(topic_key, result)
    return result
