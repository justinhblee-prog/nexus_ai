"""Wide discovery: the same category charts in every configured country.

Why: the plain mostPopular chart holds music, films and games for 14 countries, and most of
the free quota went to search.list (100 units a call). One category chart costs 1 unit, so
46 countries x 7 categories cost less than four searches.

Videos up to seven days old are kept, because an older upload can start rising today; whether
it is new to a chart is decided later from the stored history. The number of stored rows is
capped; a video that is on charts in several
countries is kept with all of its countries, otherwise its spread would be lost.
Nothing here writes to a database.
"""
from __future__ import annotations

import os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from youtube_shorts_discovery import (
    attach_outlier_scores,
    fetch_market_shorts,
    youtube_shorts_discovery_enabled,
)

SOURCE_PREFIX = "YouTube categoryCharts"
# YouTube category number -> name shown to the user. Music (10) and news (25) are left out on
# purpose: neither gives a topic this workspace can make.
WIDE_CATEGORIES = {
    "24": "연예·방송", "23": "코미디", "22": "일상·인물", "26": "생활정보",
    "28": "테크·AI", "15": "동물", "20": "게임",
}
MAX_AGE_HOURS = 168.0
MAX_ROWS = 2000
WORKERS = 8


def wide_discovery_enabled() -> bool:
    value = os.getenv("NEXUS_YOUTUBE_WIDE_DISCOVERY_ENABLED", "false").strip().lower()
    return youtube_shorts_discovery_enabled() and value in {"1", "true", "yes", "on"}


def source_name(market: str) -> str:
    return f"{SOURCE_PREFIX} {market}"


def select_rows(rows: list[dict[str, Any]], max_rows: int = MAX_ROWS) -> list[dict[str, Any]]:
    """Cap by video, not by row: shared videos first, then the fastest of each country and category in turn."""
    videos: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        videos[row["source_url"]].append(row)
    speed = {url: max(float(r.get("velocity_score") or 0) for r in group) for url, group in videos.items()}
    shared = sorted((u for u, g in videos.items() if len({r["region"] for r in g}) > 1), key=lambda u: -speed[u])
    lanes: dict[tuple[str, str], list[str]] = defaultdict(list)
    for url, group in videos.items():
        if len({r["region"] for r in group}) == 1:
            lanes[(group[0]["region"], str(group[0].get("chart_category_id")))].append(url)
    for lane in lanes.values():
        lane.sort(key=lambda u: -speed[u])
    turns = [lane[depth] for depth in range(max(map(len, lanes.values()), default=0))
             for _, lane in sorted(lanes.items()) if depth < len(lane)]
    kept: list[dict[str, Any]] = []
    for url in shared + turns:
        if len(kept) + len(videos[url]) <= max_rows:
            kept.extend(videos[url])
    return kept


def collect_wide_charts(markets, *, api_key: str | None = None, now=None, max_rows: int = MAX_ROWS):
    """Return (rows, per-market source results, funnel counts)."""
    markets = list(dict.fromkeys(str(code).strip().upper() for code in markets))
    jobs = [(market, category) for market in markets for category in WIDE_CATEGORIES]

    def fetch(job):
        market, category = job
        try:
            return fetch_market_shorts(market, api_key=api_key, now=now, category_id=category,
                                       source_name=source_name(market), with_channels=False)
        except Exception as exc:  # noqa: BLE001 - one chart must not stop the others
            return [], type(exc).__name__

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(fetch, jobs))

    seen: set[tuple[str, str]] = set()
    fresh: list[dict[str, Any]] = []
    errors: dict[str, dict[str, str]] = defaultdict(dict)
    listed = 0
    for (market, category), (rows, error) in zip(jobs, results):
        if error:
            errors[market][category] = error
        listed += len(rows)
        for row in rows:
            key, age = (market, row["source_url"]), row.get("video_age_hours")
            if key in seen or age is None or age > MAX_AGE_HOURS:
                continue
            seen.add(key)
            fresh.append({**row, "category_id": row.get("category_id") or category})
    kept = attach_outlier_scores(select_rows(fresh, max_rows), api_key=api_key)

    per_market: dict[str, int] = defaultdict(int)
    for row in kept:
        per_market[row["region"]] += 1
    # YouTube has no chart for some country/category pairs (404). A country fails only when every chart failed.
    sources = {
        source_name(market): {
            "region": market,
            "status": "failed" if len(errors[market]) == len(WIDE_CATEGORIES) else "success",
            "item_count": per_market[market],
            "error": next(iter(errors[market].values()), None) if len(errors[market]) == len(WIDE_CATEGORIES) else None,
            "missing_categories": sorted(errors[market]),
        } for market in markets
    }
    by_video: dict[str, set[str]] = defaultdict(set)
    by_category: dict[str, set[str]] = defaultdict(set)
    for row in kept:
        by_video[row["source_url"]].add(row["region"])
        by_category[WIDE_CATEGORIES.get(str(row["category_id"]), "기타")].add(row["source_url"])
    funnel = {
        "charts_requested": len(jobs), "charts_missing": sum(map(len, errors.values())),
        "listed_rows": listed, "fresh_rows": len(fresh), "fresh_videos": len({r["source_url"] for r in fresh}),
        "saved_rows": len(kept), "saved_videos": len(by_video),
        "in_two_or_more_countries": sum(len(codes) > 1 for codes in by_video.values()),
        "countries": sum(1 for count in per_market.values() if count),
        "videos_by_category": {name: len(urls) for name, urls in sorted(by_category.items(), key=lambda kv: -len(kv[1]))},
    }
    return kept, sources, funnel


if __name__ == "__main__":  # the workflow's dry_run step: counts only, no video is printed or stored
    import json

    import trend_radar
    import youtube_shorts_discovery

    _rows, _sources, _funnel = collect_wide_charts([code for code, *_ in trend_radar.MARKET_REGIONS])
    print("Wide discovery: " + json.dumps(_funnel, ensure_ascii=False))
    print("Failed countries: " + json.dumps({d["region"]: d["error"] for d in _sources.values() if d["status"] == "failed"}))
    youtube_shorts_discovery.emit_quota_report()
    raise SystemExit(0 if _rows else "No category chart returned a video")
