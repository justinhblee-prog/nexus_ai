"""Read-only adapter for source-attributed public trend signals and history."""
from __future__ import annotations

from datetime import datetime, timezone

REGIONS = ("KR", "US", "JP", "GB")


def _parse_timestamp(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def read_shared_trends(client, limit: int = 30, period_type: str = "daily") -> dict:
    """Return source-local ranks, measured history and honest per-market aggregates."""
    if period_type not in ("daily", "weekly"):
        raise ValueError("period_type must be daily or weekly")
    safe_limit = max(1, min(100, int(limit)))
    rows = client.select("public_trend_signals", {
        "select": "region,rank_no,topic,source_name,source_url,source_score,source_score_label,growth_pct,viral_score,ai_reason,created_at",
        "period_type": f"eq.{period_type}",
        "order": "rank_no.asc,created_at.desc",
        "limit": str(max(1, min(500, safe_limit * 20))),
    }) or []
    all_items = []
    seen = set()
    for row in rows:
        item = dict(row)
        topic = str(item.get("topic") or "").strip()
        normalized = " ".join(topic.casefold().split())
        region = str(item.get("region") or "").strip().upper()
        # Keep same-topic signals from different sources: their ranks,
        # scores, freshness and history are source-local observations.
        source_name = str(item.get("source_name") or "").strip()
        dedupe_key = (region, source_name.casefold(), normalized)
        if not topic or dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        item["region"] = region or "UN"
        source_url = str(item.get("source_url") or "")
        item["source_url"] = source_url if source_url.startswith("https://") else None
        all_items.append(item)

    scans = client.select("public_trend_scans", {
        "select": "status,completed_at,item_count,successful_sources,failed_sources,source_summary,updated_at",
        "period_type": f"eq.{period_type}",
        "limit": "1",
    }) or []
    scan = scans[0] if scans else {
        "status": "not_scanned", "completed_at": None, "item_count": 0,
        "successful_sources": 0, "failed_sources": 0, "source_summary": {}, "updated_at": None,
    }
    # A percentile is only meaningful inside the same market and source. It is
    # deliberately not a cross-platform/global popularity score.
    source_groups = {}
    for item in all_items:
        key = (item.get("region"), str(item.get("source_name") or ""))
        source_groups.setdefault(key, []).append(item)
    for group in source_groups.values():
        ranked = sorted(
            group,
            key=lambda item: (
                int(item.get("source_rank") or item.get("rank_no") or 10**9),
                str(item.get("topic") or "").casefold(),
            ),
        )
        denominator = len(ranked) - 1
        for index, item in enumerate(ranked):
            item["source_rank_percentile"] = (
                round((1 - index / denominator) * 100, 1) if denominator > 0 else None
            )
            item["rank_scope"] = "same_region_and_source"

    source_summary = scan.get("source_summary") if isinstance(scan.get("source_summary"), dict) else {}
    current_scan_at = _parse_timestamp(scan.get("completed_at"))
    observations = []
    if all_items:
        observations = client.select("public_trend_signal_observations", {
            "select": "region,topic,source_name,source_score,source_score_label,source_rank,observed_at",
            "period_type": f"eq.{period_type}",
            "order": "observed_at.desc",
            "limit": "2000",
        }) or []

    history_by_key = {}
    for observation in observations:
        key = (
            str(observation.get("region") or "").upper(),
            str(observation.get("source_name") or ""),
            " ".join(str(observation.get("topic") or "").casefold().split()),
        )
        stamp = _parse_timestamp(observation.get("observed_at"))
        if not stamp or (current_scan_at and stamp > current_scan_at):
            continue
        history_by_key.setdefault(key, []).append((stamp, observation))

    for item in all_items:
        source_name = str(item.get("source_name") or "")
        source_status = source_summary.get(source_name, {})
        status = source_status.get("status") if isinstance(source_status, dict) else None
        item["source_status"] = status or "unknown"
        # Unknown/running/failed source health must never be presented as a
        # fresh observation or used to calculate current growth.
        item["stale"] = status != "success"
        key = (item["region"], source_name, " ".join(str(item.get("topic") or "").casefold().split()))
        history = sorted(history_by_key.get(key, []), key=lambda pair: pair[0])[-7:]
        item["history"] = [{
            "observed_at": observation.get("observed_at"),
            "source_score": observation.get("source_score"),
            "source_score_label": observation.get("source_score_label"),
            "source_rank": observation.get("source_rank"),
        } for _, observation in history]
        item["growth_pct"] = None
        if status == "success" and current_scan_at and len(history) >= 2:
            previous = next((obs for stamp, obs in reversed(history) if stamp < current_scan_at), None)
            current_score = item.get("source_score")
            previous_score = previous.get("source_score") if previous else None
            current_label = item.get("source_score_label")
            previous_label = previous.get("source_score_label") if previous else None
            if (isinstance(current_score, (int, float)) and not isinstance(current_score, bool)
                    and isinstance(previous_score, (int, float)) and not isinstance(previous_score, bool)
                    and previous_score > 0 and current_label and current_label == previous_label):
                item["growth_pct"] = round(((current_score - previous_score) / previous_score) * 100, 1)

    market_summary = {}
    for region in REGIONS:
        market_items = [item for item in all_items if item["region"] == region]
        sources = sorted({str(item.get("source_name")) for item in market_items if item.get("source_name")})
        market_summary[region] = {
            "signal_count": len(market_items),
            "fresh_signal_count": sum(item.get("source_status") == "success" for item in market_items),
            "source_count": len(sources),
            "sources": sources,
            "growth_signal_count": sum(item.get("growth_pct") is not None for item in market_items),
            "stale_signal_count": sum(bool(item.get("stale")) for item in market_items),
            "top_signal": market_items[0]["topic"] if market_items else None,
            "best_source_rank": min((int(item.get("rank_no") or 0) for item in market_items if item.get("rank_no") is not None), default=None),
        }
    growth_available = any(item.get("growth_pct") is not None for item in all_items)
    return {
        "items": all_items[:safe_limit],
        "scan": scan,
        "market_summary": market_summary,
        "scope": "shared_public_signals",
        "period_type": period_type,
        "available": bool(scans or all_items),
        "observations_available": bool(observations),
        "global_ranking_available": False,
        "growth_series_available": growth_available,
        "ranking_basis": "source_local_rank",
    }
