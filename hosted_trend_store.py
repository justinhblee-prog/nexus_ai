"""Read-only adapter for source-attributed public trend signals and history."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import math

from hosted_intelligence import normalize_source_url, select_intelligence_rows
from revenue_taxonomy import classify_revenue_topic
from supabase_rest import SupabaseRestError
from trend_identity import normalize_topic_identity

REGIONS = ("KR", "US", "JP", "GB", "CA", "AU", "DE", "FR", "ES", "IT", "BR", "MX", "IN", "ID", "SG", "MY", "TH", "PH", "VN", "TR", "NL", "SE", "NO", "DK", "FI", "PL", "CH", "AT", "BE", "AR", "CL", "CO", "ZA", "NG", "EG", "AE", "SA", "NZ", "IE", "PT", "IL", "HK", "TW", "PK", "BD", "KE")
REGION_NAMES = {"KR": "대한민국", "US": "미국", "JP": "일본", "GB": "영국", "CA": "캐나다", "AU": "호주", "DE": "독일", "FR": "프랑스", "ES": "스페인", "IT": "이탈리아", "BR": "브라질", "MX": "멕시코", "IN": "인도", "ID": "인도네시아", "SG": "싱가포르", "MY": "말레이시아", "TH": "태국", "PH": "필리핀", "VN": "베트남", "TR": "튀르키예", "NL": "네덜란드", "SE": "스웨덴", "NO": "노르웨이", "DK": "덴마크", "FI": "핀란드", "PL": "폴란드", "CH": "스위스", "AT": "오스트리아", "BE": "벨기에", "AR": "아르헨티나", "CL": "칠레", "CO": "콜롬비아", "ZA": "남아프리카공화국", "NG": "나이지리아", "EG": "이집트", "AE": "아랍에미리트", "SA": "사우디아라비아", "NZ": "뉴질랜드", "IE": "아일랜드", "PT": "포르투갈", "IL": "이스라엘", "HK": "홍콩", "TW": "대만", "PK": "파키스탄", "BD": "방글라데시", "KE": "케냐"}


def _parse_timestamp(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        # A naive timestamp has no declared timezone. Treat it as unavailable rather
        # than silently assigning UTC and fabricating cross-market chronology.
        return parsed if parsed.tzinfo is not None and parsed.utcoffset() is not None else None
    except (TypeError, ValueError):
        return None


def _cross_market_observation_metrics(market_evidence):
    """Summarize observed market timing without inferring causal propagation."""
    by_region = {}
    recognized_timestamp_bases = {"source_observed_at", "signal_record_created_at"}
    for evidence in market_evidence:
        # Persisted observation collections can contain legacy or malformed rows.
        # Ignore non-object entries and normalize untrusted clock metadata before
        # adding it to the per-market set; a list/dict basis must not crash the API.
        if not isinstance(evidence, dict):
            continue
        region = evidence.get("region")
        if not isinstance(region, str) or region not in REGIONS:
            continue
        parsed = _parse_timestamp(evidence.get("recorded_at"))
        if parsed is None:
            continue
        basis = evidence.get("timestamp_basis")
        if not isinstance(basis, str):
            basis = None
        current = by_region.setdefault(region, {
            "first_observed_at": parsed,
            "last_observed_at": parsed,
            "observation_count": 0,
            "timestamp_bases": set(),
        })
        current["timestamp_bases"].add(basis)
        if parsed < current["first_observed_at"]:
            current["first_observed_at"] = parsed
        current["last_observed_at"] = max(current["last_observed_at"], parsed)
        current["observation_count"] += 1

    metrics = {}
    for region, values in by_region.items():
        first = values["first_observed_at"]
        last = values["last_observed_at"]
        # Every observation in a market must use the same recognized clock.
        # Looking only at the earliest record can silently mix clocks later.
        bases = values["timestamp_bases"]
        basis = next(iter(bases)) if len(bases) == 1 else None
        if basis not in recognized_timestamp_bases:
            basis = None
        values["timestamp_basis"] = basis
        metrics[region] = {
            "first_observed_at": first.isoformat(),
            "last_observed_at": last.isoformat(),
            "observation_count": values["observation_count"],
            "timestamp_basis": basis,
        }

    first_by_market = sorted(
        ((values["first_observed_at"], region) for region, values in by_region.items()),
        key=lambda pair: (pair[0], pair[1]),
    )
    lead_lag = None
    lead_lag_status = "insufficient_markets"
    if len(first_by_market) >= 2:
        # A global ordering is only meaningful when every included market uses
        # the same recognized clock. Checking just the first two rows can hide
        # a third market whose timestamp comes from an incomparable clock.
        market_bases = {values["timestamp_basis"] for values in by_region.values()}
        if len(market_bases) == 1 and None not in market_bases:
            first_time, first_region = first_by_market[0]
            second_time, second_region = first_by_market[1]
            basis = next(iter(market_bases))
            lead_lag_status = "comparable_timestamp_basis"
            lead_lag = {
                "earlier_market": first_region,
                "later_market": second_region,
                "elapsed_hours": round((second_time - first_time).total_seconds() / 3600, 2),
                "basis": basis,
                "interpretation": "descriptive_only_not_causal",
            }
        else:
            # Provider observation time and NEXUS record-creation time are
            # different clocks; comparing them would fabricate a lead/lag.
            lead_lag_status = "mixed_or_missing_timestamp_basis"
    return {
        "by_market": metrics,
        "first_observation_gap": lead_lag,
        "first_observation_gap_status": lead_lag_status,
    }


def _source_identity(item):
    """Count a named provider once, or fall back to its normalized URL."""
    name = str(item.get("source_name") or "").strip()
    if name:
        return ("name", name.casefold())
    url = normalize_source_url(item.get("source_url"))
    return ("url", url) if url else None



_IDENTITY_COLUMNS = (
    "canonical_topic_id,canonical_topic_label,canonical_topic_language,"
    "canonical_topic_match_method,canonical_topic_evidence,canonical_topic_evidence_url"
)
# Gathering-overhaul collection fields (velocity/track/format + Top-10
# metrics). Optional during staged rollout: the legacy-projection fallback
# strips them when the migration has not reached the hosted database yet.
_COLLECTION_COLUMNS = (
    "velocity_score,search_track,track,format,duration_seconds,published_at,views,"
    "subscriber_count,outlier_ratio,is_auto_music_topic,outlier_eligible"
)
_COLLECTION_COLUMN_NAMES = frozenset(_COLLECTION_COLUMNS.split(","))


def merge_fallback_cross_market_topics(existing_topics, fallback_items):
    """Include on-demand market signals in exact-title overlap without inventing source times.

    Existing persisted observation evidence is retained. Fallback timestamps are explicitly
    marked as signal-record creation times, so consumers must not draw source-observation
    propagation paths from them.
    """
    buckets = {}
    for raw in existing_topics if isinstance(existing_topics, list) else []:
        if not isinstance(raw, dict):
            continue
        topic = str(raw.get("topic") or "").strip()
        key = " ".join(topic.casefold().split())
        if not key:
            continue
        bucket = dict(raw)
        bucket["regions"] = sorted({
            str(code).strip().upper()
            for code in (raw.get("regions") or [])
            if str(code).strip().upper() in REGIONS
        })
        bucket["market_evidence"] = [
            dict(entry) for entry in (raw.get("market_evidence") or [])
            if isinstance(entry, dict)
        ]
        buckets[key] = bucket

    for item in fallback_items if isinstance(fallback_items, list) else []:
        if not isinstance(item, dict):
            continue
        region = str(item.get("region") or "").strip().upper()
        topic = str(item.get("topic") or "").strip()
        key = " ".join(topic.casefold().split())
        if region not in REGIONS or not key:
            continue
        bucket = buckets.setdefault(key, {
            "topic": topic,
            "match_method": "normalized_exact_title",
            "regions": [],
            "market_count": 0,
            "source_count": 0,
            "market_evidence": [],
        })
        if not bucket.get("topic"):
            bucket["topic"] = topic
        source_name = str(item.get("source_name") or "").strip() or None
        source_url = normalize_source_url(item.get("source_url")) or None
        recorded_at = item.get("created_at")
        evidence = {
            "region": region,
            "source_name": source_name,
            "source_url": source_url,
            "recorded_at": recorded_at,
            "timestamp_basis": "signal_record_created_at",
        }
        evidence_key = (region, source_name, source_url, str(recorded_at or ""))
        present = {
            (str(entry.get("region") or "").upper(), entry.get("source_name"),
             entry.get("source_url"), str(entry.get("recorded_at") or ""))
            for entry in bucket["market_evidence"]
        }
        if evidence_key not in present:
            bucket["market_evidence"].append(evidence)

    merged = []
    for bucket in buckets.values():
        regions = sorted({
            str(code).strip().upper()
            for code in (bucket.get("regions") or [])
            if str(code).strip().upper() in REGIONS
        } | {
            str(entry.get("region") or "").strip().upper()
            for entry in bucket.get("market_evidence", [])
            if str(entry.get("region") or "").strip().upper() in REGIONS
        })
        if len(regions) < 2:
            continue
        evidence = bucket.get("market_evidence") or []
        evidence.sort(key=lambda entry: (
            _parse_timestamp(entry.get("recorded_at")) is None,
            _parse_timestamp(entry.get("recorded_at")) or datetime.max.replace(tzinfo=timezone.utc),
            str(entry.get("region") or ""),
            str(entry.get("source_name") or ""),
        ))
        evidence_regions = {
            str(entry.get("region") or "").strip().upper()
            for entry in evidence
            if str(entry.get("region") or "").strip().upper() in REGIONS
            and _source_identity(entry) is not None
        }
        # A URL-only citation is still an attributable source. Use its
        # normalized URL as identity when the provider name is unavailable.
        sources = {
            identity
            for entry in evidence
            if (identity := _source_identity(entry)) is not None
        }
        try:
            persisted_source_count = max(0, int(bucket.get("source_count") or 0))
        except (TypeError, ValueError, OverflowError):
            persisted_source_count = 0
        merged.append({
            **bucket,
            "regions": regions,
            "market_count": len(regions),
            "markets_without_source_evidence": sorted(set(regions) - evidence_regions),
            "source_count": max(len(sources), persisted_source_count),
            "market_evidence": evidence,
        })
    merged.sort(key=lambda entry: (
        -int(entry.get("market_count") or 0),
        -int(entry.get("source_count") or 0),
        str(entry.get("topic") or "").casefold(),
    ))
    return merged[:20]


def _observation_timestamp_basis(observation) -> str:
    """Return an explicitly stored clock basis; legacy rows are NEXUS record times."""
    if isinstance(observation, dict) and observation.get("timestamp_basis") in {
        "source_observed_at", "scan_completed_at", "signal_record_created_at",
    }:
        return observation["timestamp_basis"]
    return "signal_record_created_at"


def _is_missing_identity_column_error(exc: SupabaseRestError) -> bool:
    """Allow legacy projection fallback only for a confirmed missing-column error."""
    return exc.status_code == 400 and exc.provider_code in {"42703", "PGRST204"}


def _select_with_identity_fallback(client, table: str, params: dict, legacy_columns: str):
    """Read optional identity metadata while remaining compatible with pre-migration DBs."""
    try:
        return client.select(table, params), True
    except SupabaseRestError as exc:
        # A generic 400 can indicate malformed filters or another real query
        # defect. Only the two stable missing-column codes justify fallback.
        if not _is_missing_identity_column_error(exc):
            raise
        fallback = dict(params)
        selected = str(fallback.get("select") or "")
        fallback["select"] = ",".join(
            column for column in selected.split(",")
            if not column.startswith("canonical_topic_") and column != "timestamp_basis"
            and column not in _COLLECTION_COLUMN_NAMES
        ) or legacy_columns
        return client.select(table, fallback), False

def _select_bounded_pages(client, table: str, params: dict, max_rows: int = 5000, page_size: int = 1000):
    """Read bounded PostgREST pages with a composite keyset cursor.

    Offset pagination can skip or repeat rows when new observations arrive before
    an already-read page. The immutable primary key breaks timestamp ties, so
    each request starts strictly after the last returned (observed_at, id) tuple.
    """
    safe_max = max(1, int(max_rows))
    safe_page = max(1, min(int(page_size), safe_max))
    rows = []
    cursor = None
    while len(rows) < safe_max:
        request = dict(params)
        request["limit"] = str(min(safe_page, safe_max - len(rows)))
        if cursor is not None:
            stamp, observation_id = cursor
            request["or"] = (
                f"(observed_at.lt.{stamp},"
                f"and(observed_at.eq.{stamp},observation_id.gt.{observation_id}))"
            )
        raw_page = client.select(table, request) or []
        if not raw_page:
            break
        if cursor is None and len(raw_page) > safe_page and not raw_page[0].get("observation_id"):
            # Preserve compatibility with simple adapters that ignore limit and
            # return the complete result without primary-key fields.
            return raw_page[:safe_max]
        page = raw_page[:safe_page]
        rows.extend(page)
        last = page[-1]
        stamp = last.get("observed_at")
        observation_id = last.get("observation_id")
        if not stamp or not observation_id:
            # A real paged response must expose the cursor fields selected above.
            break
        next_cursor = (str(stamp), str(observation_id))
        if next_cursor == cursor:
            break
        cursor = next_cursor
        if len(page) < safe_page:
            # A configured PostgREST cap may be lower than requested. Keep paging
            # until an empty response rather than treating a short page as EOF.
            continue
    return rows[:safe_max]

_SIGNAL_SELECT_COLUMNS = (
    "region,rank_no,topic,source_name,source_url,source_score,source_score_label,"
    "growth_pct,viral_score,ai_reason,created_at," + _COLLECTION_COLUMNS + "," + _IDENTITY_COLUMNS
)
_LEGACY_SIGNAL_SELECT_COLUMNS = (
    "region,rank_no,topic,source_name,source_url,source_score,source_score_label,"
    "growth_pct,viral_score,ai_reason,created_at"
)

# --- Keyword search and multi-select filters (Discovery / dashboard) ------------
# A user can type a free keyword (for example "체포하겠어") and pick several
# regions, sources and categories at once.  The single-value call from before
# (?region=KR) still means the same one-item selection.
_MAX_FILTER_ITEMS = 60
_MAX_KEYWORD_LENGTH = 80
_POSTGREST_FILTER_SYNTAX = "*,()%\\\"'"
_KEYWORD_FIELDS = ("topic", "ai_reason", "canonical_topic_label", "source_name")
_FRESHNESS_HOURS = {"24h": 24, "48h": 48, "7d": 168}


def normalize_search_keyword(value) -> str:
    """Return one bounded keyword, stripping PostgREST filter syntax.

    `ilike.*keyword*` stays a literal substring: commas, parentheses, quotes,
    asterisks and percent signs would otherwise change the PostgREST filter.
    """
    if value is None or isinstance(value, bool):
        return ""
    text = str(value).strip()
    if not text:
        return ""
    cleaned = "".join(ch for ch in text if ch not in _POSTGREST_FILTER_SYNTAX and ch not in ",.")
    return " ".join(cleaned.split())[:_MAX_KEYWORD_LENGTH].strip()


def normalize_multi_values(values, *, uppercase: bool = False, max_items: int = _MAX_FILTER_ITEMS,
                           max_length: int = 120) -> list[str]:
    """Accept one value, comma-separated text, repeated query params or a list.

    ``?region=KR`` (the old single-value call), ``?region=KR,US``,
    ``?region=KR&region=US`` and ``{"region": ["KR", "US"]}`` all produce the
    same de-duplicated selection.  ``ALL``/``전체``/``*`` mean "no restriction".
    """
    if values is None:
        return []
    if isinstance(values, str):
        raw = [values]
    elif isinstance(values, (list, tuple, set)):
        raw = [str(value) for value in values if value is not None]
    else:
        raw = [str(values)]
    out: list[str] = []
    seen: set[str] = set()
    for chunk in raw:
        for piece in str(chunk).split(","):
            item = piece.strip()
            if not item or item.casefold() in {"all", "전체", "*"} or len(item) > max_length:
                continue
            if uppercase:
                item = item.upper()
            key = item.casefold()
            if key in seen:
                continue
            seen.add(key)
            out.append(item)
            if len(out) >= max_items:
                return out
    return out


def _keyword_or_filter(keyword: str, *, with_canonical: bool = True) -> str:
    """PostgREST `or` expression: case-insensitive substring on the searchable text columns."""
    pattern = f"*{keyword}*"
    columns = ["topic", "ai_reason"] + (["canonical_topic_label"] if with_canonical else []) + ["source_name"]
    return "(" + ",".join(f"{column}.ilike.{pattern}" for column in columns) + ")"


def _signal_text_matches_keyword(item: dict, keyword: str) -> bool:
    if not keyword:
        return True
    needle = keyword.casefold()
    return any(needle in str(item.get(field) or "").casefold() for field in _KEYWORD_FIELDS)


def signal_matches_filters(item, *, keyword: str = "", regions=None, sources=None, categories=None,
                           opportunity_only: bool = False, freshness: str = "", min_views=None,
                           now=None) -> bool:
    """Apply the keyword + multi-select filters to one normalized signal.

    Every category is combined with AND; the values inside one multi-select
    (regions, sources, categories) are combined with OR.  Missing measurements
    never match a measured condition (no published_at, no views).
    """
    if not isinstance(item, dict):
        return False
    if keyword and not _signal_text_matches_keyword(item, keyword):
        return False
    if regions:
        wanted = {str(value).upper() for value in regions}
        if str(item.get("region") or "").strip().upper() not in wanted:
            return False
    if sources:
        wanted = {str(value).casefold() for value in sources}
        if str(item.get("source_name") or "").strip().casefold() not in wanted:
            return False
    if categories:
        wanted = {str(value).casefold() for value in categories}
        values = {str(item.get("revenue_category") or "").strip().casefold(),
                  str(item.get("content_category") or "").strip().casefold()}
        values.discard("")
        if not (values & wanted):
            return False
    if opportunity_only and not (item.get("affiliate_fit") is True or item.get("shorts_fit") is True):
        return False
    hours = _FRESHNESS_HOURS.get(str(freshness or "").strip().lower())
    if hours:
        published = _parse_timestamp(item.get("published_at"))
        if published is None:
            return False
        moment = now or datetime.now(timezone.utc)
        age_hours = max(0.0, (moment - published).total_seconds() / 3600)
        if age_hours > hours:
            return False
    if min_views is not None and not isinstance(min_views, bool):
        try:
            floor = float(min_views)
        except (TypeError, ValueError):
            floor = 0.0
        if floor > 0:
            raw_views = item.get("views")
            if raw_views is None or isinstance(raw_views, bool):
                return False
            try:
                if float(raw_views) < floor:
                    return False
            except (TypeError, ValueError):
                return False
    return True


def _read_keyword_signal_items(client, period_type: str, keyword: str, signal_select: str):
    """Read every stored row whose text contains the keyword for this period.

    The dashboard's 100-row slice is far too small for a search box, so the
    keyword is matched in PostgREST over the whole period instead of filtering
    only the first page in memory.  Falls back to the legacy projection when
    the canonical identity columns are not installed yet.
    """
    params = {
        "select": signal_select,
        "period_type": f"eq.{period_type}",
        "or": _keyword_or_filter(keyword),
        "order": "rank_no.asc,created_at.desc",
        "limit": "1000",
    }
    try:
        rows, _ = _select_with_identity_fallback(
            client, "public_trend_signals", params, _LEGACY_SIGNAL_SELECT_COLUMNS,
        )
    except SupabaseRestError as exc:
        if not _is_missing_identity_column_error(exc):
            raise
        legacy = {**params, "select": _LEGACY_SIGNAL_SELECT_COLUMNS,
                  "or": _keyword_or_filter(keyword, with_canonical=False)}
        rows = client.select("public_trend_signals", legacy) or []
    return _dedupe_shared_signal_rows(rows)



def _dedupe_shared_signal_rows(rows) -> list[dict]:
    """Normalize and de-duplicate public trend signal rows."""
    if not isinstance(rows, list):
        return []
    rows = [row for row in rows if isinstance(row, dict)]
    # Prefer an attributable URL over an invalid/missing URL for the same
    # market, provider label, and normalized title. This preserves legacy
    # duplicate suppression without collapsing distinct valid article URLs.
    valid_source_topics = {
        (
            str(row.get("region") or "").strip().upper(),
            str(row.get("source_name") or "").strip().casefold(),
            " ".join(str(row.get("topic") or "").strip().casefold().split()),
        )
        for row in rows
        if normalize_source_url(row.get("source_url"))
        and str(row.get("topic") or "").strip()
    }
    all_items = []
    seen = set()
    for row in rows:
        item = dict(row)
        topic = str(item.get("topic") or "").strip()
        normalized = " ".join(topic.casefold().split())
        region = str(item.get("region") or "").strip().upper()
        source_name = str(item.get("source_name") or "").strip()
        item["region"] = region or "UN"
        source_url = str(item.get("source_url") or "")
        item["source_url"] = normalize_source_url(source_url) or None
        source_topic_key = (region, source_name.casefold(), normalized)
        if not item["source_url"] and source_topic_key in valid_source_topics:
            continue
        # Keep distinct source articles even when a feed repeats the same title.
        # URL-only records must retain their URL in the key; otherwise unrelated
        # providers with blank source_name collapse into one market signal.
        article_identity = (
            ("url", item["source_url"]) if item["source_url"]
            else ("source", source_name.casefold()) if source_name
            else ("source", source_name.casefold())
        )
        dedupe_key = (region, normalized, article_identity)
        if not topic or dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        identity = normalize_topic_identity(item)
        if identity:
            item.update(identity)
        else:
            for field in ("canonical_topic_id", "canonical_topic_label", "canonical_topic_language", "canonical_topic_match_method", "canonical_topic_evidence", "canonical_topic_evidence_url"):
                item.pop(field, None)
        all_items.append(item)
    return all_items


def _assign_source_rank_percentiles(all_items: list[dict]) -> None:
    """Assign a within-market, within-source rank percentile to each signal."""
    # A percentile is only meaningful inside the same market and source. It is
    # deliberately not a cross-platform/global popularity score.
    source_groups = {}
    for index, item in enumerate(all_items):
        source_identity = _source_identity(item)
        # Unattributed rows cannot share a meaningful source-local rank cohort.
        key = (item.get("region"), source_identity or ("unattributed", index))
        source_groups.setdefault(key, []).append(item)
    for group in source_groups.values():
        ranked = sorted(
            group,
            key=lambda item: (
                int(
                    item.get("source_rank")
                    if item.get("source_rank") is not None
                    else item.get("rank_no")
                    if item.get("rank_no") is not None
                    else 10**9
                ),
                str(item.get("topic") or "").casefold(),
            ),
        )
        denominator = len(ranked) - 1
        # Equal provider ranks are tied observations, not distinct positions.
        # Assign the average occupied position so alphabetical tie-breaking
        # cannot manufacture different percentiles for equally ranked topics.
        position = 0
        while position < len(ranked):
            rank_value = ranked[position].get("source_rank")
            if rank_value is None:
                rank_value = ranked[position].get("rank_no")
            rank = int(rank_value if rank_value is not None else 10**9)
            end = position + 1
            while end < len(ranked):
                next_rank = int(ranked[end].get("source_rank") or ranked[end].get("rank_no") or 10**9)
                if next_rank != rank:
                    break
                end += 1
            average_position = (position + end - 1) / 2
            percentile = round((1 - average_position / denominator) * 100, 1) if denominator > 0 else None
            for item in ranked[position:end]:
                item["source_rank_percentile"] = percentile
                item["rank_scope"] = "same_region_and_source"
            position = end


def read_region_shared_trends(
    client,
    region: str,
    limit: int = 10,
    period_type: str = "daily",
) -> list[dict]:
    """Return one market's own signal inventory for the selected-market panel.

    The global dashboard response keeps the top 100 signals across every market,
    which leaves a busy market with only one or two visible rows. Selecting a
    market reads that market's own signals directly (same source-local ranking and
    de-duplication as ``read_shared_trends``) so the panel can show its real Top
    10 instead of the global slice.
    """
    normalized_region = str(region or "").strip().upper()
    if not normalized_region or period_type not in ("daily", "weekly"):
        return []
    safe_limit = max(1, min(100, int(limit)))
    rows, _ = _select_with_identity_fallback(
        client, "public_trend_signals", {
            "select": _SIGNAL_SELECT_COLUMNS,
            "period_type": f"eq.{period_type}",
            "region": f"eq.{normalized_region}",
            "order": "rank_no.asc,created_at.desc",
            "limit": str(max(safe_limit * 4, 40)),
        },
        _LEGACY_SIGNAL_SELECT_COLUMNS,
    )
    items = [
        item for item in _dedupe_shared_signal_rows(rows)
        if item.get("region") == normalized_region
    ]
    _assign_source_rank_percentiles(items)
    for item in items:
        item.update(classify_revenue_topic(item.get("topic")))
    # Same creator-first slot allocation as the global slice: plain news is
    # capped and Shorts/SNS rows are reserved so a selected market's Top 10 is
    # not filled by rank-1 Google Trends/News headlines.
    return select_intelligence_rows(items, safe_limit)


def read_shared_trends(client, limit: int = 30, period_type: str = "daily", *,
                       keyword: str = "", regions=None, sources=None, categories=None,
                       opportunity_only: bool = False, freshness: str = "", min_views=None) -> dict:
    """Return source-local ranks, measured history and honest per-market aggregates.

    Optional keyword search and multi-select filters (regions/sources/categories,
    opportunity, freshness, min_views) narrow the returned ``items`` only; the
    market/source aggregates still describe the whole collected snapshot so the
    map and coverage figures do not silently change while searching.
    """
    if period_type not in ("daily", "weekly"):
        raise ValueError("period_type must be daily or weekly")
    # 2027-01-02 audit: the weekly pass stored a 1:1 copy of the same live feeds
    # (1,081 of 1,105 weekly rows had the identical daily row: same region, source
    # and title), so the duplicate weekly storage was removed.  The weekly view
    # now reads the current daily snapshot instead of a second copy of it.
    stored_period = "daily" if period_type == "weekly" else period_type
    safe_limit = max(1, min(100, int(limit)))
    keyword = normalize_search_keyword(keyword)
    region_filter = normalize_multi_values(regions, uppercase=True)
    source_filter = normalize_multi_values(sources)
    category_filter = normalize_multi_values(categories)
    freshness_key = str(freshness or "").strip().lower()
    if freshness_key not in _FRESHNESS_HOURS:
        freshness_key = ""
    try:
        min_views_value = None if min_views in (None, "", False) else int(min_views)
    except (TypeError, ValueError):
        min_views_value = None
    if min_views_value is not None and min_views_value <= 0:
        min_views_value = None
    filters_active = bool(
        keyword or region_filter or source_filter or category_filter
        or opportunity_only or freshness_key or min_views_value is not None
    )
    signal_select = _SIGNAL_SELECT_COLUMNS
    rows, signal_identity_available = _select_with_identity_fallback(
        client, "public_trend_signals", {
            "select": signal_select,
            "period_type": f"eq.{stored_period}",
            "order": "rank_no.asc,created_at.desc",
            # Rank-1 rows of every market/source fill a 100-row slice on their own;
            # read deep enough (PostgREST caps at 1000) that YouTube most-popular
            # rows at rank 5..18 of the collected markets are part of the candidate
            # set for the video minimum share below.
            "limit": str(max(1, min(1000, safe_limit * 20))),
        },
        _LEGACY_SIGNAL_SELECT_COLUMNS,
    )
    all_items = _dedupe_shared_signal_rows(rows)
    # Keyword search reads the whole period from PostgREST instead of only the
    # first page, so a low-ranked match (a returned meme, a small source) is
    # still found.  Without a keyword the existing candidate set is unchanged.
    if keyword:
        candidates = _read_keyword_signal_items(client, stored_period, keyword, signal_select)
    else:
        candidates = all_items
    if filters_active:
        for candidate in candidates:
            candidate.update(classify_revenue_topic(candidate.get("topic")))
        candidates = [
            candidate for candidate in candidates
            if signal_matches_filters(
                candidate, keyword=keyword, regions=region_filter, sources=source_filter,
                categories=category_filter, opportunity_only=opportunity_only,
                freshness=freshness_key, min_views=min_views_value,
            )
        ]

    scans = client.select("public_trend_scans", {
        "select": "status,completed_at,item_count,successful_sources,failed_sources,source_summary,updated_at",
        "period_type": f"eq.{stored_period}",
        "order": "updated_at.desc",
        "limit": "1",
    }) or []
    scan = next((row for row in scans if isinstance(row, dict)), {
        "status": "not_scanned", "completed_at": None, "item_count": 0,
        "successful_sources": 0, "failed_sources": 0, "source_summary": {}, "updated_at": None,
    })
    _assign_source_rank_percentiles(all_items)

    source_summary = scan.get("source_summary") if isinstance(scan.get("source_summary"), dict) else {}
    current_scan_at = _parse_timestamp(scan.get("completed_at"))
    # History is independent of the current ranking inventory. A successful
    # scan may legitimately return zero current signals while prior observations
    # remain useful for timelines and must not disappear from the dashboard.
    try:
        observation_select = (
            "observation_id,region,topic,source_name,source_score,source_score_label,source_rank,observed_at,timestamp_basis,source_url,"
            + _COLLECTION_COLUMNS + "," + _IDENTITY_COLUMNS
        )
        observation_params = {
            "select": observation_select,
            "period_type": f"eq.{stored_period}",
            "order": "observed_at.desc,observation_id.asc",
        }
        try:
            observations = _select_bounded_pages(
                client, "public_trend_signal_observations", observation_params,
                max_rows=5000, page_size=1000,
            )
            observation_identity_available = True
        except SupabaseRestError as exc:
            # Retry only when PostgREST explicitly reports a missing optional
            # identity/timestamp-basis column. Other 400s remain visible.
            if not _is_missing_identity_column_error(exc):
                raise
            legacy_params = dict(observation_params)
            legacy_params["select"] = ",".join(
                column for column in observation_select.split(",")
                if not column.startswith("canonical_topic_") and column != "timestamp_basis"
                and column not in _COLLECTION_COLUMN_NAMES
            )
            observations = _select_bounded_pages(
                client, "public_trend_signal_observations", legacy_params,
                max_rows=5000, page_size=1000,
            )
            observation_identity_available = False
        observations = observations or []
        observation_store_available = True
    except Exception as exc:
        # Keep the dashboard readable during a staged rollout where the
        # history migration has not yet reached the hosted database.
        if getattr(exc, "status_code", None) != 404:
            raise
        observations = []
        observation_store_available = False
        observation_identity_available = False

    # Aggregate only persisted observations into a real cross-market time series.
    # This is an observation-volume series, not a synthetic popularity score.
    timeseries_buckets = {}
    for observation in observations:
        stamp = _parse_timestamp(observation.get("observed_at"))
        region = str(observation.get("region") or "").strip().upper()
        topic = " ".join(str(observation.get("topic") or "").casefold().split())
        source_identity = _source_identity(observation)
        # The country-market time series must not count GLOBAL, UN, or
        # unrecognized provider scopes as countries. Those scopes may remain
        # in source inventory, but they cannot inflate map replay or market counts.
        if not stamp or region not in REGIONS or not topic:
            continue
        day = stamp.date().isoformat()
        bucket = timeseries_buckets.setdefault((day, region), {
            "date": day, "region": region, "observation_count": 0,
            "topics": set(), "sources": set(), "timestamp_bases": set(),
        })
        bucket["observation_count"] += 1
        bucket["topics"].add(topic)
        bucket["timestamp_bases"].add(_observation_timestamp_basis(observation))
        if source_identity:
            bucket["sources"].add(source_identity)
    market_timeseries = []
    for (day, region), bucket in sorted(timeseries_buckets.items()):
        current_date = datetime.fromisoformat(day).date()
        previous_day = (current_date - timedelta(days=1)).isoformat()
        previous_bucket = timeseries_buckets.get((previous_day, region))
        current_basis = next(iter(bucket["timestamp_bases"])) if len(bucket["timestamp_bases"]) == 1 else None
        previous_basis = (
            next(iter(previous_bucket["timestamp_bases"]))
            if previous_bucket and len(previous_bucket["timestamp_bases"]) == 1 else None
        )
        current_count = bucket["observation_count"]
        previous_count = None
        comparison_status = "no_adjacent_day_baseline"
        if current_basis is None:
            comparison_status = "mixed_or_missing_timestamp_basis"
        elif previous_bucket:
            if previous_basis is None or previous_basis != current_basis:
                comparison_status = "incomparable_timestamp_basis"
            else:
                previous_count = previous_bucket["observation_count"]
                comparison_status = "comparable_adjacent_day"
        # Counts from different clocks must never be presented as a day-over-day
        # change. Keep raw daily volume, but compare only matching single bases.
        day_over_day_change_pct = (
            round((current_count - previous_count) / previous_count * 100, 1)
            if previous_count is not None and previous_count > 0 else None
        )
        market_timeseries.append({
            "date": day, "region": region,
            "observation_count": current_count,
            "unique_topic_count": len(bucket["topics"]),
            "source_count": len(bucket["sources"]),
            "observations_per_day": current_count,
            "timestamp_basis": current_basis or "mixed_or_missing_timestamp_basis",
            "previous_day_observation_count": previous_count,
            "day_over_day_change_pct": day_over_day_change_pct,
            "comparison_status": comparison_status,
        })
    global_timeseries_buckets = {}
    for point in market_timeseries:
        bucket = global_timeseries_buckets.setdefault(point["date"], {
            "date": point["date"], "observation_count": 0,
            "regions": set(), "sources": set(),
        })
        bucket["observation_count"] += point["observation_count"]
        bucket["regions"].add(point["region"])
        # Reuse the per-market/day source set built in the single observation pass.
        # This avoids rescanning every observation for every market/day bucket.
        market_bucket = timeseries_buckets[(point["date"], point["region"])]
        bucket["sources"].update(market_bucket["sources"])
    global_timeseries = [
        {
            "date": bucket["date"], "observation_count": bucket["observation_count"],
            "market_count": len(bucket["regions"]), "source_count": len(bucket["sources"]),
        }
        for _, bucket in sorted(global_timeseries_buckets.items())
    ]

    def history_key(item):
        region = str(item.get("region") or "").upper()
        topic = " ".join(str(item.get("topic") or "").casefold().split())
        article_url = normalize_source_url(item.get("source_url"))
        source_identity = _source_identity(item)
        if not region or not topic or not (article_url or source_identity):
            # Without an article URL or attributable source there is no safe
            # way to associate an observation with a current signal.
            return None
        identity = ("url", article_url) if article_url else ("source", source_identity)
        return region, topic, identity

    history_by_key = {}
    for observation in observations:
        # Prefer the normalized article URL so provider display-name changes
        # do not break continuity. Without a URL, fall back to source identity.
        key = history_key(observation)
        if key is None:
            continue
        stamp = _parse_timestamp(observation.get("observed_at"))
        if not stamp or (current_scan_at and stamp > current_scan_at):
            continue
        history_by_key.setdefault(key, []).append((stamp, observation))

    def earliest_observation_for_item(item):
        matches = history_by_key.get(history_key(item), []) if history_key(item) else []
        return min(matches, key=lambda pair: pair[0])[1] if matches else None

    def latest_observation_for_item(item):
        matches = history_by_key.get(history_key(item), []) if history_key(item) else []
        return max(matches, key=lambda pair: pair[0])[1] if matches else None

    # Index legacy display-name -> market membership once. Re-scanning every
    # trend row for every item made freshness attribution quadratic at the
    # bounded 5,000-row scan size.
    source_name_regions = {}
    for candidate in all_items:
        candidate_name = str(candidate.get("source_name") or "").strip()
        candidate_region = str(candidate.get("region") or "").strip().upper()
        if candidate_name and candidate_region:
            source_name_regions.setdefault(candidate_name, set()).add(candidate_region)

    for item in all_items:
        source_name = str(item.get("source_name") or "").strip()
        item_region = str(item.get("region") or "").strip().upper()
        source_status = source_summary.get(source_name, {}) if source_name else {}
        # A provider display name is not a globally unique identity. Require
        # the scan record to name this exact market before assigning freshness;
        # otherwise a same-named feed from another market could mark this item
        # fresh (or stale) incorrectly.
        summary_region = (
            str(source_status.get("region") or "").strip().upper()
            if isinstance(source_status, dict) else ""
        )
        same_name_regions = source_name_regions.get(source_name, set())
        unambiguous_legacy_name = not summary_region and same_name_regions == {item_region}
        if (
            not isinstance(source_status, dict)
            or not source_status.get("status")
            or (summary_region != item_region and not unambiguous_legacy_name)
        ):
            source_status = {}
        if not source_status:
            item_url = normalize_source_url(item.get("source_url"))
            # URL-only feed records still have a verifiable scan identity,
            # but only when both the normalized URL and market match exactly.
            source_status = next((
                details for details in source_summary.values()
                if isinstance(details, dict)
                and item_region
                and str(details.get("region") or "").strip().upper() == item_region
                and item_url
                and normalize_source_url(details.get("source_url")) == item_url
                and details.get("status")
            ), {})
        status = source_status.get("status") if isinstance(source_status, dict) else None
        item["source_status"] = status or "unknown"
        # A row the provider/store already flagged stale must never be reported as
        # fresh, even when the current scan reports its source as successful.
        item["stale"] = bool(item.get("stale")) or status != "success"
        # Reuse the same URL-first, source-fallback key used for indexing.
        key = history_key(item)
        all_history = history_by_key.get(key, []) if key else []
        history = sorted(all_history, key=lambda pair: pair[0])[-7:]
        item["history"] = [{
            "observed_at": observation.get("observed_at"),
            "timestamp_basis": _observation_timestamp_basis(observation),
            "source_score": observation.get("source_score"),
            "source_score_label": observation.get("source_score_label"),
            "source_rank": observation.get("source_rank"),
        } for _, observation in history]
        # Current hosted scan values are timestamped at NEXUS record time.
        # A provider-observed timestamp cannot be ordered against that clock
        # to select a previous score, even when the metric label matches.
        record_time_history = sorted(
            (
                pair for pair in all_history
                if _observation_timestamp_basis(pair[1]) == "signal_record_created_at"
            ),
            key=lambda pair: pair[0],
        )
        item["growth_pct"] = None
        if not item["stale"] and current_scan_at and record_time_history:
            previous = next((obs for stamp, obs in reversed(record_time_history) if stamp < current_scan_at), None)
            current_score = item.get("source_score")
            previous_score = previous.get("source_score") if previous else None
            current_label = item.get("source_score_label")
            previous_label = previous.get("source_score_label") if previous else None
            if (isinstance(current_score, (int, float)) and not isinstance(current_score, bool)
                    and math.isfinite(current_score)
                    and isinstance(previous_score, (int, float)) and not isinstance(previous_score, bool)
                    and math.isfinite(previous_score)
                    and previous_score > 0 and current_label and current_label == previous_label):
                item["growth_pct"] = round(((current_score - previous_score) / previous_score) * 100, 1)

    observation_market_summary = {}
    for observation in observations:
        region = str(observation.get("region") or "").strip().upper()
        if region not in REGIONS:
            continue
        topic = " ".join(str(observation.get("topic") or "").casefold().split())
        source = str(observation.get("source_name") or "").strip()
        source_identity = _source_identity(observation)
        bucket = observation_market_summary.setdefault(region, {
            "observation_count": 0, "topics": set(), "sources": set(),
            "latest_observed_at": None, "latest_recorded_at": None,
            "latest_timestamp_basis": None,
        })
        bucket["observation_count"] += 1
        if topic:
            bucket["topics"].add(topic)
        if source_identity:
            bucket["sources"].add(source_identity)
        stamp = _parse_timestamp(observation.get("observed_at"))
        basis = _observation_timestamp_basis(observation)
        latest_recorded = _parse_timestamp(bucket["latest_recorded_at"])
        if stamp and (latest_recorded is None or stamp > latest_recorded):
            bucket["latest_recorded_at"] = stamp.isoformat()
            bucket["latest_timestamp_basis"] = basis
        if basis == "source_observed_at":
            latest_observed = _parse_timestamp(bucket["latest_observed_at"])
            if stamp and (latest_observed is None or stamp > latest_observed):
                bucket["latest_observed_at"] = stamp.isoformat()

    market_summary = {}
    for region in REGIONS:
        market_items = [item for item in all_items if item["region"] == region]
        sources = sorted({str(item.get("source_name")) for item in market_items if item.get("source_name")})
        source_identities = {identity for item in market_items if (identity := _source_identity(item))}
        region_health = [
            details for details in source_summary.values()
            if isinstance(details, dict)
            and str(details.get("region") or "").strip().upper() == region
        ]
        normalized_source_statuses = [
            str(details.get("status") or "").strip().lower()
            for details in region_health
        ]
        successful_source_count = normalized_source_statuses.count("success")
        failed_source_count = normalized_source_statuses.count("failed")
        unknown_source_count = len(region_health) - successful_source_count - failed_source_count
        source_health_status = (
            "unknown" if not region_health else
            "degraded" if successful_source_count and failed_source_count else
            "unavailable" if failed_source_count and not successful_source_count and not unknown_source_count else
            "incomplete" if unknown_source_count else
            "healthy"
        )
        fresh_signal_count = sum(
            item.get("source_status") == "success" and not bool(item.get("stale"))
            for item in market_items
        )
        stale_signal_count = sum(bool(item.get("stale")) for item in market_items)
        coverage_status = (
            "observed" if fresh_signal_count else
            "stale_only" if market_items else
            "scanned_no_signals" if successful_source_count else
            "source_failed" if failed_source_count and not unknown_source_count else
            "not_observed"
        )
        market_summary[region] = {
            "signal_count": len(market_items),
            "fresh_signal_count": fresh_signal_count,
            "source_count": len(source_identities),
            "configured_source_count": len(region_health),
            "successful_source_count": successful_source_count,
            "failed_source_count": failed_source_count,
            "unknown_source_count": unknown_source_count,
            "source_health_status": source_health_status,
            "coverage_status": coverage_status,
            "sources": sources,
            "growth_signal_count": sum(item.get("growth_pct") is not None for item in market_items),
            "stale_signal_count": stale_signal_count,
            "top_signal": market_items[0]["topic"] if market_items else None,
            "best_source_rank": min((int(item.get("rank_no") or 0) for item in market_items if item.get("rank_no") is not None), default=None),
        }
    for region, history in observation_market_summary.items():
        market = market_summary[region]
        market["observation_count"] = history["observation_count"]
        market["observation_topic_count"] = len(history["topics"])
        market["observation_source_count"] = len(history["sources"])
        market["latest_observed_at"] = history["latest_observed_at"]
        market["latest_recorded_at"] = history["latest_recorded_at"]
        market["latest_timestamp_basis"] = history["latest_timestamp_basis"]
    growth_available = any(item.get("growth_pct") is not None for item in all_items)
    # Cross-market overlap is an observed co-occurrence count, not a synthetic
    # global popularity score. Only topics present in >=2 distinct markets qualify.
    topic_markets = {}
    for item in all_items:
        # GLOBAL, UN, and unrecognized source scopes are not country markets.
        # They must not manufacture cross-market spread or propagation evidence.
        if item.get("region") not in REGIONS:
            continue
        normalized = " ".join(str(item.get("topic") or "").casefold().split())
        if not normalized:
            continue
        bucket = topic_markets.setdefault(normalized, {
            "topic": str(item.get("topic") or "").strip(),
            "regions": set(),
            "sources": set(),
            "evidence": [],
        })
        bucket["regions"].add(item["region"])
        first_observation = earliest_observation_for_item(item)
        bucket["evidence"].append({
            "region": item["region"],
            "source_name": str(item.get("source_name") or "").strip() or None,
            "source_url": item.get("source_url"),
            "evidence_id": str((first_observation or {}).get("observation_id") or "").strip() or None,
            "recorded_at": (first_observation or {}).get("observed_at") or item.get("created_at"),
            "timestamp_basis": _observation_timestamp_basis(first_observation),
        })
        source_identity = _source_identity(item)
        if source_identity:
            bucket["sources"].add(source_identity)
    cross_market_topics = []
    for normalized, bucket in topic_markets.items():
        if len(bucket["regions"]) < 2:
            continue
        market_evidence = bucket["evidence"]
        # Order by actual recorded timestamp for a chronological evidence rail.
        # Missing or malformed timestamps remain last; this is observation order,
        # not proof that one market caused another market's signal.
        market_evidence.sort(key=lambda evidence: (
            _parse_timestamp(evidence["recorded_at"]) is None,
            _parse_timestamp(evidence["recorded_at"]) or datetime.max.replace(tzinfo=timezone.utc),
            evidence["region"],
            evidence["source_name"] or "",
        ))
        cross_market_topics.append({
            "topic": bucket["topic"],
            "match_method": "normalized_exact_title",
            "regions": sorted(bucket["regions"]),
            "market_count": len(bucket["regions"]),
            "source_count": len(bucket["sources"]),
            "market_evidence": market_evidence,
            "market_metrics": _cross_market_observation_metrics(market_evidence),
        })
    cross_market_topics.sort(key=lambda entry: (-entry["market_count"], -entry["source_count"], entry["topic"].casefold()))
    # Cross-language groups require explicit canonical IDs and provenance.
    # Similar-looking strings, translations, and coincident activity are never enough.
    canonical_buckets = {}
    for item in all_items:
        # GLOBAL/UN are source scopes or unknown regions, not country markets.
        if item.get("region") not in REGIONS:
            continue
        identity = normalize_topic_identity(item)
        if not identity:
            continue
        bucket = canonical_buckets.setdefault(identity["canonical_topic_id"], {
            "labels": {}, "methods": set(), "languages": set(), "regions": set(),
            "sources": set(), "evidence": [],
        })
        bucket["labels"].setdefault(identity["canonical_topic_label"].casefold(), identity["canonical_topic_label"])
        bucket["methods"].add(identity["canonical_topic_match_method"])
        bucket["languages"].add(identity["canonical_topic_language"])
        bucket["regions"].add(item["region"])
        source_identity = _source_identity(item)
        if source_identity:
            bucket["sources"].add(source_identity)
        latest_observation = latest_observation_for_item(item)
        bucket["evidence"].append({
            "region": item["region"],
            "topic": str(item.get("topic") or ""),
            "language": identity["canonical_topic_language"],
            "source_name": str(item.get("source_name") or "").strip() or None,
            "source_url": item.get("source_url"),
            "evidence_id": str((latest_observation or {}).get("observation_id") or "").strip() or None,
            "recorded_at": (latest_observation or {}).get("observed_at") or item.get("created_at"),
            "timestamp_basis": _observation_timestamp_basis(latest_observation),
            "match_method": identity["canonical_topic_match_method"],
            "match_evidence": identity["canonical_topic_evidence"] or None,
            "match_evidence_url": identity["canonical_topic_evidence_url"] or None,
        })
    cross_language_topics = []
    for canonical_id, bucket in canonical_buckets.items():
        # Conflicting labels/methods are withheld rather than silently merged.
        if len(bucket["labels"]) != 1 or len(bucket["methods"]) != 1:
            continue
        if len(bucket["languages"]) < 2 or len(bucket["regions"]) < 2:
            continue
        evidence = sorted(bucket["evidence"], key=lambda entry: (
            _parse_timestamp(entry["recorded_at"]) is None,
            _parse_timestamp(entry["recorded_at"]) or datetime.max.replace(tzinfo=timezone.utc),
            entry["region"], entry["source_name"] or "",
        ))
        cross_language_topics.append({
            "canonical_topic_id": canonical_id,
            "canonical_topic_label": next(iter(bucket["labels"].values())),
            "match_method": next(iter(bucket["methods"])),
            "languages": sorted(bucket["languages"]),
            "regions": sorted(bucket["regions"]),
            "market_count": len(bucket["regions"]),
            "source_count": len(bucket["sources"]),
            "market_evidence": evidence,
            "relationship_claim": "verified_entity_identity_only",
        })
    cross_language_topics.sort(key=lambda entry: (
        -entry["market_count"], -len(entry["languages"]), -entry["source_count"],
        entry["canonical_topic_label"],
    ))
    category_buckets = {}
    for item in all_items:
        category = str(item.get("matched_channel") or "Unclassified")
        bucket = category_buckets.setdefault(category, {"regions": set(), "sources": set(), "signal_count": 0})
        bucket["signal_count"] += 1
        bucket["regions"].add(item["region"])
        source_identity = _source_identity(item)
        if source_identity:
            bucket["sources"].add(source_identity)
    category_summary = [
        {"category": category, "signal_count": bucket["signal_count"],
         "market_count": len(bucket["regions"]), "source_count": len(bucket["sources"]),
         "regions": sorted(bucket["regions"])}
        for category, bucket in category_buckets.items()
    ]
    category_summary.sort(key=lambda row: (-row["signal_count"], -row["market_count"], row["category"].casefold()))
    observed_regions = sorted({region for region, market in market_summary.items() if market.get("signal_count", 0) > 0} | {item["region"] for item in all_items})
    observed_signal_count = len(all_items)
    observed_source_count = len({identity for item in all_items if (identity := _source_identity(item))})
    observed_market_count = sum(1 for region in REGIONS if market_summary.get(region, {}).get("signal_count", 0) > 0)
    coverage_pct = round(observed_market_count / len(REGIONS) * 100, 1) if REGIONS else 0.0
    source_health_market_counts = {
        status: sum(
            market_summary.get(region, {}).get("source_health_status") == status
            for region in REGIONS
        )
        for status in ("healthy", "degraded", "unavailable", "incomplete", "unknown")
    }
    global_summary = {
        "configured_market_count": len(REGIONS),
        "configured_region_codes": list(REGIONS),
        "observed_market_count": observed_market_count,
        "fresh_observed_market_count": sum(1 for region in REGIONS if market_summary.get(region, {}).get("fresh_signal_count", 0) > 0),
        "stale_only_market_count": sum(1 for region in REGIONS if market_summary.get(region, {}).get("coverage_status") == "stale_only"),
        "source_health_market_counts": source_health_market_counts,
        "source_health_observed_market_count": len(REGIONS) - source_health_market_counts["unknown"],
        "observed_region_codes": observed_regions,
        "coverage_pct": coverage_pct,
        "observed_signal_count": observed_signal_count,
        "observed_source_count": observed_source_count,
        "history_observation_count": sum(item["observation_count"] for item in observation_market_summary.values()),
        "history_market_count": len(observation_market_summary),
        "cross_market_topic_count": len(cross_market_topics),
        "cross_language_topic_count": len(cross_language_topics),
        "coverage_status": "partial" if observed_market_count < len(REGIONS) else "configured_markets_observed",
        "coverage_note": f"설정된 {len(REGIONS)}개 시장 중 실제 데이터가 관측된 {observed_market_count}개 시장만 집계합니다. 미관측 시장은 트렌드가 없다는 뜻이 아니며, 전 세계 모든 국가의 완전한 커버리지나 국가 간 통합 인기 순위를 의미하지 않습니다.",
    }
    # Six revenue-vertical labels + non-revenue news flag for every returned
    # signal, so both /trends and /intelligence consumers can filter without
    # re-classifying.  Classification is deterministic and adds no new claims.
    for item in all_items:
        item.update(classify_revenue_topic(item.get("topic")))
    return {
        # Keep the response budget but reserve the configured minimum share for
        # collected video rows (YouTube most-popular etc.) exactly as
        # build_intelligence_snapshot does; otherwise rank-1 search/news rows of
        # 46 markets take every seat and the video channel tab stays at 0.
        "items": select_intelligence_rows(candidates if filters_active else all_items, safe_limit),
        "filters": {
            "q": keyword or None,
            "regions": region_filter or None,
            "sources": source_filter or None,
            "categories": category_filter or None,
            "opportunity_only": bool(opportunity_only),
            "freshness": freshness_key or None,
            "min_views": min_views_value,
            "active": filters_active,
        },
        "filtered": filters_active,
        "matched_count": len(candidates) if filters_active else len(all_items),
        "unfiltered_count": len(all_items),
        "scan": scan,
        "market_summary": market_summary,
        "global_summary": global_summary,
        "cross_market_topics": cross_market_topics[:20],
        "cross_language_topics": cross_language_topics[:20],
        "canonical_identity_metadata_available": bool(signal_identity_available and observation_identity_available),
        "category_summary": category_summary,
        "market_timeseries": market_timeseries,
        "global_timeseries": global_timeseries,
        "market_comparison": [
            {"region": region, "name": REGION_NAMES.get(region, region), **market}
            for region, market in sorted(
                market_summary.items(),
                key=lambda pair: (-int(pair[1].get("signal_count") or 0), pair[0]),
            )
        ],
        "country_coverage": [
            {
                "region": region,
                "name": REGION_NAMES.get(region, region),
                "coverage_status": market_summary.get(region, {}).get("coverage_status", "not_observed"),
                **market_summary.get(region, {}),
            }
            for region in REGIONS
        ],
        "scope": "shared_public_signals",
        "period_type": period_type,
        "available": bool(scans or all_items),
        "observations_available": bool(observations),
        "observation_store_available": observation_store_available,
        "global_ranking_available": False,
        "growth_series_available": growth_available,
        "ranking_basis": "source_local_rank",
    }
