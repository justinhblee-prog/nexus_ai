"""Durable orchestration for owner-approved Instagram Reels publishing.

Ledger states (private.instagram_reels_deliveries):
  reserved -> container_created -> publishing -> published
  reserved | container_created -> failed        (nothing public happened)
  publishing -> outcome_unknown                  (quarantined; never auto-retried)

Creating a container is not public, so a failed or ambiguous container step is
recorded as ``failed`` and a fresh, re-consented attempt is allowed (orphan
containers expire after 24 hours). ``media_publish`` makes the Reel public, so
every exception after the atomic ``publishing`` transition is quarantined.
"""
from __future__ import annotations

from instagram_reels_publish import (
    InstagramPublishError,
    create_reels_container,
    fetch_container_status,
    fetch_media_permalink,
    publish_reels_container,
)


class InstagramReelsDeliveryError(RuntimeError):
    pass


ACTIVE_STATES = {"reserved", "container_created", "publishing"}


def start_instagram_reels_delivery(
    admin,
    *,
    variant_id: str,
    idempotency_key: str,
    consent_user_id: str,
    consent_version: str,
    content_sha256: str,
    access_token: str,
    granted_scopes,
    ig_user_id: str,
    video_url: str,
    verified_url_prefix: str,
    caption: str,
    graph_version: str | None = None,
    http_post=None,
) -> dict:
    """Reserve one consented delivery and create its (unpublished) Reels container."""
    reservation = admin.reserve_instagram_reels_publish(
        variant_id, idempotency_key, consent_user_id, consent_version, content_sha256
    )
    if not isinstance(reservation, dict) or not reservation.get("delivery_id"):
        raise InstagramReelsDeliveryError("Instagram delivery reservation was not confirmed")
    delivery_id = str(reservation["delivery_id"])
    state = str(reservation.get("state") or "")
    if reservation.get("replayed") is True:
        return {
            "delivery_id": delivery_id,
            "status": state,
            "replayed": True,
            "publicly_published": state == "published",
            "reconciliation_required": state == "outcome_unknown",
        }

    kwargs = {"http_post": http_post} if http_post is not None else {}
    try:
        container = create_reels_container(
            access_token,
            ig_user_id,
            video_url,
            caption,
            verified_url_prefix=verified_url_prefix,
            granted_scopes=granted_scopes,
            graph_version=graph_version,
            **kwargs,
        )
    except Exception as exc:
        try:
            admin.mark_instagram_reels_failed(delivery_id, _failure_code(exc, "container_failed"))
        except Exception:
            pass
        raise InstagramReelsDeliveryError("Instagram could not accept the Reel for processing") from exc

    if not admin.record_instagram_reels_container(delivery_id, container["container_id"]):
        try:
            admin.mark_instagram_reels_failed(delivery_id, "container_not_recorded")
        except Exception:
            pass
        raise InstagramReelsDeliveryError("Instagram container identity could not be recorded")
    return {
        "delivery_id": delivery_id,
        "status": "container_created",
        "replayed": False,
        "publicly_published": False,
        "reconciliation_required": False,
    }


def advance_instagram_reels_delivery(
    admin,
    *,
    delivery: dict,
    access_token: str,
    granted_scopes,
    ig_user_id: str,
    graph_version: str | None = None,
    http_get=None,
    http_post=None,
) -> dict:
    """Poll a container once and publish it exactly once when it is FINISHED."""
    delivery_id = str(delivery.get("delivery_id") or "")
    state = str(delivery.get("state") or "")
    container_id = delivery.get("container_id")
    if not delivery_id:
        raise InstagramReelsDeliveryError("Instagram delivery identity is required")
    if state != "container_created" or not container_id:
        return {
            "delivery_id": delivery_id,
            "status": state,
            "publicly_published": state == "published",
            "permalink": delivery.get("permalink"),
            "reconciliation_required": state in {"outcome_unknown", "publishing"},
        }

    get_kwargs = {"http_get": http_get} if http_get is not None else {}
    post_kwargs = {"http_post": http_post} if http_post is not None else {}
    try:
        status = fetch_container_status(
            access_token, container_id, graph_version=graph_version, **get_kwargs
        )
    except InstagramPublishError as exc:
        raise InstagramReelsDeliveryError("Instagram processing status is temporarily unavailable") from exc

    code = status["status_code"]
    if code == "IN_PROGRESS":
        return {"delivery_id": delivery_id, "status": "container_created", "provider_status": code,
                "publicly_published": False, "reconciliation_required": False}
    if code in {"ERROR", "EXPIRED"}:
        admin.mark_instagram_reels_failed(delivery_id, f"container_{code.lower()}")
        return {"delivery_id": delivery_id, "status": "failed", "provider_status": code,
                "publicly_published": False, "reconciliation_required": False}
    if code == "PUBLISHED":
        # Published outside this ledger transition (e.g. a lost response). Never
        # publish again; quarantine for an operator to reconcile.
        if admin.begin_instagram_reels_media_publish(delivery_id):
            admin.mark_instagram_reels_outcome_unknown(delivery_id, "container_already_published")
        return {"delivery_id": delivery_id, "status": "outcome_unknown", "provider_status": code,
                "publicly_published": True, "reconciliation_required": True}

    # FINISHED: atomically claim the single publish attempt.
    if not admin.begin_instagram_reels_media_publish(delivery_id):
        return {"delivery_id": delivery_id, "status": "publishing", "provider_status": code,
                "publicly_published": False, "reconciliation_required": True}
    try:
        published = publish_reels_container(
            access_token, ig_user_id, container_id,
            granted_scopes=granted_scopes, graph_version=graph_version, **post_kwargs,
        )
        permalink = fetch_media_permalink(
            access_token, published["media_id"], graph_version=graph_version, **get_kwargs
        )
        if not admin.record_instagram_reels_published(delivery_id, published["media_id"], permalink):
            raise InstagramReelsDeliveryError("Instagram media identity could not be recorded")
    except Exception as exc:
        try:
            admin.mark_instagram_reels_outcome_unknown(delivery_id, _failure_code(exc, "publish_outcome_unknown"))
        except Exception:
            pass
        raise InstagramReelsDeliveryError(
            "Instagram publish outcome is uncertain; check the account before retrying"
        ) from exc
    return {
        "delivery_id": delivery_id,
        "status": "published",
        "provider_status": "PUBLISHED",
        "permalink": permalink,
        "publicly_published": True,
        "reconciliation_required": False,
    }


def _failure_code(exc: Exception, default: str) -> str:
    text = str(exc)
    marker = "failed: "
    if isinstance(exc, InstagramPublishError) and marker in text:
        return (default + ":" + text.split(marker, 1)[1])[:80]
    return (default + ":" + type(exc).__name__)[:80]
