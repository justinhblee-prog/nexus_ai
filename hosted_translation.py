"""Lightweight automatic translation for live trend titles.

Public trend feeds arrive in the language of their market (English, Norwegian,
Japanese, Portuguese …). The dashboard shows Korean labels, so a market's leading
trend used to stay in the original script even in the Korean UI. This module adds
a small, fail-open translation layer:

* one provider call per batch of short texts (Google's public gtx endpoint),
* a process-local TTL cache so a repeated title is never translated twice,
* a strict time budget so the intelligence response is never delayed,
* a negative cache so a provider outage does not hammer the endpoint.

Nothing here invents content: a text is only reported as translated when the
provider returned a non-empty result. When translation is unavailable the call
sites keep the original title.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import difflib
import json
import os
import re
import threading
import time
from typing import Any, Iterable
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
TRANSLATE_ENDPOINT = "https://translate.googleapis.com/translate_a/single"
SUPPORTED_TARGETS = {"ko", "en", "ja"}
MAX_TEXT_LENGTH = 240
MAX_BATCH = 25
MAX_PARALLEL_REQUESTS = 6

_CACHE_TTL_SECONDS = 6 * 60 * 60
_FAILURE_TTL_SECONDS = 20
_CACHE_MAX_ENTRIES = 2000

_CACHE: dict[tuple[str, str], tuple[float, str | None]] = {}
_CACHE_LOCK = threading.Lock()


def translation_enabled() -> bool:
    """The provider can be switched off for offline/air-gapped deployments."""
    return os.getenv("NEXUS_TRANSLATION_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}


def has_hangul(value: Any) -> bool:
    return bool(HANGUL.search(str(value or "")))


def needs_korean_translation(value: Any) -> bool:
    """True when a live title is displayable text that is not already Korean."""
    text = str(value or "").strip()
    if not text or has_hangul(text):
        return False
    # Pure numbers/dates/symbols are not natural-language titles.
    return bool(re.search(r"[^\W\d_]", text, re.UNICODE))


KANA = re.compile(r"[\u3040-\u30ff]")


def needs_translation(value: Any, target: str = "ko") -> bool:
    """True when ``value`` is natural-language text that may not be in ``target``.

    Korean keeps the original Hangul rule. For English/Japanese any lettered
    text is sent (the provider auto-detects and returns it unchanged when it is
    already in the target language), except Japanese text that already has kana.
    """
    if target == "ko":
        return needs_korean_translation(value)
    text = str(value or "").strip()
    if not text or not re.search(r"[^\W\d_]", text, re.UNICODE):
        return False
    if target == "ja" and KANA.search(text):
        return False
    return True


def _cache_get(target: str, text: str) -> tuple[bool, str | None]:
    key = (target, text.casefold())
    now = time.monotonic()
    with _CACHE_LOCK:
        entry = _CACHE.get(key)
        if not entry:
            return False, None
        expires_at, value = entry
        if expires_at <= now:
            _CACHE.pop(key, None)
            return False, None
        return True, value


def _cache_put(target: str, text: str, value: str | None) -> None:
    key = (target, text.casefold())
    ttl = _CACHE_TTL_SECONDS if value else _FAILURE_TTL_SECONDS
    with _CACHE_LOCK:
        if len(_CACHE) >= _CACHE_MAX_ENTRIES:
            # Drop expired entries first, then the oldest half.
            now = time.monotonic()
            for stale in [k for k, (exp, _) in _CACHE.items() if exp <= now]:
                _CACHE.pop(stale, None)
            if len(_CACHE) >= _CACHE_MAX_ENTRIES:
                for stale in list(_CACHE)[: _CACHE_MAX_ENTRIES // 2]:
                    _CACHE.pop(stale, None)
        _CACHE[key] = (time.monotonic() + ttl, value)


def clear_cache() -> None:
    with _CACHE_LOCK:
        _CACHE.clear()


def _parse_response(payload: bytes) -> str | None:
    """Google gtx returns [[["translated", "source", ...], ...], ...]."""
    try:
        data = json.loads(payload.decode("utf-8", "replace"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(data, list) or not data or not isinstance(data[0], list):
        return None
    pieces = []
    for segment in data[0]:
        if isinstance(segment, list) and segment and isinstance(segment[0], str):
            pieces.append(segment[0])
    text = "".join(pieces).strip().replace("#반바지", "#쇼츠")  # "#shorts" is a format here, not clothes
    return text or None


def _request_translation(text: str, target: str, timeout: float) -> str | None:
    query = urlencode({"client": "gtx", "sl": "auto", "tl": target, "dt": "t", "q": text})
    request = Request(
        f"{TRANSLATE_ENDPOINT}?{query}",
        headers={"User-Agent": "NEXUS-Trend-Translator/1.0", "Accept": "application/json"},
    )
    with urlopen(request, timeout=max(0.2, timeout)) as response:  # noqa: S310 - fixed https endpoint
        return _parse_response(response.read())


_SEGMENT_SPLIT = re.compile(r"(\s*[|\uff5c]\s*|:\s+|\s*[()\uff08\uff09]\s*)")
_MAX_SEGMENTS = 6


def _mostly_unchanged(source: str, value: str | None) -> bool:
    if not value:
        return False
    return difflib.SequenceMatcher(None, source.casefold(), value.casefold()).ratio() >= 0.85


def _refine_with_segments(source: str, value: str | None, target: str, deadline: float) -> str | None:
    """Retry long "Song (Lyrical)|Artist, Artist" style titles piece by piece.

    The provider often returns such a title unchanged (it detects the wrong
    language because of the names). Translating each piece separately lets the
    real words be translated while names stay as they are. Only used when the
    first result is nearly identical to the source; otherwise ``value`` is kept.
    """
    if not _mostly_unchanged(source, value):
        return value
    parts = _SEGMENT_SPLIT.split(source)
    if len(parts) < 3:
        return value
    out: list[str] = []
    changed = False
    used = 0
    for part in parts:
        text = part.strip()
        if _SEGMENT_SPLIT.fullmatch(part) or len(text) < 3 or (text.isupper() and len(text) <= 14) or not re.search(r"[^\W\d_]", text, re.UNICODE) or used >= _MAX_SEGMENTS:
            out.append(part)
            continue
        remaining = deadline - time.monotonic()
        if remaining <= 0.2:
            out.append(part)
            continue
        used += 1
        try:
            piece = _request_translation(text, target, min(0.8, remaining))
        except Exception:  # noqa: BLE001 - fail-open: keep the original piece
            piece = None
        if piece and piece.casefold() != text.casefold():
            changed = True
            out.append(piece)
        else:
            out.append(part)
    refined = "".join(out).strip()
    return refined if changed and refined else value


def translate_text(text: str, target: str = "ko", timeout: float = 1.2) -> str | None:
    """Translate one short text. Returns None when the provider failed."""
    source = str(text or "").strip()[:MAX_TEXT_LENGTH]
    if not source or target not in SUPPORTED_TARGETS:
        return None
    cached, value = _cache_get(target, source)
    if cached:
        return value
    if not translation_enabled():
        return None
    try:
        value = _request_translation(source, target, timeout)
        value = _refine_with_segments(source, value, target, time.monotonic() + 2.0)
    except Exception:  # noqa: BLE001 - provider/network failures must stay fail-open
        value = None
    _cache_put(target, source, value)
    return value


def _result_item(source: str, value: str | None, reason: str = "provider_unavailable") -> dict[str, Any]:
    if value:
        return {"source": source, "text": value, "translated": True, "reason": "translated"}
    return {"source": source, "text": None, "translated": False, "reason": reason}


def translate_texts(
    texts: Iterable[str],
    target: str = "ko",
    *,
    budget_seconds: float = 1.5,
    max_items: int = MAX_BATCH,
) -> list[dict[str, Any]]:
    """Translate up to ``max_items`` short texts inside one shared time budget.

    Uncached texts are sent to the provider with a small bounded worker pool so a
    larger batch (up to ``MAX_BATCH``) still finishes inside the time the
    dashboard waits for. Order and response shape are unchanged.
    """
    sources: list[str] = []
    seen: set[str] = set()
    for raw in texts:
        if len(sources) >= max_items:
            break
        source = str(raw or "").strip()[:MAX_TEXT_LENGTH]
        if not source or source.casefold() in seen:
            continue
        seen.add(source.casefold())
        sources.append(source)

    results: list[dict[str, Any] | None] = [None] * len(sources)
    pending: list[tuple[int, str]] = []
    enabled = translation_enabled()
    for index, source in enumerate(sources):
        if not needs_translation(source, target):
            results[index] = {"source": source, "text": source, "translated": False, "reason": "already_localized"}
            continue
        cached, value = _cache_get(target, source)
        if cached:
            results[index] = _result_item(source, value)
            continue
        if not enabled:
            results[index] = {"source": source, "text": None, "translated": False, "reason": "provider_unavailable"}
            continue
        pending.append((index, source))

    if pending:
        deadline = time.monotonic() + max(0.1, budget_seconds)

        def translate_pending(entry: tuple[int, str]) -> tuple[int, str, str | None, str]:
            index, source = entry
            remaining = deadline - time.monotonic()
            if remaining <= 0.15:
                return index, source, None, "budget_exhausted"
            try:
                value = _request_translation(source, target, min(2.0, remaining))
                value = _refine_with_segments(source, value, target, deadline)
            except Exception:  # noqa: BLE001
                value = None
            _cache_put(target, source, value)
            return index, source, value, ("translated" if value else "provider_unavailable")

        workers = min(MAX_PARALLEL_REQUESTS, len(pending))
        if workers <= 1:
            outcomes = [translate_pending(pending[0])]
        else:
            with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="nexus-translate") as pool:
                outcomes = list(pool.map(translate_pending, pending))
        for index, source, value, reason in outcomes:
            results[index] = _result_item(source, value, reason)

    return [item for item in results if item is not None]


def enrich_snapshot(
    snapshot: dict[str, Any],
    *,
    target: str = "ko",
    budget_seconds: float = 1.5,
    max_items: int = 6,
) -> dict[str, Any]:
    """Fill ``title_ko`` on non-Korean trends in an intelligence snapshot in place.

    Only the top trends are attempted: the response must stay fast, and the
    dashboard fills anything left over with its own background request.
    """
    if not isinstance(snapshot, dict) or target != "ko":
        return snapshot
    if not translation_enabled():
        return snapshot
    trends = snapshot.get("trends")
    if not isinstance(trends, list) or not trends:
        return snapshot
    candidates = []
    for trend in trends:
        if not isinstance(trend, dict):
            continue
        title = trend.get("topic") or trend.get("title")
        if trend.get("title_ko") or trend.get("topic_ko") or trend.get("localized_title"):
            continue
        if needs_korean_translation(title):
            candidates.append(str(title))
    if not candidates:
        return snapshot
    translated = {
        item["source"]: item["text"]
        for item in translate_texts(candidates, target, budget_seconds=budget_seconds, max_items=max_items)
        if item.get("translated") and item.get("text")
    }
    if not translated:
        return snapshot
    for trend in trends:
        title = str(trend.get("topic") or trend.get("title") or "").strip()
        korean = translated.get(title)
        if korean:
            trend["title_ko"] = korean
            trend["topic_ko"] = korean
    cross_market = snapshot.get("cross_market_topics")
    if isinstance(cross_market, list):
        for topic in cross_market:
            if not isinstance(topic, dict):
                continue
            title = str(topic.get("topic") or "").strip()
            korean = translated.get(title)
            if not korean and needs_korean_translation(title):
                item = translate_texts([title], target, budget_seconds=0.8, max_items=1)
                korean = item[0].get("text") if item and item[0].get("translated") else None
            if korean:
                topic["topic_ko"] = korean
    snapshot["translation"] = {
        "target": target,
        "provider": "google_translate_gtx",
        "translated_count": len(translated),
        "pending_count": max(0, len(candidates) - len(translated)),
    }
    return snapshot
