import os
import re
import json
import sqlite3
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor

from audit_log import _redact_string_value
from hosted_intelligence import normalize_source_url
from shorts_trend_taxonomy import classify_shorts_topic
from revenue_taxonomy import annotate_trend_item as _annotate_revenue_item, classify_revenue_topic
import kr_search_shopping as _kr_search_shopping
import social_viral_sources as _social_viral
import youtube_category_discovery
from youtube_shorts_discovery import (
    DEFAULT_VIRAL_SEARCH_MARKETS,
    KR_CHART_CATEGORIES,
    fetch_market_category_chart,
    fetch_market_shorts,
    fetch_market_viral_search,
    youtube_shorts_discovery_enabled,
    youtube_viral_search_enabled,
)
from trend_identity_candidates import (
    build_cross_language_candidates, list_identity_candidates,
    persist_identity_candidates, review_identity_candidate as _review_identity_candidate,
)

DB_PATH = "data/studio_data.db"
HTTP_HEADERS = {"User-Agent": "NEXUS-STUDIO-PRO/1.0 (trend research)"}
REQUEST_TIMEOUT = 8
# 2026-12-19 collector upgrade: keep YouTube present in every major market and
# cap plain Google News items per feed so general news stops dominating.
DEFAULT_YOUTUBE_DISCOVERY_MARKETS = "KR,US,JP,GB,CA,AU,DE,FR,ES,IT,BR,MX,IN,ID,SG,MY,TH,PH,VN,TW,HK"
DEFAULT_YOUTUBE_DISCOVERY_LIMIT = 14
GOOGLE_NEWS_ITEMS_PER_FEED = 4
YOUTUBE_SEARCH_MARKETS_PER_SCAN = 4
# search.list costs 100 quota units a call and five calls a run found 68 videos, while one
# category chart costs 1 unit. Since 2027-01-01 the search budget is two calls (KR pinned, one
# other market in turn) and the rest pays for youtube_category_discovery.
KR_SEARCH_QUERIES_PER_RUN = 1
GLOBAL_SEARCH_MARKETS_PER_RUN = 1
YOUTUBE_KR_CHART_SOURCE_PREFIX = "YouTube KR차트"
HN_API_BASE = "https://hacker-news.firebaseio.com/v0"
HN_TOP_STORIES_URL = f"{HN_API_BASE}/topstories.json"
MARKET_REGIONS = (
    ("KR", "대한민국", "ko-KR", "KR", "ko"),
    ("US", "미국", "en-US", "US", "en"),
    ("JP", "일본", "ja", "JP", "ja"),
    ("GB", "영국", "en-GB", "GB", "en"),
    ("CA", "캐나다", "en-CA", "CA", "en"),
    ("AU", "호주", "en-AU", "AU", "en"),
    ("DE", "독일", "de-DE", "DE", "de"),
    ("FR", "프랑스", "fr-FR", "FR", "fr"),
    ("ES", "스페인", "es-ES", "ES", "es"),
    ("IT", "이탈리아", "it-IT", "IT", "it"),
    ("BR", "브라질", "pt-BR", "BR", "pt"),
    ("MX", "멕시코", "es-MX", "MX", "es-419"),
    ("IN", "인도", "en-IN", "IN", "en"),
    ("ID", "인도네시아", "id-ID", "ID", "id"),
    ("SG", "싱가포르", "en-SG", "SG", "en"),
    ("MY", "말레이시아", "ms-MY", "MY", "ms"),
    ("TH", "태국", "th-TH", "TH", "th"),
    ("PH", "필리핀", "en-PH", "PH", "en"),
    ("VN", "베트남", "vi-VN", "VN", "vi"),
    ("TR", "튀르키예", "tr-TR", "TR", "tr"),
    ("NL", "네덜란드", "nl-NL", "NL", "nl"),
    ("SE", "스웨덴", "sv-SE", "SE", "sv"),
    ("NO", "노르웨이", "nb-NO", "NO", "no"),
    ("DK", "덴마크", "da-DK", "DK", "da"),
    ("FI", "핀란드", "fi-FI", "FI", "fi"),
    ("PL", "폴란드", "pl-PL", "PL", "pl"),
    ("CH", "스위스", "de-CH", "CH", "de"),
    ("AT", "오스트리아", "de-AT", "AT", "de"),
    ("BE", "벨기에", "nl-BE", "BE", "nl"),
    ("AR", "아르헨티나", "es-AR", "AR", "es-419"),
    ("CL", "칠레", "es-CL", "CL", "es-419"),
    ("CO", "콜롬비아", "es-CO", "CO", "es-419"),
    ("ZA", "남아프리카공화국", "en-ZA", "ZA", "en"),
    ("NG", "나이지리아", "en-NG", "NG", "en"),
    ("EG", "이집트", "ar", "EG", "ar"),
    ("AE", "아랍에미리트", "ar-AE", "AE", "ar"),
    ("SA", "사우디아라비아", "ar-SA", "SA", "ar"),
    ("NZ", "뉴질랜드", "en-NZ", "NZ", "en"),
    ("IE", "아일랜드", "en-IE", "IE", "en"),
    ("PT", "포르투갈", "pt-PT", "PT", "pt"),
    ("IL", "이스라엘", "he", "IL", "iw"),
    ("HK", "홍콩", "zh-HK", "HK", "zh-HK"),
    ("TW", "대만", "zh-TW", "TW", "zh-TW"),
    ("PK", "파키스탄", "en-PK", "PK", "en"),
    ("BD", "방글라데시", "bn", "BD", "bn"),
    ("KE", "케냐", "en-KE", "KE", "en"),
)

# Independent Google News and Google Trends feeds per configured market.
RSS_FEEDS = tuple(
    feed
    for code, name, language, geo, trends_language in MARKET_REGIONS
    for feed in (
        (code, f"Google News {code}", f"https://news.google.com/rss?hl={language}&gl={geo}&ceid={geo}:{trends_language}"),
        (code, f"Google Trends {code}", f"https://trends.google.com/trending/rss?geo={geo}"),
    )
) + (("GB", "BBC News", "https://feeds.bbci.co.uk/news/rss.xml"),)


COLLECTION_FIELD_COLUMNS = (
    "velocity_score", "search_track", "track", "format",
    "duration_seconds", "published_at", "views",
    "subscriber_count", "outlier_ratio", "is_auto_music_topic", "outlier_eligible", "category_id",
)


def collection_field_values(item):
    """Sanitized (velocity, track, format, ...) values for one collected row.

    Collectors may omit the fields (news/RSS) or carry malformed values;
    anything unusable becomes None instead of rejecting the whole scan.
    ``track`` falls back to ``search_track`` and ``format`` to
    ``video_format`` so both collector spellings survive storage.
    """
    if not isinstance(item, dict):
        item = {}

    def _number(value):
        if isinstance(value, bool) or value is None:
            return None
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        return number if number >= 0 and number == number and number != float("inf") else None

    def _integer(value):
        number = _number(value)
        return int(number) if number is not None else None

    def _label(*values):
        for value in values:
            if isinstance(value, str) and value.strip():
                return value.strip()[:64]
        return None

    published_at = item.get("published_at")
    if isinstance(published_at, str) and published_at.strip():
        published_at = published_at.strip()[:40]
        try:
            parsed = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
        except ValueError:
            parsed = None
        # A naive/malformed timestamp cannot be ordered or stored in the
        # timestamptz column downstream; drop it rather than the row.
        if parsed is None or parsed.tzinfo is None or parsed.utcoffset() is None:
            published_at = None
    else:
        published_at = None
    outlier_ratio = _number(item.get("outlier_ratio"))
    is_auto_music_topic = item.get("is_auto_music_topic")
    is_auto_music_topic = is_auto_music_topic if isinstance(is_auto_music_topic, bool) else None
    outlier_eligible = item.get("outlier_eligible")
    if not isinstance(outlier_eligible, bool):
        # Outlier ranking gate: only an honest views/subscribers ratio from a
        # non-noise channel may be ranked (auto music Topic rows are excluded).
        outlier_eligible = (
            outlier_ratio is not None and not bool(is_auto_music_topic)
            if outlier_ratio is not None or is_auto_music_topic is not None
            else None
        )
    # YouTube snippet.categoryId (digits only); other sources have none.
    category_id = str(item.get("category_id") or "").strip()
    if not re.fullmatch(r"[0-9]{1,4}", category_id):
        category_id = None
    return {
        "velocity_score": _number(item.get("velocity_score")),
        "search_track": _label(item.get("search_track")),
        "track": _label(item.get("track"), item.get("search_track")),
        "format": _label(item.get("format"), item.get("video_format")),
        "duration_seconds": _integer(item.get("duration_seconds")),
        "published_at": published_at,
        "views": _integer(item.get("views")),
        "subscriber_count": _integer(item.get("subscriber_count")),
        "outlier_ratio": outlier_ratio,
        "is_auto_music_topic": is_auto_music_topic,
        "outlier_eligible": outlier_eligible,
        "category_id": category_id,
    }


def init_radar_db():
    # Create the parent of the configured database path, not a hard-coded
    # working-directory ./data folder. Hosted workers point DB_PATH at their
    # mounted persistent volume; local development still resolves to ./data.
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
    conn.execute("""CREATE TABLE IF NOT EXISTS trend_recommendations (
        id INTEGER PRIMARY KEY AUTOINCREMENT, period_type TEXT, region TEXT,
        rank_no INTEGER, source_rank INTEGER, is_global_top10 INTEGER, topic TEXT, matched_channel TEXT,
        source_name TEXT, source_url TEXT, source_score INTEGER, source_score_label TEXT,
        est_views INTEGER, avg_cat_views INTEGER, growth_pct INTEGER, viral_score INTEGER,
        ai_reason TEXT, created_at TEXT
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS auto_produced_topics (
        topic TEXT PRIMARY KEY, created_at TEXT
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS source_health (
        source_name TEXT PRIMARY KEY, region TEXT NOT NULL, source_url TEXT NOT NULL,
        last_attempt_at TEXT, last_success_at TEXT, last_status TEXT NOT NULL DEFAULT 'unknown',
        item_count INTEGER NOT NULL DEFAULT 0, consecutive_failures INTEGER NOT NULL DEFAULT 0,
        last_error TEXT
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS radar_scans (
        id INTEGER PRIMARY KEY AUTOINCREMENT, period_type TEXT NOT NULL,
        started_at TEXT NOT NULL, completed_at TEXT, status TEXT NOT NULL,
        item_count INTEGER NOT NULL DEFAULT 0, successful_sources INTEGER NOT NULL DEFAULT 0,
        failed_sources INTEGER NOT NULL DEFAULT 0, source_summary_json TEXT NOT NULL DEFAULT '{}'
    )""")
    recommendation_columns = {row[1] for row in conn.execute("PRAGMA table_info(trend_recommendations)")}
    for column, definition in (
        ("source_rank", "INTEGER"),
        ("source_score", "INTEGER"),
        ("source_score_label", "TEXT"),
        ("canonical_topic_id", "TEXT"),
        ("canonical_topic_label", "TEXT"),
        ("canonical_topic_language", "TEXT"),
        ("canonical_topic_match_method", "TEXT"),
        ("canonical_topic_evidence", "TEXT"),
        ("canonical_topic_evidence_url", "TEXT"),
        # Collection fields added by the gathering overhaul (velocity/track/
        # format) plus the Top-10 supporting metrics. Nullable: legacy rows
        # and non-video sources simply have no value.
        ("velocity_score", "REAL"),
        ("search_track", "TEXT"),
        ("track", "TEXT"),
        ("format", "TEXT"),
        ("duration_seconds", "INTEGER"),
        ("published_at", "TEXT"),
        ("views", "INTEGER"),
        # YouTube Outlier score (views / subscribers) and its auto-music
        # noise guard. Nullable: legacy rows and non-video sources have none.
        ("subscriber_count", "INTEGER"),
        ("outlier_ratio", "REAL"),
        ("is_auto_music_topic", "INTEGER"),
        ("outlier_eligible", "INTEGER"),
        ("category_id", "TEXT"),
    ):
        if column not in recommendation_columns:
            conn.execute(f"ALTER TABLE trend_recommendations ADD COLUMN {column} {definition}")
    conn.commit()
    return conn


def match_ch(title):
    low = title.lower()
    if any(k in low for k in ["ai", "gpt", "tech", "chip", "robot", "인공지능", "반도체", "로봇", "테크", "양자"]):
        return "Future Leak"
    if any(k in low for k in ["economy", "stock", "market", "fed", "bank", "경제", "증시", "금리", "환율", "투자", "금융"]):
        return "Money Glitch"
    if any(k in low for k in ["health", "sleep", "cancer", "doctor", "건강", "수면", "병원", "운동"]):
        return "30Sec Shift"
    if any(k in low for k in ["space", "nasa", "secret", "crime", "우주", "미스터리", "사건", "발견"]):
        return "Dark Files Global"
    # Stable fallback: do not randomly reassign a topic on each scan.
    return "Brain Glitch"


def _local_name(tag):
    return tag.rsplit("}", 1)[-1].lower()


def fetch_social_viral_snapshot():
    """Public key-free SNS/community snapshot (Reddit, Bluesky, Mastodon, Lemmy).

    Exposed as a module-level seam so tests isolate network calls.  Any failure
    degrades to no items without breaking the rest of the scan, but the
    degradation is always explicit in ``sources``: a disabled collector is
    ``skipped`` and an unexpected error is ``failed`` with the exception type.
    An empty ``sources`` map must never hide that nothing was collected.
    """
    if not _social_viral.social_viral_enabled():
        return {"items": [], "enabled": False, "item_count": 0, "empty": True, "sources": {
            "Social viral sources": {
                "name": "Social viral sources", "region": "GLOBAL",
                "status": "skipped", "item_count": 0,
                "error": "disabled: NEXUS_SOCIAL_VIRAL_ENABLED is off",
                "category": _social_viral.SOCIAL_CATEGORY,
            },
        }}
    try:
        snapshot = _social_viral.fetch_social_viral_snapshot()
    except Exception as exc:  # noqa: BLE001 - additive sources must never break the radar
        print(f"Social viral sources unavailable: {type(exc).__name__}")
        return {"items": [], "enabled": True, "item_count": 0, "empty": True, "sources": {
            "Social viral sources": {
                "name": "Social viral sources", "region": "GLOBAL",
                "status": "failed", "item_count": 0,
                "error": type(exc).__name__,
                "category": _social_viral.SOCIAL_CATEGORY,
            },
        }}
    snapshot = dict(snapshot or {})
    snapshot.setdefault("items", [])
    snapshot.setdefault("sources", {})
    # Snapshot-level zero-collection marker, independent of per-source health:
    # sources may all be healthy yet collect nothing, and that must be visible
    # without consumers having to infer it from an empty items list.
    snapshot["item_count"] = len(snapshot["items"])
    snapshot["empty"] = snapshot["item_count"] == 0
    return snapshot


def _apply_social_viral(items, source_summary, now_iso):
    """Attach SNS/community viral items and their source health rows."""
    snapshot = fetch_social_viral_snapshot() or {}
    social_items = snapshot.get("items") or []
    social_sources = snapshot.get("sources") or {}
    for name, details in social_sources.items():
        if not isinstance(details, dict):
            continue
        source_summary[name] = {
            "status": details.get("status") or "failed",
            "region": details.get("region") or "GLOBAL",
            "source_url": details.get("source_url"),
            "item_count": int(details.get("item_count") or 0),
            "error": details.get("error"),
            "category": details.get("category") or _social_viral.SOCIAL_CATEGORY,
        }
    for item in social_items:
        if not isinstance(item, dict) or not item.get("topic"):
            continue
        row = dict(item)
        row.setdefault("created_at", now_iso)
        row.setdefault("history", [])
        row.setdefault("stale", False)
        row.setdefault("source_category", _social_viral.SOCIAL_CATEGORY)
        items.append(row)
    return snapshot


def _cap_low_value_news(items, max_per_region=None):
    """Drop excess plain politics/crime/disaster/sports rows per market.

    The dashboard's 100-row budget was dominated by general news.  A small
    cap (default 2 per market) keeps the include-news toggle useful while
    leaving the bulk of collection to SNS, Shorts, shopping and viral topics.
    """
    if max_per_region is None:
        try:
            max_per_region = max(0, int(os.getenv("NEXUS_TREND_NEWS_MAX_PER_REGION", "2")))
        except (TypeError, ValueError):
            max_per_region = 2
    counts = {}
    kept = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if classify_revenue_topic(item.get("topic")).get("revenue_excluded"):
            region = str(item.get("region") or "GLOBAL").strip().upper() or "GLOBAL"
            if counts.get(region, 0) >= max_per_region:
                continue
            counts[region] = counts.get(region, 0) + 1
        kept.append(item)
    return kept


def _youtube_discovery_markets():
    configured = os.getenv("NEXUS_YOUTUBE_SHORTS_DISCOVERY_MARKETS", DEFAULT_YOUTUBE_DISCOVERY_MARKETS)
    requested = [part.strip().upper() for part in configured.split(",") if part.strip()]
    try:
        limit = max(1, min(int(os.getenv("NEXUS_YOUTUBE_SHORTS_MARKETS_PER_SCAN", str(DEFAULT_YOUTUBE_DISCOVERY_LIMIT))), 30))
    except (TypeError, ValueError):
        limit = DEFAULT_YOUTUBE_DISCOVERY_LIMIT
    supported = {row[0] for row in MARKET_REGIONS}
    return [code for code in dict.fromkeys(requested) if code in supported][:limit]


def _youtube_viral_search_plan(period_type="daily"):
    """Quota-bounded market/query plan for Shorts search expansion.

    search.list costs 100 quota units per call.  Every daily scan pins KR (the
    primary market) with ``KR_SEARCH_QUERIES_PER_RUN`` steps so the Korean
    buckets refresh each run, and rotates ``GLOBAL_SEARCH_MARKETS_PER_RUN``
    other configured markets through the remaining budget.  The rotation step
    is passed through uncapped: ``viral_search_query_with_track`` derives the
    query index from the full step (step % 2 selects the track, step // 2 the
    query), so the old ``% 4`` cap that left most KR queries unreachable is
    gone and every configured query rotates.
    """
    if period_type != "daily" or not youtube_viral_search_enabled():
        return []
    configured = os.getenv("NEXUS_YOUTUBE_SHORTS_SEARCH_MARKETS", ",".join(DEFAULT_VIRAL_SEARCH_MARKETS))
    requested = [part.strip().upper() for part in configured.split(",") if part.strip()]
    supported = {row[0] for row in MARKET_REGIONS}
    markets = [code for code in dict.fromkeys(requested) if code in supported]
    if not markets:
        return []
    now = datetime.now(timezone.utc)
    slot = now.toordinal() * 4 + now.hour // 6
    plan = []
    if "KR" in markets:
        for offset in range(KR_SEARCH_QUERIES_PER_RUN):
            plan.append(("KR", slot + offset))
    others = [code for code in markets if code != "KR"]
    if others:
        limit = min(GLOBAL_SEARCH_MARKETS_PER_RUN, len(others))
        start = slot % len(others)
        for offset in range(limit):
            plan.append((others[(start + offset) % len(others)], slot + offset))
    return plan


def fetch_kr_search_shopping_snapshot(period_type="daily"):
    """Return the KR 검색·쇼핑 snapshot (live Google Trends KR + curated fallback).

    Exposed as a module-level seam so tests can isolate feed counting without
    touching the network.  A provider failure still yields the curated fallback.
    """
    if not _kr_search_shopping.kr_search_shopping_enabled():
        return {"items": [], "sources": {}}
    try:
        return _kr_search_shopping.get_kr_search_shopping_snapshot(period_type)
    except Exception as exc:  # noqa: BLE001 - the radar must stay safe offline
        print(f"KR search/shopping source unavailable: {type(exc).__name__}")
        return {"items": [], "sources": {}}


def get_kr_search_shopping_snapshot_nonblocking(period_type="daily"):
    """Cached KR 검색·쇼핑 snapshot for request paths that must never block.

    Returns the cached live snapshot when warm, otherwise the curated fallback
    immediately while a background thread refreshes the live feed.
    """
    if not _kr_search_shopping.kr_search_shopping_enabled():
        return {"items": [], "sources": {}, "enabled": False}
    try:
        snapshot = _kr_search_shopping.get_kr_search_shopping_snapshot_nonblocking(period_type)
    except Exception:  # noqa: BLE001 - degrade to no KR items, never fail the request
        return {"items": [], "sources": {}, "enabled": False}
    snapshot = dict(snapshot or {})
    snapshot["enabled"] = True
    return snapshot


def _apply_kr_search_shopping(items, source_summary, period_type, now_iso):
    """Attach the KR 검색·쇼핑 items and their source health rows."""
    snapshot = fetch_kr_search_shopping_snapshot(period_type) or {}
    kr_items = snapshot.get("items") or []
    kr_sources = snapshot.get("sources") or {}
    for name, details in kr_sources.items():
        if not isinstance(details, dict):
            continue
        source_summary[name] = {
            "status": details.get("status") or "failed",
            "region": details.get("region") or "KR",
            "source_url": details.get("source_url"),
            "item_count": int(details.get("item_count") or 0),
            "error": details.get("error"),
            "fallback": bool(details.get("fallback")),
            "category": details.get("category") or _kr_search_shopping.SEARCH_SHOPPING_CATEGORY,
        }
    for item in kr_items:
        if not isinstance(item, dict) or not item.get("topic"):
            continue
        row = dict(item)
        row.setdefault("created_at", now_iso)
        row.setdefault("history", [])
        row.setdefault("stale", False)
        row.setdefault("source_category", _kr_search_shopping.SEARCH_SHOPPING_CATEGORY)
        items.append(row)
    return snapshot


def _source_counts_as_success(details):
    """A curated fallback is usable content, never a failed source."""
    return isinstance(details, dict) and details.get("status") in ("success", "fallback")



def _parse_rss_safe(geo, label, url):
    items = []
    error = None
    try:
        response = requests.get(url, headers=HTTP_HEADERS, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        root = ET.fromstring(response.content)
        for entry in root.iter():
            if _local_name(entry.tag) not in ("item", "entry"):
                continue
            title = ""
            link = ""
            source_score = None
            for child in list(entry):
                name = _local_name(child.tag)
                if name == "title" and not title:
                    title = "".join(child.itertext()).strip()
                elif name == "link" and not link:
                    link = (child.attrib.get("href") or "".join(child.itertext())).strip()
                elif name in {"approx_traffic", "traffic"}:
                    import re
                    match = re.search(r"([0-9][0-9,.]*)\s*([KMB]?)", "".join(child.itertext()), re.IGNORECASE)
                    if match:
                        multiplier = {"": 1, "K": 1_000, "M": 1_000_000, "B": 1_000_000_000}[match.group(2).upper()]
                        source_score = int(float(match.group(1).replace(",", "")) * multiplier)
            safe_link = normalize_source_url(link)
            if title:
                items.append((geo, title, label, safe_link or None, source_score))
            feed_limit = GOOGLE_NEWS_ITEMS_PER_FEED if label.startswith("Google News") else 5 if label == "BBC News" else 12
            if len(items) >= feed_limit:
                break
    except (requests.RequestException, ET.ParseError, ValueError) as exc:
        error = f"{type(exc).__name__}: {str(exc)[:300]}"
        print(f"RSS source unavailable [{label}]: {error}")
    return items, error


def record_source_health(conn, region, source_name, source_url, success, item_count, error=None, now=None, status=None):
    stamp = now or datetime.now().isoformat(timespec="seconds")
    previous = conn.execute(
        "SELECT last_success_at, consecutive_failures FROM source_health WHERE source_name=?",
        (source_name,),
    ).fetchone()
    # A skipped source (e.g. Reddit probe blocked, collector disabled) is
    # recorded as skipped: it neither counts as a success nor extends the
    # consecutive-failure streak, and its reason stays visible.
    status = status or ("success" if success else "failed")
    last_success = stamp if status == "success" else (previous[0] if previous else None)
    if status == "success":
        failures = 0
    elif status == "skipped":
        failures = previous[1] if previous else 0
    else:
        failures = (previous[1] if previous else 0) + 1
    conn.execute(
        """INSERT OR REPLACE INTO source_health
           (source_name, region, source_url, last_attempt_at, last_success_at, last_status,
            item_count, consecutive_failures, last_error)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (source_name, region, source_url, stamp, last_success,
         status, int(item_count), failures,
         None if status == "success" else (str(error or "no_items")[:500])),
    )


def _fetch_hn():
    endpoint = HN_API_BASE
    try:
        response = requests.get(HN_TOP_STORIES_URL, headers=HTTP_HEADERS, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        story_ids = response.json()[:12]
    except (requests.RequestException, ValueError) as exc:
        error = f"{type(exc).__name__}: {str(exc)[:300]}"
        print(f"Hacker News top stories unavailable: {error}")
        return [], error

    def fetch_one(story_id):
        try:
            response = requests.get(f"{endpoint}/item/{story_id}.json", headers=HTTP_HEADERS, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            item = response.json()
            if item and item.get("title"):
                url = normalize_source_url(item.get("url")) or f"https://news.ycombinator.com/item?id={story_id}"
                return ("GLOBAL", item["title"], "Hacker News", url, int(item.get("score") or 0))
        except (requests.RequestException, ValueError, TypeError) as exc:
            print(f"Hacker News item {story_id} unavailable: {exc}")
        return None

    with ThreadPoolExecutor(max_workers=8) as executor:
        items = [item for item in executor.map(fetch_one, story_ids) if item]
    return items, None


def get_source_health():
    conn = init_radar_db()
    conn.row_factory = sqlite3.Row
    try:
        sources = [dict(row) for row in conn.execute(
            """SELECT source_name, region, source_url, last_attempt_at, last_success_at,
                      last_status, item_count, consecutive_failures, last_error
               FROM source_health ORDER BY region, source_name"""
        ).fetchall()]
        for source in sources:
            if source.get("last_error") is not None:
                source["last_error"] = _redact_string_value(str(source["last_error"]))
        return sources
    finally:
        conn.close()


def get_scan_status(period_type="daily"):
    if period_type not in ("daily", "weekly"):
        raise ValueError("period_type must be 'daily' or 'weekly'")
    conn = init_radar_db()
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            "SELECT * FROM radar_scans WHERE period_type=? ORDER BY id DESC LIMIT 1",
            (period_type,),
        ).fetchone()
        if not row:
            return None
        result = dict(row)
        try:
            result["source_summary"] = json.loads(result.pop("source_summary_json") or "{}")
        except (TypeError, ValueError):
            result["source_summary"] = {}
        if isinstance(result["source_summary"], dict):
            for source in result["source_summary"].values():
                if isinstance(source, dict) and source.get("error") is not None:
                    source["error"] = _redact_string_value(str(source["error"]))
        if result.get("error") is not None:
            result["error"] = _redact_string_value(str(result["error"]))
        # Zero collection and skipped sources are first-class report fields,
        # not something readers must infer from item_count/source rows.
        result["empty"] = int(result.get("item_count") or 0) == 0
        summary = result["source_summary"] if isinstance(result["source_summary"], dict) else {}
        result["skipped_sources"] = sum(
            1 for source in summary.values()
            if isinstance(source, dict) and source.get("status") == "skipped"
        )
        return result
    finally:
        conn.close()


_PUBLIC_SNAPSHOT_CACHE = {}


def fetch_public_trend_snapshot(period_type="daily", cache_seconds=300):
    """Fetch a cached, read-only public trend snapshot without writing to SQLite/Supabase."""
    if period_type not in ("daily", "weekly"):
        raise ValueError("period_type must be daily or weekly")
    now = datetime.now(timezone.utc)
    cached = _PUBLIC_SNAPSHOT_CACHE.get(period_type)
    if cached and (now - cached["cached_at"]).total_seconds() < cache_seconds:
        return deepcopy(cached["result"])

    items = []
    source_summary = {}
    with ThreadPoolExecutor(max_workers=min(10, len(RSS_FEEDS) + 1)) as executor:
        futures = [executor.submit(_parse_rss_safe, geo, label, url) for geo, label, url in RSS_FEEDS]
        hn_future = executor.submit(_fetch_hn)
        feed_results = []
        for future in futures:
            try:
                feed_results.append(future.result())
            except Exception as exc:
                feed_results.append(([], f"{type(exc).__name__}: {exc}"))
        try:
            hn_items, hn_error = hn_future.result()
        except Exception as exc:
            hn_items, hn_error = [], f"{type(exc).__name__}: {exc}"
    for (geo, label, url), (rows, error) in zip(RSS_FEEDS, feed_results):
        succeeded = error is None
        source_summary[label] = {
            "status": "success" if succeeded else "failed",
            "region": geo,
            "source_url": url,
            "item_count": len(rows),
            "error": None if succeeded else _redact_string_value(str(error or "no_items"))[:300],
        }
        if not succeeded:
            continue
        for rank, row in enumerate(rows[:30], start=1):
            row_region, topic, source_name, source_url, source_score = row
            score_label = (
                "Google Trends approximate search traffic" if source_name.startswith("Google Trends") and source_score is not None
                else "Hacker News points" if source_name == "Hacker News" and source_score is not None
                else None
            )
            items.append({
                "region": row_region,
                "rank_no": rank,
                "source_rank": rank,
                "topic": topic,
                "source_name": source_name,
                "source_url": normalize_source_url(source_url) or None,
                "source_score": source_score,
                "source_score_label": score_label,
                "growth_pct": None,
                "viral_score": None,
                "ai_reason": "실시간 공개 피드 신호 · 비교 가능한 과거 관측이 없어 성장률은 표시하지 않습니다.",
                "source_status": "success",
                "stale": False,
                "history": [],
                "created_at": now.isoformat(),
            })

    hn_succeeded = hn_error is None
    source_summary["Hacker News"] = {
        "status": "success" if hn_succeeded else "failed",
        "region": "GLOBAL",
        "source_url": "https://news.ycombinator.com/",
        "item_count": len(hn_items),
        "error": None if hn_succeeded else _redact_string_value(str(hn_error or "no_items"))[:300],
    }
    for rank, row in enumerate(hn_items, start=1):
        _region, topic, source_name, source_url, source_score = row
        items.append({
            "region": "GLOBAL",
            "rank_no": rank,
            "source_rank": rank,
            "topic": topic,
            "source_name": source_name,
            "source_url": normalize_source_url(source_url) or None,
            "source_score": source_score,
            "source_score_label": "Hacker News points",
            "growth_pct": None,
            "viral_score": None,
            "ai_reason": "실시간 공개 피드 신호 · 비교 가능한 과거 관측이 없어 성장률은 표시하지 않습니다.",
            "source_status": "success",
            "stale": False,
            "history": [],
            "created_at": now.isoformat(),
        })

    # KR 검색·쇼핑 source: live Google Trends KR search feed plus a clearly
    # marked NEXUS curated fallback so blog/video topics exist even offline.
    kr_snapshot = _apply_kr_search_shopping(items, source_summary, period_type, now.isoformat())
    kr_live_available = bool(kr_snapshot.get("live_available"))

    # Public key-free SNS/community viral signals (Reddit, Bluesky, Mastodon, Lemmy).
    _apply_social_viral(items, source_summary, now.isoformat())

    # Optional public YouTube performance signals; explicitly disabled by default.
    if youtube_shorts_discovery_enabled():
        markets = _youtube_discovery_markets()
        with ThreadPoolExecutor(max_workers=min(5, max(1, len(markets)))) as pool:
            futures = {code: pool.submit(fetch_market_shorts, code) for code in markets}
            for code, future in futures.items():
                try:
                    video_rows, error = future.result()
                except Exception as exc:
                    video_rows, error = [], type(exc).__name__
                source_name = f"YouTube mostPopular {code}"
                source_summary[source_name] = {
                    "status": "success" if error is None else "failed",
                    "region": code,
                    "item_count": len(video_rows),
                    "error": None if error is None else _redact_string_value(str(error or "no_items"))[:300],
                }
                for video in video_rows:
                    video.update(classify_shorts_topic(
                        video.get("topic"),
                        has_video_performance_evidence=True,
                        video_format_verified=False,
                    ))
                    video.update({
                        "rank_no": video.get("source_rank"),
                        "source": video.get("source_name"),
                        "category": video.get("content_category"),
                        "ai_reason": video.get("shorts_recommendation_reason"),
                        "history": [],
                        "created_at": now.isoformat(),
                    })
                    items.append(video)
        # KR category charts (1 unit each): verified Shorts-rich categories only.
        # Daily scans only — the weekly re-scan keeps to mostPopular (budget).
        if period_type == "daily":
            for category_id, category_label in KR_CHART_CATEGORIES.items():
                try:
                    chart_rows, error = fetch_market_category_chart("KR", category_id)
                except Exception as exc:  # noqa: BLE001
                    chart_rows, error = [], type(exc).__name__
                source_name = f"{YOUTUBE_KR_CHART_SOURCE_PREFIX} {category_label}"
                source_summary[source_name] = {
                    "status": "success" if error is None else "failed",
                    "region": "KR",
                    "item_count": len(chart_rows),
                    "error": None if error is None else _redact_string_value(str(error or "no_items"))[:300],
                }
                for video in chart_rows:
                    video.update(classify_shorts_topic(
                        video.get("topic"),
                        has_video_performance_evidence=True,
                        video_format_verified=False,
                    ))
                    video.update({
                        "source_name": source_name,
                        "rank_no": video.get("source_rank"),
                        "source": source_name,
                        "category": video.get("content_category"),
                        "ai_reason": video.get("shorts_recommendation_reason"),
                        "history": [],
                        "created_at": now.isoformat(),
                    })
                    items.append(video)
        # Shorts/viral review search expansion (quota-bounded rotating subset).
        for code, rotation in _youtube_viral_search_plan(period_type):
            try:
                search_rows, reason = fetch_market_viral_search(code, rotation=rotation)
            except Exception as exc:  # noqa: BLE001
                search_rows, reason = [], type(exc).__name__
            source_name = f"YouTube shortsSearch {code}"
            source_summary[source_name] = {
                "status": "success" if reason is None else "failed",
                "region": code,
                "source_url": "https://www.youtube.com/",
                "item_count": len(search_rows),
                "error": None if reason is None else _redact_string_value(str(reason or "no_items"))[:300],
            }
            for video in search_rows:
                video.update({
                    "source_name": source_name,
                    "rank_no": video.get("source_rank"),
                    "source": source_name,
                    "category": video.get("content_category"),
                    "ai_reason": video.get("shorts_recommendation_reason"),
                    "history": [],
                    "created_at": now.isoformat(),
                })
                items.append(video)

    items = _cap_low_value_news(items)
    market_languages = {region: language for region, _name, _locale, _geo, language in MARKET_REGIONS}
    identity_candidates = build_cross_language_candidates(items, market_languages, period_type=period_type)
    items = [_annotate_revenue_item(item) for item in items]
    successful = sum(_source_counts_as_success(source) for source in source_summary.values())
    skipped = sum(
        1 for source in source_summary.values()
        if isinstance(source, dict) and source.get("status") == "skipped"
    )
    failed = len(source_summary) - successful - skipped
    status = "success" if successful and not failed else ("partial" if successful else "failed")
    market_summary = {}
    for region, *_ in MARKET_REGIONS:
        market_items = [item for item in items if item["region"] == region]
        sources = sorted({item["source_name"] for item in market_items})
        region_health = [details for details in source_summary.values()
                         if details.get("region") == region]
        successful_source_count = sum(_source_counts_as_success(details) for details in region_health)
        failed_source_count = sum(details.get("status") == "failed" for details in region_health)
        coverage_status = (
            "observed" if market_items else
            "scanned_no_signals" if successful_source_count else
            "source_failed" if failed_source_count else
            "not_observed"
        )
        market_summary[region] = {
            "signal_count": len(market_items),
            "fresh_signal_count": len(market_items),
            "source_count": len(sources),
            "configured_source_count": len(region_health),
            "successful_source_count": successful_source_count,
            "failed_source_count": failed_source_count,
            "coverage_status": coverage_status,
            "sources": sources,
            "growth_signal_count": 0,
            "stale_signal_count": 0,
            "top_signal": market_items[0]["topic"] if market_items else None,
            "best_source_rank": min((item["rank_no"] for item in market_items), default=None),
        }
    observed_regions = sorted(region for region, market in market_summary.items() if market.get("signal_count", 0) > 0)
    topic_regions = {}
    for item in items:
        if item["region"] == "GLOBAL":
            continue
        key = " ".join(str(item.get("topic") or "").casefold().split())
        bucket = topic_regions.setdefault(key, {"topic": item.get("topic", ""), "regions": set(), "sources": set()})
        bucket["regions"].add(item["region"])
        bucket["sources"].add(item["source_name"])
    cross_market_topics = [{"topic": bucket["topic"], "regions": sorted(bucket["regions"]), "market_count": len(bucket["regions"]), "source_count": len(bucket["sources"]), "match_method": "normalized_exact_title"} for bucket in topic_regions.values() if len(bucket["regions"]) >= 2]
    cross_market_topics.sort(key=lambda row: (-row["market_count"], -row["source_count"], row["topic"].casefold()))
    category_buckets = {}
    for item in items:
        category = str(item.get("matched_channel") or "Unclassified")
        bucket = category_buckets.setdefault(category, {"regions": set(), "sources": set(), "signal_count": 0})
        bucket["signal_count"] += 1
        bucket["regions"].add(item["region"])
        bucket["sources"].add(item["source_name"])
    category_summary = [
        {"category": category, "signal_count": bucket["signal_count"],
         "market_count": len(bucket["regions"]), "source_count": len(bucket["sources"]),
         "regions": sorted(bucket["regions"])}
        for category, bucket in category_buckets.items()
    ]
    category_summary.sort(key=lambda row: (-row["signal_count"], -row["market_count"], row["category"].casefold()))
    global_summary = {
        "configured_market_count": len(MARKET_REGIONS),
        "configured_region_codes": [region for region, *_ in MARKET_REGIONS],
        "observed_market_count": len(observed_regions),
        "observed_region_codes": observed_regions,
        "coverage_pct": round(len(observed_regions) / len(MARKET_REGIONS) * 100, 1),
        "observed_signal_count": len(items),
        "observed_source_count": len({item["source_name"] for item in items}),
        "cross_market_topic_count": len(cross_market_topics),
        "coverage_status": "partial" if len(observed_regions) < len(MARKET_REGIONS) else "configured_markets_observed",
        "coverage_note": f"설정된 {len(MARKET_REGIONS)}개 시장 중 실제 데이터가 관측된 {len(observed_regions)}개 시장만 집계합니다. 미관측 시장은 트렌드가 없다는 뜻이 아니며, 전 세계 모든 국가의 완전한 커버리지나 국가 간 통합 인기 순위를 의미하지 않습니다.",
    }
    country_coverage = [
        {"region": region, "name": name, "coverage_status": market_summary[region]["coverage_status"], **market_summary[region]}
        for region, name, *_ in MARKET_REGIONS
    ]
    result = {
        "items": items,
        "scan": {
            "status": status,
            "completed_at": now.isoformat(),
            "updated_at": now.isoformat(),
            "item_count": len(items),
            # A healthy-but-empty collection keeps status="success" (valid
            # empty feeds are not source failures) but is explicitly empty.
            "empty": len(items) == 0,
            "successful_sources": successful,
            "failed_sources": failed,
            "skipped_sources": skipped,
            "source_summary": source_summary,
        },
        "market_summary": market_summary,
        "global_summary": global_summary,
        "country_coverage": country_coverage,
        "cross_market_topics": cross_market_topics[:20],
        "identity_candidates": identity_candidates,
        "identity_candidate_count": len(identity_candidates),
        "category_summary": category_summary,
        "kr_search_shopping": {
            "enabled": _kr_search_shopping.kr_search_shopping_enabled(),
            "region": "KR",
            "category": _kr_search_shopping.SEARCH_SHOPPING_CATEGORY,
            "live_available": kr_live_available,
            "fallback_active": not kr_live_available,
            "sources": kr_snapshot.get("sources") or {},
            "updated_at": kr_snapshot.get("updated_at"),
            "note": kr_snapshot.get("note"),
        },
        "scope": "on_demand_public_feeds",
        "period_type": period_type,
        "available": bool(items),
        "observations_available": False,
        "global_ranking_available": False,
        "growth_series_available": False,
        "ranking_basis": "source_local_rank",
    }
    if successful:
        _PUBLIC_SNAPSHOT_CACHE[period_type] = {"cached_at": now, "result": deepcopy(result)}
    return result


def get_identity_candidates(status="pending_human_review", limit=100):
    connection = init_radar_db()
    try:
        return list_identity_candidates(connection, status=status, limit=limit)
    finally:
        connection.close()


def review_identity_candidate(candidate_id, decision, reviewer_id, review_note,
                              canonical_topic_id="", canonical_topic_label=""):
    connection = init_radar_db()
    try:
        return _review_identity_candidate(
            connection, candidate_id, decision, reviewer_id, review_note,
            canonical_topic_id=canonical_topic_id,
            canonical_topic_label=canonical_topic_label,
        )
    finally:
        connection.close()


def scan_global_trends(period_type="daily"):
    if period_type not in ("daily", "weekly"):
        raise ValueError("period_type must be 'daily' or 'weekly'")

    started_at = datetime.now().isoformat(timespec="seconds")
    scan_conn = init_radar_db()
    scan_cursor = scan_conn.execute(
        """INSERT INTO radar_scans (period_type, started_at, status)
           VALUES (?, ?, 'running')""",
        (period_type, started_at),
    )
    scan_id = scan_cursor.lastrowid
    scan_conn.commit()
    scan_conn.close()

    feeds = RSS_FEEDS
    hn_url = HN_TOP_STORIES_URL
    hn_items, hn_error = _fetch_hn()
    source_results = [("GLOBAL", "Hacker News", hn_url, hn_items, hn_error)]
    try:
        with ThreadPoolExecutor(max_workers=min(12, len(feeds))) as executor:
            futures = [executor.submit(_parse_rss_safe, geo, label, url) for geo, label, url in feeds]
            for future, (geo, label, url) in zip(futures, feeds):
                items, error = future.result()
                source_results.append((geo, label, url, items, error))

        all_items = []
        region_ranks = {region: 0 for region, *_ in MARKET_REGIONS}
        region_ranks["GLOBAL"] = 0
        seen = set()
        for geo, source_name, source_url, items, source_error in source_results:
            if source_error is not None or not items:
                continue
            for source_rank, item in enumerate(items, start=1):
                _, topic, _source, url, source_score = item
                dedupe_key = (geo, topic.casefold())
                if dedupe_key in seen:
                    continue
                seen.add(dedupe_key)
                region_ranks[geo] += 1
                all_items.append({
                    "region": geo,
                    "rank_no": source_rank,
                    "source_rank": source_rank,
                    "is_global_top10": 0,
                    "topic": topic,
                    "matched_channel": match_ch(topic),
                    "source_name": source_name,
                    "source_url": url or source_url,
                    "source_score": source_score,
                    "source_score_label": (
                        "Hacker News points" if source_name == "Hacker News" and source_score is not None
                        else "Google Trends approximate search traffic" if source_name.startswith("Google Trends") and source_score is not None
                        else None
                    ),
                    "est_views": None,
                    "avg_cat_views": None,
                    "growth_pct": None,
                    "viral_score": None,
                })

        # KR 검색·쇼핑 source (live Google Trends KR + curated fallback).
        kr_snapshot = fetch_kr_search_shopping_snapshot(period_type) or {}
        kr_items = kr_snapshot.get("items") or []
        kr_sources = kr_snapshot.get("sources") or {}
        for item in kr_items:
            if not isinstance(item, dict) or not item.get("topic"):
                continue
            dedupe_key = ("KR", str(item["topic"]).casefold(), str(item.get("source_name") or ""))
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)
            region_ranks["KR"] = region_ranks.get("KR", 0) + 1
            all_items.append({
                "region": "KR",
                "rank_no": item.get("rank_no"),
                "source_rank": item.get("source_rank"),
                "is_global_top10": 0,
                "topic": item.get("topic"),
                "matched_channel": match_ch(item.get("topic")),
                "source_name": item.get("source_name"),
                "source_url": item.get("source_url"),
                "source_score": item.get("source_score"),
                "source_score_label": item.get("source_score_label"),
                "est_views": None,
                "avg_cat_views": None,
                "growth_pct": None,
                "viral_score": None,
                "ai_reason": item.get("ai_reason"),
                "source_category": item.get("source_category"),
                "kr_search_shopping": True,
                "curated_fallback": bool(item.get("curated_fallback")),
                "blog_topic": True,
                **collection_field_values(item),
            })

        # Public key-free SNS/community viral signals (Reddit, Bluesky, Mastodon, Lemmy).
        social_snapshot = fetch_social_viral_snapshot() or {}
        social_sources = social_snapshot.get("sources") or {}
        for item in social_snapshot.get("items") or []:
            if not isinstance(item, dict) or not item.get("topic"):
                continue
            dedupe_key = (str(item.get("region") or "GLOBAL"), str(item["topic"]).casefold(), str(item.get("source_name") or ""))
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)
            all_items.append({
                "region": item.get("region") or "GLOBAL",
                "rank_no": item.get("rank_no") or item.get("source_rank") or 1,
                "source_rank": item.get("source_rank") or item.get("rank_no") or 1,
                "is_global_top10": 0,
                "topic": item.get("topic"),
                "matched_channel": match_ch(item.get("topic")),
                "source_name": item.get("source_name"),
                "source_url": item.get("source_url"),
                "source_score": item.get("source_score"),
                "source_score_label": item.get("source_score_label"),
                "est_views": None,
                "avg_cat_views": None,
                "growth_pct": None,
                "viral_score": None,
                "ai_reason": item.get("ai_reason"),
                "source_category": item.get("source_category") or _social_viral.SOCIAL_CATEGORY,
                "platform": item.get("platform"),
                "comments": item.get("comments"),
                **collection_field_values(item),
            })

        conn = init_radar_db()
        try:
            successful_sources = 0
            failed_sources = 0
            source_summary = {}
            now = datetime.now().isoformat(timespec="seconds")
            for region, source_name, source_url, items, error in source_results:
                # A valid empty RSS response is a successful observation, not a source failure.
                # Keep "no signals" distinct from transport, HTTP, or parse errors.
                success = error is None
                health_error = error
                record_source_health(conn, region, source_name, source_url,
                                     success=success, item_count=len(items),
                                     error=health_error, now=now)
                status = "success" if success else "failed"
                source_summary[source_name] = {
                    "region": region,
                    "status": status,
                    "item_count": len(items),
                    "error": health_error,
                }
                successful_sources += int(success)
                failed_sources += int(not success and status != "skipped")

            for source_name, details in kr_sources.items():
                if not isinstance(details, dict):
                    continue
                status = details.get("status") or "failed"
                success = status in ("success", "fallback")
                health_error = details.get("error")
                record_source_health(conn, details.get("region") or "KR", source_name,
                                     details.get("source_url") or _kr_search_shopping.GOOGLE_TRENDS_KR_URL,
                                     success=success, item_count=int(details.get("item_count") or 0),
                                     error=health_error, now=now, status=status)
                source_summary[source_name] = {
                    "region": details.get("region") or "KR",
                    "status": status,
                    "item_count": int(details.get("item_count") or 0),
                    "error": health_error,
                    "fallback": status == "fallback",
                    "source_url": details.get("source_url"),
                    "category": details.get("category") or _kr_search_shopping.SEARCH_SHOPPING_CATEGORY,
                }
                successful_sources += int(success)
                failed_sources += int(not success and status != "skipped")

            for source_name, details in social_sources.items():
                if not isinstance(details, dict):
                    continue
                status = details.get("status") or "failed"
                success = status in ("success", "fallback")
                health_error = details.get("error")
                record_source_health(conn, details.get("region") or "GLOBAL", source_name,
                                     details.get("source_url") or "https://www.reddit.com/r/popular",
                                     success=success, item_count=int(details.get("item_count") or 0),
                                     error=health_error, now=now, status=status)
                source_summary[source_name] = {
                    "region": details.get("region") or "GLOBAL",
                    "status": status,
                    "item_count": int(details.get("item_count") or 0),
                    "error": health_error,
                    "source_url": details.get("source_url"),
                    "category": details.get("category") or _social_viral.SOCIAL_CATEGORY,
                }
                successful_sources += int(success)
                failed_sources += int(not success and status != "skipped")

            # Optional YouTube short-duration performance feed is included in the
            # persisted radar only when explicitly enabled. A <=180s duration is
            # a candidate, never proof of Shorts format; taxonomy gates remain closed.
            if youtube_shorts_discovery_enabled():
                markets = _youtube_discovery_markets()
                with ThreadPoolExecutor(max_workers=min(5, max(1, len(markets)))) as pool:
                    futures = {code: pool.submit(fetch_market_shorts, code) for code in markets}
                    for code, future in futures.items():
                        try:
                            video_rows, error = future.result()
                        except Exception as exc:
                            video_rows, error = [], type(exc).__name__
                        source_name = f"YouTube mostPopular {code}"
                        source_url = "https://www.youtube.com/feed/trending"
                        success = error is None
                        source_summary[source_name] = {
                            "region": code, "status": "success" if success else "failed",
                            "item_count": len(video_rows), "error": error,
                        }
                        record_source_health(conn, code, source_name, source_url, success,
                                             len(video_rows), error=error, now=now)
                        for video in video_rows:
                            classification = classify_shorts_topic(
                                video.get("topic"), has_video_performance_evidence=True,
                                video_format_verified=False,
                            )
                            all_items.append({
                                **video, **classification, "region": code,
                                "source_name": source_name,
                                "rank_no": video.get("source_rank") or 1,
                                "is_global_top10": 0,
                                "matched_channel": classification["content_category"],
                                "est_views": None, "avg_cat_views": None,
                                "growth_pct": None, "viral_score": None,
                                "ai_reason": classification["shorts_recommendation_reason"],
                            })
                        successful_sources += int(success)
                        failed_sources += int(not success)
                # KR category charts (1 unit each): verified Shorts-rich categories
                # only; daily scans only so the weekly re-scan stays at mostPopular.
                # The wide scan reads the same charts for Korea as for everyone else.
                if period_type == "daily" and not youtube_category_discovery.wide_discovery_enabled():
                    for category_id, category_label in KR_CHART_CATEGORIES.items():
                        source_name = f"{YOUTUBE_KR_CHART_SOURCE_PREFIX} {category_label}"
                        source_url = "https://www.youtube.com/feed/trending"
                        try:
                            chart_rows, error = fetch_market_category_chart("KR", category_id)
                        except Exception as exc:  # noqa: BLE001
                            chart_rows, error = [], type(exc).__name__
                        success = error is None
                        source_summary[source_name] = {
                            "region": "KR", "status": "success" if success else "failed",
                            "item_count": len(chart_rows), "error": error,
                        }
                        record_source_health(conn, "KR", source_name, source_url, success,
                                             len(chart_rows), error=error, now=now)
                        for video in chart_rows:
                            classification = classify_shorts_topic(
                                video.get("topic"), has_video_performance_evidence=True,
                                video_format_verified=False,
                            )
                            all_items.append({
                                **video, **classification, "region": "KR",
                                "source_name": source_name,
                                "rank_no": video.get("source_rank") or 1,
                                "is_global_top10": 0,
                                "matched_channel": classification["content_category"],
                                "est_views": None, "avg_cat_views": None,
                                "growth_pct": None, "viral_score": None,
                                "ai_reason": classification["shorts_recommendation_reason"],
                            })
                        successful_sources += int(success)
                        failed_sources += int(not success)
                # Shorts/viral review search expansion (quota-bounded rotating subset).
                for code, rotation in _youtube_viral_search_plan(period_type):
                    try:
                        search_rows, reason = fetch_market_viral_search(code, rotation=rotation)
                    except Exception as exc:  # noqa: BLE001
                        search_rows, reason = [], type(exc).__name__
                    source_name = f"YouTube shortsSearch {code}"
                    source_url = "https://www.youtube.com/"
                    success = reason is None
                    source_summary[source_name] = {
                        "region": code, "status": "success" if success else "failed",
                        "item_count": len(search_rows), "error": reason,
                    }
                    record_source_health(conn, code, source_name, source_url, success,
                                         len(search_rows), error=reason, now=now)
                    for video in search_rows:
                        classification = classify_shorts_topic(
                            video.get("topic"), has_video_performance_evidence=True,
                            video_format_verified=False,
                        )
                        all_items.append({
                            **video, **classification, "region": code,
                            "source_name": source_name,
                            "rank_no": video.get("source_rank") or 1,
                            "is_global_top10": 0,
                            "matched_channel": classification["content_category"],
                            "est_views": None, "avg_cat_views": None,
                            "growth_pct": None, "viral_score": None,
                            "ai_reason": classification["shorts_recommendation_reason"],
                        })
                    successful_sources += int(success)
                    failed_sources += int(not success)

            all_items = _cap_low_value_news(all_items)
            market_languages = {region: language for region, _name, _locale, _geo, language in MARKET_REGIONS}
            identity_candidates = build_cross_language_candidates(all_items, market_languages, period_type=period_type)
            persist_identity_candidates(conn, identity_candidates, now)

            # Same category charts in all configured countries. Added after identity matching:
            # these rows only feed the flow map's history, not the shared topic list.
            if period_type == "daily" and youtube_category_discovery.wide_discovery_enabled():
                try:
                    wide_rows, wide_sources, funnel = youtube_category_discovery.collect_wide_charts(
                        [code for code, *_ in MARKET_REGIONS])
                    print("Wide discovery: " + json.dumps(funnel, ensure_ascii=False))
                except Exception as exc:  # noqa: BLE001 - keep everything collected so far
                    wide_rows, wide_sources = [], {}
                    print(f"Wide discovery unavailable: {type(exc).__name__}")
                for source_name, details in wide_sources.items():
                    source_summary[source_name] = details
                    success = details["status"] == "success"
                    record_source_health(conn, details["region"], source_name, "https://www.youtube.com/feed/trending",
                                         success, details["item_count"], error=details["error"], now=now)
                    successful_sources += int(success)
                    failed_sources += int(not success)
                for video in wide_rows:
                    all_items.append({
                        **video, "rank_no": video.get("source_rank") or 1, "is_global_top10": 0,
                        "matched_channel": video.get("content_category"),
                        "est_views": None, "avg_cat_views": None, "growth_pct": None, "viral_score": None,
                        "ai_reason": video.get("shorts_recommendation_reason"),
                    })

            # Replace rows for every successfully checked source, including valid empty
            # feeds and a curated fallback source. Failed feeds retain their last good
            # rows and are marked stale.
            for source_name, details in source_summary.items():
                if details["status"] in ("success", "fallback"):
                    conn.execute(
                        "DELETE FROM trend_recommendations WHERE period_type=? AND source_name=?",
                        (period_type, source_name),
                    )
            for item in all_items:
                reason = item.get("ai_reason") or ("[" + str(item.get("region")) + "] " + str(item.get("source_name")) + " source order #" + str(item.get("source_rank")))
                conn.execute(
                    """INSERT INTO trend_recommendations
                    (period_type, region, rank_no, source_rank, is_global_top10, topic,
                     matched_channel, source_name, source_url, source_score, source_score_label,
                     est_views, avg_cat_views, growth_pct, viral_score, ai_reason, created_at,
                     velocity_score, search_track, track, format,
                     duration_seconds, published_at, views,
                     subscriber_count, outlier_ratio, is_auto_music_topic, outlier_eligible,
                     category_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (period_type, item["region"], item["rank_no"], item["source_rank"],
                     item["is_global_top10"], item["topic"], item["matched_channel"],
                     item["source_name"], item["source_url"], item["source_score"],
                     item["source_score_label"], item["est_views"], item["avg_cat_views"],
                     item["growth_pct"], item["viral_score"], reason, now,
                     *(collection_field_values(item)[column]
                       for column in COLLECTION_FIELD_COLUMNS)),
                )

            status = "success" if failed_sources == 0 else (
                "partial" if successful_sources else "failed"
            )
            conn.execute(
                """UPDATE radar_scans SET completed_at=?, status=?, item_count=?,
                   successful_sources=?, failed_sources=?, source_summary_json=? WHERE id=?""",
                (now, status, len(all_items), successful_sources, failed_sources,
                 json.dumps(source_summary, ensure_ascii=False, sort_keys=True), scan_id),
            )
            conn.commit()
        finally:
            conn.close()
        return all_items
    except Exception as exc:
        failed_at = datetime.now().isoformat(timespec="seconds")
        conn = init_radar_db()
        try:
            conn.execute(
                """UPDATE radar_scans SET completed_at=?, status='failed',
                   source_summary_json=? WHERE id=?""",
                (failed_at, json.dumps({"scan_error": type(exc).__name__}), scan_id),
            )
            conn.commit()
        finally:
            conn.close()
        raise
