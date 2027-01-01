"""Opt-in, read-only YouTube popular-video discovery for Shorts candidates.

Uses the public YouTube Data API mostPopular chart, then retains clips of
<= 180 seconds as Shorts candidates and 181-600 second clips as
``viral_clip`` rows (viral entertainment clips that are not Shorts).  This is
video-performance evidence, not a claim that every short-duration video is a
YouTube Short.  The adapter is disabled by default.

Search expansion is split into two tracks -- shopping/affiliate reviews and
viral/entertainment -- which alternate on successive rotations so the number
of search.list calls (100 quota units each) does not grow.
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
CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"
REQUEST_TIMEOUT = 8
MAX_RESULTS = 50
# channels.list accepts up to 50 ids per call and costs 1 quota unit per call,
# so every distinct channel on a page is resolved in a single batch request.
CHANNEL_LOOKUP_BATCH = 50
# YouTube categoryId 10 = Music.  Auto-generated artist channels end in
# " - Topic" and mostPopular is full of them; both are outlier noise.
MUSIC_CATEGORY_ID = "10"
MAX_SHORT_SECONDS = 180
# mostPopular rows longer than a Short but at most this long are kept as
# viral clips (live performances, show/drama scenes, flash mobs, ...).
MAX_VIRAL_CLIP_SECONDS = 600
SEARCH_MAX_RESULTS = 25
# 2026-12-29: 14 days + order=viewCount returned "last week's hits" (live KR
# rows averaged 131h old, 2/25 within 48h).  A 3-day window targets this
# week's rising Shorts instead.
SEARCH_PUBLISHED_DAYS = 3
# Velocity denominator floor: a video younger than this is scored as if it
# were this old, so minutes-old uploads do not explode the ranking.
VELOCITY_MIN_AGE_HOURS = 1.0

TRACK_SHOPPING_REVIEW = "shopping_review"
TRACK_VIRAL_ENTERTAINMENT = "viral_entertainment"
SEARCH_TRACKS = (TRACK_SHOPPING_REVIEW, TRACK_VIRAL_ENTERTAINMENT)

# Search queries per market, split by track (2026-12-26 collector rework).
# KR/US/GB/JP carry both tracks with several queries each; every other market
# keeps its shopping query and at least one viral/entertainment query.  Each
# search.list call costs 100 quota units, so the collector rotates a small
# bounded subset of markets/queries per scan instead of searching every
# market, and successive rotations alternate tracks (see viral_search_query).
VIRAL_SEARCH_QUERIES_BY_TRACK: dict[str, dict[str, tuple[str, ...]]] = {
    # 2026-12-29 KR rebalance: drop the repetitive unboxing / flash-mob queries
    # (live KR rows were 25/25 "언박싱" shopping reviews) and use five buckets
    # that match the JTRENDS channel: 자취/리빙 살림 · 직장/부부 공감 ·
    # AI/테크 · 시즌/이슈 · 반려동물/힐링.
    "KR": {
        TRACK_SHOPPING_REVIEW: (
            "자취 살림 꿀팁", "리빙 정리 수납 꿀팁", "가성비 살림템 추천",
        ),
        TRACK_VIRAL_ENTERTAINMENT: (
            # 2027-01-02: the "체포하겠어" dance-challenge meme (ILLIT's song, KR
            # Shorts: 1.0M-8.8M views, uploaded 12/26-12/31, verified live with
            # search.list) was never matched by the previous 9 queries.  Put the
            # challenge queries first so the rotation samples them next.  Both
            # were verified live (3-day window, order=viewCount, videoDuration=short).
            "아이돌 챌린지", "유행 챌린지",
            "직장인 공감", "부부 일상 썰",
            "AI 활용 꿀팁", "스마트폰 활용 꿀팁",
            "연말 시즌 이슈", "화제의 순간",
            "반려견 일상", "고양이 일상", "힐링 영상",
        ),
    },
    "US": {
        TRACK_SHOPPING_REVIEW: ("viral gadgets review", "amazon finds"),
        TRACK_VIRAL_ENTERTAINMENT: (
            "flash mob", "live performance viral", "viral tv show scene",
            "AI short film plot twist", "storytime plot twist", "tiktok challenge",
        ),
    },
    "JP": {
        TRACK_SHOPPING_REVIEW: ("おすすめ レビュー", "新商品 開封"),
        TRACK_VIRAL_ENTERTAINMENT: (
            "フラッシュモブ", "ライブ パフォーマンス バズ", "ドラマ 名場面 バズ",
            "AI ショートフィルム どんでん返し", "バズ チャレンジ",
        ),
    },
    "GB": {
        TRACK_SHOPPING_REVIEW: ("uk shopping haul",),
        TRACK_VIRAL_ENTERTAINMENT: (
            "flash mob uk", "live performance viral", "viral tv scene",
            "AI short film plot twist", "storytime plot twist", "viral challenge",
        ),
    },
    "CA": {
        TRACK_SHOPPING_REVIEW: ("canadian deals review",),
        TRACK_VIRAL_ENTERTAINMENT: ("flash mob canada", "viral shorts"),
    },
    "AU": {
        TRACK_SHOPPING_REVIEW: ("australia shopping haul",),
        TRACK_VIRAL_ENTERTAINMENT: ("flash mob australia", "viral shorts"),
    },
    "DE": {
        TRACK_SHOPPING_REVIEW: ("produkt test review",),
        TRACK_VIRAL_ENTERTAINMENT: ("flashmob live auftritt", "viral challenge"),
    },
    "FR": {
        TRACK_SHOPPING_REVIEW: ("test produit avis",),
        TRACK_VIRAL_ENTERTAINMENT: ("flash mob performance live", "défi viral"),
    },
    "ES": {
        TRACK_SHOPPING_REVIEW: ("reseña producto recomendado",),
        TRACK_VIRAL_ENTERTAINMENT: ("flash mob actuación en vivo", "reto viral"),
    },
    "IT": {
        TRACK_SHOPPING_REVIEW: ("recensione prodotto consigliato",),
        TRACK_VIRAL_ENTERTAINMENT: ("flash mob esibizione live", "challenge virale"),
    },
    "BR": {
        TRACK_SHOPPING_REVIEW: ("review produto recomendado",),
        TRACK_VIRAL_ENTERTAINMENT: ("flash mob apresentação ao vivo", "desafio viral"),
    },
    "MX": {
        TRACK_SHOPPING_REVIEW: ("reseña producto recomendado",),
        TRACK_VIRAL_ENTERTAINMENT: ("flash mob actuación en vivo", "reto viral"),
    },
    "IN": {
        TRACK_SHOPPING_REVIEW: ("india shopping haul",),
        TRACK_VIRAL_ENTERTAINMENT: ("flash mob live performance india", "viral challenge"),
    },
    "ID": {
        TRACK_SHOPPING_REVIEW: ("review produk rekomendasi",),
        TRACK_VIRAL_ENTERTAINMENT: ("flash mob penampilan live", "tantangan viral"),
    },
    "SG": {
        TRACK_SHOPPING_REVIEW: ("singapore shopping haul",),
        TRACK_VIRAL_ENTERTAINMENT: ("flash mob live performance singapore", "viral challenge"),
    },
    "MY": {
        TRACK_SHOPPING_REVIEW: ("review produk viral",),
        TRACK_VIRAL_ENTERTAINMENT: ("flash mob persembahan live", "cabaran viral"),
    },
    "TH": {
        TRACK_SHOPPING_REVIEW: ("รีวิวสินค้าแนะนำ",),
        TRACK_VIRAL_ENTERTAINMENT: ("แฟลชม็อบ การแสดงสด", "ชาเลนจ์ไวรัล"),
    },
    "PH": {
        TRACK_SHOPPING_REVIEW: ("product review recomendado",),
        TRACK_VIRAL_ENTERTAINMENT: ("flash mob live performance philippines", "viral challenge"),
    },
    "VN": {
        TRACK_SHOPPING_REVIEW: ("review sản phẩm",),
        TRACK_VIRAL_ENTERTAINMENT: ("flash mob biểu diễn trực tiếp", "thử thách viral"),
    },
    "TW": {
        TRACK_SHOPPING_REVIEW: ("開箱 推薦 評測",),
        TRACK_VIRAL_ENTERTAINMENT: ("快閃 表演 現場", "挑戰 爆紅"),
    },
    "HK": {
        TRACK_SHOPPING_REVIEW: ("開箱 推薦 評測",),
        TRACK_VIRAL_ENTERTAINMENT: ("快閃 表演 現場", "挑戰 爆紅"),
    },
}
# Backward-compatible flat view: shopping queries first, then viral ones.
VIRAL_SEARCH_QUERIES: dict[str, tuple[str, ...]] = {
    market: tuple(
        query
        for track in SEARCH_TRACKS
        for query in by_track.get(track, ())
    )
    for market, by_track in VIRAL_SEARCH_QUERIES_BY_TRACK.items()
}
VIRAL_SEARCH_LANGUAGES: dict[str, str] = {
    "KR": "ko", "US": "en", "JP": "ja", "GB": "en", "CA": "en", "AU": "en",
    "DE": "de", "FR": "fr", "ES": "es", "IT": "it", "BR": "pt", "MX": "es",
    "IN": "en", "ID": "id", "SG": "en", "MY": "ms", "TH": "th", "PH": "en",
    "VN": "vi", "TW": "zh-Hant", "HK": "zh-Hant",
}
DEFAULT_VIRAL_SEARCH_MARKETS = ("KR", "US", "JP", "GB", "CA", "AU", "DE", "FR", "SG", "IN")
# YouTube mostPopular category charts (chart=mostPopular&videoCategoryId=) cost
# 1 quota unit per call plus 1 for the batched channels.list lookup.  Live KR
# check (2026-12-29) showed these five categories are Shorts-rich (10/10) while
# 20 Gaming (0/30 Shorts), 22 People & Blogs (long-form only) and 25 News &
# Politics (public-interest news, excluded) were skipped.
KR_CHART_CATEGORIES: dict[str, str] = {
    "23": "Comedy",
    "24": "Entertainment",
    "28": "Science & Technology",
    "15": "Pets & Animals",
    "26": "Howto & Style",
}


def youtube_viral_search_enabled() -> bool:
    """Shorts/viral search expansion follows YouTube discovery with its own gate."""
    return (
        youtube_shorts_discovery_enabled()
        and _enabled(os.getenv("NEXUS_YOUTUBE_SHORTS_SEARCH_ENABLED", "true"))
    )


def viral_search_query_with_track(
    region: str, rotation: int = 0, track: str | None = None,
) -> tuple[str, str] | None:
    """Return (query, track) for a market/rotation, or None if unconfigured.

    Without an explicit ``track``, successive rotations alternate tracks
    (rotation 0 = shopping, 1 = viral, 2 = shopping, ...) and the query
    within a track advances every two rotations.  That keeps the number of
    search.list calls per scan unchanged while both tracks get covered over
    time.  With an explicit track, ``rotation`` indexes that track's queries
    directly.  A market missing the requested/alternated track falls back to
    its other track so a scan never silently loses the market.
    """
    market = str(region or "").strip().upper()
    by_track = VIRAL_SEARCH_QUERIES_BY_TRACK.get(market)
    if not by_track:
        return None
    try:
        step = int(rotation)
    except (TypeError, ValueError):
        step = 0
    if track is not None:
        selected_track = str(track).strip()
        if selected_track not in SEARCH_TRACKS:
            return None
        queries = by_track.get(selected_track) or ()
        if not queries:
            # Fall back to whichever track this market does have.
            selected_track = next(
                (name for name in SEARCH_TRACKS if by_track.get(name)), None,
            )
            if selected_track is None:
                return None
            queries = by_track[selected_track]
        return queries[step % len(queries)], selected_track
    selected_track = SEARCH_TRACKS[step % len(SEARCH_TRACKS)]
    queries = by_track.get(selected_track) or ()
    if not queries:
        selected_track = next(
            (name for name in SEARCH_TRACKS if by_track.get(name)), None,
        )
        if selected_track is None:
            return None
        queries = by_track[selected_track]
        return queries[step % len(queries)], selected_track
    return queries[(step // len(SEARCH_TRACKS)) % len(queries)], selected_track


def viral_search_query(
    region: str, rotation: int = 0, track: str | None = None,
) -> str | None:
    """Backward-compatible query lookup; see viral_search_query_with_track."""
    selected = viral_search_query_with_track(region, rotation, track)
    return selected[0] if selected else None


def search_track_for_query(region: str, query: str) -> str | None:
    """Track a configured query belongs to in a market, else None (custom)."""
    market = str(region or "").strip().upper()
    by_track = VIRAL_SEARCH_QUERIES_BY_TRACK.get(market) or {}
    for track in SEARCH_TRACKS:
        if query in by_track.get(track, ()):
            return track
    return None


def compute_velocity_score(views: Any, age_hours: Any) -> float | None:
    """Views per hour since publish, with the age floored at one hour.

    ``velocity_score = views / max(age_hours, 1.0)``.  The floor keeps a
    minutes-old upload from outranking everything purely on a tiny
    denominator.  Returns None when views or age are unknown/invalid.
    """
    parsed_views = _nonnegative_int(views)
    if parsed_views is None or isinstance(age_hours, bool):
        return None
    try:
        age = float(age_hours)
    except (TypeError, ValueError):
        return None
    if age != age or age in (float("inf"), float("-inf")) or age < 0:
        return None
    return round(parsed_views / max(age, VELOCITY_MIN_AGE_HOURS), 2)


def velocity_score_for(
    views: Any, published_at: Any, now: datetime | None = None,
) -> float | None:
    """Velocity score from a raw published-at timestamp (ISO-8601 string)."""
    instant = now or datetime.now(timezone.utc)
    if instant.tzinfo is None or instant.utcoffset() is None:
        return None
    published = _parse_published_at(published_at)
    if published is None:
        return None
    age_hours = max(0.0, (instant - published).total_seconds() / 3600)
    return compute_velocity_score(views, age_hours)


def sort_by_velocity(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sort rows in place by velocity desc; unknown velocity keeps its order.

    The sort is stable, so rows without a velocity score (missing publish
    time) retain provider order relative to each other, and ``source_rank``
    still records the original provider position.
    """
    def key(row: dict[str, Any]) -> float:
        score = row.get("velocity_score")
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            return float("-inf")
        return float(score)

    rows.sort(key=key, reverse=True)
    return rows


def compute_outlier_ratio(views: Any, subscriber_count: Any) -> float | None:
    """YouTube Outlier score: views / subscribers, rounded to 2 decimals.

    A hidden, missing or zero subscriber count yields None instead of a
    fabricated number; the denominator is floored at 1 as specified.
    """
    parsed_views = _nonnegative_int(views)
    parsed_subscribers = _nonnegative_int(subscriber_count)
    if parsed_views is None or parsed_subscribers is None or parsed_subscribers <= 0:
        return None
    return round(parsed_views / max(parsed_subscribers, 1), 2)


def is_auto_music_topic(channel_title: Any, category_id: Any) -> bool:
    """True for YouTube Music auto-generated channels / Music-category videos.

    ``channelTitle`` ending in " - Topic" is an auto-generated artist channel;
    ``categoryId == "10"`` is the Music category.  Their tiny subscriber count
    makes views/subscribers explode (e.g. 830k views / 422 subscribers =
    1972.64x), so rows are flagged while the raw subscriber_count and
    outlier_ratio stay preserved.
    """
    if isinstance(channel_title, str) and channel_title.strip().casefold().endswith(" - topic"):
        return True
    return category_id is not None and str(category_id).strip() == MUSIC_CATEGORY_ID


def _channel_fields(snippet: Any) -> dict[str, Any]:
    """Channel identity fields from a video snippet for outlier lookups."""
    if not isinstance(snippet, dict):
        snippet = {}
    channel_id = str(snippet.get("channelId") or "").strip() or None
    channel_title = str(snippet.get("channelTitle") or "").strip()[:240] or None
    raw_category = snippet.get("categoryId")
    category_id = str(raw_category).strip() if raw_category is not None else ""
    return {
        "channel_id": channel_id,
        "channel_title": channel_title,
        "category_id": category_id or None,
    }


# --- API quota meter (free tier alert) -------------------------------------
# YouTube Data API v3 has no usage endpoint, so the collector counts its own
# calls: search.list = 100 units, videos.list / channels.list = 1 unit.  One
# collector run is projected to a day (NEXUS_TREND_RUNS_PER_DAY, default 4 =
# every 6 hours) and compared with NEXUS_YOUTUBE_DAILY_QUOTA_UNITS (default
# 10,000, the free daily quota).  The report is informational: it never fails a
# run and never changes what is collected.
QUOTA_DEFAULT_DAILY_LIMIT = 10000
QUOTA_DEFAULT_RUNS_PER_DAY = 4
QUOTA_WARN_PCT = 80.0
_QUOTA: dict[str, int] = {"units": 0, "calls": 0}


def _quota_add(units: int) -> None:
    _QUOTA["units"] += int(units)
    _QUOTA["calls"] += 1


def quota_reset() -> None:
    _QUOTA["units"] = 0
    _QUOTA["calls"] = 0


def _positive_int_env(env: Any, name: str, default: int) -> int:
    try:
        value = int(str(env.get(name) or "").strip() or default)
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


def quota_report(env: Any = None) -> dict[str, Any]:
    env = os.environ if env is None else env
    limit = _positive_int_env(env, "NEXUS_YOUTUBE_DAILY_QUOTA_UNITS", QUOTA_DEFAULT_DAILY_LIMIT)
    runs = _positive_int_env(env, "NEXUS_TREND_RUNS_PER_DAY", QUOTA_DEFAULT_RUNS_PER_DAY)
    units, calls = _QUOTA["units"], _QUOTA["calls"]
    projected = units * runs
    pct = round(projected * 100.0 / limit, 1)
    level = "over" if pct >= 100.0 else ("warn" if pct >= QUOTA_WARN_PCT else "ok")
    return {
        "units_this_run": units, "calls_this_run": calls, "runs_per_day": runs,
        "projected_daily_units": projected, "daily_limit_units": limit,
        "projected_daily_pct": pct, "level": level,
    }


def emit_quota_report(env: Any = None, out: Any = None) -> dict[str, Any] | None:
    """Print the meter (and a GitHub Actions annotation at >=80% / >=100%)."""
    report = quota_report(env)
    if report["calls_this_run"] == 0:
        return None
    emit = out or print
    line = (
        f"YouTube quota meter: {report['units_this_run']} units / {report['calls_this_run']} calls this run; "
        f"projected {report['projected_daily_units']} of {report['daily_limit_units']} units per day "
        f"({report['projected_daily_pct']}%)"
    )
    emit(line)
    if report["level"] == "over":
        emit(f"::error title=YouTube free quota exceeded::{line}. Reduce markets per scan or enable a paid quota (needs explicit budget approval).")
    elif report["level"] == "warn":
        emit(f"::warning title=YouTube free quota above 80%::{line}")
    summary_path = (os.environ if env is None else env).get("GITHUB_STEP_SUMMARY")
    if summary_path:
        try:
            with open(summary_path, "a", encoding="utf-8") as handle:
                handle.write(f"### YouTube quota meter\n\n{line}\n")
        except OSError:
            pass
    return report



def fetch_channel_subscriber_counts(
    channel_ids: Any, *, api_key: str | None = None,
) -> dict[str, int | None]:
    """Subscriber counts for channel ids via channels.list (part=statistics).

    Ids are de-duplicated and looked up in batches of up to 50 (1 quota unit
    per batch).  Every requested id is present in the result: a hidden count
    (``hiddenSubscriberCount=true``), a missing value or zero is None rather
    than an invented number.  Provider failures are swallowed per batch so
    this optional enrichment can never break collection.
    """
    key = api_key if api_key is not None else os.getenv("NEXUS_YOUTUBE_DATA_API_KEY", "")
    counts: dict[str, int | None] = {}
    ordered: list[str] = []
    for raw in channel_ids or ():
        channel_id = str(raw or "").strip()
        if re.fullmatch(r"[A-Za-z0-9_-]{6,64}", channel_id) and channel_id not in counts:
            counts[channel_id] = None
            ordered.append(channel_id)
    if not ordered or not isinstance(key, str) or not key.strip():
        return counts
    for start in range(0, len(ordered), CHANNEL_LOOKUP_BATCH):
        batch = ordered[start:start + CHANNEL_LOOKUP_BATCH]
        try:
            _quota_add(1)
            response = requests.get(
                CHANNELS_URL,
                params={
                    "part": "statistics",
                    "id": ",".join(batch),
                    "key": key.strip(),
                },
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError, TypeError):
            continue
        items = payload.get("items") if isinstance(payload, dict) else None
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            channel_id = str(item.get("id") or "").strip()
            if channel_id not in counts:
                continue
            stats = item.get("statistics") if isinstance(item.get("statistics"), dict) else {}
            if stats.get("hiddenSubscriberCount") is True:
                counts[channel_id] = None
                continue
            subscriber_count = _nonnegative_int(stats.get("subscriberCount"))
            counts[channel_id] = subscriber_count if subscriber_count else None
    return counts


def attach_outlier_scores(
    rows: list[dict[str, Any]], *, api_key: str | None = None,
) -> list[dict[str, Any]]:
    """Add subscriber_count / outlier_ratio and the auto-music noise flag.

    One batched channels.list call resolves every distinct channel in the
    rows.  Raw subscriber_count and outlier_ratio are kept even for auto
    music Topic rows; ``is_auto_music_topic`` and ``outlier_eligible`` flag
    them so the Outlier ranking / Top 10 can exclude that noise.
    """
    subscribers = fetch_channel_subscriber_counts(
        [row.get("channel_id") for row in rows if isinstance(row, dict)],
        api_key=api_key,
    )
    for row in rows:
        if not isinstance(row, dict):
            continue
        subscriber_count = subscribers.get(row.get("channel_id"))
        outlier_ratio = compute_outlier_ratio(row.get("views"), subscriber_count)
        auto_music = is_auto_music_topic(row.get("channel_title"), row.get("category_id"))
        row["subscriber_count"] = subscriber_count
        row["outlier_ratio"] = outlier_ratio
        row["is_auto_music_topic"] = auto_music
        row["outlier_eligible"] = outlier_ratio is not None and not auto_music
    return rows


def provider_error_reason(exc: BaseException) -> str:
    """Short provider failure code, keeping the HTTP status when there is one.

    ``HTTPError`` from ``raise_for_status()`` carries ``response.status_code``;
    including it (e.g. ``HTTPError_403``) makes quota vs. transport failures
    distinguishable in the persisted source-health reason.
    """
    name = type(exc).__name__
    status = getattr(getattr(exc, "response", None), "status_code", None)
    if isinstance(status, int) and not isinstance(status, bool):
        return f"{name}_{status}"
    return name


def _parse_published_at(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        published = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if published.tzinfo is None or published.utcoffset() is None:
        return None
    return published.astimezone(timezone.utc)


def _video_metrics(
    snippet: dict[str, Any], stats: dict[str, Any], views: int, instant: datetime,
) -> dict[str, Any]:
    """Publish-age, views/hour, velocity and engagement fields for one video."""
    published_raw = snippet.get("publishedAt")
    published = _parse_published_at(published_raw)
    published_at = published_raw if published is not None else None
    age_hours = None
    views_per_hour = None
    if published is not None:
        age_hours = max(0.0, (instant - published).total_seconds() / 3600)
        if age_hours > 0:
            views_per_hour = round(views / age_hours, 2)
    likes = _nonnegative_int(stats.get("likeCount"))
    comments = _nonnegative_int(stats.get("commentCount"))
    engagement_rate = (
        round((likes + comments) / views, 6)
        if views > 0 and likes is not None and comments is not None else None
    )
    return {
        "likes": likes,
        "comments": comments,
        "published_at": published_at,
        "video_age_hours": round(age_hours, 2) if age_hours is not None else None,
        "views_per_hour_since_publish": views_per_hour,
        "velocity_score": compute_velocity_score(views, age_hours),
        "velocity_score_label": "views per hour since publish (age floored at 1h)",
        "engagement_rate": engagement_rate,
    }


def fetch_market_viral_search(
    region: str, *, query: str | None = None, rotation: int = 0,
    track: str | None = None,
    api_key: str | None = None, now: datetime | None = None,
    max_results: int = SEARCH_MAX_RESULTS,
) -> tuple[list[dict[str, Any]], str | None]:
    """Search <=3-minute viral/review Shorts candidates for one market.

    Uses search.list (videoDuration=short, viewCount order, last 3 days) and
    enriches the ids with videos.list statistics.  The query comes from the
    shopping/viral track rotation unless ``query``/``track`` pin it; the
    selected track is recorded on every row as ``search_track``/``track``.
    Returns ([], error) on any provider failure so the collector keeps its
    other sources.  Rows are sorted by velocity score (see sort_by_velocity).
    """
    market = str(region or "").strip().upper()
    if not re.fullmatch(r"[A-Z]{2}", market):
        return [], "invalid_region"
    key = api_key if api_key is not None else os.getenv("NEXUS_YOUTUBE_DATA_API_KEY", "")
    if not isinstance(key, str) or not key.strip():
        return [], "api_key_missing"
    if query:
        selected_query = query
        selected_track = (
            track if track in SEARCH_TRACKS
            else search_track_for_query(market, selected_query) or "custom"
        )
    else:
        selected = viral_search_query_with_track(market, rotation, track)
        if not selected:
            return [], "no_search_query"
        selected_query, selected_track = selected
    instant = now or datetime.now(timezone.utc)
    if instant.tzinfo is None or instant.utcoffset() is None:
        return [], "timezone_aware_now_required"
    published_after = (instant - timedelta(days=SEARCH_PUBLISHED_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    language = VIRAL_SEARCH_LANGUAGES.get(market, "en")
    try:
        _quota_add(100)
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
        return [], provider_error_reason(exc)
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
        _quota_add(1)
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
        return [], provider_error_reason(exc)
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
        classification = classify_shorts_topic(
            title, has_video_performance_evidence=True, video_format_verified=False,
        )
        rows.append({
            **classification,
            **_channel_fields(snippet),
            "region": market,
            "topic": title,
            "source_name": "YouTube shortsSearch",
            "source_url": f"https://www.youtube.com/watch?v={video_id}",
            "source_rank": len(rows) + 1,
            "source_score": views,
            "source_score_label": "YouTube public video views",
            "search_query": selected_query,
            "search_track": selected_track,
            "track": selected_track,
            "chart_scope": "shorts_search_viewcount",
            "views": views,
            **_video_metrics(snippet, stats, views, instant),
            "duration_seconds": duration,
            "video_performance_evidence": True,
            "format": "short_duration_candidate",
            "video_format": "short_duration_candidate",
            "video_format_verified": False,
            "source_status": "success",
            "stale": False,
        })
    return sort_by_velocity(attach_outlier_scores(rows, api_key=key)), None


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
                        now: datetime | None = None,
                        category_id: str | None = None,
                        source_name: str = "YouTube mostPopular",
                        with_channels: bool = True,
                        ) -> tuple[list[dict[str, Any]], str | None]:
    """Fetch a market's most-popular videos (optionally one category chart).

    <=180s rows keep the existing ``short_duration_candidate`` format;
    181-600s rows are preserved as ``viral_clip`` (track
    ``viral_entertainment``) instead of being dropped; longer rows are
    still filtered out.  Rows are sorted by velocity score, while
    ``source_rank`` keeps the original chart position.  ``category_id`` adds
    ``videoCategoryId`` (still 1 quota unit) and is used by
    ``fetch_market_category_chart`` for the KR category charts.
    """
    market = str(region or "").strip().upper()
    if not re.fullmatch(r"[A-Z]{2}", market):
        return [], "invalid_region"
    key = api_key if api_key is not None else os.getenv("NEXUS_YOUTUBE_DATA_API_KEY", "")
    if not isinstance(key, str) or not key.strip():
        return [], "api_key_missing"

    try:
        params = {
            "part": "snippet,contentDetails,statistics",
            "chart": "mostPopular",
            "regionCode": market,
            "maxResults": MAX_RESULTS,
            "key": key.strip(),
        }
        if category_id is not None:
            params["videoCategoryId"] = str(category_id).strip()
        _quota_add(1)
        response = requests.get(
            API_URL,
            params=params,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError, TypeError) as exc:
        return [], provider_error_reason(exc)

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
                or duration is None or duration <= 0
                or duration > MAX_VIRAL_CLIP_SECONDS):
            continue
        if snippet.get("liveBroadcastContent") not in (None, "", "none"):
            continue
        views = _nonnegative_int(stats.get("viewCount"))
        if views is None:
            continue

        is_viral_clip = duration > MAX_SHORT_SECONDS
        video_format = "viral_clip" if is_viral_clip else "short_duration_candidate"
        classification = classify_shorts_topic(
            title,
            has_video_performance_evidence=True,
            video_format_verified=False,
        )
        if is_viral_clip and classification["shorts_recommendation_status"] != "excluded_public_interest":
            # A 3-10 minute clip is viral-entertainment evidence, not a
            # Shorts candidate; do not label it as one.
            classification = {
                **classification,
                "shorts_recommendation_status": "viral_clip_not_shorts",
                "shorts_recommendation_eligible": False,
                "shorts_recommendation_reason": "3~10분 바이럴 클립으로 Shorts 후보가 아님",
            }
        items.append({
            **classification,
            **_channel_fields(snippet),
            "region": market,
            "topic": title,
            "source_name": source_name,
            "source_url": f"https://www.youtube.com/watch?v={video_id}",
            "source_rank": provider_rank,
            "source_score": views,
            "source_score_label": "YouTube public video views",
            "chart_scope": "category_chart" if category_id is not None else "music_movies_gaming",
            "chart_scope_note": (
                f"YouTube mostPopular category chart (videoCategoryId={category_id})."
                if category_id is not None
                else "YouTube mostPopular includes trending music, movies, and gaming videos; it is not a general Shorts chart."
            ),
            "chart_category_id": str(category_id).strip() if category_id is not None else None,
            "search_track": None,
            "track": TRACK_VIRAL_ENTERTAINMENT if is_viral_clip else None,
            "views": views,
            **_video_metrics(snippet, stats, views, instant),
            "duration_seconds": duration,
            "video_performance_evidence": True,
            "format": video_format,
            "video_format": video_format,
            "video_format_verified": False,
            "source_status": "success",
            "stale": False,
        })
    # the wide scan looks every channel up once for all charts instead of once per chart
    return sort_by_velocity(attach_outlier_scores(items, api_key=key) if with_channels else items), None


def fetch_market_category_chart(
    region: str, category_id: str, *, api_key: str | None = None,
    now: datetime | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    """Fetch one KR mostPopular category chart (videoCategoryId, 1 unit).

    Only the verified Shorts-rich KR categories in ``KR_CHART_CATEGORIES`` are
    allowed.  Parsing matches ``fetch_market_shorts``; the source name becomes
    ``YouTube KR차트 <Category>`` while the region stays ``KR``.
    """
    category = str(category_id or "").strip()
    if category not in KR_CHART_CATEGORIES:
        return [], "invalid_category"
    return fetch_market_shorts(
        region, api_key=api_key, now=now, category_id=category,
        source_name=f"YouTube KR차트 {KR_CHART_CATEGORIES[category]}",
    )
