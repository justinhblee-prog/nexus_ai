"""Classify YouTube upload responses without assuming privacy succeeded."""

import re

SUCCESS_VIDEO_ID_MARKER = "영상 ID:"
UNVERIFIED_PREFIX = "UPLOAD_CREATED_PRIVACY_UNVERIFIED:"
UNCERTAIN_PREFIX = "UPLOAD_RESULT_UNCERTAIN:"
VALID_PRIVACY_STATES = ("private", "public", "unlisted")
# Visibility this app may request: private (default) or unlisted. Never public.
ALLOWED_UPLOAD_PRIVACY_STATES = ("private", "unlisted")


def normalize_upload_privacy(value):
    """Return 'private'/'unlisted' (empty means private); reject the rest."""
    normalized = str(value or "").strip().lower() or "private"
    if normalized not in ALLOWED_UPLOAD_PRIVACY_STATES:
        raise ValueError(
            "upload visibility must be private or unlisted; public is not allowed"
        )
    return normalized
# YouTube video IDs are short URL-safe tokens; anything else is not a provider ID.
VIDEO_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}")


def classify_upload_response(response, expected_privacy="private"):
    if not isinstance(response, dict):
        return "invalid_response", None, None
    video_id = response.get("id")
    if not isinstance(video_id, str) or not video_id.strip():
        return "missing_video_id", None, None
    video_id = video_id.strip()
    status = response.get("status")
    privacy = status.get("privacyStatus") if isinstance(status, dict) else None
    expected = normalize_upload_privacy(expected_privacy)
    if privacy != expected:
        return "privacy_unverified", video_id, privacy
    return expected, video_id, privacy


def parse_upload_result(message):
    """Read the provider-confirmed video ID and privacy state out of an adapter message.

    The upload adapter returns a message string, so the caller must not assume
    success from the boolean alone: only a provider-returned video ID plus a
    confirmed private state counts as a private upload.
    """
    parsed = {
        "video_id": None,
        "privacy_status": None,
        "privacy_unverified": False,
        "outcome": "unrecognized",
    }
    if not isinstance(message, str):
        parsed["outcome"] = "invalid_message"
        return parsed
    text = message.strip()
    if text.startswith(UNCERTAIN_PREFIX):
        parsed.update(privacy_status="unknown", privacy_unverified=True, outcome="uncertain")
        return parsed
    if text.startswith(UNVERIFIED_PREFIX):
        parts = text.split(":", 2)
        raw_id = parts[1].strip() if len(parts) > 1 else ""
        raw_privacy = parts[2].strip() if len(parts) > 2 else ""
        parsed.update(
            video_id=raw_id if raw_id and raw_id != "unknown" else None,
            privacy_status=raw_privacy if raw_privacy in VALID_PRIVACY_STATES else "unknown",
            privacy_unverified=True,
            outcome="privacy_unverified",
        )
        return parsed
    if SUCCESS_VIDEO_ID_MARKER in text:
        remainder = text.split(SUCCESS_VIDEO_ID_MARKER, 1)[1].split()
        candidate = remainder[0] if remainder else ""
        if VIDEO_ID_PATTERN.fullmatch(candidate):
            privacy = "unlisted" if "일부 공개" in text else "private"
            parsed.update(video_id=candidate, privacy_status=privacy, outcome=privacy)
            return parsed
        parsed["outcome"] = "missing_video_id"
        return parsed
    return parsed


def evaluate_private_upload(ok, message, expected_privacy="private"):
    """Final upload verdict: visibility must match the requested private/unlisted."""
    expected = normalize_upload_privacy(expected_privacy)
    parsed = parse_upload_result(message)
    video_id = parsed["video_id"]
    privacy_status = parsed["privacy_status"]
    if ok and video_id and privacy_status == expected:
        return {"ok": True, "video_id": video_id, "privacy_status": expected,
                "privacy_unverified": False, "message": message}
    if ok:
        return {
            "ok": False,
            "video_id": video_id,
            "privacy_status": privacy_status or "unknown",
            "privacy_unverified": True,
            "message": (
                f"{UNVERIFIED_PREFIX}{video_id or 'unknown'}:{privacy_status or 'unknown'}"
            ),
        }
    return {
        "ok": False,
        "video_id": video_id,
        "privacy_status": privacy_status,
        "privacy_unverified": bool(parsed["privacy_unverified"]),
        "message": message,
    }
