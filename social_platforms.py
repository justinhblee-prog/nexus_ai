"""Provider capability catalogue for the NEXUS multi-account social workspace.

Only providers with a complete server-side OAuth adapter are marked connectable.
A provider being listed does not imply that its publishing API has been approved.
"""

from __future__ import annotations

import os
from typing import Mapping
from urllib.parse import urlparse


PLATFORM_DEFINITIONS = (
    {
        "id": "youtube",
        "label": "YouTube",
        "detail": "Google 계정을 여러 개 연결하고 각 계정의 YouTube 채널을 관리할 수 있습니다.",
        "capabilities": ["account_connect", "channel_inventory", "private_upload", "analytics"],
        "adapter_ready": True,
        "publish_adapter_ready": True,
        "publish_status": "private_upload_supported",
    },
    {
        "id": "tiktok",
        "label": "TikTok",
        "detail": "계정 연결을 지원합니다. 크리에이터 받은편지함 업로드에는 video.upload 권한과 Content Posting API 앱 승인이 필요하며, Direct Post(video.publish)는 별도 심사·구현이 필요하고 현재 비활성화되어 있습니다.",
        "capabilities": ["account_connect", "profile"],
        "adapter_ready": True,
        "publish_adapter_ready": False,
        "publish_status": "creator_inbox_video_upload_provider_approval_required",
    },
    {
        "id": "instagram",
        "label": "Instagram",
        "detail": "Meta 계정 권한과 Instagram Reels 게시 API 검증을 준비하고 있습니다.",
        "capabilities": ["account_connect", "reels_publish", "insights"],
        "adapter_ready": False,
        "publish_adapter_ready": False,
        "publish_status": "meta_app_review_and_adapter_required",
    },
    {
        "id": "facebook",
        "label": "Facebook",
        "detail": "Meta 페이지 연결 및 Reels 게시 권한 검증을 준비하고 있습니다.",
        "capabilities": ["page_connect", "reels_publish", "insights"],
        "adapter_ready": False,
        "publish_adapter_ready": False,
        "publish_status": "meta_page_permissions_and_adapter_required",
    },
    {
        "id": "linkedin",
        "label": "LinkedIn",
        "detail": "조직·개인 계정 권한과 게시 API 승인을 검증한 뒤 연결을 제공합니다.",
        "capabilities": ["account_connect", "video_publish", "analytics"],
        "adapter_ready": False,
        "publish_adapter_ready": False,
        "publish_status": "linkedin_product_permissions_and_adapter_required",
    },
    {
        "id": "x",
        "label": "X",
        "detail": "X 계정 권한과 동영상 게시 API 접근을 검증한 뒤 연결을 제공합니다.",
        "capabilities": ["account_connect", "video_publish", "analytics"],
        "adapter_ready": False,
        "publish_adapter_ready": False,
        "publish_status": "x_product_permissions_and_adapter_required",
    },
)


def get_social_platform_catalog(env: Mapping[str, str] | None = None) -> list[dict]:
    """Return public capability metadata without exposing provider credentials."""
    values = os.environ if env is None else env
    tiktok_ready = all(values.get(key, "").strip() for key in ("NEXUS_TIKTOK_CLIENT_KEY", "NEXUS_TIKTOK_CLIENT_SECRET", "NEXUS_TIKTOK_OAUTH_REDIRECT_URI", "NEXUS_HOSTED_APP_URL"))
    google_redirect = urlparse(values.get("NEXUS_GOOGLE_OAUTH_REDIRECT_URI", "").strip())
    google_app_url = values.get("NEXUS_HOSTED_APP_URL", "").strip().rstrip("/")
    google_ready = (
        bool(values.get("NEXUS_GOOGLE_OAUTH_CLIENT_ID", "").strip())
        and bool(values.get("NEXUS_GOOGLE_OAUTH_CLIENT_SECRET", "").strip())
        and google_redirect.scheme == "https"
        and bool(google_redirect.netloc)
        and not google_redirect.username
        and not google_redirect.password
        and google_redirect.path == "/api/hosted/youtube/callback"
        and not google_redirect.query
        and not google_redirect.fragment
        and (
            not google_app_url
            or (
                urlparse(google_app_url).scheme == "https"
                and bool(urlparse(google_app_url).netloc)
                and not urlparse(google_app_url).username
                and not urlparse(google_app_url).password
                and not urlparse(google_app_url).path
                and not urlparse(google_app_url).query
                and not urlparse(google_app_url).fragment
            )
        )
    )
    result = []
    for definition in PLATFORM_DEFINITIONS:
        item = dict(definition)
        item["capabilities"] = list(definition["capabilities"])
        item["publish_adapter_ready"] = bool(definition.get("publish_adapter_ready", False))
        item["publish_status"] = definition.get("publish_status", "not_supported")
        if not definition["adapter_ready"]:
            item["status"] = "coming_soon"
            item["connectable"] = False
        elif item["id"] == "youtube" and google_ready:
            item["status"] = "ready"
            item["connectable"] = True
        elif item["id"] == "tiktok" and tiktok_ready:
            item["status"] = "ready"
            item["connectable"] = True
        else:
            item["status"] = "setup_required"
            item["connectable"] = False
        item["multiple_accounts"] = True
        result.append(item)
    return result
