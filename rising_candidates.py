"""Videos that are NOT on any chart yet: the group a "what will rise" question needs.

The category charts only show videos that already succeeded, so nothing learned from them alone can say
what a video looks like BEFORE it rises. Two samples fill that gap, and the ones that never rise are
kept too, because without them there is nothing to compare with:

  new_upload     the newest short uploads per country and field (search.list, newest first)
  channel_watch  new uploads of small channels that were on a chart at least once

Cost: search.list has its own free bucket of 100 calls a day (YouTube quota page, 2026); everything else
costs 1 unit a call. Nothing here writes to a database.
"""
from __future__ import annotations

import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from statistics import median

import requests

import youtube_shorts_discovery as yt
from youtube_category_discovery import WIDE_CATEGORIES

PLAYLIST_URL = "https://www.googleapis.com/youtube/v3/playlistItems"
SEARCHES_PER_RUN = 12
CHANNELS_PER_RUN = 300
SMALL_CHANNEL = 100_000
NEW_UPLOAD_HOURS = 3
CHANNEL_UPLOAD_HOURS = 24
BASELINE_MIN = 3  # fewer earlier uploads than this is not a baseline
WORKERS = 8
_ID = re.compile(r"[A-Za-z0-9_-]{11}")
_CHANNEL = re.compile(r"UC[A-Za-z0-9_-]{22}")
_DURATION = re.compile(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")


def enabled() -> bool:
    return os.getenv("NEXUS_YOUTUBE_CANDIDATES_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}


def _get(url, params, key):
    """(items, error). A failed call costs its share of the sample and never stops the collection."""
    try:
        response = requests.get(url, params={**params, "key": key}, timeout=yt.REQUEST_TIMEOUT)
        response.raise_for_status()
        items = response.json().get("items")
        return (items if isinstance(items, list) else []), None
    except (requests.RequestException, ValueError, AttributeError) as exc:
        return [], yt.provider_error_reason(exc)


def _seconds(value):
    match = _DURATION.fullmatch(str(value or ""))
    if not match or not any(match.groups()):
        return None
    days, hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def search_jobs(markets, rotation, calls):
    """Walk through every country and field pair in an order that changes both at each step."""
    markets, fields = list(dict.fromkeys(markets)), list(WIDE_CATEGORIES)
    total = len(markets) * len(fields)
    return [(markets[n % len(markets)], fields[(n + n // len(markets)) % len(fields)])
            for n in ((int(rotation) + step) % total for step in range(min(calls, total)))] if total else []


def newest_uploads(jobs, *, key, now):
    """{video id: country searched}, calls made, errors. Newest first, so popularity does not decide who is in."""
    after = (now - timedelta(hours=NEW_UPLOAD_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    found, errors, calls = {}, {}, 0
    for market, category in jobs:
        calls += 1
        items, error = _get(yt.SEARCH_URL, {
            "part": "id", "type": "video", "order": "date", "videoDuration": "short", "maxResults": 50,
            "regionCode": market, "videoCategoryId": category, "publishedAfter": after}, key)
        if error:
            errors[error] = errors.get(error, 0) + 1
            if error.endswith(("_403", "_429")):  # the bucket is empty: asking again only wastes calls
                break
        for item in items:
            video_id = str((item.get("id") or {}).get("videoId") or "")
            if _ID.fullmatch(video_id):
                found.setdefault(video_id, market)
    return found, calls, errors


def channel_uploads(channel_ids, *, key):
    """{channel: its latest video ids}. The uploads list of channel UCx is playlist UUx."""
    ids = [value for value in dict.fromkeys(channel_ids) if _CHANNEL.fullmatch(str(value))]

    def one(channel):
        items, error = _get(PLAYLIST_URL, {"part": "contentDetails", "playlistId": "UU" + channel[2:], "maxResults": 12}, key)
        return channel, [str((item.get("contentDetails") or {}).get("videoId") or "") for item in items], error

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        answers = list(pool.map(one, ids))
    for _ in ids:
        yt._quota_add(1)
    return {channel: [v for v in videos if _ID.fullmatch(v)] for channel, videos, error in answers if not error}, \
        sum(bool(error) for _, _, error in answers)


def video_details(video_ids, *, key):
    """{id: row} for public videos, 50 ids a unit. Hidden view counts and deleted videos are simply absent."""
    ids = [value for value in dict.fromkeys(video_ids) if _ID.fullmatch(str(value))]
    rows = {}
    for start in range(0, len(ids), 50):
        yt._quota_add(1)
        items, _ = _get(yt.API_URL, {"part": "snippet,statistics,contentDetails", "id": ",".join(ids[start:start + 50]), "maxResults": 50}, key)
        for item in items:
            snippet = item.get("snippet") or {}
            views = str((item.get("statistics") or {}).get("viewCount") or "")
            title = str(snippet.get("title") or "").replace("\x00", "").strip()[:240]
            published = yt._parse_published_at(snippet.get("publishedAt"))
            if not (views.isdigit() and title and published) or snippet.get("liveBroadcastContent") in ("live", "upcoming"):
                continue
            category = str(snippet.get("categoryId") or "")
            channel = str(snippet.get("channelId") or "")
            rows[item["id"]] = {
                "video_id": item["id"], "title": title, "published_at": published, "views": int(views),
                # One malformed row must not roll back the whole save transaction.
                "category_id": category if re.fullmatch(r"[0-9]{1,4}", category) else None,
                "channel_id": channel if _CHANNEL.fullmatch(channel) else None,
                "duration_seconds": _seconds((item.get("contentDetails") or {}).get("duration")) or None,
                "music": yt.is_auto_music_topic(snippet.get("channelTitle"), category),
            }
    return rows


def collect(markets, channels, *, known=(), rotation=0, searches=SEARCHES_PER_RUN, api_key=None, now=None):
    """Return (candidates, channel baselines, counts). ``known`` are ids already stored or already on a chart."""
    key = (api_key if api_key is not None else os.getenv("NEXUS_YOUTUBE_DATA_API_KEY", "")).strip()
    now = now or datetime.now(timezone.utc)
    if not key:
        return [], {}, {"error": "missing_api_key"}
    known = set(known)
    found, calls, errors = newest_uploads(search_jobs(markets, rotation, searches), key=key, now=now)
    lists, failed = channel_uploads(channels, key=key)
    details = video_details([*found, *(v for videos in lists.values() for v in videos)], key=key)

    baselines, watched = {}, {}
    for channel, videos in lists.items():
        rows = [details[v] for v in videos if v in details]
        # a normal video of this channel: uploads that had at least two days to collect views
        settled = [row["views"] for row in rows if now - row["published_at"] >= timedelta(hours=48)]
        baselines[channel] = round(median(settled)) if len(settled) >= BASELINE_MIN else None
        for row in rows:
            if now - row["published_at"] <= timedelta(hours=CHANNEL_UPLOAD_HOURS):
                watched[row["video_id"]] = channel

    picked, skipped = [], {"known": 0, "music_or_news": 0, "gone": 0}
    for video_id in dict.fromkeys([*watched, *found]):
        row = details.get(video_id)
        if row is None:
            skipped["gone"] += 1
        elif video_id in known:
            skipped["known"] += 1
        elif row["music"] or row["category_id"] in ("10", "25"):
            skipped["music_or_news"] += 1
        else:
            picked.append({**{k: v for k, v in row.items() if k != "music"}, "published_at": row["published_at"].isoformat(),
                           "source": "channel_watch" if video_id in watched else "new_upload", "region": found.get(video_id),
                           "channel_median": baselines.get(row["channel_id"])})
    subscribers = yt.fetch_channel_subscriber_counts([row["channel_id"] for row in picked], api_key=key)
    for row in picked:
        row["subscriber_count"] = subscribers.get(row["channel_id"])
    by = lambda source: [row for row in picked if row["source"] == source]  # noqa: E731
    share = lambda rows, floor: sum(row["views"] >= floor for row in rows)  # noqa: E731
    counts = {
        "search_calls": calls, "search_errors": errors, "search_ids": len(found), "channels_read": len(lists), "channels_failed": failed,
        "channels_with_baseline": sum(value is not None for value in baselines.values()), "skipped": skipped, "candidates": len(picked),
        **{source: {"videos": len(by(source)), "views_100": share(by(source), 100), "views_1k": share(by(source), 1000),
                    "views_10k": share(by(source), 10000)} for source in ("new_upload", "channel_watch")},
    }
    return picked, baselines, counts


def dry_run(markets, chart_videos, *, searches=20, channels=300):
    """Counts only, for the workflow's dry_run step: what would one run find? Nothing is stored."""
    small = [v["channel_id"] for v in chart_videos if v.get("channel_id") and (v.get("subscriber_count") or SMALL_CHANNEL) < SMALL_CHANNEL]
    rows, _, counts = collect(markets, list(dict.fromkeys(small))[:channels], known={v["video_id"] for v in chart_videos}, searches=searches)
    instant = datetime.now(timezone.utc)
    ages = sorted((instant - datetime.fromisoformat(row["published_at"])).total_seconds() / 3600 for row in rows)
    return {**counts, "small_channels_on_charts": len(set(small)), "median_age_hours": round(median(ages), 1) if ages else None}
