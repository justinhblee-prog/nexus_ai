"""Opt-in client for evidence retrieval from the free GDELT DOC 2.0 API.

This is a selected-topic evidence adapter, not a scheduled trend collector.
Callers must reuse one client instance so its per-process request pacing applies.
"""
from __future__ import annotations

import re
import threading
from math import isfinite
import time
from typing import Any

import requests

from hosted_intelligence import normalize_source_url

API_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
_TIMESPAN_RE = re.compile(r"^[1-9][0-9]*(?:min|h|d|w|m)$", re.IGNORECASE)


def _is_finite_number(value: int | float) -> bool:
    try:
        return isfinite(value)
    except (OverflowError, TypeError, ValueError):
        return False


class GDELTDocError(RuntimeError):
    """Raised when GDELT returns an unusable or unsuccessful response."""


class GDELTDocClient:
    """Rate-limited GDELT article lookup client.

    GDELT asks clients to limit DOC API calls to approximately one every five
    seconds. The client enforces that interval for requests made through this
    instance and applies a bounded retry for HTTP 429 responses.
    """

    def __init__(
        self,
        session: Any = None,
        *,
        min_interval_seconds: float = 5.0,
        timeout_seconds: float = 25.0,
        max_retries: int = 1,
        sleep=time.sleep,
        monotonic=time.monotonic,
    ) -> None:
        if (
            isinstance(min_interval_seconds, bool)
            or not isinstance(min_interval_seconds, (int, float))
            or not _is_finite_number(min_interval_seconds)
            or min_interval_seconds < 5.0
        ):
            raise ValueError("GDELT DOC requests must be paced at least five finite seconds apart")
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or not _is_finite_number(timeout_seconds)
            or timeout_seconds <= 0
        ):
            raise ValueError("timeout_seconds must be a positive finite number")
        if isinstance(max_retries, bool) or not isinstance(max_retries, int) or not 0 <= max_retries <= 2:
            raise ValueError("max_retries must be an integer between 0 and 2")
        self.session = session or requests
        self.min_interval_seconds = float(min_interval_seconds)
        self.timeout_seconds = float(timeout_seconds)
        self.max_retries = int(max_retries)
        self.sleep = sleep
        self.monotonic = monotonic
        self._lock = threading.Lock()
        self._last_request_at: float | None = None

    def _paced_get(self, params: dict[str, Any]):
        with self._lock:
            for attempt in range(self.max_retries + 1):
                now = self.monotonic()
                if self._last_request_at is not None:
                    delay = self.min_interval_seconds - (now - self._last_request_at)
                    if delay > 0:
                        self.sleep(delay)
                self._last_request_at = self.monotonic()
                response = self.session.get(
                    API_URL,
                    params=params,
                    timeout=self.timeout_seconds,
                    headers={"User-Agent": "NEXUS-STUDIO-PRO/1.0 (GDELT evidence lookup; https://www.gdeltproject.org/)"},
                )
                if getattr(response, "status_code", None) == 429 and attempt < self.max_retries:
                    retry_after = (getattr(response, "headers", {}) or {}).get("Retry-After")
                    try:
                        wait = float(retry_after)
                    except (TypeError, ValueError, OverflowError):
                        wait = self.min_interval_seconds
                    self.sleep(max(self.min_interval_seconds, min(wait, 30.0)))
                    continue
                response.raise_for_status()
                return response
        raise GDELTDocError("GDELT request retry budget exhausted")

    def search_articles(
        self,
        query: str,
        *,
        timespan: str = "24h",
        max_records: int = 50,
        sort: str = "DateDesc",
    ) -> list[dict[str, Any]]:
        """Return normalized article evidence for one explicitly selected topic."""
        if not isinstance(query, str) or not query.strip() or len(query) > 500:
            raise ValueError("query must be a non-empty string of at most 500 characters")
        if not isinstance(timespan, str) or not _TIMESPAN_RE.fullmatch(timespan.strip()):
            raise ValueError("timespan must use a supported value such as 24h, 7d, or 2w")
        if isinstance(max_records, bool) or not isinstance(max_records, int) or not 1 <= max_records <= 250:
            raise ValueError("max_records must be an integer between 1 and 250")
        if sort not in {"DateDesc", "DateAsc", "HybridRel", "ToneDesc", "ToneAsc"}:
            raise ValueError("unsupported GDELT sort mode")

        response = self._paced_get({
            "query": query.strip(),
            "mode": "ArtList",
            "format": "json",
            "timespan": timespan.strip(),
            "maxrecords": max_records,
            "sort": sort,
        })
        content_type = str((getattr(response, "headers", {}) or {}).get("Content-Type", "")).lower()
        if "json" not in content_type:
            raise GDELTDocError("GDELT response was not JSON; provider may have returned a rate-limit or query error")
        try:
            payload = response.json()
        except (ValueError, TypeError) as exc:
            raise GDELTDocError("GDELT response contained invalid JSON") from exc
        articles = payload.get("articles") if isinstance(payload, dict) else None
        if not isinstance(articles, list):
            raise GDELTDocError("GDELT response did not contain an articles list")

        normalized = []
        for article in articles:
            if not isinstance(article, dict):
                continue
            title = article.get("title")
            url = normalize_source_url(article.get("url"))
            if not isinstance(title, str) or not title.strip() or not url:
                continue
            source_country = article.get("sourcecountry")
            source_country = source_country.strip() if isinstance(source_country, str) else None
            normalized.append({
                "evidence_type": "news_article_mention",
                "source_id": "gdelt_doc",
                "source_name": "GDELT DOC 2.0",
                "title": title.strip()[:500],
                "source_url": url,
                "domain": str(article.get("domain") or "")[:255] or None,
                "language": str(article.get("language") or "")[:32] or None,
                "source_country": source_country[:100] if source_country else None,
                "seen_at": str(article.get("seendate") or "")[:32] or None,
                "query": query.strip(),
            })
        return normalized
