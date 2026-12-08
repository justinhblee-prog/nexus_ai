"""Pure domain logic for source-backed global trend intelligence.

No synthetic metrics are generated here. Missing or invalid source metrics remain None.
The API layer can call build_intelligence_snapshot() after applying workspace authorization.
"""

from __future__ import annotations

from collections import Counter
from math import isfinite
from typing import Any, Iterable


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if isfinite(result) and result >= 0 else None


def _text(value: Any, limit: int = 240) -> str:
    return str(value or "").strip()[:limit]


def normalize_source_url(value: Any, limit: int = 2048) -> str:
    """Accept only unambiguous HTTP(S) URLs without credentials or whitespace."""
    if not isinstance(value, str):
        return ""
    candidate = value.strip()
    if not candidate or len(candidate) > limit or candidate != value or any(char.isspace() for char in candidate) or chr(92) in candidate:
        return ""
    import ipaddress
    import re
    from urllib.parse import urlsplit, urlunsplit

    try:
        parsed = urlsplit(candidate)
        scheme = parsed.scheme.lower()
        hostname = parsed.hostname
        if scheme not in {"https", "http"} or not hostname:
            return ""
        if parsed.username is not None or parsed.password is not None or parsed.netloc.endswith(":"):
            return ""
        port = parsed.port
        if ":" in hostname:
            host = f"[{ipaddress.IPv6Address(hostname).compressed}]"
        else:
            try:
                host = str(ipaddress.IPv4Address(hostname))
            except ipaddress.AddressValueError:
                host = hostname.encode("idna").decode("ascii").lower().rstrip(".")
                labels = host.split(".")
                if not host or len(host) > 253 or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels):
                    return ""
        if port is not None and port != (443 if scheme == "https" else 80):
            host = f"{host}:{port}"
        normalized = urlunsplit((scheme, host, parsed.path or "/", parsed.query, ""))
    except (ValueError, UnicodeError):
        return ""
    return normalized if len(normalized) <= limit else ""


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
        velocity = float(velocity) if velocity is not None else None
        if velocity is not None and not isfinite(velocity):
            velocity = None
    except (TypeError, ValueError):
        velocity = None
    rank_change = row.get("rank_change")
    try:
        rank_change = int(rank_change) if not isinstance(rank_change, bool) and float(rank_change).is_integer() else None
    except (TypeError, ValueError, OverflowError):
        rank_change = None
    return {
        "topic": topic,
        "country_code": _text(row.get("country_code") or row.get("region"), 8).upper(),
        "category": _text(row.get("category"), 80),
        "language": _text(row.get("language"), 16),
        "source": _text(row.get("source") or row.get("source_name"), 80),
        "source_url": source_url,
        "reach_estimate": _number(next((row[key] for key in ("reach_estimate", "views", "volume") if row.get(key) is not None), None)),
        "source_score": _number(row.get("source_score")),
        "source_score_label": _text(row.get("source_score_label"), 48),
        # Zero is a valid provider rank; fall back only when the primary field is absent.
        "source_rank": _number(row.get("source_rank") if row.get("source_rank") is not None else row.get("rank_no")),
        "rank_change": rank_change,
        "previous_source_rank": _number(row.get("previous_source_rank")),
        "rank_scope": _text(row.get("rank_scope"), 48),
        "source_status": _text(row.get("source_status"), 32),
        "stale": bool(row.get("stale", False)),
        "velocity_pct": velocity,
        "history": [
            {
                "observed_at": _text(point.get("observed_at"), 40),
                "source_score": _number(point.get("source_score")),
                "source_score_label": _text(point.get("source_score_label"), 48),
                "source_rank": _number(point.get("source_rank")),
            }
            for point in row.get("history", [])[:7]
            if isinstance(point, dict)
        ] if isinstance(row.get("history"), list) else [],
        "observed_at": _text(row.get("observed_at") or row.get("created_at"), 40),
    }


def build_intelligence_snapshot(rows: Iterable[dict[str, Any]], *, limit: int = 100) -> dict[str, Any]:
    """Return normalized trends and aggregate counts without inventing measurements."""
    safe_limit = max(1, min(int(limit), 500))
    trends = [item for row in rows if (item := normalize_trend(row)) is not None][:safe_limit]
    country_counts = Counter(item["country_code"] or "GLOBAL" for item in trends)
    region_counts = [{"country_code": country, "trend_count": count} for country, count in sorted(country_counts.items(), key=lambda pair: (-pair[1], pair[0]))]
    observed = [item["observed_at"] for item in trends if item["observed_at"]]
    return {"as_of": max(observed) if observed else None, "total": len(trends), "regions": region_counts, "trends": trends}
