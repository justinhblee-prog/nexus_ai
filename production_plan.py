"""Daily hybrid content planning for NEXUS.

This module plans production volume only. It does not enqueue, render, approve,
or publish jobs; those side effects remain behind the existing workflow guards.
"""
from __future__ import annotations

from collections.abc import Iterable
from math import sqrt


def build_daily_production_plan(
    site_ids: Iterable[str],
    *,
    total_target: int = 30,
    minimum_per_site: int = 5,
    original_share: float | None = None,
) -> dict:
    """Return a deterministic daily target with original and adapted content.

    The total target expands when the configured site minimum requires it:
    max(total_target, site_count * minimum_per_site). Site allocations are
    balanced. When no share override is supplied, the original/adaptation mix
    is derived from the number of destinations; a single destination has no
    cross-platform adaptations. Explicit shares are raised to the minimum
    feasible master count required to cover every destination.
    """
    sites = [str(site).strip() for site in site_ids]
    if not sites or any(not site for site in sites):
        raise ValueError("at least one non-empty site_id is required")
    if len(set(sites)) != len(sites):
        raise ValueError("site_ids must be unique")
    if isinstance(total_target, bool) or not isinstance(total_target, int) or total_target < 1:
        raise ValueError("total_target must be an integer >= 1")
    if isinstance(minimum_per_site, bool) or not isinstance(minimum_per_site, int) or minimum_per_site < 1:
        raise ValueError("minimum_per_site must be an integer >= 1")
    if original_share is not None:
        if isinstance(original_share, bool) or not isinstance(original_share, (int, float)):
            raise ValueError("original_share must be a number between 0.0 and 1.0")
        if not 0.0 < float(original_share) < 1.0:
            raise ValueError("original_share must be greater than 0.0 and less than 1.0")

    site_count = len(sites)
    daily_target = max(total_target, site_count * minimum_per_site)
    base, remainder = divmod(daily_target, site_count)
    per_site = {
        site_id: base + (1 if index < remainder else 0)
        for index, site_id in enumerate(sites)
    }
    minimum_master_count = max(per_site.values())
    if site_count == 1:
        original_count = daily_target
        mix_strategy = "single_destination_original_only"
        requested_share = None if original_share is None else float(original_share)
    elif original_share is None:
        # More destinations increase the leverage of meaningful platform
        # adaptations. Keep enough master jobs to cover every destination once.
        original_count = max(minimum_master_count, round(daily_target / sqrt(site_count)))
        original_count = min(daily_target - 1, original_count)
        mix_strategy = "dynamic_destination_count"
        requested_share = None
    else:
        requested_share = float(original_share)
        requested_count = round(daily_target * requested_share)
        original_count = max(minimum_master_count, requested_count)
        original_count = min(daily_target - 1, original_count)
        mix_strategy = "explicit_share_adjusted_to_feasible_minimum" if original_count != requested_count else "explicit_share"
    actual_share = original_count / daily_target

    return {
        "daily_target": daily_target,
        "configured_target": total_target,
        "minimum_per_site": minimum_per_site,
        "site_count": site_count,
        "original_share": actual_share,
        "requested_original_share": requested_share,
        "mix_strategy": mix_strategy,
        "original_content_count": original_count,
        "adapted_variant_count": daily_target - original_count,
        "site_targets": per_site,
        "site_minimums_satisfied": all(
            count >= minimum_per_site for count in per_site.values()
        ),
        "execution_status": "plan_only",
        "publishing_status": "requires_human_approval",
    }


def allocate_platform_targets(site_targets: dict[str, int], master_job_count: int) -> list[list[str]]:
    """Distribute platform variants over master jobs without duplicate site/job pairs."""
    if not isinstance(site_targets, dict) or not site_targets:
        raise ValueError("site_targets must be a non-empty mapping")
    if isinstance(master_job_count, bool) or not isinstance(master_job_count, int) or master_job_count < 1:
        raise ValueError("master_job_count must be a positive integer")
    sites = list(site_targets)
    if any(not isinstance(site, str) or not site.strip() for site in sites):
        raise ValueError("site target identifiers must be non-empty strings")
    counts = {}
    for site, count in site_targets.items():
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise ValueError("each site target must be a positive integer")
        counts[site] = count
    total = sum(counts.values())
    if max(counts.values()) > master_job_count:
        raise ValueError("a platform cannot receive more than one variant per master job")
    if total < master_job_count or total > master_job_count * len(sites):
        raise ValueError("platform targets cannot be distributed across the planned master jobs")

    jobs: list[list[str]] = [[] for _ in range(master_job_count)]
    cumulative = 0
    for site in sites:
        start = round(cumulative * master_job_count / total) % master_job_count
        for offset in range(counts[site]):
            job_index = (start + offset) % master_job_count
            if site in jobs[job_index]:
                raise ValueError("platform allocation would duplicate a site within one job")
            jobs[job_index].append(site)
        cumulative += counts[site]

    if any(not targets for targets in jobs):
        raise ValueError("every master job must produce at least one platform variant")
    if any(len(targets) > len(sites) for targets in jobs):
        raise ValueError("a master job cannot exceed the selected platform count")
    return jobs


def partition_production_plan(
    plan: dict, *, platform_count: int, max_master_jobs: int = 100
) -> tuple[list[int], list[int]]:
    """Split a valid plan into atomic chunks without reapplying global minima.

    The platform minimum is already satisfied by the parent plan. Chunking
    only preserves at least one adaptation per chunk and the per-job rule
    (at most one variant for each selected platform).
    """
    if not isinstance(plan, dict):
        raise ValueError("plan must be a mapping")
    if isinstance(platform_count, bool) or not isinstance(platform_count, int) or platform_count < 2:
        raise ValueError("platform_count must be an integer >= 2")
    if isinstance(max_master_jobs, bool) or not isinstance(max_master_jobs, int) or max_master_jobs < 1:
        raise ValueError("max_master_jobs must be a positive integer")
    master_count = plan.get("original_content_count")
    total_target = plan.get("daily_target")
    if isinstance(master_count, bool) or not isinstance(master_count, int) or master_count < 1:
        raise ValueError("plan original_content_count must be a positive integer")
    if isinstance(total_target, bool) or not isinstance(total_target, int) or total_target <= master_count:
        raise ValueError("plan must include at least one adapted variant")
    chunk_count = (master_count + max_master_jobs - 1) // max_master_jobs
    sizes = [
        master_count // chunk_count + (1 if index < master_count % chunk_count else 0)
        for index in range(chunk_count)
    ]
    extra = total_target - master_count
    if extra < chunk_count:
        raise ValueError("plan must include at least one adapted variant per atomic chunk")
    capacities = [size * (platform_count - 1) for size in sizes]
    if extra > sum(capacities):
        raise ValueError("platform variants exceed the selected-platform capacity")
    base, remainder = divmod(extra, chunk_count)
    extras = [min(capacity, base + (1 if index < remainder else 0))
              for index, capacity in enumerate(capacities)]
    remaining = extra - sum(extras)
    for index, capacity in enumerate(capacities):
        if remaining <= 0:
            break
        addition = min(remaining, capacity - extras[index])
        extras[index] += addition
        remaining -= addition
    if remaining:
        raise ValueError("platform variants cannot be distributed across atomic chunks")
    targets = [size + count for size, count in zip(sizes, extras)]
    return sizes, targets
