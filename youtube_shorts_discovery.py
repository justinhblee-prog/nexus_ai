"""Opt-in, read-only YouTube popular-video discovery for Shorts candidates.

Uses the public YouTube Data API mostPopular chart, then filters clips to
<= 180 seconds. This is video-performance evidence, not a claim that every
short-duration video is a YouTube Short. The adapter is disabled by default.
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from shorts_trend_taxonomy import classify_shorts_topic

API_URL = "https://www.googleapis.com/youtube/v3/videos"
SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
REQUEST_TIMEOUT = 8
MAX_RESULTS = 50
MAX_SHORT_SECONDS = 180
SEARCH_MAX_RESULTS = 25
SEARCH_PUBLISHED_DAYS = 14

# Shorts/viral review queries per market (2026-12-19 collector upgrade).  Each
# search.list call costs 100 quota units, so the collector rotates a small
# bounded subset of markets/queries per scan instead of searching every market.
VIRAL_SEARCH_QUERIES: dict[str, tuple[str, ...]] = {
    "KR": ("가성비 추천 리뷰", "신상품 언박싱", "올리브영 추천", "쇼츠 챌린지"),
    "US": ("viral gadgets review", "amazon finds", "tiktok challenge"),
    "JP": ("おすすめ レビュー", "新商品 開封", "バズ チャレンジ"),
    "GB": ("uk shopping haul", "viral challenge"),
    "CA": ("canadian deals review", "viral shorts"),
    "AU": ("australia shopping haul", "viral shorts"),
    "DE": ("produkt test review", "viral challenge"),
    "FR": ("test produit avis", "défi viral"),
    "ES": ("reseña producto recomendado", "reto viral"),
    "IT": ("recensione prodotto consigliato", "challenge virale"),
    "BR": ("review produto recomendado", "desafio viral"),
    "MX": ("reseña producto recomendado", "reto viral"),
    "IN": ("india shopping haul", "viral challenge"),
    "ID": ("review produk rekomendasi", "tantangan viral"),
    "SG": ("singapore shopping haul", "viral challenge"),
    "MY": ("review produk viral", "cabaran viral"),
    "TH": ("รีวิวสินค้าแนะนำ", "ชาเลนจ์ไวรัล"),
    "PH": ("product review recomendado", "viral challenge"),
    "VN": ("review sản phẩm", "thử thách viral"),
    "TW": ("開箱 推薦 評測", "挑戰 爆紅"),
    "HK": ("開箱 推薦 評測", "挑戰 爆紅"),
}
VIRAL_SEARCH_LANGUAGES: dict[str, str] = {
    "KR": "ko", "US": "en", "JP": "ja", "GB": "en", "CA": "en", "AU": "en",
    "DE": "de", "FR": "fr", "ES": "es", "IT": "it", "BR": "pt", "MX": "es",
    "IN": "en", "ID": "id", "SG": "en", "MY": "ms", "TH": "th", "PH": "en",
    "VN": "vi", "TW": "zh-Hant", "HK": "zh-Hant",
}
DEFAULT_VIRAL_SEARCH_MARKETS = ("KR", "US", "JP", "GB", "CA", "AU", "DE", "FR", "SG", "IN")


def youtube_viral_search_enabled() -> bool:
    """Shorts/viral search expansion follows YouTube discovery with its own gate."""
    return (
        youtube_shorts_discovery_enabled()
        and _enabled(os.getenv("NEXUS_YOUTUBE_SHORTS_SEARCH_ENABLED", "true"))
    )


def viral_search_query(region: str, rotation: int = 0) -> str | None:
    market = str(region or "").strip().upper()
    queries = VIRAL_SEARCH_QUERIES.get(market)
    if not queries:
        return None
    return queries[rotation % len(queries)]


def fetch_market_viral_search(
    region: str, *, query: str | None = None, rotation: int = 0,
    api_key: str | None = None, now: datetime | None = None,
    max_results: int = SEARCH_MAX_RESULTS,
) -> tuple[list[dict[str, Any]], str | None]:
    """Search <=3-minute viral/review Shorts candidates for one market.

    Uses search.list (videoDuration=short, viewCount order, last 14 days) and
    enriches the ids with videos.list statistics.  Returns ([], error) on any
    provider failure so the collector keeps its other sources.
    """
    market = str(region or "").strip().upper()
    if not re.fullmatch(r"[A-Z]{2}", market):
        return [], "invalid_region"
    key = api_key if api_key is not None else os.getenv("NEXUS_YOUTUBE_DATA_API_KEY", "")
    if not isinstance(key, str) or not key.strip():
        return [], "api_key_missing"
    selected_query = query or viral_search_query(market, rotation)
    if not selected_query:
        return [], "no_search_query"
    instant = now or datetime.now(timezone.utc)
    if instant.tzinfo is None or instant.utcoffset() is None:
        return [], "timezone_aware_now_required"
    published_after = (instant - timedelta(days=SEARCH_PUBLISHED_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    language = VIRAL_SEARCH_LANGUAGES.get(market, "en")
    try:
        response = requests.get(
            SEARCH_URL,
            params={
                "part": "snippet",
                "type": "video",
                "videoDuration": "short",
                "order": "viewCount",
                "publishedAfter": published_after,
                "regionCode": market,
                "relevanceLanguage": language,
                "q": selected_query,
                "maxResults": max(1, min(int(max_results), 50)),
                "key": key.strip(),
            },
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        search_payload = response.json()
    except (requests.RequestException, ValueError, TypeError) as exc:
        return [], type(exc).__name__
    search_items = search_payload.get("items") if isinstance(search_payload, dict) else None
    if not isinstance(search_items, list):
        return [], "invalid_provider_payload"
    video_ids: list[str] = []
    snippets: dict[str, dict[str, Any]] = {}
    for entry in search_items:
        if not isinstance(entry, dict):
            continue
        kind = str((entry.get("id") or {}).get("kind") if isinstance(entry.get("id"), dict) else "")
        video_id = str((entry.get("id") or {}).get("videoId") if isinstance(entry.get("id"), dict) else "")
        snippet = entry.get("snippet") if isinstance(entry.get("snippet"), dict) else {}
        if (kind and kind != "youtube#video") or not re.fullmatch(r"[A-Za-z0-9_-]{6,64}", video_id):
            continue
        if snippet.get("liveBroadcastContent") not in (None, "", "none"):
            continue
        if video_id not in snippets:
            video_ids.append(video_id)
            snippets[video_id] = snippet
        if len(video_ids) >= 50:
            break
    if not video_ids:
        return [], None
    try:
        detail_response = requests.get(
            API_URL,
            params={
                "part": "snippet,contentDetails,statistics",
                "id": ",".join(video_ids),
                "maxResults": 50,
                "key": key.strip(),
            },
            timeout=REQUEST_TIMEOUT,
        )
        detail_response.raise_for_status()
        detail_payload = detail_response.json()
    except (requests.RequestException, ValueError, TypeError) as exc:
        return [], type(exc).__name__
    detail_items = detail_payload.get("items") if isinstance(detail_payload, dict) else None
    if not isinstance(detail_items, list):
        return [], "invalid_provider_payload"
    by_id = {
        str(row.get("id")): row for row in detail_items
        if isinstance(row, dict) and row.get("id")
    }
    rows: list[dict[str, Any]] = []
    for video_id in video_ids:
        row = by_id.get(video_id)
        if not isinstance(row, dict):
            continue
        snippet = row.get("snippet") if isinstance(row.get("snippet"), dict) else snippets.get(video_id, {})
        details = row.get("contentDetails") if isinstance(row.get("contentDetails"), dict) else {}
        stats = row.get("statistics") if isinstance(row.get("statistics"), dict) else {}
        duration = parse_iso8601_duration(details.get("duration"))
        title = str(snippet.get("title") or "").strip()[:240]
        if (not title or duration is None or duration <= 0 or duration > MAX_SHORT_SECONDS):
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
            title, has_video_performance_evidence=True, video_format_verified=False,
        )
        rows.append({
            **classification,
            "region": market,
            "topic": title,
            "source_name": "YouTube shortsSearch",
            "source_url": f"https://www.youtube.com/watch?v={video_id}",
            "source_rank": len(rows) + 1,
            "source_score": views,
            "source_score_label": "YouTube public video views",
            "search_query": selected_query,
            "chart_scope": "shorts_search_viewcount",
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
    return rows, None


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
