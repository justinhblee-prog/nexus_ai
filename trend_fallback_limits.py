def _trend_fallback_region_limits(regions, total_limit=100, per_market_limit=25):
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


