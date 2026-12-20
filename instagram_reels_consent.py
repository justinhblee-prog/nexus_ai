"""Canonical preview snapshot for per-post Instagram Reels publish consent.

Instagram Reels published through the API are public immediately, so the owner
or admin must review the exact media, destination account, and caption. The
SHA-256 of this snapshot is bound to the durable delivery reservation.
"""
from __future__ import annotations

import hashlib
import json

from instagram_reels_publish import InstagramPublishError, build_reels_caption


INSTAGRAM_REELS_CONSENT_VERSION = "instagram-reels-v1"


class InstagramReelsConsentError(ValueError):
    pass


def build_instagram_reels_consent_snapshot(
    variant: dict,
    destination_connection_id: str | None = None,
    reviewed_copy: dict | None = None,
) -> dict:
    if not isinstance(variant, dict) or variant.get("platform_id") != "instagram":
        raise InstagramReelsConsentError("Only Instagram platform variants can be published")
    if variant.get("status") != "approved":
        raise InstagramReelsConsentError("Instagram variant must have final human approval")
    variant_id = variant.get("variant_id")
    storage_key = variant.get("storage_key")
    metadata = variant.get("metadata")
    content = metadata.get("content") if isinstance(metadata, dict) else None
    if not isinstance(variant_id, str) or not variant_id:
        raise InstagramReelsConsentError("Instagram variant identity is missing")
    if not isinstance(storage_key, str) or not storage_key.endswith(".mp4"):
        raise InstagramReelsConsentError("Instagram Reels require a rendered MP4")
    if not isinstance(content, dict):
        raise InstagramReelsConsentError("Instagram editable content is unavailable")
    reviewed = reviewed_copy if isinstance(reviewed_copy, dict) else {}
    title = content.get("title") or ""
    description = reviewed.get("description", content.get("description") or title)
    hashtags = reviewed.get("hashtags", content.get("hashtags") or [])
    if not isinstance(description, str) or not isinstance(hashtags, list):
        raise InstagramReelsConsentError("Instagram editable content is malformed")
    if any(not isinstance(tag, str) or len(tag.strip().lstrip("#")) > 64 for tag in hashtags):
        raise InstagramReelsConsentError("Instagram hashtag is malformed or too long")
    try:
        caption = build_reels_caption(description, hashtags)
    except InstagramPublishError as exc:
        raise InstagramReelsConsentError(str(exc)) from exc
    if not caption:
        raise InstagramReelsConsentError("Instagram caption is empty")
    clean_tags, seen = [], set()
    for tag in hashtags:
        clean = tag.strip().lstrip("#").strip()
        if clean and clean.casefold() not in seen:
            seen.add(clean.casefold())
            clean_tags.append(clean)
    if destination_connection_id is not None and (
        not isinstance(destination_connection_id, str) or not destination_connection_id.strip()
    ):
        raise InstagramReelsConsentError("Instagram destination account identity is invalid")
    snapshot = {
        "variant_id": variant_id,
        "destination_connection_id": destination_connection_id,
        "platform_id": "instagram",
        "storage_key": storage_key,
        "locale": variant.get("locale"),
        "title": str(title).strip()[:150],
        "description": description.strip(),
        "hashtags": clean_tags,
        "caption": caption,
        "visibility": "public",
    }
    canonical = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {
        **snapshot,
        "content_sha256": hashlib.sha256(canonical).hexdigest(),
        "consent_version": INSTAGRAM_REELS_CONSENT_VERSION,
    }
