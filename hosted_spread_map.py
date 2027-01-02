"""Read-only data for the 확산 지도: which videos rise where, and in what order each
country's chart first showed them.

Everything is derived from stored observations (public_trend_signal_observations):
- "first" is the first COLLECTION RUN that saw the video in a country, not the moment it
  became popular there.  The order is an observation order, not proof of movement.
- A video already present in the oldest run of the window may have started earlier, so it is
  marked ``started_before_window``.
- Rows found by keyword search (shortsSearch) say nothing about the country's audience.
  They are marked ``basis: "search"`` and never become part of a route.
- Countries are compared on ONE chart each (YouTube mostPopular).  Korea also has category
  charts; they are listed in ``charts`` and give a category, but never count as "in Korea's
  chart", otherwise Korea would look several times bigger than every other country.
- Since 2027-01-01 the same seven category charts are read in all 46 countries
  (stored one row per video and run in public_trend_video_runs) and count as being on that
  country's chart. When such a chart
  is read for the first time, its videos have an unknown arrival time, so they never become an
  "in" or "out"; they join the first step of the route.
- "In the last N hours" means uploaded in that time OR new on a chart in that time
  (``range_hours``). A video already listed in a chart's first run has no known entry time.
- Search terms (Google Trends, 46 countries) are a separate view: ``build_search_spread``.
- Speed is measured between two runs at least one hour apart.  With a single measurement it
  is the average since upload and is marked ``rate_basis: "average"``.  Unknown stays None.
Nothing is written to the database and no external service is called.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

logger = logging.getLogger(__name__)
WINDOW_HOURS = 60
MAX_AGE_HOURS = 168
RANGE_HOURS = 48
MAX_ROWS = 12000
MAX_ITEMS = 900
PER_CATEGORY = 80
WIDE_PREFIX = "YouTube categoryCharts"
MAX_SEARCH_ITEMS = 1200
RUN_GAP = timedelta(minutes=30)
MIN_RATE_GAP_HOURS = 1.0
_SELECT = (
    "observation_id,region,topic,source_name,source_url,source_rank,observed_at,"
    "published_at,views,subscriber_count,duration_seconds,is_auto_music_topic,category_id"
)
_CATEGORY_CHART = re.compile(r"차트\s+(.+)$")
_CATEGORIES = {
    "Comedy": "코미디", "Pets & Animals": "동물", "Entertainment": "연예·방송",
    "Howto & Style": "생활정보", "Science & Technology": "테크·AI",
}
# YouTube's own category number for the video, saved with every chart row since 2027-01-01.
CATEGORY_NAMES = {
    "1": "영화·애니", "2": "자동차", "10": "음악", "15": "동물", "17": "스포츠", "19": "여행", "20": "게임",
    "22": "일상·인물", "23": "코미디", "24": "연예·방송", "25": "뉴스", "26": "생활정보", "27": "교육",
    "28": "테크·AI", "29": "공익",
}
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


def makeable_points(points):
    """Simulation points without music, trailers and match footage: the same exclusions as the flow map."""
    return [p for p in points or [] if content_kind(p[1], bool(p[3]) or str(p[2] or "") == "10") == "video"]


def _is_music(p):
    """The same music flag the simulation screen reads from a point: p[3] or YouTube category 10."""
    return bool(p[3]) or str(p[2] or "") == "10"


def simulation_points(points):
    """Points the trend simulation keeps for the browser: videos, plus music flagged by the data.

    Music stays in the response so a title search ("체포하겠어") can find it; the screen leaves it out
    of the default counts and graphs on its own (p.music) and only adds it once a search word is applied.
    Trailers and match footage stay out as on the flow map, and so does a title that only looks like
    music (official video, lyrics) without the data's own music flag, because the screen would not
    know to hide it from the default counts.
    """
    return [p for p in points or [] if _is_music(p) or content_kind(p[1], False) == "video"]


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


def wide_rows(payload):
    """Unfold get_public_trend_video_map: one row per video, run and country, plus the runs themselves."""
    payload = payload if isinstance(payload, dict) else {}
    rows = [{
        "region": code, "topic": video.get("title"), "source_name": f"{WIDE_PREFIX} {code}",
        "source_url": f"https://www.youtube.com/watch?v={video.get('id')}", "observed_at": at, "views": views,
        "published_at": video.get("published_at"), "subscriber_count": video.get("subscribers"),
        "duration_seconds": video.get("duration"), "is_auto_music_topic": video.get("auto_music"),
        "category_id": video.get("category_id"),
    } for video in payload.get("videos") or [] for at, views, codes in video.get("runs") or [] for code in codes]
    return rows, payload.get("scans") or []


def build_spread_map(rows, now=None, scans=()):
    now = now or datetime.now(timezone.utc)
    videos, latest_run, first_run, stamps = {}, {}, {}, []
    # when each country's charts were really read, also when none of its videos is shown here
    for stamp, codes in scans:
        at = _ts(stamp)
        for code in codes if at else ():
            source = f"{WIDE_PREFIX} {code}"
            latest_run[source] = max(at, latest_run.get(source, at))
            first_run[source] = min(at, first_run.get(source, at))
        if at:
            stamps.append(at)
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
        first_run[source] = min(at, first_run.get(source, at))
        video = videos.setdefault(match.group(1), {
            "title": "", "published": published, "history": {}, "markets": {}, "found_by_search": set(), "charts": set(),
            "subs": None, "duration": None, "music": False, "seen": None, "category": "",
        })
        if video["seen"] is None or at >= video["seen"]:
            video["seen"], video["title"] = at, str(row.get("topic") or "").strip()
            video["subs"] = _count(row.get("subscriber_count"))
            video["duration"] = _count(row.get("duration_seconds"))
        video["music"] = video["music"] or bool(row.get("is_auto_music_topic"))
        category_id = str(row.get("category_id") or "").strip()
        video["category"] = CATEGORY_NAMES.get(category_id, "") or video["category"]
        video["music"] = video["music"] or category_id == "10"
        video["history"][at] = max(views, video["history"].get(at, 0))
        if searched:
            video["found_by_search"].add(code)
            continue
        chart = _CATEGORY_CHART.search(source)
        if chart:
            video["charts"].add((code, _CATEGORIES.get(chart.group(1).strip(), chart.group(1).strip())))
            continue
        rank = _count(row.get("source_rank"))
        entry = video["markets"].setdefault(code, {"first": at, "source": source, "last": {}, "rank": rank})
        if at < entry["first"]:
            entry["first"], entry["source"] = at, source
        entry["last"][source] = max(at, entry["last"].get(source, at))
        if rank and (entry["rank"] is None or rank < entry["rank"]):
            entry["rank"] = rank

    window_start = min(stamps) if stamps else None
    items = []
    for video_id, video in videos.items():
        age = (now - video["published"]).total_seconds() / 3600
        if age < 0 or age > MAX_AGE_HOURS or not video["title"]:
            continue
        entries = list(video["markets"].values())
        # new on a chart: the chart had been read before without this video
        entered = [entry["first"] for entry in entries if entry["first"] - first_run[entry["source"]] > RUN_GAP]
        begin = min((entry["first"] for entry in entries), default=None)
        entered_at = begin if entered and min(entered) - begin <= RUN_GAP else None
        range_hours = min(age, (now - entered_at).total_seconds() / 3600) if entered_at else age
        if range_hours > RANGE_HOURS:
            continue
        for entry in entries:
            source = entry["source"]
            if (source.startswith(WIDE_PREFIX) and entry["first"] - first_run[source] <= RUN_GAP
                    and first_run[source] - window_start > RUN_GAP):
                entry["first"] = begin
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
            "category": video["category"] or next(iter(sorted(name for _, name in video["charts"])), ""),
            "charts": sorted({code for code, _ in video["charts"]}),
            "published_at": _iso(video["published"]),
            "age_hours": round(age, 1),
            "range_hours": round(range_hours, 1),
            "entered_at": _iso(entered_at),
            "band": "now" if range_hours <= 12 else ("today" if range_hours <= 24 else "late"),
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
    if len(items) > MAX_ITEMS:
        # shared videos and the fastest of every category stay, so one big category cannot push the others out
        taken, chosen = {}, set()
        for item in items:
            name = item["category"]
            if len(item["markets"]) > 1 or taken.get(name, 0) < PER_CATEGORY:
                taken[name] = taken.get(name, 0) + 1
                chosen.add(item["id"])
        items = [item for item in items if item["id"] in chosen][:MAX_ITEMS]
    chart_markets = sorted({code for video in videos.values() for code in video["markets"]})
    return {
        "generated_at": _iso(now),
        "collected_at": _iso(max(stamps)) if stamps else None,
        "window_start": _iso(window_start),
        "run_count": len({stamp.replace(second=0, microsecond=0) for stamp in stamps}),
        "markets": chart_markets,
        "items": items,
        "item_count": len(items),
        "networks": [
            {"id": "youtube", "label": "유튜브", "status": "connected" if stamps else "no_data"},
        ],
        "note": "나라별 인기 차트에서 처음 발견된 순서입니다. 실제 이동이나 인과를 뜻하지 않습니다.",
    }


_SPORTS = re.compile(r"\bvs\.?\b| v | - |対|standing|league|\bcup\b|\bfc\b|f\.c|championship|cricket|football|\bnba\b|powerball|lottery", re.I)
_ROUTINE = re.compile(
    r"weather|wetter|погода|hava durumu|m[ée]t[ée]o|cuaca|clima|天[気气氣]|날씨|طقس|new year|happy 20|\b20(?:26|27)\b|跨年|"
    r"s[iy]lvester|r[ée]veillon|a[ñn]o nuevo|새해|capodanno|ny[åa]r", re.I)


def build_search_spread(rows, now=None):
    """Google Trends terms per country, grouped by the run that first saw them."""
    now = now or datetime.now(timezone.utc)
    terms, stamps = {}, []
    for row in rows or []:
        at, code = _ts(row.get("observed_at")), str(row.get("region") or "").strip().upper()
        title = re.sub(r"\s+", " ", str(row.get("topic") or "")).strip()
        if not (at and title and re.fullmatch(r"[A-Z]{2}", code)):
            continue
        stamps.append(at)
        term = terms.setdefault(title.casefold(), {"title": title, "markets": {}})
        entry = term["markets"].setdefault(code, {"first": at, "last": at, "rank": None})
        entry["first"], entry["last"] = min(entry["first"], at), max(entry["last"], at)
    latest = max(stamps) if stamps else None
    window_start = min(stamps) if stamps else None
    items = []
    for key, term in terms.items():
        route, before = _route(term["markets"], window_start)
        first = min(entry["first"] for entry in term["markets"].values())
        items.append({
            "id": "q:" + key[:120],
            "title": term["title"][:200],
            "url": "https://www.google.com/search?q=" + quote(term["title"][:200]),
            "network": "google_trends",
            "kind": "sports" if _SPORTS.search(term["title"]) else ("routine" if _ROUTINE.search(term["title"]) else "topic"),
            "age_hours": round((latest - first).total_seconds() / 3600, 1),
            "markets": [{"code": code, "first": _iso(entry["first"]), "active": latest - entry["last"] <= RUN_GAP}
                        for code, entry in sorted(term["markets"].items(), key=lambda kv: (kv[1]["first"], kv[0]))],
            "route": route,
            "started_before_window": before,
        })
    items.sort(key=lambda item: (-len(item["markets"]), item["id"]))
    shared = [item for item in items if len(item["markets"]) > 1]
    single = [item for item in items if len(item["markets"]) == 1 and item["markets"][0]["active"]]
    return {
        "generated_at": _iso(now), "collected_at": _iso(latest), "window_start": _iso(window_start),
        "markets": sorted({code for term in terms.values() for code in term["markets"]}),
        "items": (shared + single)[:MAX_SEARCH_ITEMS], "item_count": len(items),
        "networks": [{"id": "google_trends", "label": "구글 트렌드", "status": "connected" if stamps else "no_data"}],
        "note": "나라별 검색어 순위에서 처음 발견된 순서입니다. 실제 이동이나 인과를 뜻하지 않습니다.",
    }


def load_search_spread(client, now=None):
    from hosted_trend_store import _select_bounded_pages

    now = now or datetime.now(timezone.utc)
    since = (now - timedelta(hours=WINDOW_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = _select_bounded_pages(client, "public_trend_signal_observations", {
        "select": "observation_id,region,topic,source_name,observed_at",
        "source_name": "like.Google Trends*",
        "observed_at": f"gte.{since}",
        "order": "observed_at.desc,observation_id.asc",
    }, max_rows=MAX_ROWS, page_size=1000) or []
    result = build_search_spread(rows, now)
    result["truncated"] = len(rows) >= MAX_ROWS
    return result


def load_spread_map(client, now=None):
    from hosted_trend_store import _select_bounded_pages

    now = now or datetime.now(timezone.utc)
    since = (now - timedelta(hours=WINDOW_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = _select_bounded_pages(client, "public_trend_signal_observations", {
        "select": _SELECT,
        "views": "not.is.null",
        "published_at": f"gte.{(now - timedelta(hours=MAX_AGE_HOURS)).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        "observed_at": f"gte.{since}",
        "order": "observed_at.desc,observation_id.asc",
    }, max_rows=MAX_ROWS, page_size=1000) or []
    try:
        extra, scans = wide_rows(client.rpc("get_public_trend_video_map", {}))
    except Exception as exc:  # noqa: BLE001 - before the migration, or if it is slow, the older charts still show
        logger.warning("wide trend map unavailable (%s)", type(exc).__name__)
        extra, scans = [], []
    result = build_spread_map(rows + extra, now, scans)
    result["truncated"] = len(rows) >= MAX_ROWS
    return result
