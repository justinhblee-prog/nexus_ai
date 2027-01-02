"""Overseas-first ("global-first") radar over stored public trend observations.

A topic that is already spreading in several overseas markets while the home
market (KR) has no observation yet is an early content opportunity: the
observation history knows about it before the Korean feeds pick it up.

The aggregation itself runs in Postgres (`get_global_first_topics`, additive
migration). This module only validates/clamps the request, calls the RPC and
annotates the returned clusters with the shared revenue taxonomy so the
Discovery filters keep working on the radar rows. When the migration has not
reached the database yet the reader fails closed with
``available=False, reason="migration_required"`` instead of inventing data.
"""
from __future__ import annotations

from datetime import datetime
import math

from hosted_intelligence import normalize_source_url
from revenue_taxonomy import classify_revenue_topic
from supabase_rest import SupabaseRestError

RPC_NAME = "get_global_first_topics"
HOME_REGION = "KR"
DEFAULT_DAYS = 14
MAX_DAYS = 14
DEFAULT_MIN_MARKETS = 3
MIN_MARKETS_FLOOR = 2
MIN_MARKETS_CEIL = 20
DEFAULT_LIMIT = 20
MAX_LIMIT = 50


def _as_int(value, fallback: int) -> int:
    if isinstance(value, bool):
        return fallback
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def clamp_params(days=DEFAULT_DAYS, min_markets=DEFAULT_MIN_MARKETS, limit=DEFAULT_LIMIT,
                 include_auto_music=False, home_region=HOME_REGION) -> dict:
    """Bound every knob so one request cannot scan or return an unbounded result."""
    safe_days = min(MAX_DAYS, max(1, _as_int(days, DEFAULT_DAYS)))
    safe_min_markets = min(MIN_MARKETS_CEIL, max(MIN_MARKETS_FLOOR, _as_int(min_markets, DEFAULT_MIN_MARKETS)))
    safe_limit = min(MAX_LIMIT, max(1, _as_int(limit, DEFAULT_LIMIT)))
    safe_home = str(home_region or "").strip().upper()
    if len(safe_home) != 2 or not safe_home.isalpha():
        safe_home = HOME_REGION
    return {
        "days": safe_days,
        "min_markets": safe_min_markets,
        "limit": safe_limit,
        "include_auto_music": bool(include_auto_music),
        "home_region": safe_home,
    }


def _is_missing_function_error(exc: SupabaseRestError) -> bool:
    """A missing RPC means the additive migration has not been applied yet."""
    return exc.status_code == 404 or exc.provider_code in {"PGRST202", "PGRST203", "42883"}


def _iso_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.isoformat()


def _optional_int(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return None


def _optional_float(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return parsed if math.isfinite(parsed) else None


def normalize_cluster_item(raw) -> dict | None:
    """Return one radar cluster with bounded fields, or None when unusable."""
    if not isinstance(raw, dict):
        return None
    keyword = str(raw.get("keyword") or "").strip().lower()[:40]
    topic = str(raw.get("topic") or "").strip()[:500]
    if not keyword or not topic:
        return None
    regions = []
    for code in raw.get("regions") or []:
        region = str(code or "").strip().upper()
        if len(region) == 2 and region.isalpha() and region not in regions:
            regions.append(region)
    regions.sort()
    market_count = _optional_int(raw.get("market_count"))
    if market_count is None or market_count < 0:
        market_count = len(regions)
    source_name = str(raw.get("source_name") or "").strip()[:200] or None
    item = {
        "keyword": keyword,
        "topic": topic,
        "region": str(raw.get("region") or "").strip().upper()[:2] or None,
        "regions": regions,
        "market_count": market_count,
        "max_views": _optional_int(raw.get("max_views")),
        "max_velocity": _optional_float(raw.get("max_velocity")),
        "first_observed_at": _iso_timestamp(raw.get("first_observed_at")),
        "last_observed_at": _iso_timestamp(raw.get("last_observed_at")),
        "observation_count": max(0, _optional_int(raw.get("observation_count")) or 0),
        "topic_count": max(0, _optional_int(raw.get("topic_count")) or 0),
        "is_auto_music_topic": bool(raw.get("is_auto_music_topic")),
        "auto_music_only": bool(raw.get("auto_music_only")),
        "source_name": source_name,
        "source_url": normalize_source_url(raw.get("source_url")) or None,
    }
    item.update(classify_revenue_topic(topic))
    return item


def _response_meta(params: dict) -> dict:
    return {
        "window_days": params["days"],
        "min_markets": params["min_markets"],
        "home_region": params["home_region"],
        "include_auto_music": params["include_auto_music"],
    }


def empty_unavailable(params: dict, reason: str = "migration_required") -> dict:
    return {
        **_response_meta(params),
        "available": False,
        "reason": reason,
        "generated_at": None,
        "items": [],
        "total_qualifying": 0,
    }


def read_global_first(client, *, days=DEFAULT_DAYS, min_markets=DEFAULT_MIN_MARKETS,
                      limit=DEFAULT_LIMIT, include_auto_music=False,
                      home_region=HOME_REGION) -> dict:
    """Read the overseas-first radar through the read-only aggregation RPC."""
    params = clamp_params(
        days=days, min_markets=min_markets, limit=limit,
        include_auto_music=include_auto_music, home_region=home_region,
    )
    try:
        payload = client.rpc(RPC_NAME, {
            "p_days": params["days"],
            "p_min_markets": params["min_markets"],
            "p_limit": params["limit"],
            "p_include_auto_music": params["include_auto_music"],
            "p_home_region": params["home_region"],
        })
    except SupabaseRestError as exc:
        if _is_missing_function_error(exc):
            return empty_unavailable(params)
        raise
    if isinstance(payload, list):
        payload = payload[0] if payload and isinstance(payload[0], dict) else {}
    if not isinstance(payload, dict):
        payload = {}
    items = [
        item for item in (normalize_cluster_item(raw) for raw in (payload.get("items") or []))
        if item is not None
    ]
    return {
        **_response_meta(params),
        "available": bool(payload.get("available", True)),
        "reason": payload.get("reason"),
        "generated_at": _iso_timestamp(payload.get("generated_at")),
        "items": items,
        "total_qualifying": max(0, _optional_int(payload.get("total_qualifying")) or len(items)),
    }
