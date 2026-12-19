"""Pure domain logic for source-backed global trend intelligence.

No synthetic metrics are generated here. Missing or invalid source metrics remain None.
The API layer can call build_intelligence_snapshot() after applying workspace authorization.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from math import isfinite
import os
from typing import Any, Iterable

from shorts_trend_taxonomy import classify_shorts_topic
from revenue_taxonomy import (
    annotate_trend_item, classify_revenue_topic, revenue_category_catalog, revenue_summary,
)


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (OverflowError, TypeError, ValueError):
        return None
    return result if isfinite(result) and result >= 0 else None


def _text(value: Any, limit: int = 240) -> str:
    return str(value or "").strip()[:limit]


def normalize_source_url(value: Any, limit: int = 2048) -> str:
    """Accept only unambiguous HTTP(S) URLs without credentials or whitespace."""
    if not isinstance(value, str):
        return ""
    candidate = value.strip()
    if (not candidate or len(candidate) > limit or candidate != value
            or any(char.isspace() or ord(char) < 0x20 or ord(char) == 0x7f for char in candidate)
            or chr(92) in candidate):
        return ""
    from urllib.parse import urlsplit
    try:
        parsed = urlsplit(candidate)
        if parsed.scheme.lower() not in {"https", "http"} or not parsed.hostname:
            return ""
        if parsed.username is not None or parsed.password is not None or parsed.netloc.endswith(":"):
            return ""
        _ = parsed.port
    except ValueError:
        return ""
    return candidate[:limit]


def _provider_stale(value: Any) -> bool:
    """Parse provider stale flags without treating the string "false" as true."""
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().casefold()
        if normalized in {"true", "1", "yes"}:
            return True
        if normalized in {"", "false", "0", "no"}:
            return False
    # Unknown flag encodings are treated conservatively as stale.
    return True


def _provider_timestamp(value: Any) -> str:
    """Keep only parseable provider timestamps; never synthesize observation time."""
    if not isinstance(value, str) or not value or value != value.strip() or len(value) > 40:
        return ""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        # Naive provider timestamps have no declared timezone and cannot be
        # safely ordered against observations from other markets.
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            return ""
    except ValueError:
        return ""
    return value


def _source_inventory_bucket(item: dict[str, Any]) -> str:
    """Classify one trend row into the collection panel's source buckets."""
    if item.get("kr_search_shopping") is True or str(item.get("source_category") or "").strip() == "검색·쇼핑":
        return "search_shopping"
    text = " ".join(str(item.get(key) or "") for key in ("source", "source_name", "source_url")).lower()
    if "youtube" in text or "youtu.be" in text:
        return "youtube"
    if "tiktok" in text:
        return "tiktok"
    if "instagram" in text or "reels" in text:
        return "instagram"
    if "x.com" in text or "twitter" in text:
        return "x"
    return "search_news"


def build_source_inventory(
    trends: Iterable[dict[str, Any]],
    kr_snapshot: dict[str, Any] | None = None,
    youtube_connected: bool = False,
) -> list[dict[str, Any]]:
    """Honest per-source collection counts for the dashboard "수집 현황" panel.

    Every source is listed even with zero rows so the user can see at a glance what
    was actually collected and what is missing (no API key / no connected source).
    """
    counts: dict[str, int] = {}
    for item in trends or []:
        if isinstance(item, dict):
            bucket = _source_inventory_bucket(item)
            counts[bucket] = counts.get(bucket, 0) + 1
    kr = kr_snapshot if isinstance(kr_snapshot, dict) else {}
    kr_connected = bool(kr) and bool(kr.get("enabled", bool(kr)))

    def entry(source_id: str, label: str, purpose: str, connected: bool,
              collected_note: str, empty_note: str, off_note: str) -> dict[str, Any]:
        count = counts.get(source_id, 0)
        if count > 0:
            status, note = "collected", collected_note
        elif connected:
            status, note = "empty", empty_note
        else:
            status, note = "not_connected", off_note
        return {"id": source_id, "label": label, "purpose": purpose, "count": count,
                "connected": bool(connected), "status": status, "note": note}

    inventory = [
        entry("youtube", "YouTube", "video", bool(youtube_connected),
              "YouTube Data API · 공개 영상 지표", "YouTube Data API 연결됨 · 이번 응답에 항목 없음",
              "YouTube Data API 키 미설정 · 수집 0건"),
        entry("tiktok", "TikTok", "video", False,
              "TikTok 공개 신호", "", "수집 소스 미연결 · 0건"),
        entry("instagram", "Instagram", "video", False,
              "Instagram 공개 신호", "", "수집 소스 미연결 · 0건"),
        entry("search_shopping", "검색·쇼핑", "blog", kr_connected,
              "KR Google Trends RSS · NEXUS 큐레이션", "KR 검색·쇼핑 소스 연결됨 · 이번 응답에 항목 없음",
              "KR 검색·쇼핑 소스 미연결 · 0건"),
        entry("search_news", "검색·뉴스", "search", True,
              "Google Trends RSS · 공개 뉴스 피드", "공개 피드 연결됨 · 이번 응답에 항목 없음", ""),
    ]
    if counts.get("x", 0) > 0:
        inventory.append(entry("x", "X", "video", True, "X 공개 신호", "", ""))
    return inventory


def normalize_trend(row: dict[str, Any]) -> dict[str, Any] | None:
    """Normalize a provider row while retaining only safe, displayable fields."""
    if not isinstance(row, dict):
        return None
    topic = _text(row.get("topic") or row.get("title"))
    if not topic:
        return None
    source_url = normalize_source_url(row.get("source_url") or row.get("url"), 2048)
    velocity = row.get("velocity_pct")
    try:
        velocity = float(velocity) if velocity is not None and not isinstance(velocity, bool) else None
        if velocity is not None and not isfinite(velocity):
            velocity = None
    except (OverflowError, TypeError, ValueError):
        velocity = None
    source_status = _text(row.get("source_status"), 32)
    # A null provider flag means "not supplied", not an explicit fresh result.
    # Fall back to source status so failed/partial rows cannot become fresh by
    # serializing an absent boolean as JSON null.
    stale = (
        _provider_stale(row["stale"])
        if row.get("stale") is not None
        else bool(source_status and source_status.casefold() != "success")
    )
    normalized = {
        "topic": topic,
        "country_code": _text(row.get("country_code") or row.get("region"), 8).upper(),
        "category": _text(row.get("category"), 80),
        "language": _text(row.get("language"), 16),
        "source": _text(row.get("source") or row.get("source_name"), 80),
        "source_url": source_url,
        "reach_estimate": _number(next((row[key] for key in ("reach_estimate", "views", "volume") if row.get(key) is not None), None)),
        "views": _number(row.get("views") if row.get("views") is not None else row.get("view_count")),
        "likes": _number(row.get("likes")),
        "comments": _number(row.get("comments")),
        "duration_seconds": _number(row.get("duration_seconds")),
        "video_age_hours": _number(row.get("video_age_hours")),
        "views_per_hour_since_publish": _number(row.get("views_per_hour_since_publish")),
        "engagement_rate": _number(row.get("engagement_rate")),
        "published_at": _provider_timestamp(row.get("published_at")),
        "video_format": _text(row.get("video_format"), 48),
        "video_format_verified": row.get("video_format_verified") is True,
        "source_score": _number(row.get("source_score")),
        "source_score_label": _text(row.get("source_score_label"), 48),
        # Zero is a valid provider rank; fall back only when the primary field is absent.
        "source_rank": _number(row.get("source_rank") if row.get("source_rank") is not None else row.get("rank_no")),
        "rank_scope": _text(row.get("rank_scope"), 48),
        "source_status": source_status,
        "stale": stale,
        "velocity_pct": velocity,
        "observed_at": _provider_timestamp(row.get("observed_at")),
    }
    # Topic interest classification is not proof of Shorts popularity. Only
    # verified video-performance evidence can open the recommendation gate.
    has_video_evidence = (
        row.get("video_performance_evidence") is True
        and any(
            _number(row.get(key)) is not None
            for key in ("views", "view_count", "average_view_duration_seconds", "retention_rate")
        )
    )
    normalized.update(classify_shorts_topic(
        topic,
        has_video_performance_evidence=has_video_evidence,
        video_format_verified=row.get("video_format_verified") is True,
    ))
    # Six revenue-oriented creator verticals + non-revenue news flag. The flag
    # is applied at the response layer so the include-news toggle can reveal
    # excluded rows without re-collecting provider data.
    normalized.update(classify_revenue_topic(topic))
    # Optional provenance hints for the KR search/shopping source.
    if row.get("source_category") or row.get("kr_search_shopping") is True:
        normalized["source_category"] = _text(row.get("source_category") or "검색·쇼핑", 32)
    if row.get("kr_search_shopping") is True:
        normalized["kr_search_shopping"] = True
    if row.get("curated_fallback") is True or row.get("fallback") is True:
        normalized["curated_fallback"] = True
    if row.get("blog_topic") is True:
        normalized["blog_topic"] = True
    if row.get("blog_angle") or row.get("note"):
        normalized["blog_angle"] = _text(row.get("blog_angle") or row.get("note"), 160)
    # Import lazily to keep the URL normalizer usable by the identity module itself.
    from trend_identity import normalize_topic_identity
    identity = normalize_topic_identity(row)
    if identity:
        normalized.update(identity)
    return normalized


def _video_min_share() -> float:
    """Minimum share of the response budget kept for collected video rows."""
    raw = os.getenv("NEXUS_INTELLIGENCE_VIDEO_MIN_SHARE", "0.2")
    try:
        share = float(raw)
    except (TypeError, ValueError):
        return 0.2
    if share < 0:
        return 0.0
    return min(share, 1.0)


def _is_video_trend_item(item: dict[str, Any]) -> bool:
    from trend_fallback_limits import trend_fallback_is_video_item
    return trend_fallback_is_video_item(item)


def select_intelligence_rows(eligible: list[dict[str, Any]], safe_limit: int) -> list[dict[str, Any]]:
    """Pick the response slice while keeping a minimum share of video rows.

    Search/news rank-1 rows used to take every seat of the 100-row budget, so
    YouTube most-popular videos collected in the same scan were dropped from the
    response entirely.  When more eligible rows exist than seats, the trailing
    non-video rows are swapped for the best-ranked unused video rows until the
    configured minimum share (default 20%) is met.  The original provider order
    is preserved for everything that stays.
    """
    if safe_limit >= len(eligible):
        return eligible
    base_indices = list(range(safe_limit))
    video_indices = [index for index, item in enumerate(eligible) if _is_video_trend_item(item)]
    share = _video_min_share()
    if not video_indices or share <= 0:
        return [eligible[index] for index in base_indices]
    wanted = min(len(video_indices), max(1, round(safe_limit * share)))
    video_set = set(video_indices)
    present = [index for index in base_indices if index in video_set]
    if len(present) >= wanted:
        return [eligible[index] for index in base_indices]
    extras = [index for index in video_indices if index not in present][:wanted - len(present)]
    drop = [index for index in reversed(base_indices) if index not in video_set][:len(extras)]
    selected = sorted((set(base_indices) - set(drop)) | set(extras))
    return [eligible[index] for index in selected[:safe_limit]]


def build_intelligence_snapshot(
    rows: Iterable[dict[str, Any]],
    *,
    limit: int = 100,
    include_news: bool = False,
    revenue_category: str = "",
) -> dict[str, Any]:
    """Return normalized trends and aggregate counts without inventing measurements.

    The default response keeps creator/revenue verticals and drops politics,
    crime, disaster and breaking-news topics (``include_news=False``).  Passing
    ``include_news=True`` restores them; ``revenue_category`` optionally narrows
    to one of the six revenue verticals.
    """
    safe_limit = max(1, min(int(limit), 500))
    selected_category = str(revenue_category or "").strip()
    normalized_trends = [item for row in rows if (item := normalize_trend(row)) is not None]
    excluded_news = [item for item in normalized_trends if item.get("revenue_excluded")]
    eligible = normalized_trends if include_news else [
        item for item in normalized_trends if not item.get("revenue_excluded")
    ]
    if selected_category:
        eligible = [item for item in eligible if item.get("revenue_category") == selected_category]
    trends = select_intelligence_rows(eligible, safe_limit)
    country_counts = Counter(item["country_code"] or "GLOBAL" for item in trends)
    region_counts = [
        {"country_code": country, "trend_count": count}
        for country, count in sorted(country_counts.items(), key=lambda pair: (-pair[1], pair[0]))
    ]
    observed = []
    for item in normalized_trends:
        if not item["observed_at"]:
            continue
        parsed = datetime.fromisoformat(item["observed_at"].replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        observed.append((parsed.astimezone(timezone.utc), item["observed_at"]))
    as_of = max(observed, key=lambda entry: entry[0])[1] if observed else None
    return {
        "as_of": as_of,
        "total": len(trends),
        "regions": region_counts,
        "trends": trends,
        "revenue_categories": revenue_category_catalog(),
        "revenue_summary": revenue_summary(trends),
        "include_news": bool(include_news),
        "excluded_news_count": len(excluded_news),
        "selected_revenue_category": selected_category or None,
    }
