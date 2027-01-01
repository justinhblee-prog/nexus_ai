"""Key-free public SNS / community viral sources for the NEXUS trend radar.

2026-12-19 collector upgrade: the dashboard kept showing plain politics and
sports headlines because Google News/Trends filled ~80% of the 100-row budget.
This module adds public, no-API-key SNS/community feeds that surface memes,
product virality and creator-ready topics:

    * Reddit public JSON listings (r/popular + country/interest subreddits)
    * Bluesky public trending topics (app.bsky.unspecceeed.getTrendingTopics)
    * Mastodon public trending tags (mastodon.social API v1)
    * Lemmy public hot posts (lemmy.world API v3)
    * BBC Entertainment public RSS (key-free; the RSS parser also accepts
      Atom feeds such as YouTube channel RSS)

Every request uses a descriptive User-Agent, a short timeout and per-source
error isolation.  Reddit aggressively blocks datacenter IPs with HTTP 403, so
the first Reddit request acts as a probe: when it fails, the remaining
subreddit calls are skipped, every Reddit feed is reported in the snapshot
with status ``skipped`` (not silently absent, and not ``failed``), and the
radar falls back to its other sources.  Nothing here raises to the caller.
"""
from __future__ import annotations

import os
import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import quote, urlparse

import requests

try:
    from hosted_intelligence import normalize_source_url
except ImportError:  # partial checkout without the host app module
    def normalize_source_url(value: Any) -> str | None:
        """Fallback: keep only absolute http(s) URLs, stripped."""
        if not isinstance(value, str):
            return None
        candidate = value.strip()
        parsed = urlparse(candidate)
        if parsed.scheme in {"http", "https"} and parsed.netloc:
            return candidate
        return None

SOCIAL_CATEGORY = "SNS·커뮤니티"
HTTP_HEADERS = {
    "User-Agent": (
        "NEXUS-STUDIO-PRO/1.0 (public trend research; "
        "+https://neural-network-justinhblee-9540.vercel.app)"
    ),
    "Accept": "application/json",
}
REQUEST_TIMEOUT = 6.0
MAX_ITEMS_PER_SOURCE = 12

REDDIT_BASE = "https://www.reddit.com"
REDDIT_PROBE_URL = "https://www.reddit.com/r/popular/hot.json?limit=15&raw_json=1"

# (subreddit, region, display source name, item cap)
REDDIT_FEEDS: tuple[tuple[str, str, str, int], ...] = (
    ("popular", "GLOBAL", "Reddit r/popular", 10),
    ("korea", "KR", "Reddit KR", 8),
    ("kpop", "KR", "Reddit KR", 6),
    ("gadgets", "US", "Reddit US", 6),
    ("SkincareAddiction", "US", "Reddit US", 6),
    ("TikTokCringe", "US", "Reddit US", 8),
    ("oddlysatisfying", "US", "Reddit US", 6),
    ("japanlife", "JP", "Reddit JP", 6),
    ("CasualUK", "GB", "Reddit GB", 6),
    ("de", "DE", "Reddit DE", 6),
    ("france", "FR", "Reddit FR", 6),
    ("india", "IN", "Reddit IN", 6),
    ("singapore", "SG", "Reddit SG", 6),
)

BLUESKY_TRENDS_URL = "https://public.api.bsky.app/xrpc/app.bsky.unspecced.getTrendingTopics"
BLUESKY_SOURCE = "Bluesky 트렌드"
MASTODON_TRENDS_URL = "https://mastodon.social/api/v1/trends/tags?limit=15"
MASTODON_SOURCE = "Mastodon 트렌드"
LEMMY_HOT_URL = "https://lemmy.world/api/v3/post/list?type_=All&sort=Hot&limit=20"
LEMMY_SOURCE = "Lemmy 인기글"
# Key-free public RSS.  Entertainment headlines complement the community
# feeds and keep working when Reddit blocks the egress IP.
RSS_FEED_URL = "https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml"
RSS_SOURCE = "BBC Entertainment RSS"
RSS_MAX_BYTES = 1_000_000
# Korean meme / short-form challenge entries from the site's own public RSS.
# Only the title, link and date are kept (never the article text).
YOZM_FEED_URL = "https://yozm.zip/rss.xml"
YOZM_SOURCE = "요즘.zip 밈 RSS"
# The RSS feed lists 3 monthly round-up pages + every meme page; keep headroom above 36.
YOZM_RSS_ITEM_LIMIT = 80


def _enabled(name: str, default: str = "true") -> bool:
    return os.getenv(name, default).strip().lower() not in {"0", "false", "no", "off"}


def social_viral_enabled() -> bool:
    return _enabled("NEXUS_SOCIAL_VIRAL_ENABLED", "true")


def reddit_enabled() -> bool:
    return social_viral_enabled() and _enabled("NEXUS_REDDIT_VIRAL_ENABLED", "true")


def bluesky_enabled() -> bool:
    return social_viral_enabled() and _enabled("NEXUS_BLUESKY_TRENDS_ENABLED", "true")


def mastodon_enabled() -> bool:
    return social_viral_enabled() and _enabled("NEXUS_MASTODON_TRENDS_ENABLED", "true")


def lemmy_enabled() -> bool:
    return social_viral_enabled() and _enabled("NEXUS_LEMMY_HOT_ENABLED", "true")


def rss_enabled() -> bool:
    return social_viral_enabled() and _enabled("NEXUS_RSS_VIRAL_ENABLED", "true")


def yozm_enabled() -> bool:
    return rss_enabled() and _enabled("NEXUS_YOZM_RSS_ENABLED", "true")


def _clean_title(value: Any, limit: int = 200) -> str:
    return " ".join(str(value or "").split())[:limit]


def _item(
    *,
    region: str,
    topic: str,
    source_name: str,
    source_url: str | None,
    source_score: int | None,
    source_score_label: str | None,
    rank: int,
    platform: str,
    published_at: str | None = None,
    ai_reason: str | None = None,
    comments: int | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    return {
        "region": region,
        "rank_no": rank,
        "source_rank": rank,
        "topic": topic,
        "source_name": source_name,
        "source_url": normalize_source_url(source_url) or None,
        "source_score": source_score,
        "source_score_label": source_score_label,
        "growth_pct": None,
        "viral_score": None,
        "ai_reason": ai_reason,
        "source_status": "success",
        "source_category": SOCIAL_CATEGORY,
        "platform": platform,
        "published_at": published_at,
        "comments": comments,
        "stale": False,
        "history": [],
        "created_at": created_at or datetime.now(timezone.utc).isoformat(),
    }


def parse_reddit_listing(
    payload: Any, region: str, source_name: str, limit: int = MAX_ITEMS_PER_SOURCE,
) -> list[dict[str, Any]]:
    """Parse a Reddit listing JSON into trend rows (safe, bounded)."""
    if not isinstance(payload, dict):
        return []
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    children = data.get("children") if isinstance(data.get("children"), list) else []
    rows: list[dict[str, Any]] = []
    for child in children:
        if len(rows) >= limit:
            break
        post = child.get("data") if isinstance(child, dict) else None
        if not isinstance(post, dict):
            continue
        if post.get("stickied") is True or post.get("over_18") is True:
            continue
        if post.get("removed_by_category") or post.get("deleted"):
            continue
        topic = _clean_title(post.get("title"))
        if not topic:
            continue
        permalink = str(post.get("permalink") or "").strip()
        source_url = f"{REDDIT_BASE}{permalink}" if permalink.startswith("/") else ""
        try:
            score = max(0, int(post.get("score") or 0))
        except (TypeError, ValueError):
            score = 0
        created = post.get("created_utc")
        published_at = None
        if isinstance(created, (int, float)) and created > 0:
            try:
                published_at = datetime.fromtimestamp(float(created), tz=timezone.utc).isoformat()
            except (OverflowError, OSError, ValueError):
                published_at = None
        comments = post.get("num_comments")
        try:
            comments = max(0, int(comments)) if comments is not None else None
        except (TypeError, ValueError):
            comments = None
        subreddit = post.get("subreddit_name_prefixed") or (
            f"r/{post.get('subreddit')}" if post.get("subreddit") else ""
        )
        rows.append(_item(
            region=region,
            topic=topic,
            source_name=source_name,
            source_url=source_url or None,
            source_score=score,
            source_score_label="Reddit upvotes",
            rank=len(rows) + 1,
            platform="reddit",
            published_at=published_at,
            ai_reason=f"{subreddit} 커뮤니티 인기글 · Reddit upvotes" if subreddit else "Reddit 커뮤니티 인기글",
            comments=comments,
        ))
    return rows


def _get_json(session, url: str, timeout: float) -> Any:
    response = session.get(url, headers=HTTP_HEADERS, timeout=timeout)
    response.raise_for_status()
    return response.json()


def _http_status_code(exc: Exception) -> int | None:
    """Best-effort HTTP status from a requests error (response or message)."""
    response = getattr(exc, "response", None)
    code = getattr(response, "status_code", None)
    if isinstance(code, int) and 100 <= code <= 599:
        return code
    match = re.search(r"\bHTTP\s+(\d{3})\b", str(exc))
    return int(match.group(1)) if match else None


def fetch_reddit_sources(
    *, session=requests, timeout: float = REQUEST_TIMEOUT,
    feeds: tuple[tuple[str, str, str, int], ...] | None = None,
    now: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Fetch Reddit public listings. Never raises; returns (items, sources)."""
    if not reddit_enabled():
        return [], {}
    feed_list = REDDIT_FEEDS if feeds is None else feeds
    if not feed_list:
        return [], {}
    created_at = now or datetime.now(timezone.utc).isoformat()

    # Probe with the first feed (r/popular).  A 403/429/timeout from Reddit is a
    # block of this egress IP; skip the remaining calls instead of spamming
    # failed source rows into the dashboard health panel.  The skip is still
    # explicit: every feed is reported with status "skipped" so snapshots and
    # reports can tell "Reddit blocked us" apart from "Reddit not configured".
    first_sub, first_region, first_name, first_limit = feed_list[0]
    probe_url = REDDIT_PROBE_URL if first_sub == "popular" else (
        f"{REDDIT_BASE}/r/{first_sub}/hot.json?limit=15&raw_json=1"
    )
    try:
        probe_payload = _get_json(session, probe_url, timeout)
    except Exception as exc:  # noqa: BLE001 - graceful fallback is the contract
        status_code = _http_status_code(exc)
        detail = f"HTTP {status_code}" if status_code else type(exc).__name__
        print(f"Reddit source unavailable ({detail}); skipping Reddit feeds")
        error = (
            f"skipped: Reddit probe failed ({detail}); "
            "remaining subreddit feeds not requested"
        )
        skipped: dict[str, dict[str, Any]] = {}
        for sub, region, name, _limit in feed_list:
            skipped.setdefault(name, {
                "name": name,
                "region": region,
                "status": "skipped",
                "item_count": 0,
                "source_url": (
                    REDDIT_PROBE_URL if sub == "popular"
                    else f"{REDDIT_BASE}/r/{sub}/hot.json"
                ),
                "error": error,
                "category": SOCIAL_CATEGORY,
            })
        return [], skipped
    items: list[dict[str, Any]] = []
    for row in parse_reddit_listing(probe_payload, first_region, first_name, first_limit):
        row["created_at"] = created_at
        row["source_status"] = "success"
        items.append(row)
    sources: dict[str, dict[str, Any]] = {
        first_name: {
            "name": first_name,
            "region": first_region,
            "status": "success",
            "item_count": min(first_limit, len(items)),
            "source_url": REDDIT_PROBE_URL,
            "error": None,
            "category": SOCIAL_CATEGORY,
        }
    }

    remaining = list(feed_list[1:])
    if not remaining:
        return items, sources

    def fetch_feed(feed):
        sub, region, name, limit = feed
        url = f"{REDDIT_BASE}/r/{sub}/hot.json?limit=15&raw_json=1"
        try:
            payload = _get_json(session, url, timeout)
            return feed, url, parse_reddit_listing(payload, region, name, limit), None
        except Exception as exc:  # noqa: BLE001 - per-feed isolation
            return feed, url, [], f"{type(exc).__name__}: {str(exc)[:200]}"

    # Small bounded pool keeps request bursts low enough for Reddit's anonymous
    # rate limit while still finishing within the collector timeout.
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(fetch_feed, remaining))

    per_source_counts: dict[str, int] = {}
    per_source_errors: dict[str, list[str]] = {}
    per_source_region: dict[str, str] = {}
    per_source_url: dict[str, str] = {}
    for (sub, region, name, limit), url, rows, error in results:
        per_source_region.setdefault(name, region)
        per_source_url.setdefault(name, f"{REDDIT_BASE}/r/{sub}/hot.json")
        if error is None:
            for row in rows:
                row["created_at"] = created_at
                items.append(row)
            per_source_counts[name] = per_source_counts.get(name, 0) + len(rows)
        else:
            per_source_errors.setdefault(name, []).append(error)
    for name, region in per_source_region.items():
        count = per_source_counts.get(name, 0)
        errors = per_source_errors.get(name) or []
        if count > 0 or not errors:
            sources[name] = {
                "name": name, "region": region, "status": "success", "item_count": count,
                "source_url": per_source_url.get(name), "error": None, "category": SOCIAL_CATEGORY,
            }
        else:
            sources[name] = {
                "name": name, "region": region, "status": "failed", "item_count": 0,
                "source_url": per_source_url.get(name),
                "error": errors[0][:300], "category": SOCIAL_CATEGORY,
            }
    return items, sources


def parse_bluesky_topics(
    payload: Any, *, source_name: str = BLUESKY_SOURCE, limit: int = MAX_ITEMS_PER_SOURCE,
    now: str | None = None,
) -> list[dict[str, Any]]:
    if not isinstance(payload, dict) or not isinstance(payload.get("topics"), list):
        return []
    rows: list[dict[str, Any]] = []
    for topic_row in payload["topics"]:
        if len(rows) >= limit:
            break
        if not isinstance(topic_row, dict):
            continue
        topic = _clean_title(topic_row.get("displayName") or topic_row.get("topic"))
        if not topic:
            continue
        description = _clean_title(topic_row.get("description"), 160)
        link = str(topic_row.get("link") or "").strip()
        source_url = f"https://bsky.app{link}" if link.startswith("/") else (
            f"https://bsky.app/search?q={quote(topic)}"
        )
        rows.append(_item(
            region="GLOBAL",
            topic=topic,
            source_name=source_name,
            source_url=source_url,
            source_score=None,
            source_score_label=None,
            rank=len(rows) + 1,
            platform="bluesky",
            ai_reason=description or "Bluesky 공개 실시간 트렌드 토픽",
            created_at=now,
        ))
    return rows


def parse_mastodon_tags(
    payload: Any, *, source_name: str = MASTODON_SOURCE, limit: int = MAX_ITEMS_PER_SOURCE,
    now: str | None = None,
) -> list[dict[str, Any]]:
    if not isinstance(payload, list):
        return []
    rows: list[dict[str, Any]] = []
    for tag in payload:
        if len(rows) >= limit:
            break
        if not isinstance(tag, dict):
            continue
        name = _clean_title(tag.get("name"), 80)
        if not name:
            continue
        uses = 0
        history = tag.get("history") if isinstance(tag.get("history"), list) else []
        latest = history[0] if history and isinstance(history[0], dict) else {}
        for key in ("uses", "accounts"):
            try:
                uses = max(uses, int(latest.get(key) or 0))
            except (TypeError, ValueError):
                continue
        rows.append(_item(
            region="GLOBAL",
            topic=f"#{name}",
            source_name=source_name,
            source_url=normalize_source_url(tag.get("url")) or f"https://mastodon.social/tags/{quote(name)}",
            source_score=uses if uses > 0 else None,
            source_score_label="Mastodon 최근 사용 수" if uses > 0 else None,
            rank=len(rows) + 1,
            platform="mastodon",
            ai_reason="Mastodon 공개 실시간 트렌드 태그",
            created_at=now,
        ))
    return rows


def parse_lemmy_posts(
    payload: Any, *, source_name: str = LEMMY_SOURCE, limit: int = MAX_ITEMS_PER_SOURCE,
    now: str | None = None,
) -> list[dict[str, Any]]:
    if not isinstance(payload, dict) or not isinstance(payload.get("posts"), list):
        return []
    rows: list[dict[str, Any]] = []
    for entry in payload["posts"]:
        if len(rows) >= limit:
            break
        post = entry.get("post") if isinstance(entry, dict) else None
        if not isinstance(post, dict) or post.get("nsfw") is True or post.get("deleted") or post.get("removed"):
            continue
        topic = _clean_title(post.get("name"))
        if not topic:
            continue
        counts = entry.get("counts") if isinstance(entry.get("counts"), dict) else {}
        try:
            score = max(0, int(counts.get("score") or 0))
        except (TypeError, ValueError):
            score = 0
        try:
            comments = max(0, int(counts.get("comments") or 0))
        except (TypeError, ValueError):
            comments = None
        url = normalize_source_url(post.get("url")) or normalize_source_url(post.get("ap_id")) or (
            f"https://lemmy.world/post/{post.get('id')}" if post.get("id") else None
        )
        rows.append(_item(
            region="GLOBAL",
            topic=topic,
            source_name=source_name,
            source_url=url,
            source_score=score,
            source_score_label="Lemmy score",
            rank=len(rows) + 1,
            platform="lemmy",
            ai_reason="Lemmy 공개 인기 커뮤니티 글",
            comments=comments,
            created_at=now,
        ))
    return rows


def _rss_published_at(value: str | None) -> str | None:
    """Normalize an RSS pubDate (RFC 822) or Atom timestamp to ISO-8601."""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        parsed = None
    if parsed is None:
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()


def parse_rss_items(
    payload: Any, *, source_name: str = RSS_SOURCE, region: str = "GLOBAL",
    limit: int = MAX_ITEMS_PER_SOURCE, now: str | None = None,
) -> list[dict[str, Any]]:
    """Parse a public RSS 2.0 or Atom feed (bytes/str) into trend rows.

    Atom support covers YouTube channel RSS
    (``https://www.youtube.com/feeds/videos.xml?channel_id=...``) as well as
    news feeds.  Oversized or DOCTYPE-bearing payloads are rejected so
    untrusted XML cannot drive entity-expansion work.
    """
    if isinstance(payload, str):
        raw = payload.encode("utf-8", "ignore")
    elif isinstance(payload, (bytes, bytearray)):
        raw = bytes(payload)
    else:
        return []
    if not raw or len(raw) > RSS_MAX_BYTES or b"<!DOCTYPE" in raw[:4096].upper():
        return []
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return []

    def local(tag: str) -> str:
        return tag.rsplit("}", 1)[-1].casefold()

    rows: list[dict[str, Any]] = []
    for entry in root.iter():
        if len(rows) >= limit:
            break
        if local(entry.tag) not in {"item", "entry"}:
            continue
        fields: dict[str, str] = {}
        link_href = ""
        for child in entry:
            name = local(child.tag)
            text = "".join(child.itertext()).strip()
            if name == "link":
                href = str(child.get("href") or "").strip()
                # Atom: prefer rel="alternate" (or no rel) over self/edit links.
                if href and str(child.get("rel") or "alternate") == "alternate":
                    link_href = href
                elif text and not link_href:
                    link_href = text
            elif name in {"title", "pubdate", "published", "updated"} and text:
                fields.setdefault(name, text)
        topic = _clean_title(fields.get("title"))
        source_url = normalize_source_url(link_href)
        if not topic or not source_url:
            continue
        rows.append(_item(
            region=region,
            topic=topic,
            source_name=source_name,
            source_url=source_url,
            source_score=None,
            source_score_label=None,
            rank=len(rows) + 1,
            platform="rss",
            published_at=_rss_published_at(
                fields.get("pubdate") or fields.get("published") or fields.get("updated")
            ),
            ai_reason=f"{source_name} 공개 RSS 최신 항목",
            created_at=now,
        ))
    return rows


def fetch_rss_source(
    *, session=requests, timeout: float = REQUEST_TIMEOUT, now: str | None = None,
    url: str = RSS_FEED_URL, source_name: str = RSS_SOURCE, region: str = "GLOBAL",
    limit: int = MAX_ITEMS_PER_SOURCE,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Fetch one key-free public RSS/Atom feed. Never raises."""
    if not rss_enabled():
        return [], {}
    try:
        headers = {**HTTP_HEADERS, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"}
        response = session.get(url, headers=headers, timeout=timeout)
        response.raise_for_status()
        payload = getattr(response, "content", None)
        if not payload:
            payload = getattr(response, "text", "")
        rows = parse_rss_items(
            payload, source_name=source_name, region=region, now=now, limit=limit,
        )
        if not rows:
            raise ValueError("empty provider payload")
        return rows, {
            source_name: {
                "name": source_name, "region": region, "status": "success",
                "item_count": len(rows), "source_url": url, "error": None,
                "category": SOCIAL_CATEGORY,
            }
        }
    except Exception as exc:  # noqa: BLE001 - additive source, never fatal
        error = f"{type(exc).__name__}: {str(exc)[:200]}"
        print(f"Social source unavailable [{source_name}]: {error}")
        return [], {
            source_name: {
                "name": source_name, "region": region, "status": "failed",
                "item_count": 0, "source_url": url, "error": error,
                "category": SOCIAL_CATEGORY,
            }
        }


def _fetch_public_json_source(
    url: str, parser, source_name: str, *, session, timeout: float, now: str | None,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    try:
        payload = _get_json(session, url, timeout)
        rows = parser(payload, now=now)
        if not rows:
            raise ValueError("empty provider payload")
        source = {
            "name": source_name,
            "region": "GLOBAL",
            "status": "success",
            "item_count": len(rows),
            "source_url": url,
            "error": None,
            "category": SOCIAL_CATEGORY,
        }
        return rows, {source_name: source}
    except Exception as exc:  # noqa: BLE001 - additive source, never fatal
        error = f"{type(exc).__name__}: {str(exc)[:200]}"
        print(f"Social source unavailable [{source_name}]: {error}")
        return [], {
            source_name: {
                "name": source_name,
                "region": "GLOBAL",
                "status": "failed",
                "item_count": 0,
                "source_url": url,
                "error": error,
                "category": SOCIAL_CATEGORY,
            }
        }


def fetch_yozm_source(
    *, session=requests, timeout: float = REQUEST_TIMEOUT, now: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Meme entries only; monthly round-up pages are not trends. Never raises."""
    if not yozm_enabled():
        return [], {}
    # 2027-01-02 audit: the 12-item RSS cap counted the 3 monthly round-up pages
    # first and left only 9 meme entries, so older memes still circulating (the
    # "체포하겠어" meme page, published 11/13) were cut before the /meme/ filter.
    # Read the whole feed (36 entries, a single request, no extra quota) first.
    rows, sources = fetch_rss_source(
        session=session, timeout=timeout, now=now,
        url=YOZM_FEED_URL, source_name=YOZM_SOURCE, region="KR",
        limit=YOZM_RSS_ITEM_LIMIT,
    )
    rows = [row for row in rows if "/meme/" in str(row.get("source_url") or "")]
    for rank, row in enumerate(rows, 1):
        row["topic"] = row["topic"].removeprefix("[밈]").strip()
        row["rank_no"] = row["source_rank"] = rank
    if YOZM_SOURCE in sources:
        sources[YOZM_SOURCE]["item_count"] = len(rows)
    return rows, sources


def fetch_social_viral_snapshot(
    *, session=requests, timeout: float = REQUEST_TIMEOUT,
    now: str | None = None, pause: float = 0.0,
) -> dict[str, Any]:
    """Return public SNS/community viral items and source health. Never raises."""
    if not social_viral_enabled():
        return {"items": [], "sources": {}, "enabled": False}
    created_at = now or datetime.now(timezone.utc).isoformat()
    items: list[dict[str, Any]] = []
    sources: dict[str, dict[str, Any]] = {}

    reddit_items, reddit_sources = fetch_reddit_sources(
        session=session, timeout=timeout, now=created_at,
    )
    items.extend(reddit_items)
    sources.update(reddit_sources)
    if pause > 0 and reddit_items:
        time.sleep(pause)

    if bluesky_enabled():
        rows, health = _fetch_public_json_source(
            BLUESKY_TRENDS_URL, parse_bluesky_topics, BLUESKY_SOURCE,
            session=session, timeout=timeout, now=created_at,
        )
        items.extend(rows)
        sources.update(health)
    if mastodon_enabled():
        rows, health = _fetch_public_json_source(
            MASTODON_TRENDS_URL, parse_mastodon_tags, MASTODON_SOURCE,
            session=session, timeout=timeout, now=created_at,
        )
        items.extend(rows)
        sources.update(health)
    if lemmy_enabled():
        rows, health = _fetch_public_json_source(
            LEMMY_HOT_URL, parse_lemmy_posts, LEMMY_SOURCE,
            session=session, timeout=timeout, now=created_at,
        )
        items.extend(rows)
        sources.update(health)
    if rss_enabled():
        rows, health = fetch_rss_source(
            session=session, timeout=timeout, now=created_at,
        )
        items.extend(rows)
        sources.update(health)
    if yozm_enabled():
        rows, health = fetch_yozm_source(session=session, timeout=timeout, now=created_at)
        items.extend(rows)
        sources.update(health)

    # Assign stable per-region ranks after all feeds are merged.
    region_counts: dict[str, int] = {}
    for item in items:
        region = item.get("region") or "GLOBAL"
        region_counts[region] = region_counts.get(region, 0) + 1
        item["rank_no"] = region_counts[region]
        item["source_rank"] = item.get("source_rank") or region_counts[region]
    return {"items": items, "sources": sources, "enabled": True}
