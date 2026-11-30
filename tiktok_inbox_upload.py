"""TikTok Content Posting API inbox upload adapter.

This adapter uploads a reviewed video into the creator's TikTok inbox only.
It never invokes Direct Post and never makes content public.
"""
from __future__ import annotations

import os
from urllib.parse import urlparse

import requests


TIKTOK_INBOX_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
TIKTOK_UPLOAD_HOST = "open-upload.tiktokapis.com"
MIN_CHUNK_BYTES = 5 * 1024 * 1024
MAX_CHUNK_BYTES = 64 * 1024 * 1024
MAX_VIDEO_BYTES = 4 * 1024 * 1024 * 1024
MAX_CHUNK_COUNT = 1000


class TikTokPublishError(RuntimeError):
    pass


def _payload(response, action: str) -> dict:
    try:
        value = response.json()
    except ValueError as exc:
        raise TikTokPublishError(f"TikTok returned invalid {action} JSON") from exc
    if not isinstance(value, dict):
        raise TikTokPublishError(f"TikTok returned invalid {action} payload")
    error = value.get("error") or {}
    if response.status_code not in (200, 201, 206) or (
        error and error.get("code") not in (None, "ok")
    ):
        code = str(error.get("code") or response.status_code)[:80]
        raise TikTokPublishError(f"TikTok {action} failed: {code}")
    return value


def _has_video_upload_scope(granted_scopes) -> bool:
    if isinstance(granted_scopes, str):
        scopes = set(granted_scopes.replace(",", " ").split())
    elif isinstance(granted_scopes, (list, tuple, set)):
        scopes = {str(scope).strip() for scope in granted_scopes}
    else:
        scopes = set()
    return "video.upload" in scopes


def upload_video_to_inbox(
    access_token: str,
    video_path: str,
    *,
    granted_scopes,
    owner_consent: bool = False,
    http_post=requests.post,
    http_put=requests.put,
    chunk_size: int = MAX_CHUNK_BYTES,
) -> dict:
    """Upload one MP4 to TikTok inbox; the creator must finish posting in TikTok."""
    if owner_consent is not True:
        raise TikTokPublishError("explicit owner consent is required for each TikTok inbox transfer")
    if not isinstance(access_token, str) or not access_token.strip():
        raise TikTokPublishError("TikTok access token is required")
    if not _has_video_upload_scope(granted_scopes):
        raise TikTokPublishError("TikTok video.upload scope is not granted")
    if not isinstance(video_path, str) or not os.path.isfile(video_path):
        raise TikTokPublishError("TikTok upload video file is missing")
    if not video_path.lower().endswith(".mp4"):
        raise TikTokPublishError("TikTok inbox adapter accepts MP4 files only")
    size = os.path.getsize(video_path)
    if size <= 0 or size > MAX_VIDEO_BYTES:
        raise TikTokPublishError("TikTok upload file size is outside the supported limit")
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size <= 0:
        raise TikTokPublishError("TikTok chunk size must be a positive integer")
    if size > MIN_CHUNK_BYTES and not MIN_CHUNK_BYTES <= chunk_size <= MAX_CHUNK_BYTES:
        raise TikTokPublishError("TikTok chunk size must be between 5 MB and 64 MB")
    if size <= MAX_CHUNK_BYTES:
        # TikTok requires files up to 64 MB to be sent as one whole chunk.
        effective_chunk = size
        total_chunks = 1
    else:
        # The provider expects floor(video_size / chunk_size) chunks. Any
        # remainder is appended to the final chunk (up to 128 MB total).
        effective_chunk = min(chunk_size, MAX_CHUNK_BYTES, size // 2)
        total_chunks = size // effective_chunk
    if total_chunks > MAX_CHUNK_COUNT:
        raise TikTokPublishError("TikTok upload exceeds the provider chunk-count limit")

    try:
        response = http_post(
            TIKTOK_INBOX_INIT_URL,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json; charset=UTF-8",
            },
            json={
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": size,
                    "chunk_size": effective_chunk,
                    "total_chunk_count": total_chunks,
                }
            },
            timeout=15,
            allow_redirects=False,
        )
    except requests.RequestException as exc:
        raise TikTokPublishError("TikTok inbox initialization is temporarily unavailable") from exc
    data = (_payload(response, "inbox initialization").get("data") or {})
    publish_id = str(data.get("publish_id") or "").strip()
    upload_url = str(data.get("upload_url") or "").strip()
    if not publish_id or not upload_url:
        raise TikTokPublishError("TikTok inbox initialization omitted upload metadata")
    parsed = urlparse(upload_url)
    try:
        trusted_port = parsed.port in (None, 443)
    except ValueError:
        trusted_port = False
    if (parsed.scheme != "https" or parsed.hostname != TIKTOK_UPLOAD_HOST
            or parsed.username or parsed.password or parsed.fragment or not parsed.query
            or not trusted_port):
        raise TikTokPublishError("TikTok returned an untrusted upload URL")

    uploaded_bytes = 0
    try:
        with open(video_path, "rb") as handle:
            for index in range(total_chunks):
                chunk = handle.read() if index == total_chunks - 1 else handle.read(effective_chunk)
                if not chunk:
                    raise TikTokPublishError("TikTok upload file ended before all chunks were read")
                first = uploaded_bytes
                last = first + len(chunk) - 1
                is_last = index == total_chunks - 1
                result = http_put(
                    upload_url,
                    data=chunk,
                    headers={
                        "Content-Type": "video/mp4",
                        "Content-Length": str(len(chunk)),
                        "Content-Range": f"bytes {first}-{last}/{size}",
                    },
                    timeout=60,
                    allow_redirects=False,
                )
                expected_status = 201 if is_last else 206
                if result.status_code != expected_status:
                    raise TikTokPublishError(
                        f"TikTok media transfer returned HTTP {result.status_code}"
                    )
                uploaded_bytes += len(chunk)
    except requests.RequestException as exc:
        raise TikTokPublishError("TikTok media transfer is temporarily unavailable") from exc

    if uploaded_bytes != size:
        raise TikTokPublishError("TikTok media transfer did not send the complete file")
    return {
        "publish_id": publish_id,
        "status": "uploaded_to_inbox",
        "uploaded_bytes": uploaded_bytes,
        "requires_creator_action": True,
        "publicly_published": False,
    }
