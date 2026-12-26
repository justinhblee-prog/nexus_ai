#!/usr/bin/env python3
"""Print the latest fast-rising Top 10 from collected trend rows as JSON.

Input is a collection result: a JSON list of rows, or an object holding one
under ``items`` / ``trends`` / ``results`` / ``rows`` / ``data`` (e.g. a
social snapshot). Rows are the dicts produced by ``youtube_shorts_discovery``
(and compatible sources): ``source_url``, ``duration_seconds``,
``published_at``, ``views``, ``velocity_score``, ``subscriber_count``,
``outlier_ratio``, ``is_auto_music_topic``, ``outlier_eligible`` and
``track``/``search_track`` are read when present, and the velocity score is
recomputed from views + publish time when missing.

Ranking: ``--sort velocity`` (default, views/hour) or ``--sort outlier``
(views / subscribers). YouTube Music auto-generated "- Topic" channels and
Music-category rows (``is_auto_music_topic``) are noise for Outlier scores
(422 subscribers / 830k views), so they are excluded from the Top 10 by
default; their raw subscriber_count and outlier_ratio stay on the row and
``--include-auto-music-topic`` ranks them anyway for inspection.

Usage:
    python scripts/trending_top10.py collection.json [--limit 10]
    python scripts/trending_top10.py collection.json --sort outlier
    cat collection.json | python scripts/trending_top10.py

Reusable as a module: ``build_top10(items, limit=10, sort="velocity")`` /
``trending_top10``. No network access: this only ranks rows that were
already collected.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

# Allow importing the collector modules when run as scripts/trending_top10.py.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

try:  # Reuse the collector's exact velocity definition when available.
    from youtube_shorts_discovery import velocity_score_for as _velocity_score_for
except Exception:  # noqa: BLE001 - standalone fallback (same formula)
    def _velocity_score_for(views: Any, published_at: Any, now: datetime | None = None) -> float | None:
        instant = now or datetime.now(timezone.utc)
        if instant.tzinfo is None or instant.utcoffset() is None:
            return None
        if isinstance(views, bool) or not isinstance(published_at, str):
            return None
        try:
            parsed_views = int(str(views).strip())
            published = datetime.fromisoformat(published_at.strip().replace("Z", "+00:00"))
        except (TypeError, ValueError):
            return None
        if parsed_views < 0 or published.tzinfo is None or published.utcoffset() is None:
            return None
        age_hours = max(0.0, (instant - published.astimezone(timezone.utc)).total_seconds() / 3600)
        return round(parsed_views / max(age_hours, 1.0), 2)


def extract_items(payload: Any) -> list[dict[str, Any]]:
    """Pull the row list out of a collection result in any known shape."""
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if isinstance(payload, dict):
        # "items" = shared-trend/radar payloads, "trends" = intelligence
        # snapshot; both now carry velocity/track/format from storage.
        for key in ("items", "trends", "results", "rows", "data"):
            value = payload.get(key)
            if isinstance(value, list):
                return [row for row in value if isinstance(row, dict)]
    return []


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        parsed = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return parsed if parsed >= 0 else None


def _as_float(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        parsed = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    if parsed != parsed or parsed in (float("inf"), float("-inf")) or parsed < 0:
        return None
    return parsed


def _flag(value: Any) -> bool | None:
    """Read a boolean flag that may arrive as bool (JSON/PostgREST) or 0/1 (SQLite)."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    return None


def _row_is_auto_music_topic(row: dict[str, Any]) -> bool:
    flag = _flag(row.get("is_auto_music_topic"))
    if flag is not None:
        return flag
    channel_title = row.get("channel_title")
    if isinstance(channel_title, str) and channel_title.strip().casefold().endswith(" - topic"):
        return True
    category_id = row.get("category_id")
    return category_id is not None and str(category_id).strip() == "10"


def _row_outlier_eligible(
    row: dict[str, Any], outlier_ratio: float | None, is_auto_music_topic: bool,
) -> bool:
    flag = _flag(row.get("outlier_eligible"))
    if flag is not None:
        return flag
    return outlier_ratio is not None and not is_auto_music_topic


def _published_sort_key(value: Any) -> float:
    if not isinstance(value, str):
        return float("-inf")
    try:
        published = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return float("-inf")
    if published.tzinfo is None or published.utcoffset() is None:
        published = published.replace(tzinfo=timezone.utc)
    return published.timestamp()


def _row_velocity(row: dict[str, Any], views: int | None, instant: datetime) -> float | None:
    score = row.get("velocity_score")
    if isinstance(score, bool):
        score = None
    elif isinstance(score, str):
        # Stored rows may round-trip numeric columns as strings.
        try:
            score = float(score.strip())
        except ValueError:
            score = None
    if isinstance(score, (int, float)) and score >= 0 and score == score:
        return float(score)
    return _velocity_score_for(views, row.get("published_at"), instant)


def _entry_sort_key(entry: dict[str, Any], sort_by: str) -> tuple:
    velocity = entry["velocity_score"] if entry["velocity_score"] is not None else float("-inf")
    tail = (
        _published_sort_key(entry["published_at"]),
        entry["views"] if entry["views"] is not None else -1,
    )
    if sort_by == "outlier":
        ratio = entry["outlier_ratio"] if entry["outlier_ratio"] is not None else float("-inf")
        return (ratio, velocity, *tail)
    return (velocity, *tail)


def build_top10(
    items: Iterable[dict[str, Any]] | Any,
    *,
    limit: int = 10,
    now: datetime | None = None,
    sort: str = "velocity",
    include_auto_music_topic: bool = False,
) -> list[dict[str, Any]]:
    """Rank collected rows and return the top ``limit`` as dicts.

    ``sort="velocity"`` (default) orders by views/hour desc, then newest
    publish time, then views.  ``sort="outlier"`` orders by the YouTube
    Outlier score (views / subscribers) desc among rows with an honest
    ratio, then by velocity/publish time/views.

    Rows whose ``is_auto_music_topic`` flag is set ("- Topic" auto channels
    and Music-category videos) are excluded by default because their tiny
    subscriber count produces fake outliers; pass
    ``include_auto_music_topic=True`` to rank them anyway (their raw
    subscriber_count / outlier_ratio stay on every row).

    Rows are de-duplicated by URL (the copy ranked highest by the active
    sort wins).  Each entry carries rank, title, original URL, duration,
    publish time, views, velocity score, subscriber_count, outlier_ratio,
    is_auto_music_topic, outlier_eligible, track and format (plus
    region/source when known).
    """
    rows = extract_items(items) if not isinstance(items, (list, tuple)) else [
        row for row in items if isinstance(row, dict)
    ]
    instant = now or datetime.now(timezone.utc)
    if instant.tzinfo is None or instant.utcoffset() is None:
        instant = instant.replace(tzinfo=timezone.utc)
    try:
        cap = max(0, int(limit))
    except (TypeError, ValueError):
        cap = 10
    sort_by = str(sort or "velocity").strip().lower()
    if sort_by not in ("velocity", "outlier"):
        raise ValueError("sort must be 'velocity' or 'outlier'")

    best_by_url: dict[str, dict[str, Any]] = {}
    anonymous: list[dict[str, Any]] = []
    for row in rows:
        url = str(row.get("source_url") or row.get("url") or "").strip() or None
        views = _as_int(row.get("views", row.get("source_score")))
        outlier_ratio = _as_float(row.get("outlier_ratio"))
        auto_music_topic = _row_is_auto_music_topic(row)
        outlier_eligible = _row_outlier_eligible(row, outlier_ratio, auto_music_topic)
        # Noise guard: auto-generated Topic / Music rows never enter the Top 10
        # unless explicitly requested, and the Outlier ranking only ranks rows
        # that carry an honest ratio.
        if auto_music_topic and not include_auto_music_topic:
            continue
        if sort_by == "outlier" and (
            outlier_ratio is None
            or (not outlier_eligible and not (include_auto_music_topic and auto_music_topic))
        ):
            continue
        entry = {
            "title": str(row.get("topic") or row.get("title") or "").strip() or None,
            "url": url,
            "duration_seconds": _as_int(row.get("duration_seconds")),
            "published_at": row.get("published_at") if isinstance(row.get("published_at"), str) else None,
            "views": views,
            "velocity_score": _row_velocity(row, views, instant),
            "subscriber_count": _as_int(row.get("subscriber_count")),
            "outlier_ratio": outlier_ratio,
            "is_auto_music_topic": auto_music_topic,
            "outlier_eligible": outlier_eligible,
            "track": row.get("track") or row.get("search_track"),
            "format": row.get("format") or row.get("video_format"),
            "region": row.get("region") or row.get("country_code"),
            "source_name": row.get("source_name") or row.get("source"),
        }
        if url is None:
            anonymous.append(entry)
            continue
        existing = best_by_url.get(url)
        if existing is None or (
            _entry_sort_key(entry, sort_by) > _entry_sort_key(existing, sort_by)
        ):
            best_by_url[url] = entry

    ranked = sorted(
        [*best_by_url.values(), *anonymous],
        key=lambda entry: _entry_sort_key(entry, sort_by),
        reverse=True,
    )
    return [
        {"rank": rank, **entry}
        for rank, entry in enumerate(ranked[:cap], start=1)
    ]


# Alias matching the script name, for callers that prefer it.
trending_top10 = build_top10


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Rank collected trend rows and print the fast-rising Top 10 as JSON.",
    )
    parser.add_argument(
        "input", nargs="?", default="-",
        help="collection JSON file, or '-' / omitted to read stdin",
    )
    parser.add_argument("--limit", type=int, default=10, help="rows to print (default 10)")
    parser.add_argument(
        "--sort", choices=("velocity", "outlier"), default="velocity",
        help="ranking key: velocity_score views/hour (default) or outlier_ratio views/subscribers",
    )
    parser.add_argument(
        "--include-auto-music-topic", action="store_true",
        help="include YouTube auto-generated '- Topic' / Music rows the noise guard excludes",
    )
    args = parser.parse_args(argv)

    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        payload = json.loads(text)
    except (OSError, ValueError) as exc:
        print(f"trending_top10: cannot read collection JSON: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(
        build_top10(
            payload, limit=args.limit, sort=args.sort,
            include_auto_music_topic=args.include_auto_music_topic,
        ),
        ensure_ascii=False, indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
