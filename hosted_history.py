"""Read-only observation history aggregation for the collection dashboard.

Counts are *collected observation rows* (not mention counts, not ratios). Each
source keeps its own series; nothing here merges ratios across sources or keyword
groups, and a bucket with no observation is reported as null ("unknown"), never 0.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone

GRANULARITIES = ("day", "week", "month")
MAX_RANGE_DAYS = 92
MAX_ROWS = 20000
_SELECT = "observation_id,region,topic,source_name,observed_at,views"


def parse_day(value: str, name: str) -> date:
    try:
        return date.fromisoformat(str(value or "").strip())
    except ValueError as exc:
        raise ValueError(f"{name} must be YYYY-MM-DD") from exc


def _parse_ts(value):
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def bucket_start(day: date, gran: str) -> date:
    if gran == "week":
        return day - timedelta(days=day.weekday())
    if gran == "month":
        return day.replace(day=1)
    return day


def _next_bucket(day: date, gran: str) -> date:
    if gran == "week":
        return day + timedelta(days=7)
    if gran == "month":
        return date(day.year + (day.month // 12), day.month % 12 + 1, 1)
    return day + timedelta(days=1)


def aggregate_history(rows, start: date, end: date, gran: str, tz_hours: int = 9):
    """Aggregate observation rows into per-source bucket counts."""
    tz = timezone(timedelta(hours=tz_hours))
    counts = defaultdict(Counter)  # bucket -> source -> rows
    topics = defaultdict(set)
    region_counts = Counter()
    source_counts = Counter()
    for row in rows or []:
        stamp = _parse_ts(row.get("observed_at"))
        if stamp is None:
            continue
        local_day = stamp.astimezone(tz).date()
        if local_day < start or local_day > end:
            continue
        bucket = bucket_start(local_day, gran)
        source = str(row.get("source_name") or "").strip() or "unknown"
        counts[bucket][source] += 1
        topic = str(row.get("topic") or "").strip().casefold()
        if topic:
            topics[bucket].add(topic)
        region_counts[str(row.get("region") or "?").strip().upper() or "?"] += 1
        source_counts[source] += 1
    series = []
    cursor = bucket_start(start, gran)
    while cursor <= end:
        bucket_sources = counts.get(cursor)
        series.append({
            "bucket": cursor.isoformat(),
            # null (unknown) when nothing was collected in that bucket; never 0.
            "total": sum(bucket_sources.values()) if bucket_sources else None,
            "distinct_topics": len(topics[cursor]) if bucket_sources else None,
            "by_source": dict(bucket_sources) if bucket_sources else {},
        })
        cursor = _next_bucket(cursor, gran)
    known = [point for point in series if point["total"] is not None]
    peak = max(known, key=lambda point: point["total"]) if known else None
    total = sum(point["total"] for point in known)
    return {
        "granularity": gran,
        "series": series,
        "total_observations": total,
        "peak": {"bucket": peak["bucket"], "total": peak["total"]} if peak else None,
        "average_per_bucket": round(total / len(known), 1) if known else None,
        "observed_bucket_count": len(known),
        "top_source": ({"name": source_counts.most_common(1)[0][0], "count": source_counts.most_common(1)[0][1]}
                       if source_counts else None),
        "source_totals": dict(source_counts.most_common()),
        "region_totals": dict(region_counts.most_common()),
    }


def load_history(client, start: date, end: date, gran: str, region: str = "", source: str = "",
                 q: str = "", tz_hours: int = 9, max_rows: int = MAX_ROWS):
    """Read rows via the existing keyset reader and aggregate them."""
    from hosted_trend_store import _select_bounded_pages

    if gran not in GRANULARITIES:
        raise ValueError("granularity must be day, week or month")
    if end < start:
        raise ValueError("to must not be earlier than from")
    if (end - start).days + 1 > MAX_RANGE_DAYS:
        raise ValueError(f"range must be at most {MAX_RANGE_DAYS} days")
    tz = timezone(timedelta(hours=tz_hours))
    lo = datetime.combine(start, datetime.min.time(), tz).astimezone(timezone.utc)
    hi = datetime.combine(end + timedelta(days=1), datetime.min.time(), tz).astimezone(timezone.utc)
    params = {
        "select": _SELECT,
        "period_type": "eq.daily",
        "and": f"(observed_at.gte.{lo.strftime('%Y-%m-%dT%H:%M:%SZ')},observed_at.lt.{hi.strftime('%Y-%m-%dT%H:%M:%SZ')})",
        "order": "observed_at.desc,observation_id.asc",
    }
    if region:
        params["region"] = f"eq.{region}"
    if source:
        params["source_name"] = f"eq.{source}"
    keyword = "".join(ch for ch in str(q or "").strip() if ch not in "*,()%\\")[:80]
    if keyword:
        params["topic"] = f"ilike.*{keyword}*"
    rows = _select_bounded_pages(client, "public_trend_signal_observations", params,
                                 max_rows=max_rows, page_size=1000) or []
    result = aggregate_history(rows, start, end, gran, tz_hours)
    result.update({
        "from": start.isoformat(), "to": end.isoformat(),
        "filters": {"region": region or None, "source": source or None, "q": keyword or None},
        "row_cap": max_rows, "truncated": len(rows) >= max_rows,
        "unit": "collected_observations",
        "note": "Counts are collected observation rows, not mention counts. Empty buckets are unknown (null), not zero.",
    })
    return result
