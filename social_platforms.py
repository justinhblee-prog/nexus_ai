"""Provider capability catalogue for the NEXUS multi-account social workspace.

Only providers with a complete server-side OAuth adapter are marked connectable.
A provider being listed does not imply that its publishing API has been approved.
"""
from __future__ import annotations

import os
from typing import Mapping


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
        "detail": "Instagram 프로페셔널(비즈니스·크리에이터) 계정을 연결합니다. 최종 승인된 릴스만 소유자·관리자의 건별 확인 후 게시되며, Instagram API 게시는 즉시 공개됩니다.",
        "capabilities": ["account_connect", "reels_publish"],
        "adapter_ready": True,
        "publish_adapter_ready": True,
        "publish_status": "public_reels_publish_after_approval",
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
)


# Manual channel registration is intentionally separate from the OAuth connector
# catalogue above: a manual registration never grants an OAuth token, never
# enables an upload adapter, and never claims automated publishing.
MANUAL_CHANNEL_DEFINITIONS = (
    {
        "id": "youtube",
        "label": "YouTube",
        "kind": "social",
        "display_name_label": "채널명",
        "display_name_placeholder": "예: NEXUS 공식 채널",
        "handle_label": "채널 핸들 또는 채널 ID",
        "handle_placeholder": "예: @nexus_channel",
        "url_label": "채널 URL",
        "url_placeholder": "https://www.youtube.com/@nexus_channel",
        "publish_mode": "manual_only",
        "publish_status": "manual_registration_only",
        "status_label": "수동 등록 · 자동 업로드는 OAuth 연결 필요",
        "detail": "수동 등록한 YouTube 채널은 계정·게시 채널 목록에 표시됩니다. 비공개 자동 업로드는 Google OAuth로 연결한 계정에서만 동작합니다.",
        "auto_publish_supported": False,
    },
    {
        "id": "tiktok",
        "label": "TikTok",
        "kind": "social",
        "display_name_label": "채널명",
        "display_name_placeholder": "예: NEXUS 숏폼",
        "handle_label": "TikTok 핸들",
        "handle_placeholder": "예: nexus_shorts",
        "url_label": "채널 URL",
        "url_placeholder": "https://www.tiktok.com/@nexus_shorts",
        "publish_mode": "direct_publish",
        "publish_status": "manual_registration_direct_publish",
        "status_label": "수동 등록 · 직접 발행",
        "detail": "수동 등록한 TikTok 계정은 직접 발행 대상으로 표시됩니다. 자동 업로드는 승인된 OAuth 연결과 Creator Inbox 전달 동의가 필요합니다.",
        "auto_publish_supported": False,
    },
    {
        "id": "instagram",
        "label": "Instagram",
        "kind": "social",
        "display_name_label": "채널명",
        "display_name_placeholder": "예: NEXUS 인스타그램",
        "handle_label": "Instagram 핸들",
        "handle_placeholder": "예: nexus.official",
        "url_label": "프로필 URL",
        "url_placeholder": "https://www.instagram.com/nexus.official/",
        "publish_mode": "direct_publish",
        "publish_status": "manual_registration_direct_publish",
        "status_label": "수동 등록 · 직접 발행",
        "detail": "수동 등록한 Instagram 계정은 직접 발행 대상으로 표시됩니다. 자동 게시는 Instagram 로그인(OAuth) 연결과 건별 게시 확인이 필요합니다.",
        "auto_publish_supported": False,
    },
    {
        "id": "naver_blog",
        "label": "네이버 블로그",
        "kind": "blog",
        "display_name_label": "블로그명",
        "display_name_placeholder": "예: NEXUS 트렌드 노트",
        "handle_label": "네이버 블로그 ID",
        "handle_placeholder": "예: nexustrend",
        "url_label": "블로그 URL",
        "url_placeholder": "https://blog.naver.com/nexustrend",
        "publish_mode": "watcher_or_direct",
        "publish_status": "manual_registration_watcher_direct",
        "status_label": "수동 등록 · 워처/직접 발행",
        "detail": "등록 후 NEXUS 발행 대기열과 집 PC 네이버 워처(임시저장), 직접 발행 흐름에 연결됩니다. 자동 공개 게시는 하지 않습니다.",
        "auto_publish_supported": False,
    },
    {
        "id": "tistory",
        "label": "티스토리",
        "kind": "blog",
        "display_name_label": "블로그명",
        "display_name_placeholder": "예: NEXUS 생활경제",
        "handle_label": "티스토리 블로그 ID 또는 주소",
        "handle_placeholder": "예: nexuslife",
        "url_label": "블로그 URL",
        "url_placeholder": "https://nexuslife.tistory.com/",
        "publish_mode": "watcher_or_direct",
        "publish_status": "manual_registration_watcher_direct",
        "status_label": "수동 등록 · 워처/직접 발행",
        "detail": "등록 후 발행 대기열·발행 등록 현황과 연결되며, 티스토리에는 직접 발행하고 결과를 기록합니다. 자동 공개 게시는 하지 않습니다.",
        "auto_publish_supported": False,
    },
    {
        "id": "facebook",
        "label": "Facebook",
        "kind": "social",
        "display_name_label": "페이지명",
        "display_name_placeholder": "예: NEXUS 공식 페이지",
        "handle_label": "Facebook 페이지 핸들 또는 ID",
        "handle_placeholder": "예: nexus.official",
        "url_label": "페이지 URL",
        "url_placeholder": "https://www.facebook.com/nexus.official",
        "publish_mode": "direct_publish",
        "publish_status": "manual_registration_direct_publish",
        "status_label": "수동 등록 · 직접 발행",
        "detail": "수동 등록한 Facebook 페이지는 직접 발행 대상으로 표시됩니다. 자동 게시는 Meta 페이지 권한과 OAuth 연동이 필요합니다.",
        "auto_publish_supported": False,
    },
    {
        "id": "linkedin",
        "label": "LinkedIn",
        "kind": "social",
        "display_name_label": "페이지/프로필명",
        "display_name_placeholder": "예: NEXUS 공식 페이지",
        "handle_label": "LinkedIn 페이지/프로필 ID",
        "handle_placeholder": "예: nexus-official",
        "url_label": "페이지 URL",
        "url_placeholder": "https://www.linkedin.com/company/nexus-official",
        "publish_mode": "direct_publish",
        "publish_status": "manual_registration_direct_publish",
        "status_label": "수동 등록 · 직접 발행",
        "detail": "수동 등록한 LinkedIn 계정·페이지는 직접 발행 대상으로 표시됩니다. 자동 게시는 LinkedIn API 권한과 연동이 필요합니다.",
        "auto_publish_supported": False,
    },
    {
        "id": "threads",
        "label": "Threads",
        "kind": "social",
        "display_name_label": "계정명",
        "display_name_placeholder": "예: NEXUS 스레드",
        "handle_label": "Threads 핸들",
        "handle_placeholder": "예: nexus.official",
        "url_label": "프로필 URL",
        "url_placeholder": "https://www.threads.net/@nexus.official",
        "publish_mode": "direct_publish",
        "publish_status": "manual_registration_direct_publish",
        "status_label": "수동 등록 · 직접 발행",
        "detail": "수동 등록한 Threads 계정은 직접 발행 대상으로 표시됩니다. 자동 게시는 Threads API 권한과 OAuth 연동이 필요합니다.",
        "auto_publish_supported": False,
    },
    {
        "id": "x",
        "label": "X",
        "kind": "social",
        "display_name_label": "계정명",
        "display_name_placeholder": "예: NEXUS X",
        "handle_label": "X 핸들",
        "handle_placeholder": "예: nexus_official",
        "url_label": "프로필 URL",
        "url_placeholder": "https://x.com/nexus_official",
        "publish_mode": "direct_publish",
        "publish_status": "manual_registration_direct_publish",
        "status_label": "수동 등록 · 직접 발행",
        "detail": "수동 등록한 X 계정은 직접 발행 대상으로 표시됩니다. 자동 게시는 X API 권한과 OAuth 연동이 필요합니다.",
        "auto_publish_supported": False,
    },
    {
        "id": "custom",
        "label": "기타 (직접 입력)",
        "kind": "custom",
        "display_name_label": "채널명",
        "display_name_placeholder": "예: NEXUS 브런치",
        "handle_label": "채널 핸들 또는 ID",
        "handle_placeholder": "예: nexus_brunch",
        "url_label": "채널 URL",
        "url_placeholder": "https://",
        "publish_mode": "manual_only",
        "publish_status": "manual_registration_only",
        "status_label": "수동 등록 · 직접 관리",
        "detail": "목록에 없는 플랫폼을 직접 입력해 등록합니다. 자동 업로드·워처 연결은 되지 않으며 계정·게시 채널 목록에만 표시됩니다.",
        "auto_publish_supported": False,
    },
)

# Storage carriers inside the existing hosted `youtube_connections` table.
# The live production schema constrains `provider` to five OAuth provider ids,
# so manual blog registrations reuse the two provider slots that have no OAuth
# adapter (facebook/linkedin). Rows are always tagged with
# MANUAL_SCOPE_MARKER, stored with status='disconnected' so no OAuth worker,
# analytics refresh or grant-revocation path treats them as an active provider
# grant, and decoded back to the real platform by this module.
MANUAL_SCOPE_MARKER = "nexus_manual_channel"
MANUAL_SCOPE_VERSION = "nexus_manual_v1"
MANUAL_PROVIDER_ACCOUNT_PREFIX = "manual:"
MANUAL_CUSTOM_PLATFORM_ID = "custom"
MANUAL_CARRIER_PROVIDERS = {
    "youtube": "youtube",
    "tiktok": "tiktok",
    "instagram": "instagram",
    "naver_blog": "facebook",
    "tistory": "linkedin",
    # Preset and custom platforms keep borrowing the two unused OAuth carrier
    # columns (facebook/linkedin) so the live provider CHECK constraint holds.
    "facebook": "facebook",
    "linkedin": "linkedin",
    "threads": "facebook",
    "x": "linkedin",
    "custom": "linkedin",
}
MANUAL_PLATFORM_IDS = tuple(item["id"] for item in MANUAL_CHANNEL_DEFINITIONS)


def get_manual_channel_catalog() -> list[dict]:
    """Return public metadata for manually registerable SNS channels and blogs."""
    return [dict(item) for item in MANUAL_CHANNEL_DEFINITIONS]


def get_manual_channel_definition(platform: str) -> dict | None:
    key = str(platform or "").strip().lower()
    for item in MANUAL_CHANNEL_DEFINITIONS:
        if item["id"] == key:
            return dict(item)
    return None


def is_manual_registration_scopes(scopes) -> bool:
    """True when a hosted connection row carries a manual channel registration."""
    if isinstance(scopes, str):
        return MANUAL_SCOPE_MARKER in scopes
    if not isinstance(scopes, (list, tuple)):
        return False
    return any(str(scope) == MANUAL_SCOPE_MARKER for scope in scopes)


def manual_scope_value(scopes, key: str) -> str:
    """Read one `key=value` token from a manual connection scopes array."""
    if isinstance(scopes, str):
        scopes = [scopes]
    if not isinstance(scopes, (list, tuple)):
        return ""
    prefix = str(key) + "="
    for scope in scopes:
        text = str(scope)
        if text.startswith(prefix):
            return text[len(prefix):]
    return ""


def decode_manual_connection(row: dict) -> dict | None:
    """Decode a tagged hosted connection row into a public manual channel item."""
    if not isinstance(row, dict) or not is_manual_registration_scopes(row.get("scopes")):
        return None
    scopes = row.get("scopes") or []
    platform = manual_scope_value(scopes, "manual_platform").strip().lower()
    definition = get_manual_channel_definition(platform)
    if not definition:
        return None
    platform_label = definition["label"]
    if platform == MANUAL_CUSTOM_PLATFORM_ID:
        platform_label = manual_scope_value(scopes, "manual_platform_label").strip() or definition["label"]
    handle = manual_scope_value(scopes, "handle").strip()
    if not handle:
        account_id = str(row.get("provider_account_id") or "")
        if account_id.startswith(MANUAL_PROVIDER_ACCOUNT_PREFIX):
            parts = account_id.split(":", 2)
            handle = parts[2].split(":")[-1] if len(parts) == 3 else ""
    profile_url = manual_scope_value(scopes, "url").strip()
    connection_id = str(row.get("connection_id") or "")
    return {
        "connection_id": connection_id,
        "channel_id": connection_id,
        "provider": platform,
        "platform": platform,
        "platform_label": platform_label,
        "platform_slug": manual_scope_value(scopes, "manual_platform_slug").strip(),
        "custom_platform": platform == MANUAL_CUSTOM_PLATFORM_ID,
        "provider_account_id": handle,
        "handle": handle,
        "display_name": str(row.get("display_name") or handle or platform_label),
        "profile_url": profile_url,
        "status": "manual_registered",
        "status_label": definition["status_label"],
        "connection_mode": "manual",
        "manual_registered": True,
        "publish_mode": definition["publish_mode"],
        "publish_status": definition["publish_status"],
        "publish_status_label": definition["status_label"],
        "auto_publish_supported": False,
        "is_active": True,
        "selectable_for_jobs": False,
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def get_social_platform_catalog(env: Mapping[str, str] | None = None) -> list[dict]:
    """Return public capability metadata without exposing provider credentials."""
    values = os.environ if env is None else env
    tiktok_ready = all(
        values.get(key, "").strip()
        for key in (
            "NEXUS_TIKTOK_CLIENT_KEY",
            "NEXUS_TIKTOK_CLIENT_SECRET",
            "NEXUS_TIKTOK_OAUTH_REDIRECT_URI",
            "NEXUS_HOSTED_APP_URL",
        )
    )
    google_ready = all(
        values.get(key, "").strip()
        for key in (
            "NEXUS_GOOGLE_OAUTH_CLIENT_ID",
            "NEXUS_GOOGLE_OAUTH_CLIENT_SECRET",
            "NEXUS_GOOGLE_OAUTH_REDIRECT_URI",
            "NEXUS_HOSTED_APP_URL",
        )
    )
    instagram_ready = all(
        values.get(key, "").strip()
        for key in (
            "NEXUS_INSTAGRAM_APP_ID",
            "NEXUS_INSTAGRAM_APP_SECRET",
            "NEXUS_INSTAGRAM_OAUTH_REDIRECT_URI",
            "NEXUS_HOSTED_APP_URL",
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
        elif item["id"] == "instagram" and instagram_ready:
            item["status"] = "ready"
            item["connectable"] = True
        else:
            item["status"] = "setup_required"
            item["connectable"] = False
        item["multiple_accounts"] = True
        result.append(item)
    return result
