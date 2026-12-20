"""Instagram Reels content publishing adapter (Instagram API with Instagram Login).

Publishing is a two-step provider flow:
  1. ``POST /{ig_user_id}/media`` (media_type=REELS) creates an unpublished
     container. Instagram downloads ``video_url`` itself, so the URL must be a
     short-lived signed URL under the verified NEXUS media prefix.
  2. After the container reports ``FINISHED``, ``POST /{ig_user_id}/media_publish``
     makes the Reel PUBLIC. Instagram has no private/draft visibility for
     API-published Reels, so callers must only reach step 2 after explicit,
     per-post human approval and must never retry it automatically.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

import requests

from instagram_oauth import DEFAULT_GRAPH_VERSION, INSTAGRAM_GRAPH_HOST, INSTAGRAM_PUBLISH_SCOPE, normalize_instagram_scopes


INSTAGRAM_CONTAINER_STATUSES = {"IN_PROGRESS", "FINISHED", "ERROR", "EXPIRED", "PUBLISHED"}
MAX_CAPTION_CHARS = 2200
MAX_HASHTAGS = 30
_ID_PATTERN = re.compile(r"[0-9]{1,32}")


class InstagramPublishError(RuntimeError):
    pass


def _graph(version: str | None) -> str:
    value = version or DEFAULT_GRAPH_VERSION
    if not re.fullmatch(r"v[0-9]{1,3}\.[0-9]", value):
        raise InstagramPublishError("Instagram Graph API version is invalid")
    return f"{INSTAGRAM_GRAPH_HOST}/{value}"


def _require_token(access_token) -> str:
    if not isinstance(access_token, str) or not access_token.strip():
        raise InstagramPublishError("Instagram access token is required")
    return access_token.strip()


def _require_id(value, label: str) -> str:
    text = str(value or "").strip()
    if not _ID_PATTERN.fullmatch(text):
        raise InstagramPublishError(f"Instagram {label} is invalid")
    return text


def _require_publish_scope(granted_scopes) -> None:
    if INSTAGRAM_PUBLISH_SCOPE not in normalize_instagram_scopes(granted_scopes):
        raise InstagramPublishError("Instagram content publish permission is not granted")


def _payload(response, action: str) -> dict:
    try:
        value = response.json()
    except ValueError as exc:
        raise InstagramPublishError(f"Instagram returned invalid {action} JSON") from exc
    if not isinstance(value, dict):
        raise InstagramPublishError(f"Instagram returned invalid {action} payload")
    error = value.get("error")
    if response.status_code != 200 or error:
        code = ""
        if isinstance(error, dict):
            code = str(error.get("code") or "")[:20]
            subcode = str(error.get("error_subcode") or "")[:20]
            if subcode:
                code = f"{code}.{subcode}"
        raise InstagramPublishError(f"Instagram {action} failed: {code or response.status_code}")
    return value


def validate_verified_media_url(video_url: str, verified_url_prefix: str) -> str:
    """Require an HTTPS media URL under the configured signed-media prefix."""
    if not isinstance(video_url, str) or not video_url.strip():
        raise InstagramPublishError("Instagram media URL is required")
    if not isinstance(verified_url_prefix, str) or not verified_url_prefix.strip():
        raise InstagramPublishError("Instagram verified media URL prefix is required")
    media = urlparse(video_url.strip())
    prefix = urlparse(verified_url_prefix.strip())
    try:
        media_port, prefix_port = media.port, prefix.port
    except ValueError as exc:
        raise InstagramPublishError("Instagram media URL has an invalid port") from exc
    if (
        prefix.scheme != "https" or not prefix.hostname or prefix.username or prefix.password
        or prefix.query or prefix.fragment or prefix_port not in (None, 443)
        or media.scheme != "https" or not media.hostname or media.username or media.password
        or media.fragment or media_port not in (None, 443)
        or media.hostname.lower() != prefix.hostname.lower()
    ):
        raise InstagramPublishError("Instagram media URL is outside the verified HTTPS origin")
    prefix_path = prefix.path.rstrip("/")
    if prefix_path and not (media.path == prefix_path or media.path.startswith(prefix_path + "/")):
        raise InstagramPublishError("Instagram media URL is outside the verified URL path prefix")
    return video_url.strip()


def build_reels_caption(description: str, hashtags) -> str:
    text = (description or "").strip()
    tags = []
    seen = set()
    for tag in hashtags or []:
        clean = str(tag or "").strip().lstrip("#").strip()
        if clean and clean.casefold() not in seen:
            seen.add(clean.casefold())
            tags.append("#" + clean)
    if len(tags) > MAX_HASHTAGS:
        raise InstagramPublishError("Instagram allows at most 30 hashtags per post")
    caption = (text + ("\n\n" if text and tags else "") + " ".join(tags)).strip()
    if len(caption) > MAX_CAPTION_CHARS:
        raise InstagramPublishError("Instagram caption exceeds 2,200 characters")
    return caption


def create_reels_container(
    access_token: str,
    ig_user_id: str,
    video_url: str,
    caption: str,
    *,
    verified_url_prefix: str,
    granted_scopes,
    share_to_feed: bool = True,
    graph_version: str | None = None,
    http_post=requests.post,
) -> dict:
    """Create an unpublished Reels container. Nothing is public after this call."""
    token = _require_token(access_token)
    user_id = _require_id(ig_user_id, "professional account ID")
    _require_publish_scope(granted_scopes)
    trusted_url = validate_verified_media_url(video_url, verified_url_prefix)
    if not isinstance(caption, str) or len(caption) > MAX_CAPTION_CHARS:
        raise InstagramPublishError("Instagram caption exceeds 2,200 characters")
    try:
        response = http_post(
            f"{_graph(graph_version)}/{user_id}/media",
            data={
                "media_type": "REELS",
                "video_url": trusted_url,
                "caption": caption,
                "share_to_feed": "true" if share_to_feed else "false",
                "access_token": token,
            },
            timeout=30,
            allow_redirects=False,
        )
    except requests.RequestException as exc:
        raise InstagramPublishError("Instagram container creation is temporarily unavailable") from exc
    container_id = str(_payload(response, "container creation").get("id") or "").strip()
    if not _ID_PATTERN.fullmatch(container_id):
        raise InstagramPublishError("Instagram container creation omitted the container ID")
    return {"container_id": container_id, "publicly_published": False}


def fetch_container_status(
    access_token: str,
    container_id: str,
    *,
    graph_version: str | None = None,
    http_get=requests.get,
) -> dict:
    token = _require_token(access_token)
    container = _require_id(container_id, "container ID")
    try:
        response = http_get(
            f"{_graph(graph_version)}/{container}",
            params={"fields": "status_code,status", "access_token": token},
            timeout=15,
            allow_redirects=False,
        )
    except requests.RequestException as exc:
        raise InstagramPublishError("Instagram container status is temporarily unavailable") from exc
    data = _payload(response, "container status")
    status_code = str(data.get("status_code") or "").strip().upper()
    if status_code not in INSTAGRAM_CONTAINER_STATUSES:
        raise InstagramPublishError("Instagram returned an unknown container status")
    return {
        "container_id": container,
        "status_code": status_code,
        "detail": str(data.get("status") or "")[:120] or None,
    }


def publish_reels_container(
    access_token: str,
    ig_user_id: str,
    container_id: str,
    *,
    granted_scopes,
    graph_version: str | None = None,
    http_post=requests.post,
) -> dict:
    """Publish a FINISHED container. This makes the Reel public; never retry blindly."""
    token = _require_token(access_token)
    user_id = _require_id(ig_user_id, "professional account ID")
    container = _require_id(container_id, "container ID")
    _require_publish_scope(granted_scopes)
    try:
        response = http_post(
            f"{_graph(graph_version)}/{user_id}/media_publish",
            data={"creation_id": container, "access_token": token},
            timeout=30,
            allow_redirects=False,
        )
    except requests.RequestException as exc:
        raise InstagramPublishError(
            "Instagram publish outcome is uncertain; reconcile before retrying"
        ) from exc
    media_id = str(_payload(response, "media publish").get("id") or "").strip()
    if not _ID_PATTERN.fullmatch(media_id):
        raise InstagramPublishError("Instagram publish response omitted the media ID")
    return {"media_id": media_id, "publicly_published": True}


def fetch_media_permalink(
    access_token: str,
    media_id: str,
    *,
    graph_version: str | None = None,
    http_get=requests.get,
) -> str | None:
    """Best-effort permalink lookup; failure never changes the publish outcome."""
    try:
        token = _require_token(access_token)
        media = _require_id(media_id, "media ID")
        response = http_get(
            f"{_graph(graph_version)}/{media}",
            params={"fields": "permalink", "access_token": token},
            timeout=10,
            allow_redirects=False,
        )
        link = str(_payload(response, "permalink").get("permalink") or "").strip()
    except (InstagramPublishError, requests.RequestException):
        return None
    parsed = urlparse(link)
    if parsed.scheme != "https" or (parsed.hostname or "").lower() not in {"www.instagram.com", "instagram.com"}:
        return None
    return link[:300]


def fetch_publishing_quota(
    access_token: str,
    ig_user_id: str,
    *,
    graph_version: str | None = None,
    http_get=requests.get,
) -> dict | None:
    """Return the provider's rolling 24h publishing usage, or None when unavailable."""
    try:
        token = _require_token(access_token)
        user_id = _require_id(ig_user_id, "professional account ID")
        response = http_get(
            f"{_graph(graph_version)}/{user_id}/content_publishing_limit",
            params={"fields": "quota_usage,config", "access_token": token},
            timeout=10,
            allow_redirects=False,
        )
        rows = _payload(response, "publishing limit").get("data") or []
        row = rows[0] if isinstance(rows, list) and rows and isinstance(rows[0], dict) else {}
        usage = int(row.get("quota_usage") or 0)
        total = int((row.get("config") or {}).get("quota_total") or 0)
    except (InstagramPublishError, requests.RequestException, TypeError, ValueError):
        return None
    if total <= 0:
        return None
    return {"quota_usage": max(0, usage), "quota_total": total}
