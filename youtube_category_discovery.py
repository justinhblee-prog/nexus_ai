"""Wide discovery: the same category charts in every configured country.

Why: the plain mostPopular chart holds music, films and games for 14 countries, and most of
the free quota went to search.list (100 units a call). One category chart costs 1 unit, so
46 countries x 7 categories cost about as much as three searches.

Videos up to seven days old are kept, because an older upload can start rising today; whether
it is new to a chart is decided later from the stored history. Each video becomes ONE row with
the list of countries it is on, so nothing has to be dropped to save space.
Nothing here writes to a database.
"""
from __future__ import annotations

import os
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import requests

import youtube_shorts_discovery
from youtube_shorts_discovery import (
    attach_outlier_scores,
    fetch_market_shorts,
    youtube_shorts_discovery_enabled,
)

SOURCE_PREFIX = "YouTube categoryCharts"
# YouTube category number -> name shown to the user. News (25) is left out on purpose. These are also
# the fields the rising-candidate search walks through (rising_candidates.search_jobs).
WIDE_CATEGORIES = {
    "24": "연예·방송", "23": "코미디", "22": "일상·인물", "26": "생활정보",
    "28": "테크·AI", "15": "동물", "20": "게임",
}
# 2027-01-02: the music chart is read too, so a spreading song is seen at all. Its rows carry the music flag,
# the screens hide music unless a title search asks for it, and production takes a song only as an explainer
# (auto_make.SONG_RULES). One more chart per country: +1 quota unit per country per run.
COLLECT_CATEGORIES = {**WIDE_CATEGORIES, "10": "음악"}
MAX_AGE_HOURS = 168.0
KEEP_DAYS = 7
MAX_VIDEOS = 10000  # a safety stop, far above a normal run (4,163 videos on 2027-01-01)
WORKERS = 8


def wide_discovery_enabled() -> bool:
    value = os.getenv("NEXUS_YOUTUBE_WIDE_DISCOVERY_ENABLED", "false").strip().lower()
    return youtube_shorts_discovery_enabled() and value in {"1", "true", "yes", "on"}


def collect_wide_videos(markets, *, api_key: str | None = None, now=None):
    """Return (one row per video, countries that were really read, funnel counts)."""
    markets = list(dict.fromkeys(str(code).strip().upper() for code in markets))
    jobs = [(market, category) for market in markets for category in COLLECT_CATEGORIES]

    def fetch(job):
        market, category = job
        try:
            return fetch_market_shorts(market, api_key=api_key, now=now, category_id=category,
                                       source_name=f"{SOURCE_PREFIX} {market}", with_channels=False)
        except Exception as exc:  # noqa: BLE001 - one chart must not stop the others
            return [], type(exc).__name__

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(fetch, jobs))

    best: dict[str, dict[str, Any]] = {}
    codes: dict[str, set[str]] = defaultdict(set)
    missing: dict[str, int] = defaultdict(int)
    listed = 0
    for (market, category), (rows, error) in zip(jobs, results):
        missing[market] += bool(error)
        listed += len(rows)
        for row in rows:
            age, video_id = row.get("video_age_hours"), str(row["source_url"]).rsplit("=", 1)[-1]
            if age is None or age > MAX_AGE_HOURS or len(video_id) != 11:
                continue
            codes[video_id].add(market)
            if video_id not in best or row["views"] > best[video_id]["views"]:
                best[video_id] = {**row, "video_id": video_id, "category_id": row.get("category_id") or category}
    chosen = sorted(best.values(), key=lambda row: -float(row.get("velocity_score") or 0))[:MAX_VIDEOS]
    chosen = attach_outlier_scores(chosen, api_key=api_key)
    videos = [{
        "video_id": row["video_id"], "title": row["topic"], "published_at": row["published_at"],
        "views": row["views"], "subscriber_count": row.get("subscriber_count"),
        "duration_seconds": row.get("duration_seconds"),
        "is_auto_music_topic": bool(row.get("is_auto_music_topic")),
        "category_id": str(row["category_id"]), "regions": sorted(codes[row["video_id"]]),
        "channel_id": row.get("channel_id"),
    } for row in chosen]
    # A partly read country counts as read; with every chart missing its absence means nothing.
    regions = [market for market in markets if missing[market] < len(COLLECT_CATEGORIES)]
    by_category: dict[str, int] = defaultdict(int)
    for video in videos:
        by_category[COLLECT_CATEGORIES.get(video["category_id"], "그 밖")] += 1
    funnel = {
        "charts_requested": len(jobs), "charts_missing": sum(missing.values()), "countries": len(regions),
        "listed_rows": listed, "videos": len(videos),
        "in_two_or_more_countries": sum(len(video["regions"]) > 1 for video in videos),
        "uploaded_in_48h": sum(1 for row in chosen if row["video_age_hours"] <= 48),
        "videos_by_category": dict(sorted(by_category.items(), key=lambda kv: -kv[1])),
    }
    return videos, regions, funnel


def recheck_videos(video_ids, *, api_key: str | None = None):
    """Views of videos that left every chart (videos.list by id, 50 for 1 unit). Deleted ones are simply absent."""
    key = (api_key if api_key is not None else os.getenv("NEXUS_YOUTUBE_DATA_API_KEY", "")).strip()
    ids = [value for value in dict.fromkeys(video_ids) if re.fullmatch(r"[A-Za-z0-9_-]{11}", str(value))]
    rows: list[dict[str, Any]] = []
    for start in range(0, len(ids) if key else 0, 50):
        youtube_shorts_discovery._quota_add(1)
        try:
            response = requests.get(youtube_shorts_discovery.API_URL, timeout=youtube_shorts_discovery.REQUEST_TIMEOUT, params={
                "part": "snippet,statistics", "id": ",".join(ids[start:start + 50]), "maxResults": 50, "key": key})
            response.raise_for_status()
            items = response.json().get("items") or []
        except (requests.RequestException, ValueError, AttributeError):
            continue
        for item in items:
            snippet, views = item.get("snippet") or {}, str((item.get("statistics") or {}).get("viewCount") or "")
            title, category = str(snippet.get("title") or "").strip()[:240], str(snippet.get("categoryId") or "")
            if views.isdigit() and title and snippet.get("publishedAt"):
                rows.append({
                    "video_id": item["id"], "title": title, "published_at": snippet["publishedAt"], "views": int(views),
                    "subscriber_count": None, "duration_seconds": None, "is_auto_music_topic": False,
                    "category_id": category if category.isdigit() else None, "regions": [],
                    "channel_id": snippet.get("channelId") or None,
                })
    return rows


if __name__ == "__main__":  # the workflow's dry_run step: counts only, no video is printed or stored
    import json

    import trend_radar

    _videos, _regions, _funnel = collect_wide_videos([code for code, *_ in trend_radar.MARKET_REGIONS])
    print("Wide discovery: " + json.dumps(_funnel, ensure_ascii=False))
    import rising_candidates
    _markets = [code for code, *_ in trend_radar.MARKET_REGIONS]
    print("Rising candidates: " + json.dumps(rising_candidates.dry_run(_markets, _videos), ensure_ascii=False))
    youtube_shorts_discovery.emit_quota_report()
    raise SystemExit(0 if _videos else "No category chart returned a video")
