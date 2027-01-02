"""Catch fast-spreading topics early and hand them to automatic production.

The flow map ranks videos by size. What a maker needs first is speed: how much faster a video is growing
than at the last measurement, how many new related uploads appeared in the last day, and how many new
countries picked it up. This module scores every map item on those three, spends a bounded share of the
YouTube quota searching for related uploads of the fastest seeds (every kind of video, not only Shorts),
and names the seeds that are spreading fast enough to become production candidates.

Nothing here writes to a database, approves or publishes. ``auto_make`` still places the order within the
owner's per-day limit, and a person gives the final approval of every finished video.

Quota: one search.list call is 100 units and one videos.list call (50 ids) is 1 unit. The daily budget
(NEXUS_SPREAD_DAILY_UNITS, default 2,000) is split evenly over the collection runs of a day
(NEXUS_TREND_RUNS_PER_DAY, default 6), so each run may spend at most its share.
shortcut: the budget is per run, not a durable daily counter; a manual run on top of the schedule can
spend one more share. Upgrade to a database counter if manual runs become frequent.
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timedelta, timezone

SEARCH_UNITS = 100
DEFAULT_DAILY_UNITS = 2000
DEFAULT_RUNS_PER_DAY = 6
RELATED_HOURS = 48
MAX_RESULTS = 50
DAY = timedelta(hours=24)

# production candidate thresholds (first values; tune them on collected seeds with the simulation)
MIN_ACCELERATION = 2.0  # growth per hour now vs the measurement before
MIN_RELATED_GROWTH = 2.0  # related uploads in the last 24 h vs the 24 h before
MIN_RELATED = 10
MIN_COUNTRIES = 2

_QUOTED = re.compile(r"[‘'“\"「『](.{2,40}?)[’'”\"」』]")
_NOISE = re.compile(r"#\S+|\([^)]*\)|\[[^\]]*\]|\|.*$|official|music video|\bm/?v\b|lyrics?|audio|shorts?|live|teaser|"
                    r"performance|dance practice|eng sub|vietsub|직캠|공식|뮤직비디오|가사|티저", re.I)
# what a related upload is, read from its title, duration and channel (an estimate shown as such)
KINDS = (
    ("cover", re.compile(r"\bcover\b|커버|歌ってみた|翻唱", re.I)),
    ("dance", re.compile(r"dance|challenge|choreo|챌린지|안무|춤|踊ってみた", re.I)),
    ("live", re.compile(r"\blive\b|fancam|stage|concert|직캠|무대|라이브|공연", re.I)),
    ("reaction", re.compile(r"reaction|reacts?|리액션|반응", re.I)),
    ("lyrics", re.compile(r"lyrics?|가사|歌詞", re.I)),
)


def enabled(env=None) -> bool:
    """On by default inside automatic production; NEXUS_SPREAD_SEARCH_ENABLED=false stops the searches."""
    env = os.environ if env is None else env
    return str(env.get("NEXUS_SPREAD_SEARCH_ENABLED", "true")).strip().lower() not in {"0", "false", "no", "off"}


def _int_env(env, name, default, low, high):
    try:
        value = int(str(env.get(name, default)).strip())
    except (TypeError, ValueError):
        return default
    return min(high, max(low, value))


def run_budget(env=None) -> int:
    """Units this run may spend: the daily spread budget split over the day's collection runs."""
    env = os.environ if env is None else env
    daily = _int_env(env, "NEXUS_SPREAD_DAILY_UNITS", DEFAULT_DAILY_UNITS, 0, 10000)
    runs = _int_env(env, "NEXUS_TREND_RUNS_PER_DAY", DEFAULT_RUNS_PER_DAY, 1, 48)
    return daily // runs


def _ts(value):
    try:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)


def acceleration(history):
    """Views per hour over the last interval divided by the interval before; None with fewer than three readings."""
    points = [(at, int(views)) for at, views in ((_ts(a), v) for a, v in history or []) if at and views is not None]
    points.sort()
    if len(points) < 3:
        return None
    (t0, v0), (t1, v1), (t2, v2) = points[-3:]
    before_hours, now_hours = (t1 - t0).total_seconds() / 3600, (t2 - t1).total_seconds() / 3600
    if before_hours <= 0 or now_hours <= 0:
        return None
    before, now = (v1 - v0) / before_hours, (v2 - v1) / now_hours
    if now <= 0:
        return 0.0
    return round(now / before, 2) if before > 0 else None


def new_countries(item, now):
    """Countries whose chart first showed the video in the last 24 hours."""
    return sum(1 for market in item.get("markets") or [] if (_ts(market.get("first")) or now - 2 * DAY) >= now - DAY)


def seed_score(item, now):
    """Speed, not size: acceleration, new countries and hourly views decide the order in which seeds are searched."""
    accel = acceleration(item.get("history"))
    return (round(accel if accel is not None else 1.0, 2), new_countries(item, now), item.get("rate_per_hour") or 0)


def seed_query(title):
    """A search phrase for related uploads: a quoted song or show name plus the words before it, else the title's first words."""
    text = str(title or "")
    quoted = _QUOTED.search(text)
    if quoted:
        artist = _NOISE.sub(" ", text[:quoted.start()]).split()
        return " ".join(artist[-2:] + [quoted.group(1).strip()]).strip()[:80]
    words = [w for w in _NOISE.sub(" ", text).split() if len(w) > 1]
    return " ".join(words[:5])[:80]


def related_kind(title, seconds):
    for kind, pattern in KINDS:
        if pattern.search(str(title or "")):
            return kind
    return "shorts" if seconds and seconds <= 180 else "video"


def search_related(seed, *, key, now, search=None, details=None):
    """One search (newest first, every length) in the seed's first country; returns the related-upload summary and units spent."""
    import rising_candidates as rc
    import youtube_shorts_discovery as yt

    query = seed_query(seed.get("title"))
    markets = [m.get("code") for m in seed.get("markets") or [] if m.get("code")]
    region = (markets or ["KR"])[0]
    if not query:
        return None, 0
    after = (now - timedelta(hours=RELATED_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    run_search = search or (lambda params: rc._get(yt.SEARCH_URL, params, key))
    yt._quota_add(SEARCH_UNITS)
    found, error = run_search({"part": "id", "type": "video", "order": "date", "q": query, "regionCode": region,
                               "publishedAfter": after, "maxResults": MAX_RESULTS})
    ids = [str((row.get("id") or {}).get("videoId") or "") for row in found or []]
    ids = [value for value in ids if value and value != seed.get("id")]
    rows = (details or (lambda values: rc.video_details(values, key=key)))(ids) if ids else {}
    units = SEARCH_UNITS + (len(ids) + 49) // 50
    recent = previous = 0
    kinds, channels, views = {}, set(), 0
    for row in rows.values():
        published = row.get("published_at")
        published = published if isinstance(published, datetime) else _ts(published)
        if not published:
            continue
        if published >= now - DAY:
            recent += 1
        else:
            previous += 1
        kind = related_kind(row.get("title"), row.get("duration_seconds"))
        kinds[kind] = kinds.get(kind, 0) + 1
        channels.add(row.get("channel_id"))
        views += int(row.get("views") or 0)
    return {"query": query, "region": region, "related": recent + previous, "recent": recent, "previous": previous,
            "growth": round(recent / max(1, previous), 2), "channels": len(channels - {None}), "kinds": kinds,
            "related_views": views, "error": error}, units


def spread_search(items, *, key, now=None, budget=None, search=None, details=None):
    """Search related uploads for the fastest seeds, in score order, until this run's share of the budget is spent."""
    now = now or datetime.now(timezone.utc)
    budget = run_budget() if budget is None else budget
    results, spent = {}, 0
    if not key:
        return results, spent
    seeds = [i for i in items or [] if i.get("kind") in ("video", "music") and (i.get("age_hours") or 0) <= RELATED_HOURS]
    seeds.sort(key=lambda i: seed_score(i, now), reverse=True)
    for seed in seeds:
        if spent + SEARCH_UNITS + 1 > budget:
            break
        result, units = search_related(seed, key=key, now=now, search=search, details=details)
        spent += units
        if result:
            results[seed["id"]] = {**result, "acceleration": acceleration(seed.get("history")),
                                   "new_countries": new_countries(seed, now)}
    return results, spent


def is_candidate(item, result):
    """Spreading fast enough to make now: speeding up or many new uploads, enough related uploads, more than one country."""
    if not result or result.get("error"):
        return False
    accel = result.get("acceleration") or 0
    countries = len(item.get("markets") or []) + len(item.get("found_by_search") or [])
    fast = accel >= MIN_ACCELERATION or (result.get("growth") or 0) >= MIN_RELATED_GROWTH
    return fast and result.get("related", 0) >= MIN_RELATED and countries >= MIN_COUNTRIES


def reasons(result):
    """Plain sentences for the approval screen."""
    out = []
    if result.get("acceleration"):
        out.append(f"확산 속도: 시간당 조회수 증가가 직전보다 {result['acceleration']}배입니다.")
    out.append(f"관련 영상: 최근 24시간 {result['recent']}개, 그 전 24시간 {result['previous']}개가 올라왔습니다.")
    if result.get("kinds"):
        names = {"cover": "커버", "dance": "댄스·챌린지", "live": "라이브·직캠", "reaction": "리액션", "lyrics": "가사",
                 "shorts": "쇼츠", "video": "기타 영상"}
        parts = sorted(result["kinds"].items(), key=lambda kv: -kv[1])[:4]
        out.append("관련 영상 종류(제목 기준 추정): " + ", ".join(f"{names.get(k, k)} {n}" for k, n in parts) + ".")
    return out
