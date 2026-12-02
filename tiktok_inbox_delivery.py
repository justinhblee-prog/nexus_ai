"""Durable orchestration for TikTok creator-inbox delivery.

This module is deliberately not wired into the hosted render worker. A caller
must first complete creator consent, resolve the encrypted provider credential,
and supply a verified private-media URL. Every transfer remains inbox-only.
"""
from __future__ import annotations

from tiktok_inbox_upload import (
    TikTokPublishError,
    fetch_inbox_upload_status,
    upload_video_to_inbox_from_url,
)


class TikTokInboxDeliveryError(RuntimeError):
    pass


def deliver_approved_variant_to_tiktok_inbox(
    admin,
    *,
    variant_id: str,
    idempotency_key: str,
    access_token: str,
    granted_scopes,
    video_url: str,
    verified_url_prefix: str,
    consent_user_id: str,
    consent_version: str,
    content_sha256: str,
    http_post=None,
) -> dict:
    """Reserve, initialize, and durably record one explicitly consented inbox transfer.

    A replay never repeats the provider initialization. Any exception after the
    reservation is treated as an uncertain outcome and quarantined in the
    ledger; operators must reconcile it rather than blindly retry.
    """
    reservation = admin.reserve_tiktok_inbox_init(
        variant_id, idempotency_key, consent_user_id, consent_version, content_sha256
    )
    if not isinstance(reservation, dict):
        raise TikTokInboxDeliveryError("TikTok delivery reservation was not confirmed")

    delivery_id = reservation.get("delivery_id")
    state = str(reservation.get("state") or "")
    publish_id = reservation.get("publish_id")
    replayed = reservation.get("replayed") is True
    if not delivery_id:
        raise TikTokInboxDeliveryError("TikTok delivery reservation omitted its identity")

    if replayed:
        # A prior attempt may have reached TikTok even if our process died before
        # persisting the publish_id. Never issue another init for that key.
        return {
            "delivery_id": delivery_id,
            "publish_id": publish_id,
            "status": state,
            "replayed": True,
            "requires_creator_action": state in {"upload_initiated", "pending"},
            "publicly_published": False,
            "reconciliation_required": state in {"initializing", "outcome_unknown"} or not publish_id,
        }

    try:
        kwargs = {}
        if http_post is not None:
            kwargs["http_post"] = http_post
        result = upload_video_to_inbox_from_url(
            access_token,
            video_url,
            verified_url_prefix=verified_url_prefix,
            granted_scopes=granted_scopes,
            **kwargs,
        )
        publish_id = result["publish_id"]
        if not admin.record_tiktok_inbox_init_result(delivery_id, publish_id):
            raise TikTokInboxDeliveryError("TikTok publish ID persistence was not confirmed")
    except Exception as exc:
        # A failed HTTP response, malformed provider response, timeout, or DB
        # persistence failure must not make this delivery eligible for retry.
        try:
            admin.mark_tiktok_inbox_init_unknown(delivery_id, type(exc).__name__)
        except Exception:
            pass
        if isinstance(exc, TikTokInboxDeliveryError):
            raise
        raise TikTokInboxDeliveryError(
            "TikTok delivery outcome is uncertain; reconcile before retrying"
        ) from exc

    return {
        "delivery_id": delivery_id,
        "publish_id": publish_id,
        "status": "upload_initiated",
        "replayed": False,
        "requires_creator_action": True,
        "publicly_published": False,
        "reconciliation_required": False,
    }


def reconcile_tiktok_inbox_delivery(
    admin,
    *,
    delivery_id: str,
    publish_id: str,
    access_token: str,
    granted_scopes,
    http_post=None,
) -> dict:
    """Budget and fetch provider status, then persist the normalized state."""
    # Reject malformed identifiers before reserving a provider status-poll
    # budget slot. Invalid UI/API input must not consume a user's TikTok quota.
    if not isinstance(delivery_id, str) or not delivery_id.strip():
        raise TikTokInboxDeliveryError("TikTok delivery identity is required")
    if not isinstance(publish_id, str) or not publish_id.strip() or len(publish_id.strip()) > 64:
        raise TikTokInboxDeliveryError("TikTok publish_id is invalid")
    if not isinstance(access_token, str) or not access_token.strip():
        raise TikTokInboxDeliveryError("TikTok access token is required")
    if isinstance(granted_scopes, str):
        normalized_scopes = set(granted_scopes.replace(",", " ").split())
    elif isinstance(granted_scopes, (list, tuple, set)):
        normalized_scopes = {str(scope).strip() for scope in granted_scopes}
    else:
        normalized_scopes = set()
    if "video.upload" not in normalized_scopes:
        raise TikTokInboxDeliveryError("TikTok video.upload scope is not granted")

    if not admin.reserve_tiktok_inbox_status_poll(delivery_id):
        return {"delivery_id": delivery_id, "status": "poll_deferred", "reconciliation_required": True}

    kwargs = {}
    if http_post is not None:
        kwargs["http_post"] = http_post
    try:
        result = fetch_inbox_upload_status(
            access_token,
            publish_id,
            granted_scopes=granted_scopes,
            **kwargs,
        )
    except TikTokPublishError as exc:
        # The initialization already returned a durable publish_id. A failed
        # status read must leave that known delivery retryable after the poll
        # budget window; it must not be misclassified as an unknown init.
        raise TikTokInboxDeliveryError(
            "TikTok status reconciliation is temporarily unavailable"
        ) from exc

    if not admin.record_tiktok_inbox_status(
        delivery_id,
        result["status"],
        result.get("fail_reason"),
    ):
        raise TikTokInboxDeliveryError("TikTok provider status persistence was not confirmed")

    return {
        "delivery_id": delivery_id,
        **result,
        "status_persisted": True,
    }
