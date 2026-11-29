"""Daily hybrid content planning for NEXUS.

This module plans production volume only. It does not enqueue, render, approve,
or publish jobs; those side effects remain behind the existing workflow guards.
"""
from __future__ import annotations

from collections.abc import Iterable


def build_daily_production_plan(
    site_ids: Iterable[str],
    *,
    total_target: int = 30,
    minimum_per_site: int = 5,
    original_share: float = 0.5,
) -> dict:
    """Return a deterministic daily target with original and adapted content.

    The total target expands when the configured site minimum requires it:
    max(total_target, site_count * minimum_per_site). Site allocations are
    balanced, and the content mix remains configurable rather than hard-coded.
    """
    sites = [str(site).strip() for site in site_ids]
    if not sites or any(not site for site in sites):
        raise ValueError("at least one non-empty site_id is required")
    if len(set(sites)) != len(sites):
        raise ValueError("site_ids must be unique")
    if isinstance(total_target, bool) or not isinstance(total_target, int) or total_target < 2:
        raise ValueError("total_target must be an integer >= 2")
    if isinstance(minimum_per_site, bool) or not isinstance(minimum_per_site, int) or minimum_per_site < 1:
        raise ValueError("minimum_per_site must be an integer >= 1")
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
    original_count = round(daily_target * float(original_share))
    original_count = max(1, min(daily_target - 1, original_count))

    return {
        "daily_target": daily_target,
        "configured_target": total_target,
        "minimum_per_site": minimum_per_site,
        "site_count": site_count,
        "original_share": float(original_share),
        "original_content_count": original_count,
        "adapted_variant_count": daily_target - original_count,
        "site_targets": per_site,
        "site_minimums_satisfied": all(
            count >= minimum_per_site for count in per_site.values()
        ),
        "execution_status": "plan_only",
        "publishing_status": "requires_human_approval",
    }
