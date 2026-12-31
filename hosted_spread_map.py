"""Read-only data for the 확산 지도: which videos rise where, and in what order each
country's chart first showed them.

Everything is derived from stored observations (public_trend_signal_observations):
- "first" is the first COLLECTION RUN that saw the video in a country, not the moment it
  became popular there.  The order is an observation order, not proof of movement.
- A video already present in the oldest run of the window may have started earlier, so it is
  marked ``started_before_window``.
- Rows found by keyword search (shortsSearch) say nothing about the country's audience.
  They are marked ``basis: "search"`` and never become part of a route.
- Speed is measured between two runs at least one hour apart.  With a single measurement it
  is the average since upload and is marked ``rate_basis: "average"``.  Unknown stays None.
Nothing is written to the database and no external service is called.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

WINDOW_HOURS = 60
MAX_AGE_HOURS = 48
MAX_ROWS = 12000
MAX_ITEMS = 300
RUN_GAP = timedelta(minutes=30)
MIN_RATE_GAP_HOURS = 1.0
_SELECT = (
    "observation_id,region,topic,source_name,source_url,source_rank,observed_at,"
    "published_at,views,subscriber_count,duration_seconds,is_auto_music_topic"
)
_VIDEO_ID = re.compile(r"(?:v=|youtu\.be/|/shorts/)([A-Za-z0-9_-]{11})")
_KINDS = (
    ("music", re.compile(
        r"music video|\bm/?v\b|lyric|visuali[sz]er|official (?:video|audio)|video oficial|clip officiel|"
        r"videoclip|\bsong\b|\bremix\b|\bletra\b|performance|dance practice|original mix|\bfeat\b|\bft\.|"
        r"offici?al vide|뮤직비디오|안무|\[mv\]", re.I)),
    ("trailer", re.compile(r"trailer|teaser|\bpromo\b|예고편|티저|予告", re.I)),
    ("sports", re.compile(r"\bvs\.?\b|\bhighlights?\b|하이라이트|ハイライト|resumen", re.I)),
)


def _ts(value):
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _iso(value):
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if value else None


def _count(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number >= 0 else None


def content_kind(title, auto_music=False):
    if auto_music:
        return "music"
    for kind, pattern in _KINDS:
        if pattern.search(str(title or "")):
            return kind
    return "video"


def _route(markets, window_start):
    """Group countries by the run that first saw the video, oldest first."""
    steps = []
    for code, entry in sorted(markets.items(), key=lambda kv: (kv[1]["first"], kv[1]["rank"] or 999, kv[0])):
        if steps and entry["first"] - steps[-1]["at"] <= RUN_GAP:
            steps[-1]["markets"].append(code)
        else:
            steps.append({"at": entry["first"], "markets": [code]})
    if not steps:
        return [], False
    start = steps[0]["at"]
    return (
        [{"at": _iso(step["at"]), "markets": step["markets"],
          "after_hours": round((step["at"] - start).total_seconds() / 3600, 1)} for step in steps],
        bool(window_start and start - window_start <= RUN_GAP),
    )


def _runs(history):
    """One point per collection run (daily and weekly passes are minutes apart)."""
    points = []
    for at, views in sorted(history.items()):
        if points and at - points[-1][0] <= RUN_GAP:
            points[-1] = (points[-1][0], max(views, points[-1][1]))
        else:
            points.append((at, views))
    return points


def _rate(history, published):
    last_at, last_views = history[-1]
    for at, views in reversed(history[:-1]):
        hours = (last_at - at).total_seconds() / 3600
        if hours >= MIN_RATE_GAP_HOURS:
            return max(0, round((last_views - views) / hours)), "measured"
    hours = (last_at - published).total_seconds() / 3600
    return (round(last_views / hours), "average") if hours >= 0.5 else (None, None)


def build_spread_map(rows, now=None):
    now = now or datetime.now(timezone.utc)
    videos, latest_run, stamps = {}, {}, []
    for row in rows or []:
        at, views, published = _ts(row.get("observed_at")), _count(row.get("views")), _ts(row.get("published_at"))
        match = _VIDEO_ID.search(str(row.get("source_url") or ""))
        code = str(row.get("region") or "").strip().upper()
        if not (at and match and views is not None and published and re.fullmatch(r"[A-Z]{2}", code)):
            continue
        stamps.append(at)
        source = str(row.get("source_name") or "")
        searched = "shortssearch" in source.casefold()
        latest_run[source] = max(at, latest_run.get(source, at))
        video = videos.setdefault(match.group(1), {
            "title": "", "published": published, "history": {}, "markets": {}, "found_by_search": set(),
            "subs": None, "duration": None, "music": False, "seen": None,
        })
        if video["seen"] is None or at >= video["seen"]:
            video["seen"], video["title"] = at, str(row.get("topic") or "").strip()
            video["subs"] = _count(row.get("subscriber_count"))
            video["duration"] = _count(row.get("duration_seconds"))
        video["music"] = video["music"] or bool(row.get("is_auto_music_topic"))
        video["history"][at] = max(views, video["history"].get(at, 0))
        if searched:
            video["found_by_search"].add(code)
            continue
        rank = _count(row.get("source_rank"))
        entry = video["markets"].setdefault(code, {"first": at, "last": {}, "rank": rank})
        entry["first"] = min(entry["first"], at)
        entry["last"][source] = max(at, entry["last"].get(source, at))
        if rank and (entry["rank"] is None or rank < entry["rank"]):
            entry["rank"] = rank

    window_start = min(stamps) if stamps else None
    items = []
    for video_id, video in videos.items():
        age = (now - video["published"]).total_seconds() / 3600
        if age < 0 or age > MAX_AGE_HOURS or not video["title"]:
            continue
        history = _runs(video["history"])
        rate, basis = _rate(history, video["published"])
        route, before = _route(video["markets"], window_start)
        markets = [{
            "code": code,
            "first": _iso(entry["first"]),
            "rank": entry["rank"],
            # still listed in the newest run of the same chart
            "active": any(latest_run[source] - at <= RUN_GAP for source, at in entry["last"].items()),
        } for code, entry in sorted(video["markets"].items(), key=lambda kv: (kv[1]["first"], kv[0]))]
        views = history[-1][1]
        items.append({
            "id": video_id,
            "title": video["title"][:200],
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "network": "youtube",
            "kind": content_kind(video["title"], video["music"]),
            "published_at": _iso(video["published"]),
            "age_hours": round(age, 1),
            "band": "now" if age <= 12 else ("today" if age <= 24 else "late"),
            "views": views,
            "rate_per_hour": rate,
            "rate_basis": basis,
            "measured_at": _iso(history[-1][0]),
            "history": [[_iso(at), value] for at, value in history],
            "subscribers": video["subs"],
            "duration_seconds": video["duration"],
            "markets": markets,
            "found_by_search": sorted(video["found_by_search"] - set(video["markets"])),
            "route": route,
            "started_before_window": before,
        })
    items.sort(key=lambda item: (-(item["rate_per_hour"] or 0), item["id"]))
    chart_markets = sorted({code for video in videos.values() for code in video["markets"]})
    return {
        "generated_at": _iso(now),
        "collected_at": _iso(max(stamps)) if stamps else None,
        "window_start": _iso(window_start),
        "run_count": len({stamp.replace(second=0, microsecond=0) for stamp in stamps}),
        "markets": chart_markets,
        "items": items[:MAX_ITEMS],
        "item_count": len(items),
        "networks": [
            {"id": "youtube", "label": "유튜브", "status": "connected" if stamps else "no_data"},
        ],
        "note": "나라별 인기 차트에서 처음 발견된 순서입니다. 실제 이동이나 인과를 뜻하지 않습니다.",
    }


def load_spread_map(client, now=None):
    from hosted_trend_store import _select_bounded_pages

    now = now or datetime.now(timezone.utc)
    since = (now - timedelta(hours=WINDOW_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = _select_bounded_pages(client, "public_trend_signal_observations", {
        "select": _SELECT,
        "views": "not.is.null",
        "observed_at": f"gte.{since}",
        "order": "observed_at.desc,observation_id.asc",
    }, max_rows=MAX_ROWS, page_size=1000) or []
    result = build_spread_map(rows, now)
    result["truncated"] = len(rows) >= MAX_ROWS
    return result
