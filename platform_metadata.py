"""Deterministic, review-only metadata formatting for supported destinations."""

import re

PLATFORM_LIMITS = {
    "YouTube Shorts": {"title": 100, "caption": 5000, "hashtags": 3},
    "TikTok": {"title": 150, "caption": 2200, "hashtags": 4},
    "Instagram Reels": {"title": 125, "caption": 2200, "hashtags": 5},
    "Facebook Reels": {"title": 255, "caption": 5000, "hashtags": 3},
    "LinkedIn": {"title": 200, "caption": 3000, "hashtags": 3},
}
PLATFORM_DELIVERY_POLICIES = {
    "YouTube Shorts": {
        "adapter_status": "private_upload_adapter_available",
        "delivery_policy": "private_only_after_human_approval",
    },
    "TikTok": {
        "adapter_status": "owner_initiated_action_required",
        "delivery_policy": "creator_inbox_with_per_send_owner_consent",
    },
    "Instagram Reels": {
        "adapter_status": "not_implemented",
        "delivery_policy": "manual_review_only",
    },
    "Facebook Reels": {
        "adapter_status": "not_implemented",
        "delivery_policy": "manual_review_only",
    },
    "LinkedIn": {
        "adapter_status": "not_implemented",
        "delivery_policy": "manual_review_only",
    },
}
PLATFORM_TAGS = {
    "YouTube Shorts": ["Shorts", "AI", "정보"],
    "TikTok": ["AI", "테크", "정보"],
    "Instagram Reels": ["AI", "테크", "릴스", "정보"],
    "Facebook Reels": ["AI", "테크", "정보"],
    "LinkedIn": ["AI", "Technology", "Insights"],
}


def build_platform_metadata(platform, title, script):
    """Build bounded metadata; this function never uploads or approves content."""
    if platform not in PLATFORM_LIMITS:
        raise ValueError(f"unsupported_platform:{platform}")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title_required")
    if not isinstance(script, str) or not script.strip():
        raise ValueError("script_required")

    limits = PLATFORM_LIMITS[platform]
    clean_title = re.sub(r"\s+", " ", title).strip()
    clean_script = re.sub(r"\s+", " ", script).strip()
    caption = f"{clean_title}\n\n{clean_script}"
    tags = [f"#{tag}" for tag in PLATFORM_TAGS[platform][: limits["hashtags"]]]
    suffix = " " + " ".join(tags)
    caption = caption[: max(0, limits["caption"] - len(suffix))].rstrip() + suffix
    return {
        "platform": platform,
        **PLATFORM_DELIVERY_POLICIES[platform],
        "title": clean_title[: limits["title"]],
        "caption": caption,
        "hashtags": tags,
        "character_limits": dict(limits),
        "review_required": True,
        "publish_authorized": False,
        "upload_authorized": False,
        "policy_note": "Draft metadata only; human review and platform-specific authorization are required.",
    }
