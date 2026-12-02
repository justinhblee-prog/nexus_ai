"""Canonical preview snapshot for per-transfer TikTok creator consent."""
from __future__ import annotations

import hashlib
import json


TIKTOK_INBOX_CONSENT_VERSION = "tiktok-inbox-v1"


class TikTokInboxConsentError(ValueError):
    pass


def build_tiktok_inbox_consent_snapshot(variant: dict, destination_connection_id: str | None = None, reviewed_copy: dict | None = None) -> dict:
    """Build the exact editable copy/media identity a creator must review before transfer."""
    if not isinstance(variant, dict) or variant.get("platform_id") != "tiktok":
        raise TikTokInboxConsentError("Only TikTok platform variants can be transferred")
    if variant.get("status") != "approved":
        raise TikTokInboxConsentError("TikTok variant must have final human approval")
    variant_id = variant.get("variant_id")
    storage_key = variant.get("storage_key")
    metadata = variant.get("metadata")
    content = metadata.get("content") if isinstance(metadata, dict) else None
    if not isinstance(variant_id, str) or not variant_id:
        raise TikTokInboxConsentError("TikTok variant identity is missing")
    if not isinstance(storage_key, str) or not storage_key:
        raise TikTokInboxConsentError("TikTok private media identity is missing")
    if not isinstance(content, dict):
        raise TikTokInboxConsentError("TikTok editable content is unavailable")
    reviewed = reviewed_copy if isinstance(reviewed_copy, dict) else {}
    title = reviewed.get("title", content.get("title"))
    description = reviewed.get("description", content.get("description") or "")
    hashtags = reviewed.get("hashtags", content.get("hashtags") or [])
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 150:
        raise TikTokInboxConsentError("TikTok title is unavailable or exceeds the editable limit")
    if not isinstance(description, str) or len(description) > 2200 or not isinstance(hashtags, list):
        raise TikTokInboxConsentError("TikTok editable content is malformed or exceeds the platform limit")
    clean_hashtags = []
    seen_tags = set()
    for tag in hashtags:
        if not isinstance(tag, str) or not tag.strip():
            raise TikTokInboxConsentError("TikTok hashtag list is malformed")
        normalized = tag.strip().lstrip("#").strip()
        if not normalized or len(normalized) > 64:
            raise TikTokInboxConsentError("TikTok hashtag is empty or exceeds the editable limit")
        if normalized.casefold() not in seen_tags:
            clean_hashtags.append(normalized)
            seen_tags.add(normalized.casefold())
    if len(clean_hashtags) > 10:
        raise TikTokInboxConsentError("TikTok hashtag count exceeds the editable limit")

    if destination_connection_id is not None and (
        not isinstance(destination_connection_id, str) or not destination_connection_id.strip()
    ):
        raise TikTokInboxConsentError("TikTok destination account identity is invalid")

    snapshot = {
        "variant_id": variant_id,
        "destination_connection_id": destination_connection_id,
        "platform_id": "tiktok",
        "storage_key": storage_key,
        "locale": variant.get("locale"),
        "title": title.strip(),
        "description": description.strip(),
        "hashtags": clean_hashtags,
    }
    canonical = json.dumps(
        snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return {
        **snapshot,
        "content_sha256": hashlib.sha256(canonical).hexdigest(),
        "consent_version": TIKTOK_INBOX_CONSENT_VERSION,
    }
