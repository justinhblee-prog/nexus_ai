"""Response-budget allocation for on-demand public trend fallbacks.

The shared 100-row response budget is split across every market that has no
fresh shared signal, so one busy market can never crowd the others out. Within
a market budget, video sources (YouTube most-popular, TikTok, Instagram) must
not disappear behind a long list of search/news rank-1 rows: a minimum share of
the budget is reserved for them while the remaining slots still follow the
provider rank order.
"""

VIDEO_SOURCE_HINTS = ("youtube", "youtu.be", "tiktok", "instagram", "reels")
# 2026-12-19 collector upgrade: video/Shorts share raised from 20% to 38%.
DEFAULT_VIDEO_MIN_SHARE = 0.38


def _clamp_share(value, default=DEFAULT_VIDEO_MIN_SHARE):
    try:
        share = float(value)
    except (TypeError, ValueError):
        share = default
    if share < 0:
        return 0.0
    return min(share, 1.0)


def trend_fallback_is_video_item(item):
    """Return True when a fallback row came from a short-form video source."""
    if not isinstance(item, dict):
        return False
    text = " ".join(
        str(item.get(key) or "")
        for key in ("source_name", "source", "source_url", "url")
    ).casefold()
    return any(hint in text for hint in VIDEO_SOURCE_HINTS)


def trend_fallback_region_limits(regions, total_limit=100, per_market_limit=25):
    """Allocate a bounded response budget fairly across missing configured markets."""
    ordered = sorted({str(region).upper() for region in regions if region})
    if not ordered or total_limit <= 0 or per_market_limit <= 0:
        return {}
    base = min(per_market_limit, total_limit // len(ordered))
    extra = 0 if base >= per_market_limit else total_limit - base * len(ordered)
    return {
        region: base + (1 if index < extra else 0)
        for index, region in enumerate(ordered)
    }


def _fallback_rank_key(item):
    """Provider rank first, then topic text — deterministic and independent of input order."""
    try:
        rank = int(item.get("rank_no") or item.get("source_rank") or 10**9)
    except (TypeError, ValueError):
        rank = 10**9
    return (rank, str(item.get("topic") or "").casefold())


def allocate_trend_fallback_items(
    fallback_by_region,
    total_limit=100,
    per_market_limit=25,
    video_min_share=DEFAULT_VIDEO_MIN_SHARE,
):
    """Pick fallback rows within the total response budget.

    Every region first receives its fair share (``trend_fallback_region_limits``)
    and up to ``video_min_share`` of that share is reserved for video rows so a
    YouTube video at rank 3 is not pushed out by search/news rows at rank 1.
    When the reserved video slots across all regions still fall below the global
    minimum (``total_limit * video_min_share``), remaining seats are handed to
    regions that have more collected videos to show.  Chosen rows keep their
    provider rank order inside each region; the returned list contains at most
    ``total_limit`` items (the sum of the per-region budgets).
    """
    if not isinstance(fallback_by_region, dict) or not fallback_by_region:
        return []
    regions = sorted(
        str(region).upper()
        for region, rows in fallback_by_region.items()
        if region and isinstance(rows, (list, tuple))
    )
    if not regions:
        return []
    share = _clamp_share(video_min_share)
    limits = trend_fallback_region_limits(regions, total_limit, per_market_limit)
    if not limits:
        return []

    ranked = {}
    video_indices = {}
    other_indices = {}
    for region in regions:
        rows = list(fallback_by_region.get(region) or fallback_by_region.get(region.lower()) or [])
        ranked[region] = sorted(
            (row for row in rows if isinstance(row, dict)), key=_fallback_rank_key
        )
        video_indices[region] = [
            index for index, row in enumerate(ranked[region]) if trend_fallback_is_video_item(row)
        ]
        other_indices[region] = [
            index for index, row in enumerate(ranked[region]) if not trend_fallback_is_video_item(row)
        ]

    video_count = {region: 0 for region in regions}
    other_count = {region: 0 for region in regions}
    budget_total = 0
    for region in regions:
        budget = limits.get(region, 0)
        if budget <= 0:
            continue
        budget_total += budget
        available_videos = len(video_indices[region])
        available_others = len(other_indices[region])
        # Reserve a video share inside the market budget (at least one seat when
        # the market has more than one seat and a video was actually collected).
        reserve = 0
        if available_videos and budget > 1 and share > 0:
            reserve = max(1, min(available_videos, round(budget * share)))
            if reserve == 0:
                reserve = 1
        take_video = min(available_videos, reserve)
        take_other = min(available_others, budget - take_video)
        # Fill leftover seats from whichever side still has rows.
        take_video = min(available_videos, take_video + (budget - take_video - take_other))
        video_count[region] = take_video
        other_count[region] = take_other

    total_videos_available = sum(len(video_indices[region]) for region in regions)
    target_videos = 0
    if share > 0 and budget_total:
        target_videos = min(total_videos_available, max(1, round(budget_total * share)))
    current_videos = sum(video_count.values())
    # Global top-up: swap a non-video seat for an unused video in the same market
    # until the overall video minimum is met or no market has capacity left.
    while current_videos < target_videos:
        progressed = False
        for region in regions:
            if current_videos >= target_videos:
                break
            if (video_count[region] < len(video_indices[region])
                    and other_count[region] > 0
                    and video_count[region] + other_count[region] > 0):
                other_count[region] -= 1
                video_count[region] += 1
                current_videos += 1
                progressed = True
        if not progressed:
            break

    selected = []
    for region in regions:
        chosen = sorted(
            video_indices[region][:video_count[region]]
            + other_indices[region][:other_count[region]]
        )
        selected.extend(ranked[region][index] for index in chosen)
    return selected[:budget_total]
