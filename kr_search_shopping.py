"""KR search & shopping trend source for the NEXUS trend radar.

Live signal
    Google Trends KR public RSS feed (``https://trends.google.com/trending/rss?geo=KR``).
    This is the same official public feed the radar already lists in ``RSS_FEEDS``;
    here the KR rows are tagged as the domestic ``검색·쇼핑`` source so blog/video
    writers see real-time Korean search keywords in one place.

Curated fallback
    NEXUS's own seasonal KR search/shopping keyword pool (예: 경량패딩, 가습기,
    비니, AI안경).  It guarantees a usable blog-topic list even when the external
    request fails, and every row is clearly flagged ``curated_fallback=True`` /
    ``source_status="fallback"`` so it is never mistaken for a live ranking.

NAVER DataLab / Shopping Insight
    The official NAVER API HUB adapters stay opt-in and credentialed
    (see ``naver_datalab.py`` and ``docs/NEXUS_TREND_SOURCE_COMPLIANCE.md``).
    NAVER DataLab web pages are not scraped: their robots policy and the
    project source-compliance register forbid undocumented collection.
"""
from __future__ import annotations

import os
import threading
import xml.etree.ElementTree as ET
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote

import requests

from hosted_intelligence import normalize_source_url

KR_REGION = "KR"
SEARCH_SHOPPING_CATEGORY = "검색·쇼핑"
GOOGLE_TRENDS_KR_URL = "https://trends.google.com/trending/rss?geo=KR"
GOOGLE_TRENDS_KR_SOURCE = "Google Trends KR · 검색"
CURATED_SOURCE_NAME = "KR 검색·쇼핑 큐레이션"
CURATED_SOURCE_URL = "https://trends.google.com/trending?geo=KR"
KR_SHOPPING_NEWS_SOURCE = "KR 쇼핑·트렌드 뉴스"
KR_SHOPPING_NEWS_URL = "https://news.google.com/rss/search?q="
KR_SHOPPING_NEWS_QUERIES: tuple[str, ...] = (
    "올리브영 인기 상품",
    "가성비 가전 추천",
    "신상품 리뷰 추천",
    "쇼핑 트렌드",
)
MAX_SHOPPING_NEWS_ITEMS = 10
KR_REQUEST_TIMEOUT = 4.0
KR_CACHE_TTL_SECONDS = 300
MAX_LIVE_ITEMS = 12
MAX_CURATED_ITEMS = 12
# The first four curated keywords stay available every day (tests and the
# dashboard contract depend on them); the other slots rotate through the wider
# seasonal shopping/living/beauty/tech pool so KR is not stuck on one item.
CURATED_CORE_COUNT = 4
HTTP_HEADERS = {"User-Agent": "NEXUS-STUDIO-PRO/1.0 (trend research)"}
LIVE_SOURCE_STATUS = "success"
CURATED_SOURCE_STATUS = "fallback"

# NEXUS-owned selector pool.  These are editorial topic ideas, not measured
# rankings: each carries a blog angle and a hint for the revenue classifier.
CURATED_KEYWORDS: tuple[dict[str, str], ...] = (
    {"keyword": "경량패딩", "blog_angle": "가격대별 경량패딩 비교와 코디 팁"},
    {"keyword": "가습기", "blog_angle": "겨울철 가습기 추천과 관리법"},
    {"keyword": "비니", "blog_angle": "얼굴형별 비니 스타일링"},
    {"keyword": "AI안경", "blog_angle": "AI 스마트글래스 기능과 활용 시나리오"},
    {"keyword": "공기청정기", "blog_angle": "필터 교체 주기와 방 크기별 선택"},
    {"keyword": "로봇청소기", "blog_angle": "물걸레 로봇청소기 장단점 비교"},
    {"keyword": "에어프라이어", "blog_angle": "초간단 에어프라이어 레시피"},
    {"keyword": "어그부츠", "blog_angle": "겨울 부츠 종류와 관리법"},
    {"keyword": "무드등", "blog_angle": "방 분위기 바꾸는 무드등 추천"},
    {"keyword": "AI 노트북", "blog_angle": "AI 기능 중심 노트북 선택 기준"},
    {"keyword": "스마트워치", "blog_angle": "건강 관리용 스마트워치 비교"},
    {"keyword": "크리스마스 케이크", "blog_angle": "예약·홈베이킹 크리스마스 케이크 가이드"},
    {"keyword": "연말 파티 음식", "blog_angle": "홈파티 메뉴 아이디어"},
    {"keyword": "홈카페 디저트", "blog_angle": "집에서 만드는 카페 디저트"},
    {"keyword": "키즈 크리스마스 선물", "blog_angle": "연령별 어린이 선물 추천"},
    {"keyword": "반려견 겨울 옷", "blog_angle": "반려견 방한복 사이즈 선택"},
    {"keyword": "크리스마스 영화 추천", "blog_angle": "가족과 볼 크리스마스 영화 리스트"},
    {"keyword": "연말 예능", "blog_angle": "연말 예능·특집 프로그램 정리"},
    {"keyword": "무선이어폰 추천", "blog_angle": "가격대별 무선이어폰 노이즈캔슬링 비교"},
    {"keyword": "올리브영 세일 추천템", "blog_angle": "올리브영 연말 세일 인기 뷰티 아이템 정리"},
    {"keyword": "다이소 신상템", "blog_angle": "다이소 겨울 신상 리빙·뷰티 아이템 리뷰"},
    {"keyword": "겨울 패딩 코디", "blog_angle": "키·체형별 겨울 패딩 스타일링"},
    {"keyword": "로봇청소기 물걸레 비교", "blog_angle": "물걸레 로봇청소기 추천과 관리 팁"},
    {"keyword": "에어프라이어 초간단 레시피", "blog_angle": "10분 완성 에어프라이어 겨울 간식"},
    {"keyword": "홈카페 커피머신", "blog_angle": "캡슐·전자동 커피머신 비교 추천"},
    {"keyword": "스킨케어 루틴", "blog_angle": "건조한 겨울 피부 타입별 스킨케어 루틴"},
    {"keyword": "립스틱 컬러 추천", "blog_angle": "퍼스널 컬러별 겨울 립스틱 추천"},
    {"keyword": "향수 추천", "blog_angle": "겨울 데일리 향수 추천과 잔향 팁"},
    {"keyword": "미니빔 프로젝터", "blog_angle": "방에서 쓰기 좋은 미니빔 가성비 비교"},
    {"keyword": "보조배터리 추천", "blog_angle": "고속충전 보조배터리 용량별 추천"},
    {"keyword": "기계식 키보드 추천", "blog_angle": "입문용 기계식 키보드 축·가격 비교"},
    {"keyword": "무선청소기 가성비", "blog_angle": "무선청소기 흡입력·무게별 추천"},
    {"keyword": "전기요금 절약 가전", "blog_angle": "겨울 전기요금 줄이는 가전 사용법"},
    {"keyword": "겨울 이불 추천", "blog_angle": "극세사·양모 겨울 이불 비교"},
    {"keyword": "패딩 클리닝", "blog_angle": "경량패딩 셀프 세탁·보관법"},
    {"keyword": "반려견 방한복", "blog_angle": "견종·사이즈별 반려견 겨울 옷 추천"},
    {"keyword": "연말 홈파티 음식", "blog_angle": "홈파티 준비물과 간단 메뉴 레시피"},
    {"keyword": "AI 스마트글래스", "blog_angle": "스마트글래스 기능 비교와 실사용 후기"},
    {"keyword": "스마트워치 건강관리", "blog_angle": "수면·심박 측정 스마트워치 비교"},
    {"keyword": "겨울 가습기 관리", "blog_angle": "가습기 물때 청소와 적정 습도 관리"},
    {"keyword": "디퓨저 선물", "blog_angle": "연말 선물용 디퓨저 향 비교"},
    {"keyword": "캠핑 난로 추천", "blog_angle": "겨울 캠핑 난로 안전 사용법과 추천"},
    {"keyword": "홈트레이닝 루틴", "blog_angle": "집에서 하는 15분 홈트 루틴"},
    {"keyword": "다이어트 식단", "blog_angle": "연말 후 관리하기 좋은 가벼운 식단"},
    {"keyword": "여행 캐리어 추천", "blog_angle": "연말 여행용 캐리어 크기·소재 비교"},
    {"keyword": "겨울 등산 복장", "blog_angle": "초보자 겨울 등산 레이어링 팁"},
    {"keyword": "노트북 거치대", "blog_angle": "재택근무용 노트북 거치대 추천"},
    {"keyword": "크리스마스 조명", "blog_angle": "집 분위기 내는 크리스마스 조명 트리"},
    {"keyword": "네일 디자인", "blog_angle": "겨울 시즌 네일 아트 디자인 추천"},
)

_LOCK = threading.Lock()
_SNAPSHOT_CACHE: dict[str, dict[str, Any]] = {}
_REFRESHING: set[str] = set()


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _parse_traffic(text: str) -> int | None:
    import re
    match = re.search(r"([0-9][0-9,.]*)\s*([KMB]?)", text or "", re.IGNORECASE)
    if not match:
        return None
    multiplier = {"": 1, "K": 1_000, "M": 1_000_000, "B": 1_000_000_000}[match.group(2).upper()]
    try:
        return int(float(match.group(1).replace(",", "")) * multiplier)
    except (TypeError, ValueError, OverflowError):
        return None


def parse_google_trends_kr_rss(content: bytes) -> list[dict[str, Any]]:
    """Parse the public Google Trends KR RSS feed into (title, url, score) rows."""
    rows: list[dict[str, Any]] = []
    try:
        root = ET.fromstring(content)
    except ET.ParseError:
        return rows
    for entry in root.iter():
        if _local_name(entry.tag) not in ("item", "entry"):
            continue
        title = ""
        link = ""
        score = None
        for child in list(entry):
            name = _local_name(child.tag)
            if name == "title" and not title:
                title = "".join(child.itertext()).strip()
            elif name == "link" and not link:
                link = (child.attrib.get("href") or "".join(child.itertext())).strip()
            elif name in {"approx_traffic", "traffic"}:
                score = _parse_traffic("".join(child.itertext()))
        title = " ".join(title.split())[:200]
        if title:
            rows.append({
                "topic": title,
                "source_url": normalize_source_url(link) or None,
                "source_score": score,
            })
        if len(rows) >= MAX_LIVE_ITEMS:
            break
    return rows


def fetch_live_google_trends_kr(
    *, session=requests, timeout: float = KR_REQUEST_TIMEOUT
) -> tuple[list[dict[str, Any]], str | None]:
    """Fetch the live KR search feed. Never raises; returns (rows, error)."""
    try:
        response = session.get(GOOGLE_TRENDS_KR_URL, headers=HTTP_HEADERS, timeout=timeout)
        response.raise_for_status()
        rows = parse_google_trends_kr_rss(response.content)
        if not rows:
            return [], "Google Trends KR returned no trending items"
        return rows, None
    except Exception as exc:  # noqa: BLE001 - a failed live call must fall back safely
        return [], f"{type(exc).__name__}: {str(exc)[:200]}"


def parse_google_news_rss_titles(content: bytes, limit: int = 5) -> list[dict[str, Any]]:
    """Parse a Google News RSS search feed into clean trend titles."""
    rows: list[dict[str, Any]] = []
    try:
        root = ET.fromstring(content)
    except ET.ParseError:
        return rows
    for entry in root.iter():
        if _local_name(entry.tag) not in ("item", "entry"):
            continue
        title = ""
        link = ""
        for child in list(entry):
            name = _local_name(child.tag)
            if name == "title" and not title:
                title = "".join(child.itertext()).strip()
            elif name == "link" and not link:
                link = (child.attrib.get("href") or "".join(child.itertext())).strip()
        title = " ".join(title.split())
        # Google News appends " - Publisher"; strip it when the headline stays meaningful.
        if " - " in title:
            head, tail = title.rsplit(" - ", 1)
            if 2 <= len(tail) <= 40 and len(head.strip()) >= 8:
                title = head.strip()
        if title:
            rows.append({"topic": title[:200], "source_url": normalize_source_url(link) or None})
        if len(rows) >= limit:
            break
    return rows


def fetch_live_kr_shopping_news(
    *, session=requests, timeout: float = KR_REQUEST_TIMEOUT,
) -> tuple[list[dict[str, Any]], str | None]:
    """Fetch public Google News KR shopping/trend query RSS (key-free).

    These are article-style shopping trend headlines (beauty, appliances, new
    products) that give KR blog/video writers more than one seasonal keyword.
    Never raises; returns (rows, error).
    """
    if os.getenv("NEXUS_KR_SHOPPING_NEWS_ENABLED", "true").strip().lower() in {
        "0", "false", "no", "off",
    }:
        return [], None
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    errors: list[str] = []
    per_query = max(1, (MAX_SHOPPING_NEWS_ITEMS + len(KR_SHOPPING_NEWS_QUERIES) - 1) // len(KR_SHOPPING_NEWS_QUERIES))
    for query in KR_SHOPPING_NEWS_QUERIES:
        if len(rows) >= MAX_SHOPPING_NEWS_ITEMS:
            break
        url = f"{KR_SHOPPING_NEWS_URL}{quote(query)}&hl=ko&gl=KR&ceid=KR:ko"
        try:
            response = session.get(url, headers=HTTP_HEADERS, timeout=timeout)
            response.raise_for_status()
            parsed = parse_google_news_rss_titles(response.content, limit=per_query)
            if not parsed:
                errors.append(f"{query}: no items")
                continue
            for row in parsed:
                key = " ".join(row["topic"].casefold().split())
                if key in seen:
                    continue
                seen.add(key)
                rows.append(row)
                if len(rows) >= MAX_SHOPPING_NEWS_ITEMS:
                    break
        except Exception as exc:  # noqa: BLE001 - additive source, never fatal
            errors.append(f"{type(exc).__name__}")
    if rows:
        return rows[:MAX_SHOPPING_NEWS_ITEMS], None
    return [], "; ".join(errors[:4]) or "no live response"


def _make_item(
    *,
    topic: str,
    source_name: str,
    source_url: str | None,
    source_score: int | None,
    source_score_label: str | None,
    rank: int,
    source_status: str,
    curated_fallback: bool,
    blog_angle: str | None = None,
    now: str | None = None,
    provider_note: str | None = None,
) -> dict[str, Any]:
    return {
        "region": KR_REGION,
        "rank_no": rank,
        "source_rank": rank,
        "topic": topic,
        "source_name": source_name,
        "source_url": source_url,
        "source_score": source_score,
        "source_score_label": source_score_label,
        "growth_pct": None,
        "viral_score": None,
        "ai_reason": (
            provider_note
            if provider_note
            else "NEXUS KR 검색·쇼핑 큐레이션(폴백). 외부 실시간 조회 실패 시에도 글감을 제공합니다."
            if curated_fallback
            else "Google Trends KR 공개 RSS 실시간 검색 신호입니다."
        ),
        "source_status": source_status,
        "source_category": SEARCH_SHOPPING_CATEGORY,
        "platform": SEARCH_SHOPPING_CATEGORY,
        "kr_search_shopping": True,
        "curated_fallback": curated_fallback,
        "fallback": curated_fallback,
        "blog_topic": True,
        "blog_angle": blog_angle,
        "stale": False,
        "history": [],
        "created_at": now or datetime.now(timezone.utc).isoformat(),
    }


def _curated_selection(now: str) -> list[tuple[dict[str, str], int]]:
    """Core keywords + a day-rotated slice of the seasonal shopping pool."""
    core = list(CURATED_KEYWORDS[:max(0, min(CURATED_CORE_COUNT, len(CURATED_KEYWORDS)))])
    pool = list(CURATED_KEYWORDS[len(core):])
    remaining = max(0, MAX_CURATED_ITEMS - len(core))
    if remaining and pool:
        try:
            day_key = datetime.fromisoformat(str(now).replace("Z", "+00:00")).date().toordinal()
        except (TypeError, ValueError):
            day_key = datetime.now(timezone.utc).date().toordinal()
        offset = day_key % len(pool)
        rotated = pool[offset:] + pool[:offset]
        selected = core + rotated[:remaining]
    else:
        selected = core
    return [(entry, len(CURATED_KEYWORDS) - index) for index, entry in enumerate(selected)]


def _curated_items(now: str) -> list[dict[str, Any]]:
    items = []
    for index, (entry, score) in enumerate(_curated_selection(now), start=1):
        items.append(_make_item(
            topic=entry["keyword"],
            source_name=CURATED_SOURCE_NAME,
            source_url=CURATED_SOURCE_URL,
            source_score=max(1, score),
            source_score_label="NEXUS KR 검색·쇼핑 큐레이션 순위",
            rank=index,
            source_status=CURATED_SOURCE_STATUS,
            curated_fallback=True,
            blog_angle=entry.get("blog_angle"),
            now=now,
        ))
    return items


def _build_snapshot(
    *,
    live_rows: list[dict[str, Any]] | None,
    live_error: str | None,
    curated: bool = True,
    shopping_news_rows: list[dict[str, Any]] | None = None,
    shopping_news_error: str | None = None,
) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    items: list[dict[str, Any]] = []
    sources: dict[str, dict[str, Any]] = {}
    if live_rows:
        for index, row in enumerate(live_rows[:MAX_LIVE_ITEMS], start=1):
            items.append(_make_item(
                topic=row["topic"],
                source_name=GOOGLE_TRENDS_KR_SOURCE,
                source_url=row.get("source_url") or "https://trends.google.com/trending?geo=KR",
                source_score=row.get("source_score"),
                source_score_label=(
                    "Google Trends approximate search traffic" if row.get("source_score") is not None
                    else None
                ),
                rank=index,
                source_status=LIVE_SOURCE_STATUS,
                curated_fallback=False,
                now=now,
            ))
        sources[GOOGLE_TRENDS_KR_SOURCE] = {
            "name": GOOGLE_TRENDS_KR_SOURCE,
            "region": KR_REGION,
            "status": "success",
            "item_count": len(live_rows[:MAX_LIVE_ITEMS]),
            "source_url": GOOGLE_TRENDS_KR_URL,
            "error": None,
            "fallback": False,
            "category": SEARCH_SHOPPING_CATEGORY,
        }
    else:
        sources[GOOGLE_TRENDS_KR_SOURCE] = {
            "name": GOOGLE_TRENDS_KR_SOURCE,
            "region": KR_REGION,
            "status": "failed",
            "item_count": 0,
            "source_url": GOOGLE_TRENDS_KR_URL,
            "error": (live_error or "no live response")[:300],
            "fallback": False,
            "category": SEARCH_SHOPPING_CATEGORY,
        }
    shopping_news_rows = shopping_news_rows or []
    if shopping_news_rows:
        for index, row in enumerate(shopping_news_rows[:MAX_SHOPPING_NEWS_ITEMS], start=1):
            items.append(_make_item(
                topic=row["topic"],
                source_name=KR_SHOPPING_NEWS_SOURCE,
                source_url=row.get("source_url") or "https://news.google.com/",
                source_score=None,
                source_score_label=None,
                rank=index,
                source_status=LIVE_SOURCE_STATUS,
                curated_fallback=False,
                now=now,
                provider_note="Google News KR 공개 RSS 쇼핑·트렌드 검색 기사입니다.",
            ))
        sources[KR_SHOPPING_NEWS_SOURCE] = {
            "name": KR_SHOPPING_NEWS_SOURCE,
            "region": KR_REGION,
            "status": "success",
            "item_count": len(shopping_news_rows[:MAX_SHOPPING_NEWS_ITEMS]),
            "source_url": KR_SHOPPING_NEWS_URL,
            "error": None,
            "fallback": False,
            "category": SEARCH_SHOPPING_CATEGORY,
        }
    elif shopping_news_error is not None or shopping_news_rows is not None:
        if os.getenv("NEXUS_KR_SHOPPING_NEWS_ENABLED", "true").strip().lower() not in {
            "0", "false", "no", "off",
        }:
            sources[KR_SHOPPING_NEWS_SOURCE] = {
                "name": KR_SHOPPING_NEWS_SOURCE,
                "region": KR_REGION,
                "status": "failed",
                "item_count": 0,
                "source_url": KR_SHOPPING_NEWS_URL,
                "error": (shopping_news_error or "no shopping news items")[:300],
                "fallback": False,
                "category": SEARCH_SHOPPING_CATEGORY,
            }
    if curated:
        curated_rows = _curated_items(now)
        items.extend(curated_rows)
        sources[CURATED_SOURCE_NAME] = {
            "name": CURATED_SOURCE_NAME,
            "region": KR_REGION,
            "status": CURATED_SOURCE_STATUS,
            "item_count": len(curated_rows),
            "source_url": CURATED_SOURCE_URL,
            "error": None,
            "fallback": True,
            "category": SEARCH_SHOPPING_CATEGORY,
        }
    return {
        "region": KR_REGION,
        "category": SEARCH_SHOPPING_CATEGORY,
        "items": items,
        "sources": sources,
        "live_available": bool(live_rows),
        "fallback_active": not bool(live_rows),
        "updated_at": now,
        "note": (
            "Google Trends KR 공개 RSS 실시간 검색어와 NEXUS KR 검색·쇼핑 큐레이션을 "
            "합친 글감 목록입니다. 외부 조회 실패 시에도 큐레이션 폴백을 표시하며, "
            "실측 순위가 아닌 항목은 폴백으로 표기합니다."
        ),
        "collection_policy": "public_rss_plus_nexus_curated_fallback_no_scraping",
    }


def get_kr_search_shopping_snapshot(
    period_type: str = "daily", *, force_refresh: bool = False, session=requests,
    timeout: float = KR_REQUEST_TIMEOUT,
) -> dict[str, Any]:
    """Return a cached KR search/shopping snapshot, fetching live RSS on miss."""
    key = str(period_type or "daily")
    now_ts = datetime.now(timezone.utc).timestamp()
    with _LOCK:
        cached = _SNAPSHOT_CACHE.get(key)
        if cached and not force_refresh and now_ts - cached["cached_ts"] < KR_CACHE_TTL_SECONDS:
            return deepcopy(cached["snapshot"])
    live_rows, live_error = fetch_live_google_trends_kr(session=session, timeout=timeout)
    news_rows, news_error = fetch_live_kr_shopping_news(session=session, timeout=timeout)
    snapshot = _build_snapshot(
        live_rows=live_rows, live_error=live_error, curated=True,
        shopping_news_rows=news_rows, shopping_news_error=news_error,
    )
    with _LOCK:
        _SNAPSHOT_CACHE[key] = {"cached_ts": now_ts, "snapshot": snapshot}
    return deepcopy(snapshot)


def _refresh_in_background(period_type: str) -> None:
    key = str(period_type or "daily")
    with _LOCK:
        if key in _REFRESHING:
            return
        _REFRESHING.add(key)
    def worker():
        try:
            get_kr_search_shopping_snapshot(key, force_refresh=True)
        finally:
            with _LOCK:
                _REFRESHING.discard(key)
    thread = threading.Thread(target=worker, name="nexus-kr-search-shopping", daemon=True)
    thread.start()


def get_kr_search_shopping_snapshot_nonblocking(period_type: str = "daily") -> dict[str, Any]:
    """Never wait on the network: serve cache (or curated-only) and refresh async."""
    key = str(period_type or "daily")
    now_ts = datetime.now(timezone.utc).timestamp()
    with _LOCK:
        cached = _SNAPSHOT_CACHE.get(key)
        if cached and now_ts - cached["cached_ts"] < KR_CACHE_TTL_SECONDS:
            return deepcopy(cached["snapshot"])
        if cached:
            stale_snapshot = deepcopy(cached["snapshot"])
        else:
            stale_snapshot = None
    _refresh_in_background(key)
    if stale_snapshot is not None:
        return stale_snapshot
    return _build_snapshot(live_rows=None, live_error="live feed warming up", curated=True)


def reset_kr_search_shopping_cache() -> None:
    with _LOCK:
        _SNAPSHOT_CACHE.clear()
        _REFRESHING.clear()


def kr_search_shopping_enabled() -> bool:
    """Feature gate: enabled unless explicitly disabled."""
    return os.getenv("NEXUS_KR_SEARCH_SHOPPING_ENABLED", "true").strip().lower() not in {
        "0", "false", "no", "off",
    }
