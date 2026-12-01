"""Read-only adapter for shared public trend data in Supabase."""
from __future__ import annotations


REGIONS = ("KR", "US", "JP", "GB")


def read_shared_trends(client, limit: int = 30, period_type: str = "daily") -> dict:
    """Return source-attributed signals and honest per-market aggregates.

    The current public schema stores the latest signal inventory, not historical
    observations. Consequently this read model never manufactures growth rates,
    time-series values, or a cross-source viral ranking.
    """
    if period_type not in ("daily", "weekly"):
        raise ValueError("period_type must be daily or weekly")
    safe_limit = max(1, min(100, int(limit)))
    rows = client.select("public_trend_signals", {
        "select": "region,rank_no,topic,source_name,source_url,source_score,source_score_label,growth_pct,viral_score,ai_reason,created_at",
        "period_type": f"eq.{period_type}",
        "order": "rank_no.asc,created_at.desc",
        "limit": str(max(1, min(500, safe_limit * 20))),
    }) or []
    items = []
    seen = set()
    for row in rows:
        item = dict(row)
        topic = str(item.get("topic") or "").strip()
        normalized = " ".join(topic.casefold().split())
        region = str(item.get("region") or "").strip().upper()
        dedupe_key = (region, normalized)
        if not topic or dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        item["region"] = region or "UN"
        source_url = str(item.get("source_url") or "")
        item["source_url"] = source_url if source_url.startswith("https://") else None
        items.append(item)
        if len(items) >= safe_limit:
            break

    scans = client.select("public_trend_scans", {
        "select": "status,completed_at,item_count,successful_sources,failed_sources,source_summary,updated_at",
        "period_type": f"eq.{period_type}",
        "limit": "1",
    }) or []
    scan = scans[0] if scans else {
        "status": "not_scanned", "completed_at": None, "item_count": 0,
        "successful_sources": 0, "failed_sources": 0, "source_summary": {}, "updated_at": None,
    }
    market_summary = {}
    for region in REGIONS:
        market_items = [item for item in items if item["region"] == region]
        sources = sorted({str(item.get("source_name")) for item in market_items if item.get("source_name")})
        market_summary[region] = {
            "signal_count": len(market_items),
            "source_count": len(sources),
            "sources": sources,
            "top_signal": market_items[0]["topic"] if market_items else None,
            "best_source_rank": min((int(item.get("source_rank") or item.get("rank_no") or 0)
                                      for item in market_items
                                      if item.get("source_rank") is not None or item.get("rank_no") is not None),
                                     default=None),
        }
    return {
        "items": items,
        "scan": scan,
        "market_summary": market_summary,
        "scope": "shared_public_signals",
        "period_type": period_type,
        "available": bool(scans or items),
        "global_ranking_available": False,
        "growth_series_available": False,
        "ranking_basis": "source_local_rank",
    }
