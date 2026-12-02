"""Pure, non-network platform delivery session state contracts.

This module models resumable adapter progress. It never uploads, publishes,
reads credentials, or treats a local state transition as provider confirmation.
"""
from __future__ import annotations

import hashlib
import json


STATES = (
    "planned",
    "permission_verified",
    "destination_verified",
    "upload_initialized",
    "transferring",
    "uploaded",
    "finalized",
    "published",
    "failed",
    "unknown",
)
_FORWARD = {
    "planned": {"permission_verified", "failed"},
    "permission_verified": {"destination_verified", "failed"},
    "destination_verified": {"upload_initialized", "failed"},
    "upload_initialized": {"transferring", "uploaded", "failed", "unknown"},
    "transferring": {"transferring", "uploaded", "failed", "unknown"},
    "uploaded": {"finalized", "failed", "unknown"},
    "finalized": {"published", "failed", "unknown"},
    "published": set(),
    "failed": set(),
    "unknown": set(),
}
_PROVIDER_CONFIRMED = {"permission_verified", "destination_verified", "uploaded", "finalized", "published"}


def build_idempotency_key(*, job_id, platform, destination_id, media_sha256):
    """Stable opaque key scoped to one job, destination, and immutable media."""
    values = (job_id, platform, destination_id, media_sha256)
    if not all(isinstance(value, str) and value.strip() for value in values):
        raise ValueError("delivery_identity_fields_required")
    if len(media_sha256) != 64 or any(ch not in "0123456789abcdefABCDEF" for ch in media_sha256):
        raise ValueError("media_sha256_must_be_64_hex_characters")
    payload = json.dumps(values, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def new_delivery_session(*, job_id, platform, destination_id, media_sha256):
    key = build_idempotency_key(
        job_id=job_id, platform=platform,
        destination_id=destination_id, media_sha256=media_sha256,
    )
    return {
        "job_id": job_id,
        "platform": platform,
        "destination_id": destination_id,
        "media_sha256": media_sha256.lower(),
        "idempotency_key": key,
        "state": "planned",
        "provider_session_id": None,
        "provider_asset_id": None,
        "last_error_code": None,
        "retry_permitted": True,
        "provider_confirmation_required": True,
        "network_request_performed": False,
        "upload_authorized": False,
        "publish_authorized": False,
        "history": [{"state": "planned", "evidence": "local_plan_created"}],
    }


def advance_delivery_session(session, next_state, *, evidence,
                             provider_session_id=None, provider_asset_id=None,
                             error_code=None):
    """Validate a state transition; callers must supply independently verified evidence."""
    if not isinstance(session, dict) or session.get("state") not in STATES:
        raise ValueError("invalid_delivery_session")
    current = session["state"]
    if next_state not in STATES or next_state not in _FORWARD[current]:
        raise ValueError(f"invalid_delivery_transition:{current}:{next_state}")
    if not isinstance(evidence, str) or not evidence.strip():
        raise ValueError("transition_evidence_required")

    updated = dict(session)
    updated["history"] = list(session.get("history") or [])
    if next_state in _PROVIDER_CONFIRMED and evidence.strip() == "local_plan_created":
        raise ValueError("provider_evidence_required")
    if next_state in {"permission_verified", "destination_verified", "uploaded", "finalized", "published"}:
        if not (provider_session_id or provider_asset_id or evidence.strip()):
            raise ValueError("provider_confirmation_required")
    if provider_session_id is not None:
        if not isinstance(provider_session_id, str) or not provider_session_id.strip():
            raise ValueError("provider_session_id_invalid")
        updated["provider_session_id"] = provider_session_id
    if provider_asset_id is not None:
        if not isinstance(provider_asset_id, str) or not provider_asset_id.strip():
            raise ValueError("provider_asset_id_invalid")
        updated["provider_asset_id"] = provider_asset_id
    updated["state"] = next_state
    updated["last_error_code"] = error_code if next_state in {"failed", "unknown"} else None
    # A failed/unknown upload may have reached the provider. Never auto-retry it.
    updated["retry_permitted"] = next_state not in {"failed", "unknown", "published"}
    updated["provider_confirmation_required"] = next_state in {"unknown", "failed"}
    updated["network_request_performed"] = False
    updated["upload_authorized"] = False
    updated["publish_authorized"] = False
    updated["history"].append({"state": next_state, "evidence": evidence.strip()})
    return updated
