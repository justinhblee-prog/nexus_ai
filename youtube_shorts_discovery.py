"""Opt-in, read-only YouTube popular-video discovery for Shorts candidates.

Uses the public YouTube Data API mostPopular chart, then filters clips to
<= 180 seconds. This is video-performance evidence, not a claim that every
short-duration video is a YouTube Short. The adapter is disabled by default.
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from typing import Any

import requests

from shorts_trend_taxonomy import classify_shorts_topic

API_URL = "https://www.googleapis.com/youtube/v3/videos"
REQUEST_TIMEOUT = 8
MAX_RESULTS = 50
MAX_SHORT_SECONDS = 180


def _enabled(value: Any) -> bool:
    return isinstance(value, str) and value.strip().casefold() in {"1", "true", "yes", "on"}


def youtube_shorts_discovery_enabled() -> bool:
    return (
        _enabled(os.getenv("NEXUS_YOUTUBE_SHORTS_DISCOVERY_ENABLED", ""))
        and bool(os.getenv("NEXUS_YOUTUBE_DATA_API_KEY", "").strip())
    )


def parse_iso8601_duration(value: Any) -> int | None:
    """Parse YouTube's ISO-8601 duration into seconds; reject malformed values."""
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", value)
    if not match or not any(part is not None for part in match.groups()):
        return None
    # ISO-8601 permits a date-only PnD value, but a T designator must be
    # followed by at least one time component (PT and P1DT are malformed).
    if "T" in value and not any(match.group(index) is not None for index in (2, 3, 4)):
        return None
    # Bound untrusted component length before int() to avoid pathological conversions.
    if any(part is not None and len(part) > 6 for part in match.groups()):
        return None
    days, hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def _nonnegative_int(value: Any) -> int | None:
    """Parse bounded unsigned provider counters without coercion or huge-int failures."""
    max_counter = (1 << 64) - 1
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if 0 <= value <= max_counter else None
    if isinstance(value, str):
        normalized = value.strip()
        if not re.fullmatch(r"[0-9]{1,20}", normalized):
            return None
        try:
            parsed = int(normalized)
        except (ValueError, OverflowError):
            return None
        return parsed if parsed <= max_counter else None
    return None


def fetch_market_shorts(region: str, *, api_key: str | None = None,
                        now: datetime | None = None) -> tuple[list[dict[str, Any]], str | None]:
    """Fetch a market's most-popular videos and retain <=3-minute candidates."""
    market = str(region or "").strip().upper()
    if not re.fullmatch(r"[A-Z]{2}", market):
        return [], "invalid_region"
    key = api_key if api_key is not None else os.getenv("NEXUS_YOUTUBE_DATA_API_KEY", "")
    if not isinstance(key, str) or not key.strip():
        return [], "api_key_missing"

    try:
        response = requests.get(
            API_URL,
            params={
                "part": "snippet,contentDetails,statistics",
                "chart": "mostPopular",
                "regionCode": market,
                "maxResults": MAX_RESULTS,
                "key": key.strip(),
            },
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError, TypeError) as exc:
        return [], type(exc).__name__

    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        return [], "invalid_provider_payload"

    instant = now or datetime.now(timezone.utc)
    if instant.tzinfo is None or instant.utcoffset() is None:
        return [], "timezone_aware_now_required"

    items = []
    for provider_rank, row in enumerate(payload["items"], start=1):
        if not isinstance(row, dict):
            continue
        video_id = str(row.get("id") or "").strip()
        snippet = row.get("snippet") if isinstance(row.get("snippet"), dict) else {}
        details = row.get("contentDetails") if isinstance(row.get("contentDetails"), dict) else {}
        stats = row.get("statistics") if isinstance(row.get("statistics"), dict) else {}
        duration = parse_iso8601_duration(details.get("duration"))
        title = str(snippet.get("title") or "").strip()[:240]
        if (not re.fullmatch(r"[A-Za-z0-9_-]{6,64}", video_id) or not title
                or duration is None or duration <= 0 or duration > MAX_SHORT_SECONDS):
            continue
        if snippet.get("liveBroadcastContent") not in (None, "", "none"):
            continue
        views = _nonnegative_int(stats.get("viewCount"))
        if views is None:
            continue

        published_at = snippet.get("publishedAt")
        views_per_hour = None
        age_hours = None
        if isinstance(published_at, str):
            try:
                published = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
                if published.tzinfo is not None and published.utcoffset() is not None:
                    age_hours = max(0.0, (instant - published.astimezone(timezone.utc)).total_seconds() / 3600)
                    if age_hours > 0:
                        views_per_hour = round(views / age_hours, 2)
            except ValueError:
                published_at = None
        else:
            published_at = None

        likes = _nonnegative_int(stats.get("likeCount"))
        comments = _nonnegative_int(stats.get("commentCount"))
        engagement_rate = (
            round((likes + comments) / views, 6)
            if views > 0 and likes is not None and comments is not None else None
        )
        classification = classify_shorts_topic(
            title,
            has_video_performance_evidence=True,
            video_format_verified=False,
        )
        items.append({
            **classification,
            "region": market,
            "topic": title,
            "source_name": "YouTube mostPopular",
            "source_url": f"https://www.youtube.com/watch?v={video_id}",
            "source_rank": provider_rank,
            "source_score": views,
            "source_score_label": "YouTube public video views",
            "chart_scope": "music_movies_gaming",
            "chart_scope_note": "YouTube mostPopular includes trending music, movies, and gaming videos; it is not a general Shorts chart.",
            "views": views,
            "likes": likes,
            "comments": comments,
            "duration_seconds": duration,
            "published_at": published_at,
            "video_age_hours": round(age_hours, 2) if age_hours is not None else None,
            "views_per_hour_since_publish": views_per_hour,
            "engagement_rate": engagement_rate,
            "video_performance_evidence": True,
            "video_format": "short_duration_candidate",
            "video_format_verified": False,
            "source_status": "success",
            "stale": False,
        })
    return items, None
