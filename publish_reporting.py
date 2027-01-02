"""Producer-side helpers for all-channel publish records (publish_reports).

Every executor (YouTube private upload, TikTok creator inbox, Instagram
Reels, blog watchers) reports its outcome through the same payload shape so
the dashboard never stays at zero while work actually happened:

    platform, title, url, status, category, coupang_links, published_at, error

Status semantics are deliberately honest about visibility:
  published        publicly visible; a URL is required
  uploaded_private YouTube private upload (human must publish separately)
  uploaded_unlisted YouTube unlisted/link-only upload (not public)
  inbox_delivered  TikTok creator inbox (creator must post separately)
  draft_saved      blog draft saved by a watcher
  failed           the attempt failed (error carries the reason; an
                   ``outcome_unknown:`` prefix means the provider may have
                   accepted it and an operator must reconcile)

Coupang link placeholders appear in content as ``{{LINK_n}}`` and as the
alias ``{{COUPANG_LINK_n}}``; both forms are detected and substituted here.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from urllib.parse import urlparse

logger = logging.getLogger("nexus.publish_reporting")

PUBLISH_CHANNELS = ("tistory", "naver_blog", "youtube", "tiktok", "instagram", "threads")
PUBLISH_STATUSES = ("draft_saved", "published", "uploaded_private", "uploaded_unlisted", "inbox_delivered", "failed")
# Statuses that claim a reachable artifact must carry its URL.
URL_REQUIRED_STATUSES = ("published", "uploaded_private", "uploaded_unlisted")

PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*(?:COUPANG_)?LINK_(\d{1,2})\s*\}\}")
_COUPANG_URL_PATTERN = re.compile(r"https://link\.coupang\.com/[^\s\"'<>)\]]+")


class PublishReportError(ValueError):
    """A publish record or pre-publish content check failed validation."""


def clean_coupang_links(values) -> list[str]:
    links: list[str] = []
    for value in (values or [])[:50]:
        link = str(value or "").strip()[:500]
        if link and link not in links:
            links.append(link)
    return links


def extract_coupang_links(*texts) -> list[str]:
    """Collect issued link.coupang.com URLs already present in content."""
    found: list[str] = []
    for value in texts:
        for chunk in (value if isinstance(value, (list, tuple)) else [value]):
            for match in _COUPANG_URL_PATTERN.finditer(str(chunk or "")):
                link = match.group(0).rstrip(".,;")
                if link not in found:
                    found.append(link)
    return clean_coupang_links(found)


def unresolved_coupang_slots(*texts) -> list[int]:
    """Slot numbers whose {{LINK_n}} / {{COUPANG_LINK_n}} is still unfilled."""
    found = set()
    for value in texts:
        for chunk in (value if isinstance(value, (list, tuple)) else [value]):
            for match in PLACEHOLDER_PATTERN.finditer(str(chunk or "")):
                number = int(match.group(1))
                if 1 <= number <= 50:
                    found.add(number)
    return sorted(found)


def substitute_coupang_placeholders(text: str, links_by_slot) -> str:
    """Fill both placeholder spellings from a {slot: url} mapping.

    Slots without an issued link are left untouched so the caller can block
    publishing instead of silently dropping the purchase link.
    """
    if not text:
        return text or ""
    mapping = {}
    if isinstance(links_by_slot, dict):
        for slot, url in links_by_slot.items():
            try:
                number = int(str(slot).rsplit("_", 1)[-1])
            except (TypeError, ValueError):
                continue
            if str(url or "").strip():
                mapping[number] = str(url).strip()
    elif isinstance(links_by_slot, (list, tuple)):
        for index, url in enumerate(links_by_slot, start=1):
            if str(url or "").strip():
                mapping[index] = str(url).strip()

    def _replace(match: re.Match) -> str:
        return mapping.get(int(match.group(1)), match.group(0))

    return PLACEHOLDER_PATTERN.sub(_replace, str(text))


def resolve_coupang_placeholders(text: str, links_by_slot) -> str:
    """Substitute issued links, then refuse to publish what is left over."""
    resolved = substitute_coupang_placeholders(text or "", links_by_slot)
    remaining = unresolved_coupang_slots(resolved)
    if remaining:
        raise PublishReportError(
            "unresolved Coupang link placeholders: "
            + ", ".join(f"LINK_{slot}" for slot in remaining)
        )
    return resolved


def assert_no_unresolved_placeholders(*texts) -> None:
    """Block publishing consent-bound copy that still holds placeholders.

    Used where the exact reviewed text cannot be rewritten after consent
    (TikTok / Instagram reviewed copy): the operator must re-review copy
    whose links have been issued instead of us mutating it silently.
    """
    remaining = unresolved_coupang_slots(*texts)
    if remaining:
        raise PublishReportError(
            "unresolved Coupang link placeholders: "
            + ", ".join(f"LINK_{slot}" for slot in remaining)
        )


def build_publish_report(
    *,
    post_id: str,
    platform: str,
    status: str,
    title: str = "",
    url: str = "",
    category: str = "",
    coupang_links=None,
    published_at: str = "",
    error: str = "",
) -> dict:
    """Validate and normalize one publish record for any channel executor."""
    channel = str(platform or "").strip().lower()
    if channel not in PUBLISH_CHANNELS:
        raise PublishReportError(
            "platform must be one of " + ", ".join(PUBLISH_CHANNELS)
        )
    normalized_status = str(status or "").strip().lower()
    if normalized_status not in PUBLISH_STATUSES:
        raise PublishReportError(
            "status must be one of " + ", ".join(PUBLISH_STATUSES)
        )
    clean_post_id = str(post_id or "").strip()[:200]
    if not clean_post_id:
        raise PublishReportError("post_id is required")
    clean_url = str(url or "").strip()
    if clean_url:
        parsed = urlparse(clean_url)
        if (
            parsed.scheme.lower() not in ("https", "http")
            or not parsed.hostname
            or len(clean_url) > 2048
            or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in clean_url)
            or chr(92) in clean_url
        ):
            raise PublishReportError("url must be a clean http(s) URL")
    if normalized_status in URL_REQUIRED_STATUSES and not clean_url:
        raise PublishReportError(f"url is required for status {normalized_status}")
    stamp = str(published_at or "").strip() or datetime.now(timezone.utc).isoformat(timespec="seconds")
    return {
        "post_id": clean_post_id,
        "platform": channel,
        "channel": channel,
        "status": normalized_status,
        "title": " ".join(str(title or "").split())[:300],
        "url": clean_url,
        "editor_url": clean_url,
        "category": str(category or "").strip()[:120],
        "coupang_links": clean_coupang_links(coupang_links),
        "published_at": stamp,
        "saved_at": stamp,
        "error": str(error or "").strip()[:1000],
    }


def record_safely(sink, report: dict) -> bool:
    """Persist a publish record without ever breaking the publish itself.

    A recording failure is logged (type only, never payload secrets) and
    reported as False; the executor outcome already happened either way.
    """
    try:
        result = sink(report)
    except Exception as exc:  # noqa: BLE001 - recording must not break publishing
        logger.warning(
            "Publish report recording failed for %s/%s (%s)",
            report.get("platform"), report.get("status"), type(exc).__name__,
        )
        return False
    return result is not False
