"""Pure domain logic for source-backed global trend intelligence.

No synthetic metrics are generated here. Missing or invalid source metrics remain None.
The API layer can call build_intelligence_snapshot() after applying workspace authorization.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from math import isfinite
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
    trends = eligible[:safe_limit]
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
