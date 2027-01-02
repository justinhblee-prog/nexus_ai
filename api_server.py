import os, time, sqlite3, threading, logging, hmac, hashlib, secrets, re, copy, math, json
import base64, tempfile
from pathlib import Path
from datetime import date, datetime, timezone, timedelta
from uuid import UUID, uuid4
from urllib.parse import urlparse
from fastapi import FastAPI, BackgroundTasks, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, Field, model_validator
from types import SimpleNamespace
from hosted_auth import (
    HostedAuthConfigurationError, HostedAuthError, HostedAuthUnavailableError,
    extract_bearer_token, is_hosted_auth_enabled, public_auth_config,
    verify_access_token,
)
# Hosted ASGI runtimes do not render local media or run local analytics/radar
# workers. Avoid importing the local video stack and schedulers in hosted mode.
if is_hosted_auth_enabled():
    # Trend ingestion is read-only and lightweight; hosted requests may use it for a
    # cached public-feed fallback without loading the local video/analytics stack.
    import trend_radar
    trend_radar.DB_PATH = os.getenv("NEXUS_TREND_RADAR_DB_PATH", "data/studio_data.db")
else:
    import video_maker, trend_radar, youtube_analytics, yt_uploader
from audit_log import safe_record_event as record_event, list_events, get_ops_metrics
from video_qa import validate_video
from upload_safety import parse_upload_result
from script_templates import split_manual_script
from review_workflow import claim_upload, recover_stale_uploads, upload_result_stage
from platform_delivery_store import (
    DeliverySessionConflict,
    create_delivery_session,
    count_delivery_sessions_by_state,
    get_delivery_session,
    initialize_delivery_session_schema,
    list_delivery_sessions,
    update_delivery_session,
)
from platform_delivery_state import advance_delivery_session, new_delivery_session
from supabase_rest import SupabaseRestClient, SupabaseRestError, SupabaseAnonRpcClient
from supabase_admin import SupabaseAdminRestClient, SupabaseAdminError
from studio_project import ProjectValidationError, apply_timeline_command, validate_project_document
from hosted_trend_store import read_shared_trends
from hosted_global_first import read_global_first
from voice_profiles import SUPPORTED_EDGE_VOICES, voice_supports_language
from trend_fallback_limits import (
    allocate_trend_fallback_items as _allocate_trend_fallback_items,
    trend_fallback_region_limits as _trend_fallback_region_limits,
)
from shorts_trend_taxonomy import classify_shorts_topic
from social_platforms import (
    MANUAL_CARRIER_PROVIDERS,
    MANUAL_CUSTOM_PLATFORM_ID,
    MANUAL_PLATFORM_IDS,
    MANUAL_PROVIDER_ACCOUNT_PREFIX,
    MANUAL_SCOPE_MARKER,
    MANUAL_SCOPE_VERSION,
    decode_manual_connection,
    get_manual_channel_catalog,
    get_manual_channel_definition,
    get_social_platform_catalog,
    is_manual_registration_scopes,
)
from youtube_oauth import GoogleOAuthConfig, GoogleOAuthError, create_oauth_state, create_pkce_pair
from tiktok_oauth import TikTokOAuthConfig, TikTokOAuthError, TikTokOAuthReauthRequired
from tiktok_hosted_credentials import (
    TikTokHostedCredentialError, resolve_tiktok_inbox_access_token,
)
from tiktok_inbox_consent import (
    TIKTOK_INBOX_CONSENT_VERSION, TikTokInboxConsentError,
    build_tiktok_inbox_consent_snapshot,
)
from tiktok_inbox_delivery import (
    TikTokInboxDeliveryError, deliver_approved_variant_to_tiktok_inbox,
    reconcile_tiktok_inbox_delivery,
)
from instagram_oauth import (
    INSTAGRAM_PUBLISH_SCOPE, INSTAGRAM_SCOPES, InstagramOAuthConfig, InstagramOAuthError, normalize_instagram_scopes,
)
from instagram_hosted_credentials import (
    InstagramHostedCredentialError, resolve_instagram_access_token,
)
from instagram_reels_consent import (
    INSTAGRAM_REELS_CONSENT_VERSION, InstagramReelsConsentError,
    build_instagram_reels_consent_snapshot,
)
from instagram_reels_delivery import (
    InstagramReelsDeliveryError, advance_instagram_reels_delivery, start_instagram_reels_delivery,
)
from instagram_reels_publish import fetch_publishing_quota
from publish_reporting import (
    PublishReportError,
    assert_no_unresolved_placeholders as _assert_no_unresolved_coupang,
    build_publish_report as _build_publish_report,
    extract_coupang_links as _extract_coupang_links,
    record_safely as _record_publish_safely,
    resolve_coupang_placeholders as _resolve_coupang_placeholders,
)
from token_vault import (
    encrypt_refresh_token, decrypt_refresh_token,
    encrypt_workspace_api_key, decrypt_workspace_api_key, validate_token_vault_config, TokenVaultError,
)

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("nexus.api")


class NaverDataLabTrendRequest(BaseModel):
    """Bounded, on-demand NAVER Search Trend query; ratios remain ephemeral."""
    keyword_groups: list[dict] = Field(min_length=1, max_length=5)
    start_date: date
    end_date: date
    time_unit: str = "date"


class PublishReportReq(BaseModel):
    """Registration status reported by the home-PC Naver/Tistory watcher."""
    post_id: str = Field(min_length=1, max_length=200)
    channel: str = Field(default="naver_blog", max_length=40)
    status: str = Field(min_length=1, max_length=40)
    title: str = Field(default="", max_length=300)
    editor_url: str = Field(default="", max_length=2048)
    saved_at: str = Field(default="", max_length=64)
    error: str = Field(default="", max_length=1000)
    # All-channel publish record fields (platform/url are aliases of channel/editor_url).
    platform: str = Field(default="", max_length=40)
    url: str = Field(default="", max_length=2048)
    category: str = Field(default="", max_length=120)
    coupang_links: list[str] = Field(default_factory=list, max_length=50)
    published_at: str = Field(default="", max_length=64)


class NaverBlogDraftReq(BaseModel):
    """One publish-ready blog draft exposed through /api/naver-blog/manifest."""
    post_id: str = Field(default="", max_length=200)
    channel: str = Field(default="naver_blog", max_length=40)
    title: str = Field(min_length=1, max_length=300)
    body_lines: list[str] = Field(default_factory=list, max_length=2000)
    markdown: str = Field(default="", max_length=200000)
    html: str = Field(default="", max_length=400000)
    images: list[dict] = Field(default_factory=list, max_length=100)
    tags: list[str] = Field(default_factory=list, max_length=100)
    status: str = Field(default="pending", max_length=40)


class BlogEditorDocReq(BaseModel):
    """One block-editor working draft for a blog request (02 제작). Blocks only; no HTML."""
    title: str = Field(default="", max_length=300)
    template: str = Field(default="compare", max_length=20)
    blocks: list[dict] = Field(default_factory=list, max_length=120)


# External watcher / assistant routes that accept either a Supabase bearer token
# or a workspace-scoped X-Api-Key (nxk_...) created under Settings.
COUPANG_API_KEY_PATHS = {"/api/coupang-targets", "/api/coupang-links"}
# The home-PC Naver/Tistory watcher also sends its workspace-scoped X-Api-Key to
# the blog manifest and publish report paths (bearer tokens still work there).
NAVER_WATCHER_API_KEY_PATHS = {"/api/naver-blog/manifest", "/api/publish/report"}
# Home-PC AI STUDIO agent (orders/claim/upload/result/fail) and the publishing assistant
# (approved list, file link, published report) use the same workspace-scoped X-Api-Key.
LIPSYNC_API_KEY_PATHS = {
    "/api/lipsync/orders", "/api/lipsync/orders/claim", "/api/lipsync/orders/upload",
    "/api/lipsync/orders/result", "/api/lipsync/orders/fail",
    "/api/lipsync/approved", "/api/lipsync/file", "/api/lipsync/published",
}
WATCHER_API_KEY_PATHS = COUPANG_API_KEY_PATHS | NAVER_WATCHER_API_KEY_PATHS | LIPSYNC_API_KEY_PATHS
_COUPANG_API_KEY_PATTERN = re.compile(r"^nxk_[A-Za-z0-9_-]{40,}$")
_COUPANG_STATUSES = ("pending", "done", "failed")
_COUPANG_DRAFT_KEY = re.compile(r"[A-Za-z0-9._:-]{1,200}")
_LINK_PLACEHOLDER = re.compile(r"\{\{\s*(?:COUPANG_)?LINK_(\d{1,2})\s*\}\}")


class CoupangLinkItemReq(BaseModel):
    """One {{LINK_n}} purchase button keyword queued for the home-PC Coupang bot."""
    slot_index: int = Field(ge=1, le=50)
    keyword: str = Field(min_length=1, max_length=120)
    product_name: str = Field(default="", max_length=200)

    class Config:
        extra = "forbid"


class CoupangLinkRequestsReq(BaseModel):
    draft_id: str = Field(min_length=1, max_length=200)
    items: list[CoupangLinkItemReq] = Field(min_length=1, max_length=50)

    class Config:
        extra = "forbid"


class CoupangLinkReportReq(BaseModel):
    """short_url reported by the home-PC bot for one queued link request."""
    id: str | None = Field(default=None, max_length=64)
    draft_id: str | None = Field(default=None, max_length=200)
    slot_index: int | None = Field(default=None, ge=1, le=50)
    short_url: str = Field(default="", max_length=500)
    status: str = Field(default="done", pattern="^(pending|done|failed)$")
    error: str = Field(default="", max_length=1000)

    class Config:
        extra = "forbid"


class WorkspaceApiKeyReq(BaseModel):
    """Name for a new external watcher API key (shown once, stored hashed)."""
    name: str = Field(min_length=1, max_length=60)

    class Config:
        extra = "forbid"


# OAuth start failures must read as plain Korean guidance in the workspace, never as
# raw provider/config error text, so nobody is left guessing why connecting fails.
_OAUTH_SETUP_REQUIRED_MESSAGE = (
    "운영자 OAuth 키 설정 전에는 자동 연결을 쓸 수 없어요. 아래 수동 등록에서 채널을 관리하세요."
)
_OAUTH_CONNECT_STORAGE_MESSAGE = (
    "계정 연결 준비 정보를 저장하지 못했습니다. 잠시 후 다시 시도하고, 계속 실패하면 수동 등록으로 채널을 관리하세요."
)


class ManualSocialChannelReq(BaseModel):
    """Manually register an SNS channel or blog without an OAuth grant."""
    platform: str = Field(min_length=1, max_length=40)
    display_name: str = Field(min_length=1, max_length=80)
    handle: str = Field(min_length=1, max_length=80)
    profile_url: str = Field(min_length=1, max_length=2048)
    # Display name typed by the user when platform == "custom" (기타 직접 입력).
    platform_label: str | None = Field(default=None, max_length=40)

    class Config:
        extra = "forbid"


_MANUAL_HANDLE_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,80}$")


def _manual_channel_url_is_safe(url: str) -> bool:
    if not isinstance(url, str) or not url or len(url) > 2048 or url != url.strip():
        return False
    if chr(92) in url or any(
        char.isspace() or ord(char) < 0x20 or ord(char) == 0x7F for char in url
    ):
        return False
    try:
        parsed = urlparse(url)
        _ = parsed.port  # Reject malformed port numbers.
    except ValueError:
        return False
    return (
        parsed.scheme.lower() in {"https", "http"}
        and bool(parsed.hostname)
        and parsed.username is None
        and parsed.password is None
    )


_MANUAL_CUSTOM_SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]{0,29}$")


def _manual_custom_platform_slug(label: str) -> str:
    """Stable storage slug for a user-typed custom platform name."""
    ascii_slug = re.sub(r"[\s_]+", "-", label.strip().lower())
    if _MANUAL_CUSTOM_SLUG_PATTERN.fullmatch(ascii_slug):
        return ascii_slug
    return "custom-" + hashlib.sha1(label.encode("utf-8")).hexdigest()[:8]


def _normalize_manual_channel_request(req: ManualSocialChannelReq) -> dict:
    platform = str(req.platform or "")
    if platform not in MANUAL_PLATFORM_IDS:
        raise HTTPException(
            status_code=422,
            detail="지원하지 않는 수동 등록 플랫폼입니다. (" + ", ".join(MANUAL_PLATFORM_IDS) + ")",
        )
    definition = get_manual_channel_definition(platform)
    requested_label = " ".join(str(req.platform_label or "").split())
    platform_label = definition["label"]
    platform_slug = ""
    if platform == MANUAL_CUSTOM_PLATFORM_ID:
        if not requested_label or len(requested_label) > 40 or any(
            ord(char) < 0x20 or ord(char) == 0x7F for char in requested_label
        ):
            raise HTTPException(status_code=422, detail="기타 플랫폼 이름은 1~40자로 입력하세요.")
        platform_label = requested_label
        platform_slug = _manual_custom_platform_slug(platform_label)
    elif requested_label:
        raise HTTPException(
            status_code=422,
            detail="기타 플랫폼 이름은 플랫폼을 '기타 (직접 입력)'으로 선택했을 때만 입력하세요.",
        )
    display_name = " ".join(str(req.display_name or "").split())
    if not display_name or len(display_name) > 80:
        raise HTTPException(status_code=422, detail="채널명/블로그명은 1~80자로 입력하세요.")
    raw_handle = str(req.handle or "")
    if raw_handle != raw_handle.strip():
        raise HTTPException(status_code=422, detail="핸들 또는 블로그 ID 앞뒤에는 공백을 넣을 수 없습니다.")
    handle = raw_handle.lstrip("@")
    if not _MANUAL_HANDLE_PATTERN.fullmatch(handle):
        raise HTTPException(
            status_code=422,
            detail="핸들 또는 블로그 ID는 영문·숫자·점(.)·밑줄(_)·하이픈(-) 1~80자로 입력하세요.",
        )
    profile_url = str(req.profile_url or "")
    if not _manual_channel_url_is_safe(profile_url):
        raise HTTPException(
            status_code=422,
            detail="채널/블로그 URL은 사용자 정보 없는 http(s) 주소로 입력하세요.",
        )
    return {
        "platform": platform,
        "definition": definition,
        "display_name": display_name,
        "handle": handle,
        "profile_url": profile_url,
        "publish_mode": definition["publish_mode"],
        "platform_label": platform_label,
        "platform_slug": platform_slug,
        "custom": platform == MANUAL_CUSTOM_PLATFORM_ID,
    }


def _manual_provider_account_id(platform: str, handle: str, platform_slug: str = "") -> str:
    if platform == MANUAL_CUSTOM_PLATFORM_ID and platform_slug:
        return f"{MANUAL_PROVIDER_ACCOUNT_PREFIX}{platform}:{platform_slug}:{handle.lower()}"
    return f"{MANUAL_PROVIDER_ACCOUNT_PREFIX}{platform}:{handle.lower()}"


def _manual_channel_scopes(
    platform: str,
    handle: str,
    profile_url: str,
    publish_mode: str,
    platform_label: str = "",
    platform_slug: str = "",
) -> list[str]:
    scopes = [
        MANUAL_SCOPE_MARKER,
        MANUAL_SCOPE_VERSION,
        f"manual_platform={platform}",
    ]
    if platform == MANUAL_CUSTOM_PLATFORM_ID:
        scopes.extend([
            f"manual_platform_label={platform_label}",
            f"manual_platform_slug={platform_slug}",
        ])
    scopes.extend([
        f"handle={handle}",
        f"url={profile_url}",
        f"publish_mode={publish_mode}",
    ])
    return scopes


def _list_manual_channel_rows(client, workspace_id: str) -> list[dict]:
    """Read manual registrations carried as tagged rows in youtube_connections."""
    rows = client.select("youtube_connections", {
        "select": "connection_id,provider,provider_account_id,display_name,scopes,status,created_at,updated_at",
        "workspace_id": f"eq.{workspace_id}",
        "order": "created_at.desc",
    }) or []
    return [
        row for row in rows
        if isinstance(row, dict) and is_manual_registration_scopes(row.get("scopes"))
    ]


class OAuthCallbackLogFilter(logging.Filter):
    """Redact authorization code and state query strings from access logs."""
    def filter(self, record):
        args = record.args
        if isinstance(args, tuple) and len(args) >= 3:
            target = args[2]
            if isinstance(target, str) and target.startswith(("/api/hosted/youtube/callback", "/api/hosted/tiktok/callback", "/api/hosted/instagram/callback")):
                redacted = list(args)
                redacted[2] = record.args[2].split("?", 1)[0] + "?[REDACTED]"
                record.args = tuple(redacted)
        return True


logging.getLogger("uvicorn.access").addFilter(OAuthCallbackLogFilter())

app = FastAPI(title="NEXUS STUDIO PRO API")
# Serve first-party workspace modules from the same origin.
FRONTEND_ASSET_DIR = Path(__file__).resolve().parent / "frontend"
if FRONTEND_ASSET_DIR.is_dir():
    app.mount("/frontend", StaticFiles(directory=str(FRONTEND_ASSET_DIR)), name="frontend")
# Browser sessions are signed server-side and stored in HttpOnly cookies.
API_PASSWORD = os.getenv('NEXUS_API_PASSWORD', '')
SESSION_SECRET = os.getenv('NEXUS_SESSION_SECRET', '')
SESSION_COOKIE_NAME = 'nexus_session'
SESSION_TTL_SECONDS = 12 * 60 * 60

def auth_is_configured() -> bool:
    return len(API_PASSWORD) >= 12 and len(SESSION_SECRET) >= 32


def auth_is_required() -> bool:
    """Authentication is opt-in for loopback-only local deployments."""
    configured = os.getenv("NEXUS_AUTH_ENABLED", "false")
    return configured.strip().lower() in ("1", "true", "yes", "on")

def create_session_cookie(now: int | None = None) -> str:
    if not auth_is_configured():
        raise RuntimeError('API session secrets are not configured')
    issued = int(time.time() if now is None else now)
    payload = f'{issued + SESSION_TTL_SECONDS}.{secrets.token_urlsafe(18)}'
    signature = hmac.new(SESSION_SECRET.encode('utf-8'), payload.encode('utf-8'), hashlib.sha256).hexdigest()
    return f'{payload}.{signature}'

def verify_session_cookie(cookie: str | None, now: int | None = None) -> bool:
    if not auth_is_configured() or not cookie:
        return False
    try:
        expires_text, nonce, signature = cookie.split('.', 2)
        expires = int(expires_text)
        current = int(time.time() if now is None else now)
        if expires <= current or expires > current + SESSION_TTL_SECONDS + 60 or not nonce:
            return False
        payload = f'{expires_text}.{nonce}'
        expected = hmac.new(SESSION_SECRET.encode('utf-8'), payload.encode('utf-8'), hashlib.sha256).hexdigest()
        return hmac.compare_digest(signature, expected)
    except (TypeError, ValueError):
        return False

# The compose file binds host ports to loopback; CORS is limited to local UI origins.
LOCAL_UI_ORIGINS = {
    # Container-internal defaults (8502/8503) and isolated host-published ports.
    "http://127.0.0.1:8502", "http://localhost:8502",
    "http://127.0.0.1:8503", "http://localhost:8503",
    "http://127.0.0.1:28502", "http://localhost:28502",
    "http://127.0.0.1:28503", "http://localhost:28503",
}
HOSTED_UI_ORIGINS = {
    item.strip().rstrip("/")
    for item in os.getenv("NEXUS_CORS_ALLOWED_ORIGINS", "").split(",")
    if item.strip()
}
configured_hosted_app_origin = os.getenv("NEXUS_HOSTED_APP_URL", "").strip().rstrip("/")
if configured_hosted_app_origin.startswith("https://"):
    HOSTED_UI_ORIGINS.add(configured_hosted_app_origin)
ALLOWED_UI_ORIGINS = LOCAL_UI_ORIGINS | HOSTED_UI_ORIGINS
app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(ALLOWED_UI_ORIGINS),
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Api-Key"],
)

@app.middleware("http")
async def enforce_local_origin_and_session(request, call_next):
    origin = request.headers.get("origin")
    request_origin = f"{request.url.scheme}://{request.url.netloc}"
    if request.method not in ("GET", "HEAD", "OPTIONS") and origin and origin not in ALLOWED_UI_ORIGINS and origin != request_origin:
        return JSONResponse(status_code=403, content={"detail": "Cross-origin mutation rejected"})
    path = request.url.path
    # Supabase browser sessions use origin-scoped localStorage. Always move
    # hosted UI traffic to the configured canonical origin before loading the
    # page, so a Google OAuth callback returns to the same origin that owns the
    # initiating login session.
    if is_hosted_auth_enabled() and request.method in ("GET", "HEAD") and path != "/healthz" and not path.startswith("/api/"):
        canonical_app_url = os.getenv("NEXUS_HOSTED_APP_URL", "").strip().rstrip("/")
        canonical = urlparse(canonical_app_url)
        canonical_host = (canonical.hostname or "").lower()
        request_host = (request.url.hostname or "").lower()
        if (
            canonical.scheme == "https"
            and canonical_host
            and not canonical.path
            and not canonical.query
            and not canonical.fragment
            and request_host != canonical_host
        ):
            target = f"{canonical_app_url}{path}"
            if request.url.query:
                target += f"?{request.url.query}"
            return RedirectResponse(url=target, status_code=307)
    if is_hosted_auth_enabled():
        if path in {"/api/hosted/auth-config", "/api/session/status"} and request.method == "GET":
            return await call_next(request)
        if path == "/api/health" and request.method == "GET":
            return await call_next(request)
        # Called by the database schedule, which has no user session: the route itself claims a one-time ticket.
        if path == "/api/hosted/trend-collection/wake" and request.method == "POST":
            return await call_next(request)
        if path in {"/api/hosted/youtube/callback", "/api/hosted/tiktok/callback", "/api/hosted/instagram/callback"} and request.method == "GET":
            return await call_next(request)
        # The home-PC Naver/Tistory watcher uses these two stable paths with a
        # verified Supabase bearer token (the same JWT the workspace uses).
        hosted_watcher_api = path in NAVER_WATCHER_API_KEY_PATHS
        hosted_watcher_api = hosted_watcher_api or path in COUPANG_API_KEY_PATHS
        # External watcher / assistant calls to the Coupang link and Naver/Tistory
        # publish watcher endpoints accept an X-Api-Key (nxk_...) instead of a
        # Supabase bearer token. The key is resolved to one workspace inside a
        # SECURITY DEFINER RPC; no user session is created.
        if path in WATCHER_API_KEY_PATHS and request.headers.get("x-api-key") is not None:
            supplied_api_key = (request.headers.get("x-api-key") or "").strip()
            if not _COUPANG_API_KEY_PATTERN.fullmatch(supplied_api_key):
                return JSONResponse(status_code=401, content={"detail": "Valid X-Api-Key required"})
            request.state.watcher_api_key = supplied_api_key
            return await call_next(request)
        if path.startswith("/api/hosted/") or hosted_watcher_api:
            try:
                token = extract_bearer_token(request.headers.get("authorization"))
                request.state.hosted_user = verify_access_token(token)
                request.state.hosted_access_token = token
                tombstone_client = SupabaseRestClient(token)
                request.state.account_deletion_tombstoned = bool(
                    tombstone_client.rpc("is_account_deletion_tombstoned", {})
                )
                if request.state.account_deletion_tombstoned:
                    # Only the existing deletion request may be retried, and only
                    # to finish session revocation; no other API remains available.
                    if not (path == "/api/hosted/account/deletion/request" and request.method == "POST"):
                        return JSONResponse(status_code=401, content={"detail": "This account is no longer active"})
            except SupabaseRestError:
                return JSONResponse(status_code=503, content={"detail": "Account status could not be verified safely"})
            except HostedAuthConfigurationError as exc:
                return JSONResponse(status_code=503, content={"detail": str(exc)})
            except HostedAuthUnavailableError:
                return JSONResponse(status_code=503, content={"detail": "Supabase Auth verification is temporarily unavailable"})
            except HostedAuthError:
                return JSONResponse(status_code=401, content={"detail": "Valid Supabase bearer token required"})
            return await call_next(request)
        if path.startswith("/api/") or path.startswith("/output/"):
            return JSONResponse(
                status_code=503,
                content={"detail": "Hosted tenant-scoped API is not enabled for this route yet"},
            )
    public_paths = {
        "/api/session/status", "/api/session/login", "/api/session/logout",
        "/api/hosted/auth-config",
    }
    # Local (single-user) mode: an external watcher may send X-Api-Key matching
    # NEXUS_WATCHER_API_KEY on the Coupang link and Naver publish watcher endpoints
    # instead of a session cookie.
    if path in WATCHER_API_KEY_PATHS and request.headers.get("x-api-key") is not None:
        supplied_api_key = (request.headers.get("x-api-key") or "").strip()
        expected_api_key = os.getenv("NEXUS_WATCHER_API_KEY", "").strip()
        if not expected_api_key or not supplied_api_key or not hmac.compare_digest(supplied_api_key, expected_api_key):
            return JSONResponse(status_code=401, content={"detail": "Valid X-Api-Key required"})
        request.state.watcher_api_key = supplied_api_key
        return await call_next(request)
    protected = (path.startswith("/api/") and path not in public_paths) or path.startswith("/output/")
    if protected and auth_is_required():
        if not auth_is_configured():
            return JSONResponse(status_code=503, content={"detail": "Set NEXUS_API_PASSWORD and NEXUS_SESSION_SECRET to enable API authentication."})
        if not verify_session_cookie(request.cookies.get(SESSION_COOKIE_NAME)):
            return JSONResponse(status_code=401, content={"detail": "Authentication required"})
    return await call_next(request)

@app.get("/login")
@app.get("/signup")
def signup_page():
    """Serve the hosted account registration and login experience."""
    page_path = Path(__file__).resolve().parent / "signup.html"
    return FileResponse(str(page_path), media_type="text/html; charset=utf-8")


@app.get("/api/hosted/auth-config")
def hosted_auth_configuration():
    """Expose only the Supabase URL and publishable key required by browser auth."""
    try:
        return public_auth_config()
    except HostedAuthConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/hosted/session")
def hosted_session(request: Request):
    """Return the identity verified by the hosted-auth middleware."""
    user = getattr(request.state, "hosted_user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Valid Supabase bearer token required")
    return {"authenticated": True, "user": user}


class HostedAccountDeletionReq(BaseModel):
    confirmation: str = Field(pattern="^DELETE MY ACCOUNT$")

    class Config:
        extra = "forbid"


class WorkspaceMemberRoleUpdateReq(BaseModel):
    role: str = Field(pattern="^(admin|editor|viewer)$")

    class Config:
        extra = "forbid"


class WorkspaceOwnershipTransferReq(BaseModel):
    new_owner_id: UUID

    class Config:
        extra = "forbid"


class HostedTopicQueueCreateReq(BaseModel):
    topic: str = Field(min_length=1, max_length=300)
    source: str = Field(default="manual", pattern="^(manual|trend_radar)$", max_length=40)
    region: str = Field(default="", max_length=12)
    category: str = Field(default="", max_length=128)
    source_name: str = Field(default="", max_length=120)
    source_url: str | None = Field(default=None, max_length=2048)

    class Config:
        extra = "forbid"


class HostedTrendApprovalReq(BaseModel):
    topic: str = Field(min_length=1, max_length=300)
    region: str = Field(default="GLOBAL", max_length=32)
    category: str = Field(default="", max_length=128)
    source_name: str = Field(default="", max_length=120)
    source_url: str = Field(default="", max_length=2048)

    class Config:
        extra = "forbid"


class HostedTrendApprovalReviewReq(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")

    class Config:
        extra = "forbid"


class HostedProductionApprovalReviewReq(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")

    class Config:
        extra = "forbid"

class RadarIdentityCandidateReviewReq(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    reviewer_id: str = Field(min_length=3, max_length=120)
    review_note: str = Field(min_length=10, max_length=1000)
    canonical_topic_id: str = Field(default="", max_length=128)
    canonical_topic_label: str = Field(default="", max_length=240)

    class Config:
        extra = "forbid"




class HostedApprovalPolicyReq(BaseModel):
    trend_approval_mode: str = Field(default="required", pattern="^(required|delegated)$")
    production_approval_mode: str = Field(default="required", pattern="^(required|delegated)$")
    publishing_approval_mode: str = Field(default="required", pattern="^(required|delegated)$")
    prevent_self_approval: bool = True
    allow_auto_publish: bool = False
    youtube_privacy_status: str = Field(default="private", pattern="^(private|unlisted)$")

    class Config:
        extra = "forbid"


from typing import Literal as _AutoRuleLiteral


class HostedAutoApprovalRuleReq(BaseModel):
    enabled: bool = False
    scope: str = Field(default="global_top", pattern="^(global_top|country_top)$")
    top_n: _AutoRuleLiteral[5, 10] = 10
    countries: list[str] = Field(default_factory=list, max_length=60)
    min_evidence: int = Field(default=3, ge=1, le=4)
    daily_cap: int = Field(default=10, ge=1, le=50)
    banned_categories: list[str] = Field(default_factory=list, max_length=60)
    auto_production_start: bool = False

    class Config:
        extra = "forbid"


class HostedApprovalDelegationReq(BaseModel):
    delegate_user_id: UUID
    scope: dict = Field(default_factory=dict)
    expires_at: datetime
    note: str = Field(default="", max_length=500)

    class Config:
        extra = "forbid"


class HostedWorkspacePreferencesReq(BaseModel):
    locale: str = Field(default="ko", pattern="^(ko|en|ja)$")
    layout: str = Field(default="intelligence", pattern="^(intelligence|creator|global|operations)$")
    theme: str = Field(default="navy", pattern="^(black|charcoal|navy|light)$")
    accent: str = Field(default="#4d8dff", pattern="^#[0-9A-Fa-f]{6}$")
    card: str = Field(default="rounded", pattern="^(flat|rounded|glass)$")
    density: str = Field(default="comfortable", pattern="^(comfortable|compact)$")
    font: str = Field(default="pretendard", pattern="^(pretendard|malgun|system)$")
    chart: str = Field(default="expanded", pattern="^(expanded|compact)$")

    class Config:
        extra = "forbid"


class HostedScheduleCreateReq(BaseModel):
    scheduled_at: datetime

    class Config:
        extra = "forbid"

class HostedTikTokInboxDeliveryReq(BaseModel):
    consent_confirmed: bool
    preview_sha256: str = Field(pattern="^[0-9a-f]{64}$")
    title: str = Field(min_length=1, max_length=150)
    description: str = Field(default="", max_length=2200)
    hashtags: list[str] = Field(default_factory=list, max_length=10)
    idempotency_key: str = Field(min_length=16, max_length=128, pattern="^[A-Za-z0-9._:-]{16,128}$")

    class Config:
        extra = "forbid"


class HostedInstagramReelsPublishReq(BaseModel):
    consent_confirmed: bool
    public_visibility_acknowledged: bool
    preview_sha256: str = Field(pattern="^[0-9a-f]{64}$")
    description: str = Field(default="", max_length=2200)
    hashtags: list[str] = Field(default_factory=list, max_length=30)
    idempotency_key: str = Field(min_length=16, max_length=128, pattern="^[A-Za-z0-9._:-]{16,128}$")

    class Config:
        extra = "forbid"


class HostedScheduleUpdateReq(BaseModel):
    scheduled_at: datetime

    class Config:
        extra = "forbid"


class HostedJobCreateReq(BaseModel):
    channel_id: UUID
    idempotency_key: str = Field(min_length=16, max_length=128, pattern="^[A-Za-z0-9._:-]{16,128}$")
    topic: str = Field(min_length=1, max_length=300)
    title: str = Field(default="", max_length=200)
    script: str = Field(default="", max_length=12000)
    platform_ids: list[str] | None = Field(default=None, max_length=5)
    platform_locales: dict[str, str] | None = Field(default=None, max_length=5)
    studio_settings: dict | None = None

    class Config:
        extra = "forbid"

class HostedVoicePreviewReq(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    voice_profile: str = Field(
        default="ko-KR-SunHiNeural",
        pattern="^(" + "|".join(sorted(SUPPORTED_EDGE_VOICES)) + ")$",
    )
    voice_rate: int = Field(default=12, ge=-20, le=30)
    voice_pitch: int = Field(default=2, ge=-10, le=10)

    class Config:
        extra = "forbid"


class HostedJobRevisionReq(BaseModel):
    idempotency_key: str = Field(min_length=16, max_length=128, pattern="^[A-Za-z0-9._:-]{16,128}$")
    topic: str = Field(min_length=1, max_length=300)
    title: str = Field(default="", max_length=200)
    script: str = Field(default="", max_length=12000)
    platform_ids: list[str] | None = Field(default=None, max_length=5)
    platform_locales: dict[str, str] | None = Field(default=None, max_length=5)

    class Config:
        extra = "forbid"


class HostedProductionPlanReq(BaseModel):
    platform_ids: list[str] = Field(min_length=1, max_length=20)
    total_target: int = Field(default=30, ge=30, le=1000)
    minimum_per_platform: int = Field(default=5, ge=5, le=100)
    original_share: float | None = Field(default=None, gt=0, lt=1)

    class Config:
        extra = "forbid"


class HostedProductionBatchJobReq(BaseModel):
    channel_id: UUID
    topic: str = Field(min_length=1, max_length=300)
    title: str = Field(default="", max_length=200)
    script: str = Field(default="", max_length=12000)
    platform_ids: list[str] = Field(min_length=1, max_length=5)
    platform_locales: dict[str, str] | None = Field(default=None, max_length=5)

    class Config:
        extra = "forbid"


class HostedProductionBatchReq(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=128, pattern="^[A-Za-z0-9._:-]+$")
    platform_ids: list[str] = Field(min_length=1, max_length=5)
    total_target: int = Field(default=30, ge=30, le=1000)
    minimum_per_platform: int = Field(default=5, ge=5, le=100)
    original_share: float | None = Field(default=None, gt=0, lt=1)
    jobs: list[HostedProductionBatchJobReq] = Field(min_length=1, max_length=100)

    class Config:
        extra = "forbid"


class HostedProductionAutoBatchReq(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=128, pattern="^[A-Za-z0-9._:-]+$")
    platform_ids: list[str] = Field(min_length=2, max_length=5)
    total_target: int = Field(default=30, ge=30, le=200)
    minimum_per_platform: int = Field(default=5, ge=5, le=100)
    original_share: float | None = Field(default=None, gt=0, lt=1)
    source_channel_id: UUID | None = None
    source_locale: str = Field(default="ko-KR", pattern="^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")

    class Config:
        extra = "forbid"



def _hosted_rest_client(request: Request) -> SupabaseRestClient:
    token = getattr(request.state, "hosted_access_token", None)
    user = getattr(request.state, "hosted_user", None)
    if not token or not user:
        raise HTTPException(status_code=401, detail="Valid Supabase bearer token required")
    try:
        return SupabaseRestClient(token)
    except HostedAuthConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def _require_workspace_member(client: SupabaseRestClient, workspace_id: str, user_id: str) -> str:
    """Verify membership before reading or mutating workspace-scoped resources."""
    try:
        memberships = client.select("workspace_members", {
            "select": "role",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user_id}",
            "limit": "1",
        }) or []
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    if not memberships:
        raise HTTPException(status_code=404, detail="Workspace not found")
    return str(memberships[0].get("role") or "")


def _hosted_delegation_scope_matches(scope: dict, job: dict) -> bool:
    """Fail-closed check for a time-limited delegated approval scope."""
    if not isinstance(scope, dict):
        return False
    dimensions = {
        "countries": str(job.get("country_code") or job.get("region") or "").upper(),
        "categories": str(job.get("category") or "").casefold(),
    }
    for key, value in dimensions.items():
        allowed = scope.get(key, [])
        if not isinstance(allowed, list):
            return False
        if allowed and (not value or value not in [
            str(item).casefold() if key == "categories" else str(item).upper()
            for item in allowed
        ]):
            return False
    allowed_channels = scope.get("channels", [])
    job_channels = job.get("channel_ids")
    if not isinstance(allowed_channels, list) or (
        job_channels is not None and not isinstance(job_channels, list)
    ):
        return False
    if not job_channels:
        job_channels = [job.get("channel_id") or ""]
    normalized_channels = [str(item).lower() for item in allowed_channels]
    normalized_job_channels = [str(item or "").lower() for item in job_channels]
    if allowed_channels and (
        not normalized_job_channels
        or any(not channel or channel not in normalized_channels for channel in normalized_job_channels)
    ):
        return False
    allowed_platforms = scope.get("platforms", [])
    job_platforms = job.get("platform_ids", [])
    if not isinstance(allowed_platforms, list) or not isinstance(job_platforms, list):
        return False
    if allowed_platforms and (not job_platforms or not set(map(lambda x: str(x).lower(), job_platforms)).issubset(set(map(lambda x: str(x).lower(), allowed_platforms)))):
        return False
    return True


def _hosted_user_has_delegated_authority(client, workspace_id: str, user_id: str, job: dict) -> bool:
    """Fail closed if the delegator no longer holds workspace owner/admin authority."""
    now = datetime.now(timezone.utc).isoformat()
    rows = client.select("workspace_approval_delegations", {
        "select": "scope,expires_at,delegator_user_id",
        "workspace_id": f"eq.{workspace_id}",
        "delegate_user_id": f"eq.{user_id}",
        "revoked_at": "is.null",
        "expires_at": f"gt.{now}",
        "order": "created_at.desc",
        "limit": "100",
    }) or []
    delegator_ids = sorted({
        str(row.get("delegator_user_id") or "")
        for row in rows
        if row.get("delegator_user_id")
    })
    if not delegator_ids:
        return False
    active_admins = client.select("workspace_members", {
        "select": "user_id,role",
        "workspace_id": f"eq.{workspace_id}",
        "user_id": "in.(" + ",".join(delegator_ids) + ")",
        "role": "in.(owner,admin)",
        "limit": "100",
    }) or []
    active_admin_ids = {str(row.get("user_id") or "") for row in active_admins}
    return any(
        str(row.get("delegator_user_id") or "") in active_admin_ids
        and _hosted_delegation_scope_matches(row.get("scope") or {}, job)
        for row in rows
    )

def _hosted_rest_error(exc: SupabaseRestError):
    status = exc.status_code if 400 <= exc.status_code < 500 else 502
    raise HTTPException(status_code=status, detail=exc.public_message) from exc

def _hosted_studio_rpc_error(exc: SupabaseRestError):
    """Translate stable SQLSTATEs without depending on redacted provider messages."""
    code = exc.provider_code
    if code == "P0002":
        raise HTTPException(status_code=404, detail="Workspace job not found") from exc
    if code == "40001":
        raise HTTPException(status_code=409, detail="Studio project changed; reload the latest revision") from exc
    if code == "55000":
        raise HTTPException(status_code=409, detail="Studio project is locked after approval or render handoff") from exc
    if code == "42501":
        raise HTTPException(status_code=403, detail="Workspace access denied") from exc
    if code == "22023":
        raise HTTPException(status_code=422, detail="Studio project data is invalid") from exc
    _hosted_rest_error(exc)


def _validate_workspace_id(workspace_id: str):
    if not re.fullmatch(r"wsp_[0-9a-fA-F-]{36}", workspace_id or ""):
        raise HTTPException(status_code=404, detail="Workspace not found")


@app.get("/api/hosted/workspaces")
def hosted_workspaces(request: Request):
    client = _hosted_rest_client(request)
    try:
        # someone who was given access by e-mail joins on the first visit; a failure never blocks the list
        client.rpc("accept_workspace_invites", {})
    except SupabaseRestError as exc:
        logger.info("workspace invites were not checked (%s)", exc.provider_code or exc.status_code)
    try:
        items = client.select("workspaces", {
            "select": "workspace_id,workspace_name,owner_id,created_at",
            "order": "created_at.asc",
        }) or []
        memberships = client.select("workspace_members", {
            "select": "workspace_id,role",
            "user_id": f"eq.{request.state.hosted_user['user_id']}",
        }) or []
        roles = {item["workspace_id"]: item["role"] for item in memberships}
        for item in items:
            item["member_role"] = roles.get(item["workspace_id"])
        return {"items": items}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.patch("/api/hosted/workspaces/{workspace_id}/members/{member_id}/role")
def hosted_update_workspace_member_role(
    workspace_id: str,
    member_id: UUID,
    req: WorkspaceMemberRoleUpdateReq,
    request: Request,
):
    """Allow only the current owner to promote or change a non-owner member role."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    if str(member_id) == str(user_id):
        raise HTTPException(status_code=400, detail="The current owner role cannot be changed here")
    try:
        own_role = _require_workspace_member(client, workspace_id, user_id)
        if own_role not in ("owner", "admin"):
            raise HTTPException(status_code=403, detail="Workspace owner or admin permission required")
        target = client.select("workspace_members", {
            "select": "user_id",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{member_id}",
            "limit": "1",
        }) or []
        if not target:
            raise HTTPException(status_code=404, detail="Workspace member not found")
        updated = client.update("workspace_members", {
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{member_id}",
        }, {"role": req.role}) or []
        return {"updated": bool(updated), "user_id": str(member_id), "role": req.role}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


class WorkspaceInviteReq(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    role: str = Field(pattern="^(admin|editor|viewer)$")

    class Config:
        extra = "forbid"


class WorkspaceInviteRemoveReq(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

    class Config:
        extra = "forbid"


def _require_workspace_role(client, workspace_id: str, user_id, allowed: set[str], detail: str) -> str:
    role = _require_workspace_member(client, workspace_id, user_id)
    if role not in allowed:
        raise HTTPException(status_code=403, detail=detail)
    return role


@app.get("/api/hosted/workspaces/{workspace_id}/team")
def hosted_workspace_team(workspace_id: str, request: Request):
    """People with access (owner/admin) and, for the owner, addresses that have not joined yet."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        role = _require_workspace_role(client, workspace_id, request.state.hosted_user["user_id"], {"owner", "admin"}, "소유자와 관리 권한만 볼 수 있습니다.")
        members = client.rpc("workspace_member_list", {"p_workspace_id": workspace_id}) or []
        invites = client.select("workspace_invites", {
            "select": "email,role,created_at,expires_at",
            "workspace_id": f"eq.{workspace_id}",
            "accepted_at": "is.null",
            "order": "created_at.desc",
            "limit": "100",
        }) or [] if role == "owner" else []
        return {"members": members, "invites": invites}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/invites")
def hosted_workspace_invite(workspace_id: str, req: WorkspaceInviteReq, request: Request):
    """The owner gives an e-mail address a role; the person joins by signing in with that confirmed address."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        _require_workspace_role(client, workspace_id, request.state.hosted_user["user_id"], {"owner"}, "권한을 줄 수 있는 사람은 소유자뿐입니다.")
        return client.rpc("workspace_invite_create", {"p_workspace_id": workspace_id, "p_email": req.email, "p_role": req.role})
    except SupabaseRestError as exc:
        if exc.provider_code == "23505":
            raise HTTPException(status_code=409, detail="이미 들어와 있는 사람입니다. 아래 목록에서 권한을 바꿔 주세요.") from exc
        if exc.provider_code == "54000":
            raise HTTPException(status_code=409, detail="기다리는 초대가 50개입니다. 필요 없는 것을 먼저 취소해 주세요.") from exc
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/invites/remove")
def hosted_workspace_invite_remove(workspace_id: str, req: WorkspaceInviteRemoveReq, request: Request):
    """Take back access that was not used yet (the address stays out of the URL)."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        _require_workspace_role(client, workspace_id, request.state.hosted_user["user_id"], {"owner"}, "권한을 취소할 수 있는 사람은 소유자뿐입니다.")
        client.delete("workspace_invites", {"workspace_id": f"eq.{workspace_id}", "email": f"eq.{req.email.strip().lower()}", "accepted_at": "is.null"})
        return {"removed": True}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/members/{member_id}/remove")
def hosted_workspace_member_remove(workspace_id: str, member_id: UUID, request: Request):
    """The owner ends someone's access at once. Their work stays in the workspace."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    if str(member_id) == str(user_id):
        raise HTTPException(status_code=400, detail="소유자 자신은 내보낼 수 없습니다.")
    try:
        _require_workspace_role(client, workspace_id, user_id, {"owner"}, "내보낼 수 있는 사람은 소유자뿐입니다.")
        client.delete("workspace_members", {"workspace_id": f"eq.{workspace_id}", "user_id": f"eq.{member_id}", "role": "neq.owner"})
        return {"removed": True}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


class AutoMakeReq(BaseModel):
    enabled: bool
    per_day: int = Field(default=3, ge=1, le=10)

    class Config:
        extra = "forbid"


@app.get("/api/hosted/workspaces/{workspace_id}/auto-make")
def hosted_auto_make(workspace_id: str, request: Request):
    """Whether the AI orders videos by itself, and how many a day."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        role = _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        rows = client.select("workspace_auto_make", {"select": "enabled,per_day,updated_at", "workspace_id": f"eq.{workspace_id}", "limit": "1"}) or []
        row = rows[0] if rows else {"enabled": False, "per_day": 3, "updated_at": None}
        return {**row, "can_change": role == "owner"}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/auto-make")
def hosted_auto_make_save(workspace_id: str, req: AutoMakeReq, request: Request):
    """The owner's switch. Turning it on lets videos be made, never approved or published."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        _require_workspace_role(client, workspace_id, request.state.hosted_user["user_id"], {"owner"}, "AI 자동 제작은 소유자만 켜고 끌 수 있습니다.")
        client.insert("workspace_auto_make", {
            "workspace_id": workspace_id, "enabled": req.enabled, "per_day": req.per_day,
            "updated_by": request.state.hosted_user["user_id"], "updated_at": datetime.now(timezone.utc).isoformat(),
        }, params={"on_conflict": "workspace_id"}, prefer="resolution=merge-duplicates,return=minimal")
        return {"enabled": req.enabled, "per_day": req.per_day, "can_change": True}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/transfer-ownership")
def hosted_transfer_workspace_ownership(
    workspace_id: str,
    req: WorkspaceOwnershipTransferReq,
    request: Request,
):
    """Transfer ownership to an existing admin before the current owner deletes their account."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        client.rpc("transfer_workspace_ownership", {
            "p_workspace_id": workspace_id,
            "p_new_owner_id": str(req.new_owner_id),
        })
        return {"transferred": True, "workspace_id": workspace_id}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/members")
def hosted_workspace_members(workspace_id: str, request: Request):
    """List workspace members for verified workspace owners and admins."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        member_role = _require_workspace_member(client, workspace_id, user_id)
        if member_role not in {"owner", "admin"}:
            raise HTTPException(status_code=403, detail="Workspace owner or admin permission required")
        items = client.select("workspace_members", {
            "select": "user_id,role,created_at",
            "workspace_id": f"eq.{workspace_id}",
            "order": "created_at.asc",
        }) or []
        return {"items": items}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


def has_recent_password_reauthentication(user, now=None, max_age_seconds=600):
    current = time.time() if now is None else now
    entries = user.get("amr") if isinstance(user, dict) else None
    if not isinstance(entries, list):
        return False
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("method") != "password":
            continue
        timestamp = entry.get("timestamp")
        if (
            isinstance(timestamp, (int, float))
            and not isinstance(timestamp, bool)
            and current - max_age_seconds <= timestamp <= current + 30
        ):
            return True
    return False


def account_deletion_is_enabled():
    return (
        os.getenv("NEXUS_ACCOUNT_DELETION_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
        and os.getenv("NEXUS_ACCOUNT_DELETION_WORKER_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
        and is_hosted_auth_enabled()
    )


@app.get("/api/hosted/account/deletion/preflight")
def hosted_account_deletion_preflight(request: Request):
    """Report workspace and Storage blockers without starting destructive cleanup."""
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        memberships = client.select("workspace_members", {
            "select": "workspace_id,role",
            "user_id": f"eq.{user_id}",
            "order": "created_at.asc",
        }) or []
        owned_workspaces = client.select("workspaces", {
            "select": "workspace_id,workspace_name,owner_id",
            "owner_id": f"eq.{user_id}",
            "order": "created_at.asc",
        }) or []
        membership_by_workspace = {row["workspace_id"]: row for row in memberships}
        workspace_ids = list(dict.fromkeys(
            [row["workspace_id"] for row in memberships]
            + [row["workspace_id"] for row in owned_workspaces]
        ))
        blockers = []
        summaries = []
        shared_workspace_ids = set()
        if len(workspace_ids) > 100:
            return {
                "ownership_clear": False,
                "storage_clear": False,
                "preflight_clear": False,
                "workspaces": [],
                "owned_workspaces": [],
                "active_worker_lease_count": 0,
                "youtube_oauth": {},
                "storage": {},
                "blockers": [{"reason": "This account has more than 100 workspace memberships; support-assisted cleanup is required."}],
                "account_deletion_enabled": False,
                "account_deletion_worker_online": False,
                "account_deletion_reason": "Workspace inventory exceeds the safe automated deletion limit.",
            }
        for wid in workspace_ids:
            membership = membership_by_workspace.get(wid, {"role": "owner"})
            workspace_rows = client.select("workspaces", {
                "select": "workspace_id,workspace_name,owner_id",
                "workspace_id": f"eq.{wid}",
                "limit": "1",
            }) or []
            if not workspace_rows:
                continue
            workspace = workspace_rows[0]
            members = client.select("workspace_members", {
                "select": "user_id,role",
                "workspace_id": f"eq.{wid}",
            }) or []
            others = [member for member in members if member.get("user_id") != user_id]
            is_owner = workspace.get("owner_id") == user_id
            if is_owner and (
                wid not in membership_by_workspace
                or membership_by_workspace[wid].get("role") != "owner"
            ):
                blockers.append({
                    "workspace_id": wid,
                    "reason": "Workspace ownership and membership records do not match; resolve this before deletion.",
                })
            if not is_owner and membership.get("role") == "owner":
                blockers.append({
                    "workspace_id": wid,
                    "reason": "Workspace owner and membership records do not match; resolve this before deletion.",
                })
            if others or not is_owner:
                # Non-owners can only see their own membership row under RLS;
                # treat those workspaces as shared rather than guessing member count.
                shared_workspace_ids.add(wid)
            summary = {
                "workspace_id": wid,
                "workspace_name": workspace.get("workspace_name") or "My Workspace",
                "member_count": len(members) if is_owner else None,
                "role": membership.get("role"),
                "owned_by_current_user": is_owner,
                "transfer_ready": is_owner and any(member.get("role") == "admin" for member in others),
            }
            summaries.append(summary)
            if is_owner and others:
                if not summary["transfer_ready"]:
                    blockers.append({
                        "workspace_id": wid,
                        "reason": "Promote another workspace member to admin before transferring ownership.",
                    })
                else:
                    blockers.append({
                        "workspace_id": wid,
                        "reason": "Transfer workspace ownership to an existing admin before account deletion.",
                    })

        deletion_workspace_ids = [
            item["workspace_id"] for item in summaries
            if item["owned_by_current_user"] and item["member_count"] <= 1
        ]
        admin = SupabaseAdminRestClient()
        worker_online = account_deletion_is_enabled() and admin.is_account_deletion_worker_online()
        active_leases = admin.list_account_deletion_active_leases(deletion_workspace_ids)
        if active_leases:
            blockers.append({
                "reason": "Wait for active render or upload workers to finish before deleting a workspace.",
                "active_lease_count": len(active_leases),
                "latest_lease_expiry": max(item["lease_until"] for item in active_leases),
            })
        storage_objects = []
        offset = 0
        while True:
            page = admin.list_account_deletion_storage_objects(user_id, limit=1000, offset=offset, workspace_ids=deletion_workspace_ids)
            storage_objects.extend(page)
            if len(page) < 1000:
                break
            offset += len(page)
        personal_gallery_images = admin.list_account_personal_gallery_images(user_id)
        personal_gallery_keys = {
            key for item in personal_gallery_images
            for key in (item.get("storage_key"), item.get("thumbnail_key"))
            if key
        }
        connections = admin.list_social_connections_for_workspaces(deletion_workspace_ids)
        credential_cleanup_count = len(connections)
        provider_grants_to_revoke = 0
        shared_provider_grants_preserved = 0
        seen_provider_accounts = set()
        for connection in connections:
            if connection.get("status") != "connected":
                continue
            provider = connection.get("provider") or "youtube"
            provider_account_id = connection.get("provider_account_id")
            provider_key = (provider, provider_account_id)
            if not provider_account_id or provider_key in seen_provider_accounts:
                continue
            seen_provider_accounts.add(provider_key)
            if admin.has_active_connection_outside_workspaces(
                provider_account_id,
                deletion_workspace_ids,
                provider=provider,
            ):
                shared_provider_grants_preserved += 1
            else:
                provider_grants_to_revoke += 1
                if not admin.get_credential(str(connection.get("connection_id"))):
                    blockers.append({
                        "reason": f"A connected {provider} account has no stored refresh credential to revoke safely.",
                        "connection_id": connection.get("connection_id"),
                    })
        bucket_counts = {}
        shared_storage_count = 0
        unclassified_storage_count = 0
        user_owned_storage_count = 0
        buckets_by_name = {}
        allowed_storage_buckets = {"acs-assets", "acs-gallery", "acs-outputs", "nexus-shorts"}
        for obj in storage_objects:
            object_name = obj.get("name") or ""
            buckets_by_name.setdefault(object_name, set()).add(obj.get("bucket_id"))
            if obj.get("bucket_id") not in allowed_storage_buckets:
                blockers.append({
                    "reason": "An account Storage object uses an unsupported bucket and requires safe mapping.",
                    "bucket_id": obj.get("bucket_id") or "unknown",
                })
        if any(len(values) > 1 for values in buckets_by_name.values()):
            blockers.append({"reason": "Storage contains duplicate object paths across buckets; resolve the ambiguity before deletion."})
        for obj in storage_objects:
            bucket = obj.get("bucket_id") or "unknown"
            bucket_counts[bucket] = bucket_counts.get(bucket, 0) + 1
            if obj.get("owner") == user_id or obj.get("owner_id") == user_id:
                user_owned_storage_count += 1
            workspace_prefix = (obj.get("name") or "").split("/", 1)[0]
            if workspace_prefix in shared_workspace_ids:
                shared_storage_count += 1
            elif workspace_prefix not in deletion_workspace_ids and obj.get("name") not in personal_gallery_keys:
                unclassified_storage_count += 1
        if shared_storage_count:
            blockers.append({
                "reason": "Some Storage objects owned by this account belong to shared workspaces. Re-upload or safely transfer those files before deleting the account.",
                "storage_object_count": shared_storage_count,
            })
        if unclassified_storage_count:
            blockers.append({
                "reason": "Some account-owned Storage objects cannot be mapped safely to a workspace. Map or remove them before account deletion.",
                "storage_object_count": unclassified_storage_count,
            })
        return {
            "ownership_clear": not any(item.get("workspace_id") for item in blockers),
            "storage_clear": shared_storage_count == 0 and unclassified_storage_count == 0,
            "preflight_clear": not blockers,
            "workspaces": summaries,
            "owned_workspaces": [item for item in summaries if item["owned_by_current_user"]],
            "active_worker_lease_count": len(active_leases),
            "youtube_oauth": {
                "workspace_connections_to_clean": credential_cleanup_count,
                "provider_grants_to_revoke": provider_grants_to_revoke,
                "provider_grants_preserved_for_other_workspaces": shared_provider_grants_preserved,
            },
            "storage": {
                "cleanup_candidate_object_count": len(storage_objects),
                "account_owned_object_count": user_owned_storage_count,
                "personal_gallery_image_count": len(personal_gallery_images),
                "unclassified_object_blockers": unclassified_storage_count,
                "objects_by_bucket": bucket_counts,
                "shared_workspace_object_blockers": shared_storage_count,
            },
            "blockers": blockers,
            "account_deletion_enabled": worker_online,
            "account_deletion_worker_online": worker_online,
            "account_deletion_reason": None if worker_online else "The hosted account deletion API and a live cleanup worker must both be enabled after the reviewed migration is applied and free-tier service configuration is verified.",
        }
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except SupabaseAdminError as exc:
        raise HTTPException(status_code=503, detail="Account deletion preflight could not verify Storage ownership safely") from exc

@app.post("/api/hosted/account/deletion/request")
def hosted_account_deletion_request(req: HostedAccountDeletionReq, request: Request):
    """Queue an explicitly confirmed deletion only after fresh authentication."""
    if not account_deletion_is_enabled():
        raise HTTPException(status_code=503, detail="Account deletion is not enabled for this deployment")
    user = request.state.hosted_user
    if not has_recent_password_reauthentication(user):
        raise HTTPException(status_code=403, detail="Fresh password sign-in is required before account deletion")

    user_id = user["user_id"]
    try:
        admin = SupabaseAdminRestClient()
        if getattr(request.state, "account_deletion_tombstoned", False):
            # A prior request already passed preflight and atomically created both
            # tombstone and queue row. Do not rerun preflight: active leases or
            # changed membership visibility must not strand session revocation.
            queued = admin.get_account_deletion_request(user_id)
            if not queued:
                raise SupabaseAdminError("Existing tombstone has no verifiable deletion request")
        else:
            preflight = hosted_account_deletion_preflight(request)
            if not preflight.get("account_deletion_enabled"):
                raise HTTPException(status_code=503, detail="The account deletion worker is not online; no deletion request was queued")
            if not preflight.get("preflight_clear"):
                raise HTTPException(status_code=409, detail={
                    "message": "Resolve account deletion blockers before confirming deletion",
                    "blockers": preflight.get("blockers", []),
                })
            queued = admin.enqueue_account_deletion(user_id, {
                "preflight_clear": True,
                "workspace_ids": [item["workspace_id"] for item in preflight.get("workspaces", [])],
                "requested_at": datetime.now(timezone.utc).isoformat(),
            })
            if not queued:
                raise SupabaseAdminError("Account deletion queue did not return a durable request")
        if not queued.get("sessions_revoked"):
            admin.revoke_user_sessions(request.state.hosted_access_token)
            if not admin.mark_account_deletion_sessions_revoked(user_id):
                raise SupabaseAdminError("Account deletion session revocation state could not be persisted")
        return {
            "status": queued.get("status", "pending"),
            "phase": queued.get("phase", "queued"),
            "message": "Deletion request is durably queued. Cleanup will run asynchronously and can be retried safely.",
        }
    except SupabaseAdminError as exc:
        raise HTTPException(
            status_code=503,
            detail="The deletion request is safely retained, but session revocation or queue verification needs retry. Submit the same confirmation again.",
        ) from exc


@app.get("/api/hosted/workspaces/{workspace_id}/channels")
def hosted_workspace_channels(workspace_id: str, request: Request):
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        rows = client.select("shorts_channels", {
            "select": "channel_id,platform,provider_channel_id,display_name,persona,is_active,created_at,updated_at",
            "workspace_id": f"eq.{workspace_id}",
            "order": "created_at.desc",
        }) or []
        items = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            item = dict(row)
            item["connection_mode"] = "oauth"
            item["manual_registered"] = False
            item["selectable_for_jobs"] = True
            items.append(item)
        manual_count = 0
        # Manual registrations live in the existing hosted connection store so
        # the feature works on the live schema without a pending migration.
        for row in _list_manual_channel_rows(client, workspace_id):
            decoded = decode_manual_connection(row)
            if not decoded:
                continue
            manual_count += 1
            items.append({
                **decoded,
                "channel_id": decoded["connection_id"],
                "provider_channel_id": decoded["handle"],
                "persona": "수동 등록",
                "is_active": True,
            })
        return {"items": items, "manual_count": manual_count}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


class HostedStudioTimelineCommandReq(BaseModel):
    expected_revision: int = Field(ge=1)
    command: dict

    class Config:
        extra = "forbid"


class HostedStudioProjectSaveReq(BaseModel):
    expected_revision: int = Field(ge=0)
    project: dict

    class Config:
        extra = "forbid"


@app.get("/api/hosted/workspaces/{workspace_id}/jobs/{job_id}/studio-project")
def hosted_studio_project_get(workspace_id: str, job_id: UUID, request: Request):
    """Load the versioned editor document through a membership-checked SQL RPC."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        project = client.rpc("load_hosted_studio_project", {
            "p_workspace_id": workspace_id, "p_job_id": str(job_id),
        })
        return {"project": project, "revision": project.get("revision", 0) if isinstance(project, dict) else 0}
    except SupabaseRestError as exc:
        _hosted_studio_rpc_error(exc)


@app.put("/api/hosted/workspaces/{workspace_id}/jobs/{job_id}/studio-project")
def hosted_studio_project_save(
    workspace_id: str, job_id: UUID, req: HostedStudioProjectSaveReq, request: Request
):
    """Validate and atomically persist a workspace-owned immutable project revision."""
    _validate_workspace_id(workspace_id)
    try:
        project = validate_project_document(req.project)
    except ProjectValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if len(str(project).encode("utf-8")) > 2 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Studio project exceeds the 2 MiB limit")
    client = _hosted_rest_client(request)
    try:
        result = client.rpc("save_hosted_studio_project", {
            "p_workspace_id": workspace_id,
            "p_job_id": str(job_id),
            "p_expected_revision": req.expected_revision,
            "p_document": project,
        })
        if not isinstance(result, dict) or result.get("saved") is not True:
            raise HTTPException(status_code=503, detail="Studio project save could not be confirmed")
        return result
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_studio_rpc_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/jobs/{job_id}/studio-project/commands")
def hosted_studio_project_command(
    workspace_id: str, job_id: UUID, req: HostedStudioTimelineCommandReq, request: Request
):
    """Apply a deterministic clip edit and persist it as the next immutable revision."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        current = client.rpc("load_hosted_studio_project", {
            "p_workspace_id": workspace_id, "p_job_id": str(job_id),
        })
        if not isinstance(current, dict):
            raise HTTPException(status_code=409, detail="Initialize the Studio project before editing clips")
        if current.get("revision") != req.expected_revision:
            raise HTTPException(status_code=409, detail="Studio project changed; reload the latest revision")
        try:
            updated = apply_timeline_command(current, req.command)
        except ProjectValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        result = client.rpc("save_hosted_studio_project", {
            "p_workspace_id": workspace_id,
            "p_job_id": str(job_id),
            "p_expected_revision": req.expected_revision,
            "p_document": updated,
        })
        if not isinstance(result, dict) or result.get("saved") is not True:
            raise HTTPException(status_code=503, detail="Studio timeline edit could not be confirmed")
        return result
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_studio_rpc_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/jobs/{job_id}/studio-assets")
def hosted_studio_asset_list(workspace_id: str, job_id: UUID, request: Request):
    """List private Studio assets only within the verified workspace and job boundary."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        jobs = client.select("shorts_jobs", {
            "select": "job_id,stage",
            "workspace_id": f"eq.{workspace_id}",
            "job_id": f"eq.{job_id}",
            "limit": "1",
        }) or []
        if not jobs:
            raise HTTPException(status_code=404, detail="Workspace job not found")
        rows = client.select("shorts_assets", {
            "select": "asset_id,asset_kind,media_type,size_bytes,created_at",
            "workspace_id": f"eq.{workspace_id}",
            "storage_key": f"like.{workspace_id}/{job_id}/%",
            "deleted_at": "is.null",
            "order": "created_at.desc",
            "limit": "32",
        }) or []
        assets = []
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict):
                continue
            try:
                size_bytes = int(row.get("size_bytes") or 0)
            except (TypeError, ValueError, OverflowError):
                size_bytes = 0
            assets.append({
                "asset_id": str(row.get("asset_id") or ""),
                "asset_kind": str(row.get("asset_kind") or ""),
                "media_type": str(row.get("media_type") or ""),
                "size_bytes": max(0, size_bytes),
                "created_at": row.get("created_at"),
            })
        return {"assets": assets}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/jobs/{job_id}/studio-assets")
async def hosted_studio_asset_upload(workspace_id: str, job_id: UUID, request: Request):
    """Upload a bounded private Studio source asset after membership and job-stage checks."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        role = _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        if role not in {"owner", "admin", "editor"}:
            raise HTTPException(status_code=403, detail="Workspace editor access is required")
        jobs = client.select("shorts_jobs", {
            "select": "job_id,stage",
            "workspace_id": f"eq.{workspace_id}",
            "job_id": f"eq.{job_id}",
            "limit": "1",
        }) or []
        if not jobs:
            raise HTTPException(status_code=404, detail="Workspace job not found")
        if str(jobs[0].get("stage") or "") != "queued":
            raise HTTPException(status_code=409, detail="Studio assets are locked after approval or render handoff")
        existing_assets = client.select("shorts_assets", {
            "select": "asset_id,size_bytes",
            "workspace_id": f"eq.{workspace_id}",
            "storage_key": f"like.{workspace_id}/{job_id}/%",
            "deleted_at": "is.null",
            "limit": "33",
        }) or []
        if len(existing_assets) >= 32:
            raise HTTPException(status_code=409, detail="A Studio job can contain at most 32 source assets")
        existing_bytes = sum(max(0, int(row.get("size_bytes") or 0)) for row in existing_assets)
        if existing_bytes >= 250 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Studio source assets exceed the 250 MB job limit")
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)

    upload = None
    storage_key = None
    try:
        form = await request.form()
        upload = form.get("file")
        if upload is None or not hasattr(upload, "read") or not hasattr(upload, "filename"):
            raise HTTPException(status_code=422, detail="A Studio media file is required")
        content_type = str(getattr(upload, "content_type", "") or "").lower().strip()
        allowed_types = {
            "video/mp4": ("source_video", "mp4"),
            "image/png": ("image", "png"),
            "image/jpeg": ("image", "jpg"),
            "audio/mpeg": ("audio", "mp3"),
            "audio/wav": ("audio", "wav"),
            "audio/x-wav": ("audio", "wav"),
        }
        media = allowed_types.get(content_type)
        if not media:
            raise HTTPException(status_code=415, detail="Only MP4, PNG, JPEG, MP3, and WAV assets are supported")
        content = await upload.read(50 * 1024 * 1024 + 1)
        if not content:
            raise HTTPException(status_code=422, detail="Studio media file is empty")
        if len(content) > 50 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Studio media files must be 50 MB or smaller")
        if existing_bytes + len(content) > 250 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Studio source assets exceed the 250 MB job limit")
        valid_signature = (
            content_type == "video/mp4" and len(content) >= 12 and content[4:8] == b"ftyp"
            or content_type == "image/png" and content.startswith(b"\x89PNG\r\n\x1a\n")
            or content_type == "image/jpeg" and content.startswith(b"\xff\xd8\xff")
            or content_type == "audio/mpeg" and (content.startswith(b"ID3") or (len(content) > 1 and content[0] == 0xFF and content[1] & 0xE0 == 0xE0))
            or content_type in {"audio/wav", "audio/x-wav"} and len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WAVE"
        )
        if not valid_signature:
            raise HTTPException(status_code=415, detail="Media content does not match its declared file type")
        asset_id = secrets.token_hex(16)
        asset_kind, extension = media
        storage_key = f"{workspace_id}/{job_id}/{asset_id}-source.{extension}"
        admin = SupabaseAdminRestClient()
        admin.upload_storage_object(storage_key, content, content_type)
        registered = client.rpc("register_hosted_studio_asset", {
            "p_workspace_id": workspace_id,
            "p_job_id": str(job_id),
            "p_asset_kind": asset_kind,
            "p_storage_key": storage_key,
            "p_media_type": content_type,
            "p_size_bytes": len(content),
            "p_checksum_sha256": hashlib.sha256(content).hexdigest(),
        })
        if not isinstance(registered, dict) or not registered.get("asset_id"):
            raise HTTPException(status_code=502, detail="Studio media metadata could not be confirmed")
        return {"asset": {
            "asset_id": registered["asset_id"],
            "media_type": content_type,
            "size_bytes": len(content),
            "asset_kind": asset_kind,
        }}
    except HTTPException:
        if storage_key:
            try:
                cleanup = SupabaseAdminRestClient()
                # A registration response can be lost after the SQL transaction
                # commits. Remove both the possible metadata row and object.
                cleanup.delete_asset(storage_key)
                cleanup.delete_storage_object(storage_key)
            except Exception:
                logger.warning("Could not clean up Studio upload after rejection for job %s", job_id)
        raise
    except SupabaseRestError as exc:
        if storage_key:
            try:
                cleanup = SupabaseAdminRestClient()
                cleanup.delete_asset(storage_key)
                cleanup.delete_storage_object(storage_key)
            except Exception:
                logger.warning("Could not clean up unregistered Studio upload for job %s", job_id)
        if exc.status_code == 409:
            raise HTTPException(status_code=409, detail="Studio job is no longer editable") from exc
        _hosted_rest_error(exc)
    except SupabaseAdminError as exc:
        if storage_key:
            try:
                cleanup = SupabaseAdminRestClient()
                cleanup.delete_asset(storage_key)
                cleanup.delete_storage_object(storage_key)
            except Exception:
                logger.warning("Could not clean up failed Studio upload for job %s", job_id)
        raise HTTPException(status_code=502, detail="Studio media upload could not be stored") from exc
    except Exception as exc:
        # Unexpected client/runtime failures after object creation must not leave
        # an orphaned private object behind. Keep provider details out of the API.
        if storage_key:
            try:
                cleanup = SupabaseAdminRestClient()
                try:
                    cleanup.delete_asset(storage_key)
                except Exception:
                    logger.warning("Could not clean up Studio upload metadata for job %s", job_id)
                try:
                    cleanup.delete_storage_object(storage_key)
                except Exception:
                    logger.warning("Could not clean up Studio upload object for job %s", job_id)
            except Exception:
                logger.warning("Could not initialize Studio upload cleanup for job %s", job_id)
        raise HTTPException(status_code=502, detail="Studio media upload could not be stored") from exc
    finally:
        if upload is not None and hasattr(upload, "close"):
            await upload.close()


@app.get("/api/hosted/workspaces/{workspace_id}/jobs/{job_id}/studio-assets/{asset_id}/signed-url")
def hosted_studio_asset_signed_url(workspace_id: str, job_id: UUID, asset_id: UUID, request: Request):
    """Issue a short-lived private-media URL scoped to the exact workspace job."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        rows = client.select("shorts_assets", {
            "select": "storage_key,media_type",
            "workspace_id": f"eq.{workspace_id}",
            "storage_key": f"like.{workspace_id}/{job_id}/%",
            "asset_id": f"eq.{asset_id}",
            "deleted_at": "is.null",
            "limit": "1",
        }) or []
        if not rows:
            raise HTTPException(status_code=404, detail="Studio media asset not found")
        signed_url = SupabaseAdminRestClient().create_signed_url(rows[0]["storage_key"], 300)
        return {"url": signed_url, "media_type": rows[0].get("media_type") or ""}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except SupabaseAdminError as exc:
        raise HTTPException(status_code=502, detail="Studio media preview is temporarily unavailable") from exc


@app.delete("/api/hosted/workspaces/{workspace_id}/jobs/{job_id}/studio-assets/{asset_id}")
def hosted_studio_asset_delete(workspace_id: str, job_id: UUID, asset_id: UUID, request: Request):
    """Atomically delete only an unreferenced asset belonging to this queued job."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        role = _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        if role not in {"owner", "admin", "editor"}:
            raise HTTPException(status_code=403, detail="Workspace editor access is required")

        # The RPC locks the job row, checks the current project references, and
        # deletes the asset row in one transaction. Separate REST reads followed
        # by deletion allowed a concurrent project save to create a dangling ref.
        result = client.rpc("delete_hosted_studio_asset", {
            "p_workspace_id": workspace_id,
            "p_job_id": str(job_id),
            "p_asset_id": str(asset_id),
        })
        if not isinstance(result, dict) or result.get("deleted") is not True:
            raise HTTPException(status_code=502, detail="Studio media deletion could not be confirmed")
        cleanup_id = str(result.get("cleanup_id") or "")
        cleanup_status = str(result.get("cleanup_status") or "pending")
        storage_key = str(result.get("storage_key") or "")
        if not cleanup_id or not storage_key.startswith(f"{workspace_id}/{job_id}/"):
            raise HTTPException(status_code=502, detail="Studio media deletion returned an invalid cleanup record")
        if cleanup_status == "completed":
            return {"deleted": True, "cleanup_status": "completed"}
        admin = SupabaseAdminRestClient()
        try:
            admin.delete_storage_object(storage_key)
        except SupabaseAdminError as exc:
            # The database queue row survives this failure. Repeating the same
            # DELETE request resumes the exact object cleanup without requiring
            # the already-deleted shorts_assets row.
            try:
                admin.finish_hosted_studio_asset_cleanup(
                    cleanup_id, success=False, error_code="storage_delete_failed"
                )
            except SupabaseAdminError:
                logger.warning("Studio cleanup retry state could not be updated for job %s", job_id)
            raise HTTPException(
                status_code=502,
                detail="Studio media was detached safely; storage cleanup is queued for retry",
            ) from exc
        if not admin.finish_hosted_studio_asset_cleanup(cleanup_id, success=True):
            raise HTTPException(
                status_code=502,
                detail="Studio media was removed; cleanup acknowledgement is queued for retry",
            )
        return {"deleted": True, "cleanup_status": "completed"}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        # PostgREST deliberately sanitizes database exception text. Use its
        # HTTP status contract rather than matching hidden SQL error messages.
        if exc.status_code == 409:
            raise HTTPException(
                status_code=409,
                detail="Studio media is referenced or the job is no longer editable",
            ) from exc
        if exc.status_code == 404:
            raise HTTPException(status_code=404, detail="Studio media asset or job not found") from exc
        _hosted_rest_error(exc)
    except SupabaseAdminError as exc:
        raise HTTPException(status_code=502, detail="Studio media cleanup is temporarily unavailable") from exc

@app.get("/api/hosted/workspaces/{workspace_id}/jobs")
def hosted_workspace_jobs(
    workspace_id: str,
    request: Request,
    limit: int = 50,
    offset: int = 0,
):
    _validate_workspace_id(workspace_id)
    if limit < 1 or limit > 100 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid jobs pagination")
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        # Fetch one extra row to determine whether another page exists without
        # requiring a separate count query or exposing rows outside this tenant.
        rows = client.select("shorts_jobs", {
            "select": "job_id,channel_id,topic,title,script,stage,approval_status,privacy_status,output_storage_key,created_at,updated_at",
            "workspace_id": f"eq.{workspace_id}",
            "order": "created_at.desc,job_id.desc",
            "limit": str(limit + 1),
            "offset": str(offset),
        }) or []
        has_more = len(rows) > limit
        items = rows[:limit]
        for item in items:
            item["has_preview"] = bool(item.pop("output_storage_key", None))
        return {
            "items": items,
            "has_more": has_more,
            "next_offset": offset + len(items) if has_more else None,
        }
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/jobs/{job_id}/events")
def hosted_workspace_job_events(
    workspace_id: str,
    job_id: UUID,
    request: Request,
    limit: int = 50,
    offset: int = 0,
):
    """Return tenant-scoped, credential-safe operational history for one job."""
    _validate_workspace_id(workspace_id)
    if limit < 1 or limit > 100 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid job event pagination")
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        _require_workspace_member(client, workspace_id, user_id)
        jobs = client.select("shorts_jobs", {
            "select": "job_id",
            "workspace_id": f"eq.{workspace_id}",
            "job_id": f"eq.{job_id}",
            "limit": "1",
        }) or []
        if not jobs:
            raise HTTPException(status_code=404, detail="Job not found")
        rows = client.select("shorts_job_events", {
            "select": "event_id,event_type,details,created_at",
            "workspace_id": f"eq.{workspace_id}",
            "job_id": f"eq.{job_id}",
            "order": "created_at.desc,event_id.desc",
            "limit": str(limit + 1),
            "offset": str(offset),
        }) or []
        has_more = len(rows) > limit
        items = []
        safe_detail_keys = {
            "stage", "attempt", "error_type", "progress", "percent",
            "phase", "retry_after_seconds", "qa_status",
            "qa_passed_count", "qa_failed_count", "qa_error_codes",
        }
        for row in rows[:limit]:
            raw_details = row.get("details")
            details = {}
            if isinstance(raw_details, dict):
                for key in safe_detail_keys:
                    if key not in raw_details:
                        continue
                    value = raw_details[key]
                    if key == "qa_error_codes":
                        if isinstance(value, list):
                            codes = [
                                item[:40] for item in value[:20]
                                if isinstance(item, str) and item
                                and len(item) <= 40
                                and all(char.isascii() and (char.isalnum() or char in "._-") for char in item)
                            ]
                            details[key] = codes
                        continue
                    if isinstance(value, (str, int, float, bool)) or value is None:
                        if isinstance(value, str):
                            value = value[:120]
                        details[key] = value
            items.append({
                "event_id": row.get("event_id"),
                "event_type": str(row.get("event_type") or "unknown")[:100],
                "details": details,
                "created_at": row.get("created_at"),
            })
        return {
            "items": items,
            "has_more": has_more,
            "next_offset": offset + len(items) if has_more else None,
        }
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


RENDER_QUEUE_STALL_MINUTES = 15
RENDER_EVENT_TYPES = (
    "render.started", "render.phase", "render.qa_passed", "render.qa_failed",
    "render.completed", "render.failed",
)


def _age_minutes(value, now: datetime):
    raw = str(value or "").strip()
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return max(0, int((now - parsed.astimezone(timezone.utc)).total_seconds() // 60))


@app.get("/api/hosted/workspaces/{workspace_id}/render-queue")
def hosted_workspace_render_queue(workspace_id: str, request: Request):
    """Report whether queued Shorts jobs are being consumed by a render worker."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        workspace_filter = {"workspace_id": f"eq.{workspace_id}"}
        queued_count = client.count("shorts_jobs", {**workspace_filter, "stage": "eq.queued"})
        oldest_rows = client.select("shorts_jobs", {
            "select": "job_id,topic,title,created_at",
            "workspace_id": f"eq.{workspace_id}",
            "stage": "eq.queued",
            "order": "created_at.asc,job_id.asc",
            "limit": "1",
        }) or []
        event_rows = client.select("shorts_job_events", {
            "select": "event_type,created_at",
            "workspace_id": f"eq.{workspace_id}",
            "event_type": "in.(" + ",".join(RENDER_EVENT_TYPES) + ")",
            "order": "created_at.desc,event_id.desc",
            "limit": "1",
        }) or []
        oldest = oldest_rows[0] if oldest_rows and isinstance(oldest_rows[0], dict) else {}
        last_event = event_rows[0] if event_rows and isinstance(event_rows[0], dict) else {}
        now = datetime.now(timezone.utc)
        waiting_minutes = _age_minutes(oldest.get("created_at"), now) if queued_count else None
        last_event_minutes = _age_minutes(last_event.get("created_at"), now)
        worker_seen_recently = (
            last_event_minutes is not None and last_event_minutes <= RENDER_QUEUE_STALL_MINUTES
        )
        stalled = bool(
            queued_count > 0
            and waiting_minutes is not None
            and waiting_minutes >= RENDER_QUEUE_STALL_MINUTES
            and not worker_seen_recently
        )
        state = "empty" if queued_count == 0 else ("stalled" if stalled else "queued")
        return {
            "workspace_id": workspace_id,
            "queued_count": queued_count,
            "state": state,
            "stalled": stalled,
            "stall_threshold_minutes": RENDER_QUEUE_STALL_MINUTES,
            "oldest_queued_job_id": oldest.get("job_id"),
            "oldest_queued_title": str(oldest.get("title") or oldest.get("topic") or "")[:200],
            "oldest_queued_at": oldest.get("created_at") if queued_count else None,
            "oldest_waiting_minutes": waiting_minutes,
            "last_render_event_type": last_event.get("event_type"),
            "last_render_event_at": last_event.get("created_at"),
            "last_render_event_minutes": last_event_minutes,
            "worker_seen_recently": worker_seen_recently,
            "render_worker_enabled": _hosted_worker_enabled("NEXUS_HOSTED_WORKER_ENABLED"),
            "action_hint": (
                "렌더 워커가 제작 대기 작업을 처리하지 않고 있습니다. "
                "GitHub Actions 렌더 워커(NEXUS_RENDER_WORKER_ENABLED)를 활성화하거나 "
                "집 PC에서 python hosted_worker.py --drain --max-jobs 2 를 실행하세요."
            ) if stalled else "",
        }
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/topic-queue")
def hosted_topic_queue_list(workspace_id: str, request: Request):
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        _require_workspace_member(client, workspace_id, user_id)
        items = client.select("shorts_topic_queue", {
            "select": "topic_id,topic,source,region,category,source_name,source_url,created_at",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user_id}",
            "order": "created_at.desc,topic_id.desc",
            "limit": "50",
        }) or []
        return {"items": items, "storage": "server"}
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(
                status_code=503,
                detail="서버 저장형 주제 큐의 데이터베이스 마이그레이션이 아직 적용되지 않았습니다.",
            ) from exc
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/topic-queue")
def hosted_topic_queue_add(
    workspace_id: str, req: HostedTopicQueueCreateReq, request: Request
):
    _validate_workspace_id(workspace_id)
    topic = " ".join(req.topic.split())
    if not topic:
        raise HTTPException(status_code=422, detail="Topic is required")
    source_url = req.source_url.strip() if req.source_url else None
    if source_url and not source_url.startswith("https://"):
        raise HTTPException(status_code=422, detail="Only HTTPS source URLs are accepted")
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, user_id)
        rows = client.insert("shorts_topic_queue", {
            "workspace_id": workspace_id,
            "user_id": user_id,
            "topic": topic,
            "source": req.source.strip() or "manual",
            "region": req.region.strip(),
            "category": req.category.strip(),
            "source_name": req.source_name.strip(),
            "source_url": source_url,
        }) or []
        if not rows:
            raise HTTPException(status_code=403, detail="Workspace topic queue write was denied")
        return {"item": rows[0], "storage": "server"}
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(
                status_code=503,
                detail="서버 저장형 주제 큐의 데이터베이스 마이그레이션이 아직 적용되지 않았습니다.",
            ) from exc
        if exc.status_code == 409:
            raise HTTPException(status_code=409, detail="이미 저장된 주제입니다.") from exc
        _hosted_rest_error(exc)


@app.delete("/api/hosted/workspaces/{workspace_id}/topic-queue/{topic_id}")
def hosted_topic_queue_delete(workspace_id: str, topic_id: UUID, request: Request):
    _validate_workspace_id(workspace_id)
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, user_id)
        client.delete("shorts_topic_queue", {
            "topic_id": f"eq.{topic_id}",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user_id}",
        })
        return {"deleted": True}
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(
                status_code=503,
                detail="서버 저장형 주제 큐의 데이터베이스 마이그레이션이 아직 적용되지 않았습니다.",
            ) from exc
        _hosted_rest_error(exc)


class ProductionRequestsArchiveReq(BaseModel):
    request_ids: list[UUID] = Field(min_length=1, max_length=100)


_PRODUCTION_REQUEST_FIELDS = (
    "request_id,kind,title,region,source_name,status,created_at,updated_at,archived_at"
)


@app.get("/api/hosted/workspaces/{workspace_id}/production-requests")
def hosted_production_requests_list(
    workspace_id: str, request: Request, include_archived: bool = False
):
    """List the workspace's unified production requests (archived ones only on request)."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        _require_workspace_member(client, workspace_id, user_id)
        params = {
            "select": _PRODUCTION_REQUEST_FIELDS,
            "workspace_id": f"eq.{workspace_id}",
            "order": "created_at.desc,request_id.desc",
            "limit": "200",
        }
        if not include_archived:
            params["archived_at"] = "is.null"
        return {"items": client.select("production_requests", params) or []}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/production-requests/archive")
def hosted_production_requests_archive(
    workspace_id: str, req: ProductionRequestsArchiveReq, request: Request
):
    """Archive (hide on the server) production requests. Rows are kept, never deleted.

    Editors and above only: the table's row-level security allows the update for those roles,
    and a row that is already archived or not visible is simply not counted.
    """
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    ids = ",".join(sorted({str(i) for i in req.request_ids}))
    try:
        _require_workspace_member(client, workspace_id, user_id)
        rows = client.update(
            "production_requests",
            {
                "workspace_id": f"eq.{workspace_id}",
                "request_id": f"in.({ids})",
                "archived_at": "is.null",
            },
            {
                "status": "archived",
                "archived_at": datetime.now(timezone.utc).isoformat(),
            },
            select_params="request_id",
            prefer="return=representation",
        ) or []
        return {"archived": len(rows), "request_ids": [r.get("request_id") for r in rows]}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


# ---------------------------------------------------------------------------
# Lip-sync video orders (kind = 'lipsync_video' on production_requests).
# DRAFT: needs migration 20261229120000_nexus_lipsync_orders.sql applied separately.
#   editor (bearer)  : create order, list, approve, signed link to a result file
#   home PC (X-Api-Key): list/claim order, upload mp4+srt, report result or failure
#   assistant (X-Api-Key): list APPROVED orders, signed link, report published
# Nothing here publishes anything, and nothing here can approve with an API key.
# ---------------------------------------------------------------------------

_LIPSYNC_ORDER_TTL_HOURS = 24
_LIPSYNC_MAX_BYTES = {"mp4": 150 * 1024 * 1024, "srt": 1024 * 1024}
_LIPSYNC_CONTENT_TYPE = {"mp4": "video/mp4", "srt": "application/x-subrip"}
_LIPSYNC_FILE_NAME = {"mp4": "video.mp4", "srt": "subtitles.srt"}
_LIPSYNC_PRIVACY = ("private", "unlisted", "public")


class LipsyncAutoFacts(BaseModel):
    """Measured facts of a found video; the home PC writes the script from these only."""
    model_config = {"extra": "forbid"}
    title: str = Field(min_length=1, max_length=300)
    title_ko: str = Field(default="", max_length=300)
    category: str = Field(default="", max_length=60)
    url: str = Field(default="", max_length=300, pattern=r"^(https://[^\s]+)?$")
    age_hours: float | None = Field(default=None, ge=0, le=8760)
    views: int | None = Field(default=None, ge=0)
    rate_per_hour: int | None = Field(default=None, ge=0)
    first: list[str] = Field(default_factory=list, max_length=10)
    then: list[str] = Field(default_factory=list, max_length=10)
    markets: list[str] = Field(default_factory=list, max_length=10)
    countries: int | None = Field(default=None, ge=0, le=250)
    in_korea: bool | None = None
    why: list[str] = Field(default_factory=list, max_length=6)
    review_flag: bool = False
    clip_rules: list[str] = Field(default_factory=list, max_length=8)

    @model_validator(mode="after")
    def _clip_review_flag(self):
        """Film, entertainment and comedy are short clips only; songs are explainers only: flag them and attach the rules."""
        from auto_make import CLIP_RULES, MUSIC_CATEGORY, SONG_RULES, needs_clip_review
        if self.category == MUSIC_CATEGORY:
            # a song is someone else's work: always flagged, always under the song rules
            self.review_flag = True
            if not set(SONG_RULES) <= set(self.clip_rules):
                self.clip_rules = list(SONG_RULES)
        elif needs_clip_review(self.category, self.title):
            self.review_flag = True
            if not self.clip_rules:
                self.clip_rules = list(CLIP_RULES)
        return self


class LipsyncOrderSpec(BaseModel):
    announcer: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    script: str = Field(default="", max_length=3000)
    auto: LipsyncAutoFacts | None = None
    voice: str = Field(default="", max_length=40, pattern=r"^[A-Za-z0-9_-]*$")
    srt: bool = True
    rights_confirmed: bool = False


class LipsyncOrderRejectReq(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class LipsyncOrderCreateReq(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    spec: LipsyncOrderSpec


class LipsyncClaimReq(BaseModel):
    request_id: UUID


class LipsyncFileInfo(BaseModel):
    bytes: int = Field(gt=0, le=150 * 1024 * 1024)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class LipsyncCheck(BaseModel):
    """What the home PC's own review says. Advice only: a person decides."""
    advice: str = Field(pattern="^(approve|hold)$")
    script: str = Field(default="", max_length=1500)
    reasons: list[str] = Field(default_factory=list, max_length=8)


class LipsyncResultReq(BaseModel):
    request_id: UUID
    mp4: LipsyncFileInfo
    srt: LipsyncFileInfo
    check: LipsyncCheck | None = None


class LipsyncFailReq(BaseModel):
    request_id: UUID
    error: str = Field(default="", max_length=1000)


class LipsyncPublishedReq(BaseModel):
    request_id: UUID
    url: str = Field(min_length=9, max_length=2048)
    privacy: str = "public"


def _lipsync_rpc(name: str, params: dict):
    try:
        result = SupabaseAnonRpcClient().rpc(name, params)
    except SupabaseRestError as exc:
        if exc.provider_code == "55000":
            raise HTTPException(status_code=409, detail="Order is not in a state that allows this step") from exc
        _watcher_publish_rpc_error(exc)
    return result if isinstance(result, dict) else {}


def _lipsync_admin_client() -> SupabaseAdminRestClient:
    try:
        client = SupabaseAdminRestClient()
    except SupabaseAdminError as exc:
        raise HTTPException(status_code=503, detail="Lip-sync file storage is not configured on this server") from exc
    return client


def _lipsync_storage_error(exc: SupabaseAdminError):
    raise HTTPException(status_code=exc.status_code if exc.status_code in (400, 403, 404, 413) else 502,
                        detail="Lip-sync file storage is temporarily unavailable") from exc


def _lipsync_files_from_row(row: dict, workspace_id: str, request_id: str) -> dict:
    """Only storage keys of THIS workspace/order are ever returned or signed."""
    files = row.get("result_files") if isinstance(row.get("result_files"), dict) else {}
    prefix = f"{workspace_id}/lipsync/{request_id}/"
    out = {}
    for role in ("mp4", "srt"):
        info = files.get(role) if isinstance(files.get(role), dict) else {}
        path = str(info.get("path") or "")
        if path == prefix + _LIPSYNC_FILE_NAME[role]:
            out[role] = {"bytes": info.get("bytes"), "sha256": info.get("sha256")}
    return out


# --- editor (hosted bearer) -------------------------------------------------

@app.post("/api/hosted/workspaces/{workspace_id}/lipsync-orders")
def hosted_lipsync_order_create(workspace_id: str, req: LipsyncOrderCreateReq, request: Request):
    """Create a lip-sync video order. Editors and above; the home PC picks it up within 24 h."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        role = _require_workspace_member(client, workspace_id, user_id)
        if role not in {"owner", "admin", "editor"}:
            raise HTTPException(status_code=403, detail="Editor access required")
        title = req.title.strip()
        if not req.spec.script.strip() and req.spec.auto is None:
            raise HTTPException(status_code=422, detail="Script required")
        now = datetime.now(timezone.utc)
        rows = client.insert("production_requests", {
            "workspace_id": workspace_id,
            "kind": "lipsync_video",
            "title": title,
            "normalized_title": f"lipsync:{uuid4().hex}",
            "region": "KR",
            "source_name": "lipsync_order",
            "status": "new",
            "created_by": user_id,
            "order_spec": req.spec.model_dump(exclude_none=True),
            "order_state": "queued",
            "order_expires_at": (now + timedelta(hours=_LIPSYNC_ORDER_TTL_HOURS)).isoformat(),
        }) or []
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    row = rows[0] if rows and isinstance(rows[0], dict) else {}
    return {"request_id": row.get("request_id"), "order_state": "queued",
            "expires_in_hours": _LIPSYNC_ORDER_TTL_HOURS}


_LIPSYNC_FIELDS = (
    "request_id,title,status,order_state,order_spec,order_expires_at,order_error,"
    "result_files,approved_at,publish_url,publish_privacy,published_at,created_at,updated_at"
)


@app.get("/api/hosted/workspaces/{workspace_id}/lipsync-orders")
def hosted_lipsync_orders_list(workspace_id: str, request: Request):
    """List the workspace's lip-sync orders (newest first); storage paths are never returned."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        _require_workspace_member(client, workspace_id, user_id)
        rows = client.select("production_requests", {
            "select": _LIPSYNC_FIELDS,
            "workspace_id": f"eq.{workspace_id}",
            "kind": "eq.lipsync_video",
            "archived_at": "is.null",
            "order": "created_at.desc",
            "limit": "100",
        }) or []
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    items = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        item = dict(row)
        item["result_files"] = _lipsync_files_from_row(row, workspace_id, str(row.get("request_id")))
        stored = row.get("result_files")
        item["check"] = stored.get("check") if isinstance(stored, dict) and isinstance(stored.get("check"), dict) else None
        items.append(item)
    return {"items": items}


@app.post("/api/hosted/workspaces/{workspace_id}/lipsync-orders/{request_id}/approve")
def hosted_lipsync_order_approve(workspace_id: str, request_id: UUID, request: Request):
    """FINAL approval by a signed-in editor. API keys cannot reach this route or its RPC."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        role = _require_workspace_member(client, workspace_id, user_id)
        if role not in {"owner", "admin"}:
            raise HTTPException(status_code=403, detail="최종 승인과 반려는 소유자와 관리 권한만 할 수 있습니다.")
        result = client.rpc("lipsync_order_approve", {"p_workspace_id": workspace_id, "p_request_id": str(request_id)})
    except SupabaseRestError as exc:
        if exc.provider_code == "55000":
            raise HTTPException(status_code=409, detail="Order is not ready for approval") from exc
        _hosted_rest_error(exc)
    return result if isinstance(result, dict) else {"request_id": str(request_id), "status": "approved"}


@app.post("/api/hosted/workspaces/{workspace_id}/lipsync-orders/{request_id}/reject")
def hosted_lipsync_order_reject(workspace_id: str, request_id: UUID, req: LipsyncOrderRejectReq, request: Request):
    """REJECT a finished order with a reason (signed-in editor). Rejected orders are never published."""
    _validate_workspace_id(workspace_id)
    reason = req.reason.strip()
    if not reason:
        raise HTTPException(status_code=422, detail="Reason required")
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        role = _require_workspace_member(client, workspace_id, user_id)
        if role not in {"owner", "admin"}:
            raise HTTPException(status_code=403, detail="최종 승인과 반려는 소유자와 관리 권한만 할 수 있습니다.")
        result = client.rpc("lipsync_order_reject", {"p_workspace_id": workspace_id, "p_request_id": str(request_id), "p_reason": reason})
    except SupabaseRestError as exc:
        if exc.provider_code == "55000":
            raise HTTPException(status_code=409, detail="Order is not ready for review") from exc
        _hosted_rest_error(exc)
    return result if isinstance(result, dict) else {"request_id": str(request_id), "status": "rejected"}


@app.post("/api/hosted/workspaces/{workspace_id}/lipsync-orders/{request_id}/cancel")
def hosted_lipsync_order_cancel(workspace_id: str, request_id: UUID, request: Request):
    """CANCEL an order that is still waiting or being made (signed-in editor)."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        role = _require_workspace_member(client, workspace_id, user_id)
        if role not in {"owner", "admin", "editor"}:
            raise HTTPException(status_code=403, detail="Editor access required")
        result = client.rpc("lipsync_order_cancel", {"p_workspace_id": workspace_id, "p_request_id": str(request_id)})
    except SupabaseRestError as exc:
        if exc.provider_code == "55000":
            raise HTTPException(status_code=409, detail="Order is not cancellable") from exc
        _hosted_rest_error(exc)
    return result if isinstance(result, dict) else {"request_id": str(request_id), "status": "rejected", "order_state": "failed"}


@app.get("/api/hosted/workspaces/{workspace_id}/lipsync-orders/{request_id}/file")
def hosted_lipsync_order_file(workspace_id: str, request_id: UUID, role: str, request: Request):
    """Short-lived signed link so a member can review the result before approving."""
    _validate_workspace_id(workspace_id)
    role = str(role or "").lower()
    if role not in _LIPSYNC_FILE_NAME:
        raise HTTPException(status_code=422, detail="role must be mp4 or srt")
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        _require_workspace_member(client, workspace_id, user_id)
        rows = client.select("production_requests", {
            "select": "request_id,order_state,result_files",
            "workspace_id": f"eq.{workspace_id}",
            "request_id": f"eq.{request_id}",
            "kind": "eq.lipsync_video",
            "limit": "1",
        }) or []
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    if not rows or rows[0].get("order_state") != "done" or role not in _lipsync_files_from_row(rows[0], workspace_id, str(request_id)):
        raise HTTPException(status_code=404, detail="File not found")
    try:
        url = _lipsync_admin_client().create_lipsync_signed_url(f"{workspace_id}/lipsync/{request_id}/{_LIPSYNC_FILE_NAME[role]}", 300)
    except SupabaseAdminError as exc:
        _lipsync_storage_error(exc)
    return {"url": url, "expires_in": 300}


# --- home PC agent (X-Api-Key) ----------------------------------------------

@app.get("/api/lipsync/orders")
def lipsync_orders_pending(request: Request, limit: int = 5):
    """Queued orders for the home-PC AI STUDIO agent (also closes expired ones)."""
    if limit < 1 or limit > 20:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 20")
    payload = _lipsync_rpc("lipsync_orders_by_api_key", {"p_key": _validated_watcher_api_key(request), "p_limit": limit})
    items = [r for r in (payload.get("items") or []) if isinstance(r, dict)]
    return {"workspace_id": payload.get("workspace_id"), "count": len(items), "items": items}


@app.post("/api/lipsync/orders/claim")
def lipsync_order_claim(req: LipsyncClaimReq, request: Request):
    payload = _lipsync_rpc("lipsync_order_claim_by_api_key", {"p_key": _validated_watcher_api_key(request), "p_request_id": str(req.request_id)})
    return {"workspace_id": payload.get("workspace_id"), "item": payload.get("item")}


@app.post("/api/lipsync/orders/upload")
async def lipsync_order_upload(request: Request, request_id: UUID, role: str):
    """Raw-body upload of one result file. The storage key is fixed by the server, never the caller."""
    role = str(role or "").lower()
    if role not in _LIPSYNC_FILE_NAME:
        raise HTTPException(status_code=422, detail="role must be mp4 or srt")
    key = _validated_watcher_api_key(request)
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > _LIPSYNC_MAX_BYTES[role]:
        raise HTTPException(status_code=413, detail="File is too large")
    target = _lipsync_rpc("lipsync_upload_target_by_api_key", {"p_key": key, "p_request_id": str(request_id), "p_role": role})
    storage_key = str(target.get("storage_key") or "")
    content = await request.body()
    if not content or len(content) > _LIPSYNC_MAX_BYTES[role]:
        raise HTTPException(status_code=413 if content else 422, detail="File is empty or too large")
    if role == "mp4" and content[4:8] != b"ftyp":
        raise HTTPException(status_code=422, detail="Not an mp4 file")
    admin = _lipsync_admin_client()
    try:
        admin.upload_lipsync_object(storage_key, content, _LIPSYNC_CONTENT_TYPE[role])
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Upload target is invalid") from exc
    except SupabaseAdminError as exc:
        _lipsync_storage_error(exc)
    return {"role": role, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


@app.post("/api/lipsync/orders/result")
def lipsync_order_result(req: LipsyncResultReq, request: Request):
    """Done only when BOTH mp4 and srt are described; the order then waits for a person's approval."""
    rid = str(req.request_id)
    key = _validated_watcher_api_key(request)
    target = _lipsync_rpc("lipsync_upload_target_by_api_key", {"p_key": key, "p_request_id": rid, "p_role": "mp4"})
    workspace_id = str(target.get("workspace_id") or "")
    prefix = f"{workspace_id}/lipsync/{rid}/"
    files = {
        "mp4": {"path": prefix + "video.mp4", **req.mp4.model_dump()},
        "srt": {"path": prefix + "subtitles.srt", **req.srt.model_dump()},
    }
    if req.check:
        files["check"] = {**req.check.model_dump(), "reasons": [reason[:200] for reason in req.check.reasons]}
    payload = _lipsync_rpc("lipsync_order_result_by_api_key", {"p_key": key, "p_request_id": rid, "p_files": files})
    return {"workspace_id": payload.get("workspace_id"), "item": payload.get("item")}


@app.post("/api/lipsync/orders/fail")
def lipsync_order_fail(req: LipsyncFailReq, request: Request):
    payload = _lipsync_rpc("lipsync_order_fail_by_api_key", {
        "p_key": _validated_watcher_api_key(request), "p_request_id": str(req.request_id), "p_error": req.error})
    return {"workspace_id": payload.get("workspace_id"), "item": payload.get("item")}


# --- publishing assistant (X-Api-Key): approved orders only -------------------

@app.get("/api/lipsync/approved")
def lipsync_approved(request: Request, limit: int = 5):
    """Orders a PERSON approved and that are not published yet. Nothing else is ever listed."""
    if limit < 1 or limit > 20:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 20")
    payload = _lipsync_rpc("lipsync_approved_by_api_key", {"p_key": _validated_watcher_api_key(request), "p_limit": limit})
    workspace_id = str(payload.get("workspace_id") or "")
    items = []
    for row in payload.get("items") or []:
        if not isinstance(row, dict):
            continue
        rid = str(row.get("request_id") or "")
        items.append({
            "request_id": rid, "title": row.get("title"), "order_spec": row.get("order_spec"),
            "approved_at": row.get("approved_at"),
            "files": _lipsync_files_from_row(row, workspace_id, rid),
        })
    return {"workspace_id": workspace_id, "count": len(items), "items": items}


@app.get("/api/lipsync/file")
def lipsync_approved_file(request: Request, request_id: UUID, role: str):
    """Signed download link for a file of an APPROVED order (not available before approval)."""
    role = str(role or "").lower()
    if role not in _LIPSYNC_FILE_NAME:
        raise HTTPException(status_code=422, detail="role must be mp4 or srt")
    payload = _lipsync_rpc("lipsync_approved_by_api_key", {"p_key": _validated_watcher_api_key(request), "p_limit": 20})
    workspace_id = str(payload.get("workspace_id") or "")
    rid = str(request_id)
    match = next((r for r in payload.get("items") or [] if isinstance(r, dict) and str(r.get("request_id")) == rid), None)
    if not match or role not in _lipsync_files_from_row(match, workspace_id, rid):
        raise HTTPException(status_code=404, detail="Approved file not found")
    try:
        url = _lipsync_admin_client().create_lipsync_signed_url(f"{workspace_id}/lipsync/{rid}/{_LIPSYNC_FILE_NAME[role]}", 300)
    except SupabaseAdminError as exc:
        _lipsync_storage_error(exc)
    return {"url": url, "expires_in": 300}


@app.post("/api/lipsync/published")
def lipsync_mark_published(req: LipsyncPublishedReq, request: Request):
    """Record where an approved order was posted. Fails (409) for anything not approved."""
    privacy = str(req.privacy or "").lower()
    if privacy not in _LIPSYNC_PRIVACY:
        raise HTTPException(status_code=422, detail="privacy must be private, unlisted or public")
    payload = _lipsync_rpc("lipsync_mark_published_by_api_key", {
        "p_key": _validated_watcher_api_key(request), "p_request_id": str(req.request_id),
        "p_url": req.url, "p_privacy": privacy})
    return {"workspace_id": payload.get("workspace_id"), "item": payload.get("item")}


def _workspace_preferences_locale_missing(exc: SupabaseRestError) -> bool:
    """Detect only a missing optional locale column on the existing preferences table."""
    return (
        exc.table == "workspace_preferences"
        and exc.provider_code in {"42703", "PGRST204"}
    )


@app.get("/api/hosted/workspaces/{workspace_id}/preferences")
def hosted_workspace_preferences_get(workspace_id: str, request: Request):
    """Read appearance preferences, remaining compatible before the additive locale migration."""
    _validate_workspace_id(workspace_id)
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    defaults = {
        "locale": "ko", "layout": "intelligence", "theme": "navy", "accent": "#4d8dff",
        "card": "rounded", "density": "comfortable", "font": "pretendard",
        "chart": "expanded",
    }
    try:
        _require_workspace_member(client, workspace_id, user_id)
        locale_persisted = True
        try:
            rows = client.select("workspace_preferences", {
                "select": "locale,layout,theme,accent,card,density,font,chart,updated_at",
                "workspace_id": f"eq.{workspace_id}",
                "user_id": f"eq.{user_id}",
                "limit": "1",
            }) or []
        except SupabaseRestError as exc:
            if not _workspace_preferences_locale_missing(exc):
                raise
            locale_persisted = False
            rows = client.select("workspace_preferences", {
                "select": "layout,theme,accent,card,density,font,chart,updated_at",
                "workspace_id": f"eq.{workspace_id}",
                "user_id": f"eq.{user_id}",
                "limit": "1",
            }) or []
        if not rows:
            return {
                "settings": defaults,
                "configured": False,
                "storage": "server",
                "locale_persisted": locale_persisted,
            }
        settings = {
            key: rows[0][key]
            for key in defaults
            if key != "locale" or locale_persisted
        }
        if not locale_persisted:
            settings["locale"] = "ko"
        return {
            "settings": settings,
            "configured": True,
            "updated_at": rows[0].get("updated_at"),
            "storage": "server",
            "locale_persisted": locale_persisted,
        }
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(
                status_code=503,
                detail="워크스페이스 설정 저장소의 데이터베이스 마이그레이션이 아직 적용되지 않았습니다.",
            ) from exc
        _hosted_rest_error(exc)


@app.put("/api/hosted/workspaces/{workspace_id}/preferences")
def hosted_workspace_preferences_put(
    workspace_id: str, req: HostedWorkspacePreferencesReq, request: Request
):
    """Persist allowlisted preferences; keep locale browser-local until its additive migration exists."""
    _validate_workspace_id(workspace_id)
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    settings = req.dict()
    payload = {
        "workspace_id": workspace_id,
        "user_id": user_id,
        **settings,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    filters = {
        "workspace_id": f"eq.{workspace_id}",
        "user_id": f"eq.{user_id}",
    }

    def save_values(values: dict, row_payload: dict, existing: bool):
        if existing:
            return client.update("workspace_preferences", filters, {
                **values, "updated_at": payload["updated_at"],
            }) or []
        try:
            return client.insert("workspace_preferences", row_payload) or []
        except SupabaseRestError as insert_error:
            # Resolve a concurrent first-save race without widening the RLS scope.
            if insert_error.status_code != 409:
                raise
            return client.update("workspace_preferences", filters, {
                **values, "updated_at": payload["updated_at"],
            }) or []

    try:
        _require_workspace_member(client, workspace_id, user_id)
        existing = client.select("workspace_preferences", {
            "select": "preference_id",
            **filters,
            "limit": "1",
        }) or []
        locale_persisted = True
        try:
            rows = save_values(settings, payload, bool(existing))
        except SupabaseRestError as exc:
            if not _workspace_preferences_locale_missing(exc):
                raise
            locale_persisted = False
            legacy_settings = {key: value for key, value in settings.items() if key != "locale"}
            legacy_payload = {key: value for key, value in payload.items() if key != "locale"}
            rows = save_values(legacy_settings, legacy_payload, bool(existing))
        if not rows:
            raise HTTPException(status_code=403, detail="워크스페이스 설정 저장 권한이 없습니다.")
        return {
            "saved": True,
            "settings": settings,
            "updated_at": payload["updated_at"],
            "storage": "server",
            "locale_persisted": locale_persisted,
        }
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(
                status_code=503,
                detail="워크스페이스 설정 저장소의 데이터베이스 마이그레이션이 아직 적용되지 않았습니다.",
            ) from exc
        _hosted_rest_error(exc)


def _hosted_worker_enabled(variable: str) -> bool:
    """Expose only safe worker activation flags; never expose credentials or claim process health."""
    return os.getenv(variable, "false").strip().lower() in {"1", "true", "yes", "on"}


@app.get("/api/hosted/workspaces/{workspace_id}/trend-approvals")
def hosted_trend_approvals_list(workspace_id: str, request: Request, status: str = "all"):
    _validate_workspace_id(workspace_id)
    if status not in ("all", "pending", "approved", "rejected"):
        raise HTTPException(status_code=422, detail="invalid trend approval status")
    client = _hosted_rest_client(request)
    try:
        user_id = request.state.hosted_user["user_id"]
        member_role = _require_workspace_member(client, workspace_id, user_id)
        filters = {"workspace_id": f"eq.{workspace_id}", "order": "created_at.desc", "limit": "100"}
        if status != "all":
            filters["status"] = f"eq.{status}"
        rows = client.select("workspace_trend_approvals", {
            "select": "approval_id,trend_key,topic,region,category,source_name,source_url,requested_by,status,reviewed_by,reviewed_at,created_at,updated_at",
            **filters,
        }) or []
        can_review_all = member_role in ("owner", "admin")
        policy_rows = client.select("workspace_approval_policies", {
            "select": "trend_approval_mode",
            "workspace_id": f"eq.{workspace_id}",
            "limit": "1",
        }) or []
        delegated_mode = bool(policy_rows and policy_rows[0].get("trend_approval_mode") == "delegated")
        delegations = []
        if not can_review_all and delegated_mode:
            delegations = client.select("workspace_approval_delegations", {
                "select": "scope,expires_at,revoked_at",
                "workspace_id": f"eq.{workspace_id}",
                "delegate_user_id": f"eq.{user_id}",
                "revoked_at": "is.null",
                "expires_at": f"gt.{datetime.now(timezone.utc).isoformat()}",
                "limit": "100",
            }) or []
        now = datetime.now(timezone.utc)
        for item in rows:
            can_review = can_review_all
            if not can_review and delegated_mode:
                region = str(item.get("region") or "GLOBAL").upper()
                category = str(item.get("category") or "").casefold()
                for delegation in delegations:
                    scope = delegation.get("scope") or {}
                    if not isinstance(scope, dict):
                        continue
                    countries = scope.get("countries", [])
                    categories = scope.get("categories", [])
                    if not isinstance(countries, list) or not isinstance(categories, list):
                        continue
                    if countries and region not in {str(value).upper() for value in countries}:
                        continue
                    if categories and (not category or category not in {str(value).casefold() for value in categories}):
                        continue
                    try:
                        expires_at = datetime.fromisoformat(str(delegation.get("expires_at", "")).replace("Z", "+00:00"))
                    except (TypeError, ValueError):
                        continue
                    if expires_at.tzinfo is None or expires_at <= now:
                        continue
                    can_review = True
                    break
            item["can_review"] = can_review
        return {"items": rows, "count": len(rows)}
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=503, detail="트렌드 승인 마이그레이션이 적용되지 않았습니다.") from exc
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/trend-approvals")
def hosted_trend_approval_request(workspace_id: str, req: HostedTrendApprovalReq, request: Request):
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    topic = req.topic.strip()
    region = (req.region or "GLOBAL").strip().upper()
    category = req.category.strip()
    source_name = req.source_name.strip()
    source_url = req.source_url.strip()
    if not topic:
        raise HTTPException(status_code=422, detail="topic is required")
    if source_url:
        parsed = urlparse(source_url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise HTTPException(status_code=422, detail="source_url must be an HTTPS URL")
    trend_key = hashlib.sha256("\x1f".join((
        topic.casefold(), region, category.casefold(), source_name.casefold(), source_url
    )).encode("utf-8")).hexdigest()
    try:
        member_role = _require_workspace_member(client, workspace_id, user_id)
        if member_role not in ("owner", "admin", "editor"):
            raise HTTPException(status_code=403, detail="트렌드 승인 요청은 워크스페이스 편집 권한이 필요합니다.")
        existing = client.select("workspace_trend_approvals", {
            "select": "approval_id,trend_key,topic,region,category,source_name,source_url,requested_by,status,reviewed_by,reviewed_at,created_at,updated_at",
            "workspace_id": f"eq.{workspace_id}",
            "trend_key": f"eq.{trend_key}",
            "status": "in.(pending,approved)",
            "limit": "1",
        }) or []
        if existing:
            return {"created": False, "idempotent_replay": True, "approval": existing[0]}
        now = datetime.now(timezone.utc).isoformat()
        try:
            rows = client.insert("workspace_trend_approvals", {
                "workspace_id": workspace_id,
                "trend_key": trend_key,
                "topic": topic,
                "region": region,
                "category": category,
                "source_name": source_name,
                "source_url": source_url,
                "requested_by": user_id,
                "status": "pending",
                "created_at": now,
                "updated_at": now,
            }) or []
        except SupabaseRestError as insert_error:
            if insert_error.status_code != 409:
                raise
            rows = client.select("workspace_trend_approvals", {
                "select": "approval_id,trend_key,topic,region,category,source_name,source_url,requested_by,status,reviewed_by,reviewed_at,created_at,updated_at",
                "workspace_id": f"eq.{workspace_id}",
                "trend_key": f"eq.{trend_key}",
                "status": "in.(pending,approved)",
                "limit": "1",
            }) or []
            return {"created": False, "idempotent_replay": True, "approval": rows[0] if rows else None}
        if not rows:
            raise HTTPException(status_code=502, detail="트렌드 승인 요청 저장 결과를 확인할 수 없습니다.")
        created_row = rows[0]
        auto = {"auto": False, "reason": "not_attempted"}
        if created_row.get("approval_id"):
            try:
                result = client.rpc("auto_approve_workspace_trend", {"p_approval_id": str(created_row["approval_id"])})
                if isinstance(result, list):
                    result = result[0] if result else {}
                if isinstance(result, dict) and result.get("auto") and isinstance(result.get("approval"), dict):
                    return {"created": True, "approval": result["approval"], "auto_approved": True}
                if isinstance(result, dict):
                    auto = {"auto": False, "reason": str(result.get("reason") or "pending")}
            except SupabaseRestError:
                # rule feature not migrated / transient error: the request stays pending for a human
                auto = {"auto": False, "reason": "auto_approval_unavailable"}
        return {"created": True, "approval": created_row, "auto_approved": False, "auto_reason": auto["reason"]}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=503, detail="트렌드 승인 마이그레이션이 적용되지 않았습니다.") from exc
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/trend-approvals/{approval_id}/review")
def hosted_trend_approval_review(
    workspace_id: str, approval_id: UUID, req: HostedTrendApprovalReviewReq, request: Request
):
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        result = client.rpc("review_workspace_trend_approval", {
            "p_approval_id": str(approval_id),
            "p_decision": req.decision,
        })
        if not isinstance(result, dict):
            raise HTTPException(status_code=502, detail="트렌드 승인 결과를 확인할 수 없습니다.")
        if result.get("error") == "not_found":
            raise HTTPException(status_code=404, detail="트렌드 승인 요청을 찾을 수 없습니다.")
        if result.get("error") == "not_reviewable":
            raise HTTPException(status_code=409, detail="이미 처리된 트렌드 승인 요청입니다.")
        return result
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/production-approvals")
def hosted_production_approvals_list(workspace_id: str, request: Request, status: str = "pending"):
    """List production-start requests and calculate current scoped reviewer eligibility."""
    _validate_workspace_id(workspace_id)
    if status not in ("all", "pending", "approved", "rejected"):
        raise HTTPException(status_code=422, detail="invalid production approval status")
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        role = _require_workspace_member(client, workspace_id, user_id)
        filters = {"workspace_id": f"eq.{workspace_id}", "order": "created_at.desc", "limit": "100"}
        if status != "all":
            filters["status"] = f"eq.{status}"
        approvals = client.select("workspace_production_approvals", {
            "select": "approval_id,job_id,requested_by,status,reviewed_by,reviewed_at,created_at,updated_at",
            **filters,
        }) or []
        job_ids = [str(item["job_id"]) for item in approvals]
        jobs = client.select("shorts_jobs", {
            "select": "job_id,channel_id,topic,title,stage,created_by",
            "workspace_id": f"eq.{workspace_id}",
            "job_id": "in.(" + ",".join(job_ids) + ")" if job_ids else "eq.00000000-0000-0000-0000-000000000000",
            "limit": "100",
        }) or []
        # authenticated has no SELECT on studio settings (service_role only). Read them
        # server-side, limited to jobs the member's own RLS-scoped query returned.
        settings = []
        settings_available = True
        visible_job_ids = [str(row["job_id"]) for row in jobs]
        if visible_job_ids:
            try:
                settings = SupabaseAdminRestClient().list_job_studio_settings(workspace_id, visible_job_ids)
            except SupabaseAdminError:
                settings_available = False
        variants = client.select("shorts_job_platform_variants", {
            "select": "job_id,platform_id,target_channel_id", "workspace_id": f"eq.{workspace_id}",
            "job_id": "in.(" + ",".join(job_ids) + ")" if job_ids else "eq.00000000-0000-0000-0000-000000000000",
            "limit": "500",
        }) or []
        settings_by_job = {str(row["job_id"]): row.get("settings") or {} for row in settings}
        variants_by_job = {}
        for row in variants:
            variants_by_job.setdefault(str(row["job_id"]), []).append(row)
        jobs_by_id = {str(row["job_id"]): row for row in jobs}
        policy_rows = client.select("workspace_approval_policies", {
            "select": "production_approval_mode", "workspace_id": f"eq.{workspace_id}", "limit": "1",
        }) or []
        mode = policy_rows[0].get("production_approval_mode", "required") if policy_rows else "required"
        items = []
        for approval in approvals:
            job = jobs_by_id.get(str(approval["job_id"]))
            if not job:
                continue
            context = settings_by_job.get(str(approval["job_id"]), {}).get("trend_context") or {}
            job_scope = {
                "channel_id": str(job.get("channel_id") or ""),
                "channel_ids": [
                    str(row.get("target_channel_id") or "")
                    for row in variants_by_job.get(str(approval["job_id"]), [])
                ],
                "platform_ids": [str(row.get("platform_id")) for row in variants_by_job.get(str(approval["job_id"]), [])],
                "country_code": str(context.get("region") or "").upper(),
                "category": str(context.get("category") or ""),
            }
            can_review = role in ("owner", "admin")
            # Without settings the country/category scope is unknown: do not delegate.
            if not can_review and mode == "delegated" and settings_available:
                can_review = _hosted_user_has_delegated_authority(client, workspace_id, user_id, job_scope)
            items.append({**approval, "job": job, "can_review": can_review and approval.get("status") == "pending"
                          and str(approval.get("requested_by")) != str(user_id)})
        return {"items": items, "count": len(items), "approval_mode": mode}
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=503, detail="제작 시작 승인 마이그레이션이 적용되지 않았습니다.") from exc
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/production-approvals/{approval_id}/review")
def hosted_production_approval_review(
    workspace_id: str, approval_id: UUID, req: HostedProductionApprovalReviewReq, request: Request
):
    """Approve or reject the production-start gate; the worker is released only on approval."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        result = client.rpc("review_workspace_production_approval", {
            "p_approval_id": str(approval_id), "p_decision": req.decision,
        })
        if not isinstance(result, dict):
            raise HTTPException(status_code=502, detail="제작 시작 승인 결과를 확인할 수 없습니다.")
        if result.get("error") == "not_found":
            raise HTTPException(status_code=404, detail="제작 시작 승인 요청을 찾을 수 없습니다.")
        if result.get("error") == "not_reviewable":
            raise HTTPException(status_code=409, detail="이미 처리된 제작 시작 승인 요청입니다.")
        return result
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/approval-events")
def hosted_approval_events(workspace_id: str, request: Request, limit: int = 50):
    """Return immutable approval and rejection history for workspace members."""
    _validate_workspace_id(workspace_id)
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100")
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        events = client.select("workspace_approval_events", {
            "select": "event_id,workspace_id,job_id,trend_approval_id,actor_user_id,decision,stage,details,created_at",
            "workspace_id": f"eq.{workspace_id}",
            "order": "created_at.desc",
            "limit": str(limit),
        }) or []
        return {"items": events, "count": len(events)}
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=503, detail="승인 이력 마이그레이션이 적용되지 않았습니다.") from exc
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/approval-policy")
def hosted_approval_policy_get(workspace_id: str, request: Request):
    """Return workspace approval policy and active delegation records."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    defaults = {
        "trend_approval_mode": "required",
        "production_approval_mode": "required",
        "publishing_approval_mode": "required",
        "prevent_self_approval": True,
        "allow_auto_publish": False,
        "youtube_privacy_status": "private",
    }
    try:
        role = _require_workspace_member(client, workspace_id, user_id)
        rows = client.select("workspace_approval_policies", {
            "select": "trend_approval_mode,production_approval_mode,publishing_approval_mode,prevent_self_approval,allow_auto_publish,youtube_privacy_status,updated_at,updated_by",
            "workspace_id": f"eq.{workspace_id}", "limit": "1",
        }) or []
        delegations = client.select("workspace_approval_delegations", {
            "select": "delegation_id,delegate_user_id,scope,expires_at,revoked_at,note,created_at",
            "workspace_id": f"eq.{workspace_id}",
            "order": "created_at.desc", "limit": "100",
        }) or []
        my_delegations = client.select("workspace_approval_delegations", {
            "select": "delegation_id,delegator_user_id",
            "workspace_id": f"eq.{workspace_id}",
            "delegate_user_id": f"eq.{user_id}",
            "revoked_at": "is.null",
            "expires_at": f"gt.{datetime.now(timezone.utc).isoformat()}",
            "limit": "100",
        }) or []
        delegator_ids = sorted({str(item.get("delegator_user_id") or "") for item in my_delegations if item.get("delegator_user_id")})
        active_delegator_ids = set()
        if delegator_ids:
            active_delegators = client.select("workspace_members", {
                "select": "user_id,role",
                "workspace_id": f"eq.{workspace_id}",
                "user_id": "in.(" + ",".join(delegator_ids) + ")",
                "role": "in.(owner,admin)",
                "limit": "100",
            }) or []
            active_delegator_ids = {str(item.get("user_id") or "") for item in active_delegators}
        active_delegation = any(str(item.get("delegator_user_id") or "") in active_delegator_ids for item in my_delegations)
        policy = ({**defaults, **rows[0]} if rows else defaults)
        return {
            "policy": policy,
            "configured": bool(rows),
            "delegations": delegations,
            "can_manage": role in ("owner", "admin"),
            "can_review_delegated": active_delegation and policy["publishing_approval_mode"] == "delegated",
            "can_review_trend_delegated": active_delegation and policy["trend_approval_mode"] == "delegated",
            "can_review_production_delegated": active_delegation and policy["production_approval_mode"] == "delegated",
            "storage": "supabase",
        }
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=503, detail="승인 정책 마이그레이션이 적용되지 않았습니다.") from exc
        _hosted_rest_error(exc)


@app.put("/api/hosted/workspaces/{workspace_id}/approval-policy")
def hosted_approval_policy_put(workspace_id: str, req: HostedApprovalPolicyReq, request: Request):
    """Persist approval policy; auto-publication is intentionally hard-disabled."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        role = _require_workspace_member(client, workspace_id, user_id)
        if role not in ("owner", "admin"):
            raise HTTPException(status_code=403, detail="워크스페이스 소유자 또는 관리자만 승인 정책을 변경할 수 있습니다.")
        if req.allow_auto_publish:
            raise HTTPException(status_code=422, detail="자동 공개 게시 기능은 안전 정책상 현재 활성화할 수 없습니다.")
        settings = req.dict()
        # Workspace policy youtube_privacy_status is private (default) or
        # unlisted only; public is a per-job / worker-setting selection, not
        # a workspace default. allow_auto_publish stays off.
        payload = {
            "workspace_id": workspace_id, **settings,
            "updated_by": user_id, "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        existing = client.select("workspace_approval_policies", {
            "select": "workspace_id", "workspace_id": f"eq.{workspace_id}", "limit": "1",
        }) or []
        if existing:
            rows = client.update("workspace_approval_policies", {
                "workspace_id": f"eq.{workspace_id}",
            }, payload) or []
        else:
            try:
                rows = client.insert("workspace_approval_policies", payload) or []
            except SupabaseRestError as insert_error:
                if insert_error.status_code != 409:
                    raise
                rows = client.update("workspace_approval_policies", {
                    "workspace_id": f"eq.{workspace_id}",
                }, payload) or []
        if not rows:
            raise HTTPException(status_code=403, detail="승인 정책을 저장하지 못했습니다.")
        return {"saved": True, "policy": settings, "updated_at": payload["updated_at"]}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=503, detail="승인 정책 마이그레이션이 적용되지 않았습니다.") from exc
        _hosted_rest_error(exc)


_AUTO_RULE_DEFAULTS = {
    "enabled": False, "scope": "global_top", "top_n": 10, "countries": [],
    "min_evidence": 3, "daily_cap": 10, "banned_categories": [], "auto_production_start": False,
}


@app.get("/api/hosted/workspaces/{workspace_id}/auto-approval-rule")
def hosted_auto_approval_rule_get(workspace_id: str, request: Request):
    """Auto-approval applies to trend selection only; production start and final review stay human."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        role = _require_workspace_member(client, workspace_id, user_id)
        rows = client.select("workspace_auto_approval_rules", {
            "select": "enabled,scope,top_n,countries,min_evidence,daily_cap,banned_categories,auto_production_start,updated_by,updated_at",
            "workspace_id": f"eq.{workspace_id}", "limit": "1",
        }) or []
        used_today = 0
        events = client.select("workspace_approval_events", {
            "select": "event_id,details,created_at",
            "workspace_id": f"eq.{workspace_id}", "stage": "eq.trend_selection",
            "created_at": f"gte.{(datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()}",
            "limit": "200",
        }) or []
        used_today = sum(1 for e in events if isinstance(e.get("details"), dict) and e["details"].get("auto_rule") is True)
        return {
            "rule": ({**_AUTO_RULE_DEFAULTS, **rows[0]} if rows else dict(_AUTO_RULE_DEFAULTS)),
            "configured": bool(rows), "used_today": used_today,
            "can_manage": role in ("owner", "admin"), "stage": "trend_selection",
        }
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=503, detail="auto approval migration is not applied") from exc
        _hosted_rest_error(exc)


@app.put("/api/hosted/workspaces/{workspace_id}/auto-approval-rule")
def hosted_auto_approval_rule_put(workspace_id: str, req: HostedAutoApprovalRuleReq, request: Request):
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        role = _require_workspace_member(client, workspace_id, user_id)
        if role not in ("owner", "admin"):
            raise HTTPException(status_code=403, detail="only a workspace owner or admin can change auto-approval rules")
        clean = req.dict()
        clean["countries"] = sorted({str(c).strip().upper() for c in clean["countries"] if re.fullmatch(r"[A-Za-z]{2}", str(c).strip())})
        clean["banned_categories"] = sorted({str(c).strip()[:64] for c in clean["banned_categories"] if str(c).strip()})
        payload = {"workspace_id": workspace_id, **clean, "updated_by": user_id,
                   "updated_at": datetime.now(timezone.utc).isoformat()}
        existing = client.select("workspace_auto_approval_rules", {
            "select": "workspace_id", "workspace_id": f"eq.{workspace_id}", "limit": "1",
        }) or []
        if existing:
            rows = client.update("workspace_auto_approval_rules", {"workspace_id": f"eq.{workspace_id}"}, payload) or []
        else:
            rows = client.insert("workspace_auto_approval_rules", payload) or []
        if not rows:
            raise HTTPException(status_code=403, detail="auto-approval rule was not saved")
        return {"saved": True, "rule": clean, "updated_at": payload["updated_at"]}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=503, detail="auto approval migration is not applied") from exc
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/approval-delegations")
def hosted_approval_delegation_create(
    workspace_id: str, req: HostedApprovalDelegationReq, request: Request
):
    """Grant time-limited, scoped approval authority to an existing workspace member."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    now = datetime.now(timezone.utc)
    expires = req.expires_at
    if expires.tzinfo is None:
        raise HTTPException(status_code=422, detail="위임 만료 시각에는 시간대가 포함되어야 합니다.")
    if expires <= now or expires > now + timedelta(days=365):
        raise HTTPException(status_code=422, detail="위임 만료는 현재 이후 365일 이내여야 합니다.")
    allowed_scope = {"countries", "platforms", "channels", "categories"}
    if set(req.scope) - allowed_scope:
        raise HTTPException(status_code=422, detail="위임 범위에는 countries, platforms, channels, categories만 사용할 수 있습니다.")
    normalized_scope = {key: req.scope.get(key, []) for key in allowed_scope}
    for key, values in normalized_scope.items():
        if not isinstance(values, list) or len(values) > 100 or any(not isinstance(v, str) or not v.strip() or len(v) > 128 for v in values):
            raise HTTPException(status_code=422, detail=f"{key} 위임 범위 값이 올바르지 않습니다.")
    try:
        normalized_scope["countries"] = list(dict.fromkeys(v.strip().upper() for v in normalized_scope["countries"]))
        if any(not re.fullmatch(r"[A-Z]{2}", value) for value in normalized_scope["countries"]):
            raise ValueError("country code must be ISO alpha-2")
        normalized_scope["platforms"] = list(dict.fromkeys(v.strip().lower() for v in normalized_scope["platforms"]))
        normalized_scope["channels"] = list(dict.fromkeys(str(UUID(v.strip())) for v in normalized_scope["channels"]))
        normalized_scope["categories"] = list(dict.fromkeys(v.strip().casefold() for v in normalized_scope["categories"]))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="위임 범위의 국가 코드 또는 채널 UUID가 올바르지 않습니다.") from exc
    if str(req.delegate_user_id) == str(user_id):
        raise HTTPException(status_code=422, detail="본인에게 승인 권한을 위임할 수 없습니다.")
    try:
        role = _require_workspace_member(client, workspace_id, user_id)
        if role not in ("owner", "admin"):
            raise HTTPException(status_code=403, detail="워크스페이스 소유자 또는 관리자만 승인 권한을 위임할 수 있습니다.")
        _require_workspace_member(client, workspace_id, str(req.delegate_user_id))
        rows = client.insert("workspace_approval_delegations", {
            "workspace_id": workspace_id,
            "delegator_user_id": user_id,
            "delegate_user_id": str(req.delegate_user_id),
            "scope": normalized_scope,
            "expires_at": expires.astimezone(timezone.utc).isoformat(),
            "note": req.note.strip(),
        }) or []
        if not rows:
            raise HTTPException(status_code=502, detail="위임 권한 저장 결과를 확인할 수 없습니다.")
        return {"created": True, "delegation": rows[0]}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=503, detail="승인 위임 마이그레이션이 적용되지 않았습니다.") from exc
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/approval-delegations/{delegation_id}/revoke")
def hosted_approval_delegation_revoke(workspace_id: str, delegation_id: UUID, request: Request):
    """Revoke a delegation without deleting its audit history."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        role = _require_workspace_member(client, workspace_id, user_id)
        if role not in ("owner", "admin"):
            raise HTTPException(status_code=403, detail="워크스페이스 소유자 또는 관리자만 위임을 해제할 수 있습니다.")
        result = client.rpc("revoke_workspace_approval_delegation", {"p_delegation_id": str(delegation_id)})
        if not isinstance(result, dict):
            raise HTTPException(status_code=502, detail="위임 회수 결과를 확인할 수 없습니다.")
        if result.get("error") == "not_found":
            raise HTTPException(status_code=404, detail="위임 내역을 찾을 수 없습니다.")
        if result.get("error") == "already_revoked":
            raise HTTPException(status_code=409, detail="이미 회수된 위임입니다.")
        return {"revoked": True, "delegation": result.get("delegation")}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=503, detail="승인 위임 마이그레이션이 적용되지 않았습니다.") from exc
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/overview")
def hosted_workspace_overview(workspace_id: str, request: Request):
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        workspace_filter = {"workspace_id": f"eq.{workspace_id}"}
        return {
            "workspace_id": workspace_id,
            # Exact counts are evaluated under the caller's JWT/RLS.
            # HEAD avoids downloading job rows and removes the previous 1,000-row cap.
            "channel_count": client.count("shorts_channels", workspace_filter),
            "active_channel_count": client.count(
                "shorts_channels", {**workspace_filter, "is_active": "eq.true"}
            ),
            "job_count": client.count("shorts_jobs", workspace_filter),
            "queued_count": client.count(
                "shorts_jobs", {**workspace_filter, "stage": "eq.queued"}
            ),
            "review_pending_count": client.count(
                "shorts_jobs", {
                    **workspace_filter,
                    "stage": "eq.review_pending",
                    "approval_status": "eq.pending",
                }
            ),
            "published_count": client.count(
                "shorts_jobs", {**workspace_filter, "stage": "eq.published"}
            ),
            "worker_activation": {
                "render": _hosted_worker_enabled("NEXUS_HOSTED_WORKER_ENABLED"),
                "upload": _hosted_worker_enabled("NEXUS_HOSTED_UPLOAD_ENABLED"),
                "trends": _hosted_worker_enabled("NEXUS_TREND_WORKER_ENABLED"),
                "account_deletion": _hosted_worker_enabled("NEXUS_ACCOUNT_DELETION_WORKER_ENABLED"),
            },
            # No heartbeat table or process probe exists yet. Keep this explicitly unknown.
            "worker_health": "not_observed",
        }
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


def _hosted_refresh_display_summary(result: dict) -> None:
    """Add request-scoped fallback feeds to display totals, preserving persisted-history totals."""
    markets = result.get("market_summary") if isinstance(result.get("market_summary"), dict) else {}
    summary = dict(result.get("global_summary") or {})
    signal_count = 0
    observed_markets = 0
    observed_sources = set()
    for market in markets.values():
        if not isinstance(market, dict):
            continue
        try:
            count = max(0, int(market.get("signal_count") or 0))
        except (TypeError, ValueError):
            count = 0
        signal_count += count
        if count:
            observed_markets += 1
        sources = market.get("sources") if isinstance(market.get("sources"), list) else []
        # Count a named provider once regardless of letter case, matching the
        # casefolded source identity used by observed_source_count.
        observed_sources.update(str(source).strip().casefold() for source in sources if str(source).strip())
    configured = max(0, int(summary.get("configured_market_count") or len(markets)))
    summary.update({
        "display_signal_count": signal_count,
        "display_market_count": observed_markets,
        "display_source_count": len(observed_sources),
        "display_coverage_pct": round(observed_markets / configured * 100, 1) if configured else 0.0,
    })
    result["global_summary"] = summary

class TopicSpreadLookupRequest(BaseModel):
    topic: str = Field(min_length=2, max_length=120)
    markets: list[str] = Field(min_length=1, max_length=6)


@app.post("/api/hosted/workspaces/{workspace_id}/topic-spread-lookup")
def hosted_topic_spread_lookup(workspace_id: str, req: TopicSpreadLookupRequest, request: Request):
    """Click-triggered per-country "earliest upload seen" lookup for one topic.

    Guarded by a per-topic cool-down and a daily YouTube quota cap (see
    topic_spread_lookup); nothing is written to the database.
    """
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
    import topic_spread_lookup
    return topic_spread_lookup.lookup_topic_spread(req.topic, req.markets)


@app.get("/api/hosted/workspaces/{workspace_id}/spread-map")
def hosted_spread_map_view(workspace_id: str, request: Request, source: str = "video"):
    """Read-only: where collected videos rise and the order country charts first showed them."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
    from hosted_spread_map import load_search_spread, load_spread_map
    if source not in ("video", "search"):
        raise HTTPException(status_code=422, detail="source must be video or search")
    try:
        return load_search_spread(client) if source == "search" else load_spread_map(client)
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/trend-simulation")
def hosted_trend_simulation(workspace_id: str, request: Request, source: str = "wide"):
    """Read-only: each stored video when it was first found and its views about a day later."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
    if source not in ("wide", "rising", "chart"):
        raise HTTPException(status_code=422, detail="source must be wide, rising or chart")
    from hosted_spread_map import CATEGORY_NAMES, simulation_points
    try:
        data = (client.rpc("get_public_trend_candidates", {"p_days": 7}) if source == "rising"
                else client.rpc("get_public_trend_simulation", {"p_source": source, "p_days": 14})) or {}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    # Music flagged by the data (p[3] / category 10) goes to the screen so a title search can find it;
    # the screen keeps it out of the default counts until a search word is applied. Trailers and match
    # footage stay out, as on the flow map (makeable_points itself is unchanged for the map).
    return {**data, "points": simulation_points(data.get("points")), "source": source, "categories": CATEGORY_NAMES}


@app.get("/api/hosted/workspaces/{workspace_id}/trend-experts")
def hosted_trend_experts(workspace_id: str, request: Request, source: str = "wide"):
    """Read-only: what the four data experts say now and how the same opinions did in the past."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
    if source not in ("wide", "chart"):
        raise HTTPException(status_code=422, detail="source must be wide or chart")
    from trend_experts import analyse
    try:
        return {**analyse(client.rpc("get_public_trend_expert_points", {"p_source": source, "p_days": 14})), "source": source}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


class TrendCollectionWake(BaseModel):
    ticket: str = Field(min_length=36, max_length=36)


@app.post("/api/hosted/trend-collection/wake")
def hosted_trend_collection_wake(req: TrendCollectionWake):
    """Restart a missed collection. Only a fresh one-time ticket from our own database is accepted."""
    from trend_collect_dispatch import wake_collection
    result = wake_collection(req.ticket)
    if result is None:
        raise HTTPException(status_code=403, detail="A valid ticket is required")
    return result


@app.get("/api/hosted/workspaces/{workspace_id}/trend-collection")
def hosted_trend_collection_status(workspace_id: str, request: Request):
    """Whether the public trend collector is running and when it may be started by hand."""
    _validate_workspace_id(workspace_id)
    role = _require_workspace_member(_hosted_rest_client(request), workspace_id, request.state.hosted_user["user_id"])
    from trend_collect_dispatch import collection_status
    return {**collection_status(), "can_start": role == "owner"}


@app.post("/api/hosted/workspaces/{workspace_id}/trend-collection")
def hosted_trend_collection_start(workspace_id: str, request: Request):
    """Start one collection run. The hourly and daily limits are checked on the server."""
    _validate_workspace_id(workspace_id)
    role = _require_workspace_member(_hosted_rest_client(request), workspace_id, request.state.hosted_user["user_id"])
    if role != "owner":
        raise HTTPException(status_code=403, detail="Only a workspace owner can start a collection")
    from trend_collect_dispatch import start_collection
    return {**start_collection(), "can_start": True}


@app.get("/api/hosted/workspaces/{workspace_id}/trends")
def hosted_workspace_trends(
    workspace_id: str, request: Request, period: str = "daily",
    q: str = "",
    region: list[str] | None = Query(default=None),
    source: list[str] | None = Query(default=None),
    category: list[str] | None = Query(default=None),
    opportunity: str = "",
    freshness: str = "",
    min_views: str = "",
):
    """Read shared public trend signals and market aggregates after membership verification.

    Keyword search and multi-select filters (Discovery view):
    - ``q``: case-insensitive substring over topic, ai_reason, canonical_topic_label, source_name.
    - ``region`` / ``source`` / ``category``: several values at once.  A single
      value (``?region=KR``) is the old call and still works; comma separated
      (``?region=KR,US``) and repeated params (``?region=KR&region=US``) are also accepted.
    - ``opportunity=monetizable``: only rows with a monetisation badge.
    - ``freshness``: 24h | 48h | 7d measured from published_at.
    - ``min_views``: minimum measured view count.
    With no filter the response is exactly the previous behaviour (top 100 slice).
    """
    if period not in ("daily", "weekly"):
        raise HTTPException(status_code=422, detail="period must be daily or weekly")
    if len(str(q or "")) > 200:
        raise HTTPException(status_code=422, detail="q is too long")
    if freshness and freshness not in ("24h", "48h", "7d"):
        raise HTTPException(status_code=422, detail="freshness must be 24h, 48h or 7d")
    min_views_value = None
    if str(min_views or "").strip():
        try:
            min_views_value = int(str(min_views).strip())
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="min_views must be a number") from exc
        if min_views_value < 0:
            raise HTTPException(status_code=422, detail="min_views must not be negative")
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)

    def _multi_query_param(value):
        """Real requests give a list or a single string; a direct call keeps the Query default."""
        if isinstance(value, (list, tuple)):
            return [str(item) for item in value if item is not None]
        if isinstance(value, str):
            return [value]
        return None

    try:
        memberships = client.select("workspace_members", {
            "select": "role",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{request.state.hosted_user['user_id']}",
            "limit": "1",
        }) or []
        if not memberships:
            raise HTTPException(status_code=404, detail="Workspace not found")
        result = read_shared_trends(
            client, limit=100, period_type=period,
            keyword=q, regions=_multi_query_param(region), sources=_multi_query_param(source),
            categories=_multi_query_param(category),
            opportunity_only=str(opportunity or "").strip().lower() in {"monetizable", "1", "true", "yes"},
            freshness=freshness, min_views=min_views_value,
        )
        stored_items = result.get("items") or []
        fallback_enabled = os.getenv("NEXUS_TREND_ON_DEMAND_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
        if not fallback_enabled or result.get("filtered"):
            # A keyword/filter query answers from stored signals; mixing in a live
            # on-demand snapshot would silently drop the filter.
            return result

        # Fill only markets with no fresh shared signals. A healthy market's
        # persisted inventory is never replaced by an on-demand public snapshot.
        market_summary = result.get("market_summary") or {}
        configured_regions = [
            str(item.get("region") or "").upper()
            for item in (result.get("country_coverage") or [])
            if item.get("region")
        ] or list(market_summary)
        fallback_regions = {
            region for region in configured_regions
            if int((market_summary.get(region) or {}).get(
                "fresh_signal_count",
                int((market_summary.get(region) or {}).get("signal_count") or 0)
                - int((market_summary.get(region) or {}).get("stale_signal_count") or 0),
            ) or 0) <= 0
        }
        if not fallback_regions:
            return result

        snapshot = trend_radar.fetch_public_trend_snapshot(period_type=period)
        result["identity_candidates"] = snapshot.get("identity_candidates") or []
        result["identity_candidate_count"] = len(result["identity_candidates"])
        snapshot_market_summary = snapshot.get("market_summary") or {}
        for region in fallback_regions:
            if region in snapshot_market_summary:
                market_summary[region] = snapshot_market_summary[region]
        result["market_summary"] = market_summary
        snapshot_coverage = {
            str(item.get("region") or "").upper(): item
            for item in (snapshot.get("country_coverage") or [])
            if item.get("region")
        }
        for coverage in (result.get("country_coverage") or []):
            region = str(coverage.get("region") or "").upper()
            if region in fallback_regions and region in snapshot_market_summary:
                coverage.update(snapshot_coverage.get(region) or snapshot_market_summary[region])
        result["fallback_scan"] = snapshot.get("scan")
        result["fallback_scanned_regions"] = sorted(
            region for region in fallback_regions
            if (snapshot_market_summary.get(region) or {}).get("coverage_status") != "not_observed"
        )

        fallback_by_region = {}
        for item in (snapshot.get("items") or []):
            region = str(item.get("region") or "").upper()
            if region not in fallback_regions:
                continue
            fallback_by_region.setdefault(region, []).append(item)
        # Reserve a bounded share for each missing market. The complete
        # fallback payload must stay within the 100-row API response budget, and
        # a minimum share of that budget is reserved for collected video rows
        # (YouTube most-popular etc.) so rank-1 search/news rows cannot push
        # every YouTube signal out of the 100-row slice.
        fallback_items = [
            {**item, "scope": "on_demand_public_feeds"}
            for item in _allocate_trend_fallback_items(fallback_by_region)
        ]
        if not fallback_items:
            return result

        for item in stored_items:
            item.setdefault("scope", "shared_public_signals")
        stored_budget = max(0, 100 - len(fallback_items))
        result["items"] = stored_items[:stored_budget] + fallback_items
        result["fallback_regions"] = sorted({item.get("region") for item in fallback_items})
        result["scope"] = "mixed_shared_and_on_demand_public_feeds" if stored_items else "on_demand_public_feeds"
        _hosted_refresh_display_summary(result)
        return result
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/global-first")
def hosted_workspace_global_first(
    workspace_id: str, request: Request,
    days: int = 14, min_markets: int = 3, limit: int = 20,
    include_auto_music: bool = False,
):
    """Read-only overseas-first radar: 3+ foreign markets, home market (KR) not reached yet.

    Aggregates stored daily observations through ``get_global_first_topics``
    (additive migration). A cluster whose every observation is auto-music
    (``is_auto_music_topic``) is excluded unless ``include_auto_music=true``;
    a mixed cluster stays and is flagged ``is_auto_music_topic=true``.
    Before the migration is applied the response is 200 with
    ``available=false, reason="migration_required"`` and an empty item list.
    """
    _validate_workspace_id(workspace_id)
    if not 1 <= days <= 14:
        raise HTTPException(status_code=422, detail="days must be between 1 and 14")
    if not 2 <= min_markets <= 20:
        raise HTTPException(status_code=422, detail="min_markets must be between 2 and 20")
    if not 1 <= limit <= 50:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 50")
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        return _cached_hosted_global_first(
            client, workspace_id, days=days, min_markets=min_markets, limit=limit,
            include_auto_music=bool(include_auto_music),
        )
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


def _optional_youtube_metric(value, *, integer=False):
    """Return a provider metric value, or None when the provider did not report it.

    A missing column, an empty report row, or a non-numeric value is uncollected
    data. It must stay null instead of being coerced to 0 (which would claim
    measured zero performance).
    """
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return int(number) if integer else number


@app.get("/api/hosted/workspaces/{workspace_id}/analytics")
def hosted_workspace_analytics(workspace_id: str, request: Request, refresh: bool = False):
    """Return real YouTube Analytics metrics for connections owned by this workspace."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user = request.state.hosted_user
    try:
        memberships = client.select("workspace_members", {
            "select": "role",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user['user_id']}",
            "limit": "1",
        }) or []
        if not memberships:
            raise HTTPException(status_code=404, detail="Workspace not found")

        connections = client.select("youtube_connections", {
            "select": "connection_id,display_name,status,scopes",
            "workspace_id": f"eq.{workspace_id}",
            "provider": "eq.youtube",
            "status": "in.(connected,reauth_required)",
            "order": "created_at.asc",
        }) or []
        today = date.today()
        end_date = today - timedelta(days=2)
        start_date = end_date - timedelta(days=27)
        start_text, end_text = start_date.isoformat(), end_date.isoformat()
        connection_ids = [str(item["connection_id"]) for item in connections]
        channel_rows = client.select("shorts_channels", {
            "select": "channel_id,connection_id,provider_channel_id,display_name",
            "workspace_id": f"eq.{workspace_id}",
            "connection_id": "in.(" + ",".join(connection_ids) + ")",
            "platform": "eq.youtube",
            "is_active": "eq.true",
        }) or [] if connection_ids else []
        if connections and all(item.get("status") == "connected" for item in connections) and channel_rows and not refresh:
            cutoff = (datetime.now(timezone.utc) - timedelta(hours=12)).isoformat(timespec="seconds")
            channel_ids = [str(item["channel_id"]) for item in channel_rows]
            snapshots = client.select("shorts_analytics_snapshots", {
                "select": "channel_id,metrics,fetched_at",
                "workspace_id": f"eq.{workspace_id}",
                "channel_id": "in.(" + ",".join(channel_ids) + ")",
                "period": "eq.month",
                "fetched_at": f"gte.{cutoff}",
                "order": "fetched_at.desc",
            }) or []
            latest = {}
            for snapshot in snapshots:
                latest.setdefault(str(snapshot["channel_id"]), snapshot)
            if all(channel_id in latest for channel_id in channel_ids):
                cached_channels = []
                cached_metric_values = {
                    key: [] for key in (
                        "views", "watch_minutes", "likes", "comments", "shares",
                        "subscribers_gained", "subscribers_lost",
                    )
                }
                cached_weighted_duration = 0.0
                cached_views_for_duration = 0.0
                cached_duration_complete = True
                cached_subscribers = []
                for channel in channel_rows:
                    snapshot = latest[str(channel["channel_id"])]
                    metric = snapshot.get("metrics") or {}
                    if metric.get("provider_channel_id") != channel.get("provider_channel_id"):
                        cached_channels = []
                        break
                    for key in cached_metric_values:
                        cached_metric_values[key].append(metric.get(key))
                    views_value = metric.get("views")
                    duration_value = metric.get("average_view_duration_seconds")
                    if views_value is None or duration_value is None:
                        cached_duration_complete = False
                    else:
                        views = float(views_value)
                        cached_views_for_duration += views
                        cached_weighted_duration += float(duration_value) * views
                    cached_subscribers.append(metric.get("subscriber_count"))
                    cached_channels.append({
                        "channel_id": str(channel["channel_id"]),
                        "display_name": channel.get("display_name") or "YouTube",
                        "status": "connected",
                        **{key: metric.get(key) for key in (
                            "views", "watch_minutes", "average_view_duration_seconds",
                            "likes", "comments", "shares", "subscribers_gained",
                            "subscribers_lost", "subscriber_count",
                        )},
                    })
                cached_periods = {
                    (
                        str((latest[channel_id].get("metrics") or {}).get("period_start") or ""),
                        str((latest[channel_id].get("metrics") or {}).get("period_end") or ""),
                    )
                    for channel_id in channel_ids
                }
                if len(cached_channels) == len(channel_rows) and len(cached_periods) == 1:
                    cached_period_start, cached_period_end = next(iter(cached_periods))
                    cached_period_start = cached_period_start or start_text
                    cached_period_end = cached_period_end or end_text
                    cached_totals = {
                        key: (
                            sum(float(value) for value in values)
                            if values and all(value is not None for value in values)
                            else None
                        )
                        for key, values in cached_metric_values.items()
                    }
                    engagement_inputs = (
                        cached_totals["views"], cached_totals["likes"],
                        cached_totals["comments"], cached_totals["shares"],
                    )
                    engagement = None
                    if all(value is not None for value in engagement_inputs) and cached_totals["views"] > 0:
                        engagement = (
                            cached_totals["likes"] + cached_totals["comments"] + cached_totals["shares"]
                        ) / cached_totals["views"] * 100
                    subscriber_count = (
                        sum(int(value) for value in cached_subscribers)
                        if cached_subscribers and all(value is not None for value in cached_subscribers)
                        else None
                    )
                    average_view_duration = (
                        cached_weighted_duration / cached_views_for_duration
                        if cached_duration_complete and cached_views_for_duration > 0
                        else None
                    )
                    return {
                        "status": "connected",
                        "period_days": 28,
                        "period_start": cached_period_start,
                        "period_end": cached_period_end,
                        **cached_totals,
                        "average_view_duration_seconds": average_view_duration,
                        "subscriber_count": subscriber_count,
                        "engagement_rate": engagement,
                        "source": "YouTube Analytics API · saved snapshot",
                        "updated_at": max(item["fetched_at"] for item in latest.values()),
                        "channels": cached_channels,
                        "note": "최근 12시간 이내 저장된 실제 YouTube Analytics API 스냅샷입니다. 새로고침을 누르면 최신 데이터를 다시 조회합니다.",
                    }
        if not connections:
            return {
                "status": "not_connected", "period_days": 28,
                "period_start": start_text, "period_end": end_text,
                "views": None, "watch_minutes": None, "average_view_duration_seconds": None,
                "likes": None, "comments": None, "shares": None,
                "subscribers_gained": None, "subscribers_lost": None,
                "engagement_rate": None, "source": None, "updated_at": None,
                "channels": [], "note": "YouTube 계정을 연결하면 실제 Analytics 지표가 표시됩니다.",
            }

        admin = SupabaseAdminRestClient()
        config = GoogleOAuthConfig.from_env()
        from google.auth.exceptions import RefreshError
        from google.auth.transport.requests import Request as GoogleRequest
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        channel_results = []
        for connection in connections:
            connection_id = str(connection["connection_id"])
            if connection.get("status") == "reauth_required":
                channel_results.append({
                    "connection_id": connection_id,
                    "display_name": connection.get("display_name") or "YouTube",
                    "status": "reauth_required",
                })
                continue
            scopes = set(connection.get("scopes") or [])
            required_scopes = {
                "https://www.googleapis.com/auth/yt-analytics.readonly",
                "https://www.googleapis.com/auth/youtube.readonly",
            }
            if not required_scopes.issubset(scopes):
                channel_results.append({
                    "connection_id": connection_id,
                    "display_name": connection.get("display_name") or "YouTube",
                    "status": "scope_required",
                })
                continue
            try:
                credential = admin.get_credential(connection_id)
                if not credential:
                    channel_results.append({
                        "connection_id": connection_id,
                        "display_name": connection.get("display_name") or "YouTube",
                        "status": "reauth_required",
                    })
                    continue
                refresh_token = decrypt_refresh_token(
                    credential["encrypted_refresh_token_hex"],
                    credential["encryption_key_version"],
                    provider=credential.get("encryption_provider") or "youtube",
                )
                credentials = Credentials(
                    token=None,
                    refresh_token=refresh_token,
                    token_uri="https://oauth2.googleapis.com/token",
                    client_id=config.client_id,
                    client_secret=config.client_secret,
                    scopes=sorted(required_scopes),
                )
                credentials.refresh(GoogleRequest())
                # Google may rotate a refresh token during refresh. Persist a
                # replacement encrypted before issuing further provider calls;
                # otherwise the next request could be left with a revoked token.
                rotated_refresh_token = credentials.refresh_token
                if rotated_refresh_token and rotated_refresh_token != refresh_token:
                    encrypted_refresh = encrypt_refresh_token(rotated_refresh_token)
                    admin.upsert_credential(
                        connection_id,
                        workspace_id,
                        encrypted_refresh["ciphertext_hex"],
                        encrypted_refresh["key_version"],
                        sorted(required_scopes),
                        credentials.expiry.isoformat() if credentials.expiry else None,
                    )
                analytics = build("youtubeAnalytics", "v2", credentials=credentials, cache_discovery=False)
                youtube = build("youtube", "v3", credentials=credentials, cache_discovery=False)
                report = analytics.reports().query(
                    ids="channel==MINE",
                    startDate=start_text,
                    endDate=end_text,
                    metrics="views,estimatedMinutesWatched,averageViewDuration,likes,comments,shares,subscribersGained,subscribersLost",
                ).execute()
                headers = [item.get("name") for item in report.get("columnHeaders", [])]
                row = (report.get("rows") or [[]])[0]
                values = dict(zip(headers, row))
                stats_response = youtube.channels().list(part="id,statistics", mine=True).execute()
                stats_items = stats_response.get("items") or []
                stats_item = stats_items[0] if stats_items else {}
                stats = stats_item.get("statistics") or {}
                provider_channel_id = str(stats_item.get("id") or "")
                metric = {
                    "views": _optional_youtube_metric(values.get("views"), integer=True),
                    "watch_minutes": _optional_youtube_metric(values.get("estimatedMinutesWatched")),
                    "average_view_duration_seconds": _optional_youtube_metric(values.get("averageViewDuration")),
                    "likes": _optional_youtube_metric(values.get("likes"), integer=True),
                    "comments": _optional_youtube_metric(values.get("comments"), integer=True),
                    "shares": _optional_youtube_metric(values.get("shares"), integer=True),
                    "subscribers_gained": _optional_youtube_metric(values.get("subscribersGained"), integer=True),
                    "subscribers_lost": _optional_youtube_metric(values.get("subscribersLost"), integer=True),
                    "subscriber_count": None if stats.get("hiddenSubscriberCount", False) else _optional_youtube_metric(stats.get("subscriberCount"), integer=True),
                    "period_start": start_text,
                    "period_end": end_text,
                    "provider_channel_id": provider_channel_id,
                }
                matched_channels = [
                    item for item in channel_rows
                    if item.get("provider_channel_id") == provider_channel_id
                    and str(item.get("connection_id") or "") == connection_id
                ]
                if not matched_channels:
                    # Never report a provider account's metrics as workspace
                    # analytics unless its verified provider channel is linked
                    # to an active channel row in this exact workspace.
                    channel_results.append({
                        "connection_id": connection_id,
                        "display_name": connection.get("display_name") or "YouTube",
                        "status": "channel_mismatch",
                    })
                    continue
                snapshot_persisted = True
                for channel in matched_channels:
                    try:
                        admin.save_analytics_snapshot(
                            workspace_id,
                            str(channel["channel_id"]),
                            metric,
                            period="month",
                        )
                    except Exception as snapshot_exc:
                        snapshot_persisted = False
                        logger.warning(
                            "Hosted Analytics snapshot persistence failed (%s)",
                            type(snapshot_exc).__name__,
                        )
                channel_results.append({
                    "connection_id": connection_id,
                    "display_name": connection.get("display_name") or "YouTube",
                    "status": "connected",
                    "channel_id": matched_channels[0]["channel_id"] if matched_channels else None,
                    "snapshot_persisted": snapshot_persisted,
                    **{key: value for key, value in metric.items() if key not in {"period_start", "period_end"}},
                })
            except RefreshError as exc:
                # Google auth wraps refresh-token invalid_grant responses in
                # RefreshError. Distinguish revoked/expired credentials from
                # transient provider failures without logging token material.
                error_text = str(exc).lower()
                reauth_required = (
                    "invalid_grant" in error_text
                    or ("refresh token" in error_text and ("expired" in error_text or "revoked" in error_text))
                )
                logger.warning(
                    "Hosted YouTube Analytics token refresh failed (%s)",
                    "reauthorization_required" if reauth_required else type(exc).__name__,
                )
                if reauth_required:
                    try:
                        admin.update_connection(
                            connection_id,
                            workspace_id,
                            {"status": "reauth_required"},
                        )
                    except Exception as status_exc:
                        logger.warning(
                            "Hosted YouTube connection status update failed (%s)",
                            type(status_exc).__name__,
                        )
                channel_results.append({
                    "connection_id": connection_id,
                    "display_name": connection.get("display_name") or "YouTube",
                    "status": "reauth_required" if reauth_required else "error",
                    "error_type": type(exc).__name__,
                })
            except Exception as exc:
                logger.warning("Hosted YouTube Analytics query failed (%s)", type(exc).__name__)
                channel_results.append({
                    "connection_id": connection_id,
                    "display_name": connection.get("display_name") or "YouTube",
                    "status": "error",
                    "error_type": type(exc).__name__,
                })

        connected_count = sum(1 for item in channel_results if item["status"] == "connected")
        failed_count = len(channel_results) - connected_count
        snapshot_persistence_failed = any(
            item.get("status") == "connected" and item.get("snapshot_persisted") is False
            for item in channel_results
        )
        if not connected_count:
            status = ("scope_required" if any(x["status"] == "scope_required" for x in channel_results) else "reauth_required" if any(x["status"] == "reauth_required" for x in channel_results) else "error")
            return {
                "status": status, "period_days": 28,
                "period_start": start_text, "period_end": end_text,
                "views": None, "watch_minutes": None, "average_view_duration_seconds": None,
                "likes": None, "comments": None, "shares": None,
                "subscribers_gained": None, "subscribers_lost": None,
                "engagement_rate": None, "subscriber_count": None,
                "source": None, "updated_at": None, "channels": channel_results,
                "note": "Analytics 권한을 확인하거나 YouTube 계정을 다시 연결해 주세요. 실제 수치는 추정하지 않습니다.",
            }
        # Aggregate only complete provider data. A metric reported by some but not
        # all connected channels, or an undefined ratio (no views), stays null
        # just like the saved-snapshot path instead of presenting fabricated zeros.
        connected_results = [item for item in channel_results if item["status"] == "connected"]
        totals = {}
        for key in (
            "views", "watch_minutes", "likes", "comments", "shares",
            "subscribers_gained", "subscribers_lost",
        ):
            values_for_key = [item.get(key) for item in connected_results]
            totals[key] = (
                sum(values_for_key)
                if values_for_key and all(value is not None for value in values_for_key)
                else None
            )
        duration_inputs = [
            item for item in connected_results
            if item.get("views") is not None and item.get("average_view_duration_seconds") is not None
        ]
        duration_views = sum(item["views"] for item in duration_inputs)
        average_view_duration = (
            sum(item["average_view_duration_seconds"] * item["views"] for item in duration_inputs) / duration_views
            if len(duration_inputs) == len(connected_results) and duration_views > 0
            else None
        )
        engagement_inputs = [totals["views"], totals["likes"], totals["comments"], totals["shares"]]
        engagement = (
            (totals["likes"] + totals["comments"] + totals["shares"]) / totals["views"] * 100
            if all(value is not None for value in engagement_inputs) and totals["views"] > 0
            else None
        )
        subscriber_values = [item.get("subscriber_count") for item in connected_results]
        subscriber_count = (
            sum(subscriber_values)
            if subscriber_values and all(value is not None for value in subscriber_values)
            else None
        )
        return {
            "status": "partial" if failed_count or snapshot_persistence_failed else "connected",
            "snapshot_persistence": "partial" if snapshot_persistence_failed else "saved",
            "period_days": 28,
            "period_start": start_text,
            "period_end": end_text,
            **totals,
            "average_view_duration_seconds": average_view_duration,
            "subscriber_count": subscriber_count,
            "engagement_rate": engagement,
            "source": "YouTube Analytics API",
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "channels": channel_results,
            "note": (
                "실제 YouTube Analytics API의 최근 완료된 28일 데이터입니다. 예상치나 샘플 수치는 포함하지 않습니다."
                + (" 일부 Analytics 스냅샷 저장에 실패해 최신 수치는 이번 응답에만 표시됩니다." if snapshot_persistence_failed else "")
            ),
        }
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except (GoogleOAuthError, SupabaseAdminError, TokenVaultError) as exc:
        logger.warning("Hosted Analytics setup failed (%s)", type(exc).__name__)
        raise HTTPException(status_code=503, detail="YouTube Analytics를 안전하게 조회할 수 없습니다.") from exc


@app.post("/api/hosted/workspaces/{workspace_id}/jobs")
def hosted_create_job(workspace_id: str, req: HostedJobCreateReq, request: Request):
    """Create a job and its target-platform inventory atomically under user RLS."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user = request.state.hosted_user
    topic = req.topic.strip()
    if not topic:
        raise HTTPException(status_code=422, detail="Topic is required")
    try:
        member_role = _require_workspace_member(client, workspace_id, user["user_id"])
        policy_rows = client.select("workspace_approval_policies", {
            "select": "production_approval_mode",
            "workspace_id": f"eq.{workspace_id}",
            "limit": "1",
        }) or []
        production_mode = policy_rows[0].get("production_approval_mode", "required") if policy_rows else "required"
        trend_context_for_scope = (req.studio_settings or {}).get("trend_context", {})
        if trend_context_for_scope is None:
            trend_context_for_scope = {}
        if not isinstance(trend_context_for_scope, dict):
            raise HTTPException(status_code=422, detail="Trend context must be an object")
        # Delegation authorizes review, not request creation. Editors may submit
        # jobs; the SQL RPC holds them before rendering until a separate reviewer acts.
        if member_role not in ("owner", "admin") and production_mode == "required" and not trend_context_for_scope:
            raise HTTPException(status_code=403, detail="수동 주제는 관리자 승인 또는 전결 권한이 필요합니다. Discovery에서 승인된 트렌드를 선택하세요.")
        if trend_context_for_scope:
            approval_id = str(trend_context_for_scope.get("trend_approval_id") or "")
            try:
                approval_id = str(UUID(approval_id))
            except (ValueError, AttributeError):
                raise HTTPException(status_code=403, detail="선택한 트렌드는 먼저 1차 승인을 받아야 제작할 수 있습니다.")
            approved_trends = client.select("workspace_trend_approvals", {
                "select": "approval_id,topic,region,category,source_name,source_url,status",
                "workspace_id": f"eq.{workspace_id}",
                "approval_id": f"eq.{approval_id}",
                "status": "eq.approved",
                "limit": "1",
            }) or []
            if not approved_trends:
                raise HTTPException(status_code=403, detail="트렌드 1차 승인 상태를 확인할 수 없습니다.")
            approved_trend = approved_trends[0]
            if approved_trend.get("topic", "").casefold() != topic.casefold():
                raise HTTPException(status_code=403, detail="승인된 트렌드와 제작 주제가 일치하지 않습니다.")
            if str(approved_trend.get("region") or "GLOBAL").upper() != str(trend_context_for_scope.get("region") or "GLOBAL").upper():
                raise HTTPException(status_code=403, detail="승인된 트렌드의 국가 정보가 일치하지 않습니다.")
            if str(approved_trend.get("category") or "").casefold() != str(trend_context_for_scope.get("category") or "").casefold():
                raise HTTPException(status_code=403, detail="승인된 트렌드의 카테고리 정보가 일치하지 않습니다.")
            if str(approved_trend.get("source_name") or "").casefold() != str(trend_context_for_scope.get("source_name") or "").casefold():
                raise HTTPException(status_code=403, detail="승인된 트렌드의 출처 정보가 일치하지 않습니다.")
            if str(approved_trend.get("source_url") or "") != str(trend_context_for_scope.get("source_url") or ""):
                raise HTTPException(status_code=403, detail="승인된 트렌드의 원본 URL이 일치하지 않습니다.")
        if req.platform_ids is not None:
            if len(set(req.platform_ids)) != len(req.platform_ids):
                raise HTTPException(status_code=422, detail="platform_ids must be unique")
            catalog = {item["id"]: item for item in get_social_platform_catalog()}
            unknown = sorted(set(req.platform_ids) - set(catalog))
            if unknown:
                raise HTTPException(status_code=422, detail="Unsupported platform id: " + ", ".join(unknown))
            unavailable = sorted(
                platform_id for platform_id in req.platform_ids
                if not catalog[platform_id]["adapter_ready"]
            )
            if unavailable:
                raise HTTPException(
                    status_code=422,
                    detail="Platform adapters are not ready: " + ", ".join(unavailable),
                )
        if req.platform_locales:
            for platform_id, locale in req.platform_locales.items():
                if req.platform_ids is not None and platform_id not in req.platform_ids:
                    raise HTTPException(status_code=422, detail="A platform locale must match a selected platform")
                if not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", locale or ""):
                    raise HTTPException(status_code=422, detail="Platform locale must use a BCP-47 language tag")
        studio_settings = req.studio_settings
        if studio_settings is not None:
            allowed_settings = {"voice_profile", "voice_rate", "voice_pitch", "caption_style", "caption_language", "scene_plan", "trend_context"}
            if set(studio_settings) - allowed_settings:
                raise HTTPException(status_code=422, detail="Unsupported Studio setting")
            voice_profile = studio_settings.get("voice_profile", "ko-KR-SunHiNeural")
            # Hosted master renders are Korean, so accept every catalog voice that speaks Korean.
            if voice_profile not in SUPPORTED_EDGE_VOICES or not voice_supports_language(voice_profile, "ko"):
                raise HTTPException(status_code=422, detail="Unsupported voice profile")
            voice_rate = studio_settings.get("voice_rate", 12)
            voice_pitch = studio_settings.get("voice_pitch", 2)
            if isinstance(voice_rate, bool) or not isinstance(voice_rate, int) or not -20 <= voice_rate <= 30:
                raise HTTPException(status_code=422, detail="Voice rate must be an integer from -20 to 30")
            if isinstance(voice_pitch, bool) or not isinstance(voice_pitch, int) or not -10 <= voice_pitch <= 10:
                raise HTTPException(status_code=422, detail="Voice pitch must be an integer from -10 to 10")
            caption_style = studio_settings.get("caption_style", "nexus")
            if caption_style not in {"nexus", "minimal", "high_contrast"}:
                raise HTTPException(status_code=422, detail="Unsupported caption style")
            caption_language = studio_settings.get("caption_language", "ko-KR")
            if caption_language != "ko-KR":
                raise HTTPException(status_code=422, detail="Only Korean captions are currently supported")
            scene_plan = studio_settings.get("scene_plan", [])
            if not isinstance(scene_plan, list) or len(scene_plan) > 8 or any(
                not isinstance(scene, str) or len(scene) > 500 for scene in scene_plan
            ):
                raise HTTPException(status_code=422, detail="Scene plan must contain at most 8 text prompts of 500 characters")
            trend_context = studio_settings.get("trend_context")
            if trend_context is not None:
                if not isinstance(trend_context, dict):
                    raise HTTPException(status_code=422, detail="Trend context must be an object")
                allowed_context = {"trend_approval_id", "region", "category", "source_name", "source_url", "source_score", "source_score_label", "source_rank", "observed_at", "title_original", "title_ko", "summary"}
                if set(trend_context) - allowed_context:
                    raise HTTPException(status_code=422, detail="Unsupported trend context field")
                trend_approval_id = str(trend_context.get("trend_approval_id") or "").strip()
                if not re.fullmatch(r"[0-9a-fA-F-]{36}", trend_approval_id):
                    raise HTTPException(status_code=422, detail="Trend context must include an approved trend approval id")
                region = str(trend_context.get("region") or "").strip().upper()
                configured_regions = {item[0] for item in trend_radar.MARKET_REGIONS}
                if region not in configured_regions | {"GLOBAL"}:
                    raise HTTPException(status_code=422, detail="Trend context region is not configured")
                category = str(trend_context.get("category") or "").strip()
                if len(category) > 128:
                    raise HTTPException(status_code=422, detail="Trend category is too long")
                source_name = str(trend_context.get("source_name") or "").strip()
                if len(source_name) > 120:
                    raise HTTPException(status_code=422, detail="Trend source name is too long")
                source_url = str(trend_context.get("source_url") or "").strip()
                if source_url and (len(source_url) > 2048 or urlparse(source_url).scheme != "https" or not urlparse(source_url).netloc):
                    raise HTTPException(status_code=422, detail="Trend source URL must be HTTPS")
                source_score = trend_context.get("source_score")
                if source_score is not None and (isinstance(source_score, bool) or not isinstance(source_score, (int, float))):
                    raise HTTPException(status_code=422, detail="Trend source score must be numeric")
                source_rank = trend_context.get("source_rank")
                if source_rank is not None and (isinstance(source_rank, bool) or not isinstance(source_rank, int) or source_rank < 1):
                    raise HTTPException(status_code=422, detail="Trend source rank must be a positive integer")
                source_score_label = str(trend_context.get("source_score_label") or "").strip()
                observed_at = str(trend_context.get("observed_at") or "").strip()
                if len(source_score_label) > 160 or len(observed_at) > 64:
                    raise HTTPException(status_code=422, detail="Trend context metadata is too long")
                title_original = str(trend_context.get("title_original") or "").strip()
                title_ko = str(trend_context.get("title_ko") or "").strip()
                trend_summary = str(trend_context.get("summary") or "").strip()
                if len(title_original) > 300 or len(title_ko) > 300 or len(trend_summary) > 1200:
                    raise HTTPException(status_code=422, detail="Trend context text is too long")
                trend_context = {
                    "trend_approval_id": trend_approval_id,
                    "region": region,
                    "category": category,
                    "source_name": source_name,
                    "source_url": source_url or None,
                    "source_score": source_score,
                    "source_score_label": source_score_label or None,
                    "source_rank": source_rank,
                    "observed_at": observed_at or None,
                    "title_original": title_original or None,
                    "title_ko": title_ko or None,
                    "summary": trend_summary or None,
                }
            studio_settings = {
                "voice_profile": voice_profile,
                "voice_rate": voice_rate,
                "voice_pitch": voice_pitch,
                "caption_style": caption_style,
                "caption_language": caption_language,
                "scene_plan": [scene.strip() for scene in scene_plan if scene.strip()],
                **({"trend_context": trend_context} if trend_context is not None else {}),
            }
        # Always use the atomic wrapper so the production-start approval gate
        # cannot be bypassed by omitting optional Studio settings.
        rpc_name = "create_hosted_shorts_job_with_studio_settings"
        rpc_params = {
            "p_workspace_id": workspace_id,
            "p_idempotency_key": req.idempotency_key,
            "p_channel_id": str(req.channel_id),
            "p_topic": topic,
            "p_title": req.title.strip(),
            "p_script": req.script.strip(),
            "p_platform_ids": req.platform_ids,
            "p_platform_locales": req.platform_locales or {},
        }
        rpc_params["p_studio_settings"] = studio_settings if studio_settings is not None else {}
        job = client.rpc(rpc_name, rpc_params)
        if isinstance(job, dict) and job.get("error") == "idempotency_conflict":
            raise HTTPException(status_code= 409, detail="This request key was already used for different job content or Studio settings")
        if not isinstance(job, dict) or not job.get("job_id"):
            raise HTTPException(status_code=403, detail="Workspace job creation was denied")
        if studio_settings is not None and job.get("studio_settings_saved") is not True:
            raise HTTPException(status_code=503, detail="Studio voice and scene settings could not be confirmed")
        auto_production = None
        pending_trend = ((studio_settings or {}).get("trend_context") or {}).get("trend_approval_id") if isinstance(studio_settings, dict) else None
        if job.get("production_approval_status") == "pending" and pending_trend:
            # Production start may be auto-approved by the workspace rule when the job came from an approved trend.
            # Final review and publishing always remain human decisions.
            try:
                auto_result = client.rpc("auto_approve_workspace_production", {"p_job_id": str(job["job_id"]), "p_trend_approval_id": str(pending_trend)})
                if isinstance(auto_result, list):
                    auto_result = auto_result[0] if auto_result else {}
                if isinstance(auto_result, dict) and auto_result.get("auto") and isinstance(auto_result.get("job"), dict):
                    job = {**job, **auto_result["job"], "production_approval_status": "approved"}
                    auto_production = True
                elif isinstance(auto_result, dict):
                    auto_production = False
                    job = {**job, "production_auto_reason": str(auto_result.get("reason") or "pending")}
            except SupabaseRestError:
                job = {**job, "production_auto_reason": "auto_approval_unavailable"}
        response = {"job": job, "idempotent_replay": bool(job.get("idempotent_replay"))}
        if str(job.get("stage") or "") == "queued" and not job.get("idempotent_replay"):
            # Start the render right away instead of waiting for the delayed schedule.
            # No-op without NEXUS_RENDER_DISPATCH_TOKEN; failure never affects the request.
            from render_dispatch import request_render_worker
            response["render_dispatch"] = request_render_worker(workspace_id)
        if auto_production:
            response["production_auto_approved"] = True
        return response
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/voice-preview")
async def hosted_voice_preview(workspace_id: str, req: HostedVoicePreviewReq, request: Request):
    """Generate a short, tenant-authorized Edge TTS sample without persisting audio."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    temp_path = None
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        try:
            import edge_tts
        except ImportError as exc:
            logger.error("Hosted voice preview unavailable: edge-tts is not installed in this deployment")
            raise HTTPException(status_code=503, detail="음성 미리듣기 엔진(edge-tts)이 서버에 설치되어 있지 않습니다.") from exc

        with tempfile.NamedTemporaryFile(prefix="nexus-voice-preview-", suffix=".mp3", delete=False) as handle:
            temp_path = handle.name
        await edge_tts.Communicate(
            req.text.strip(),
            req.voice_profile,
            rate=f"{req.voice_rate:+d}%",
            pitch=f"{req.voice_pitch:+d}Hz",
        ).save(temp_path)
        audio = Path(temp_path).read_bytes()
        if len(audio) < 500 or len(audio) > 1_000_000:
            raise HTTPException(status_code=502, detail="음성 미리듣기 파일 크기가 허용 범위를 벗어났습니다.")
        return {
            "content_type": "audio/mpeg",
            "audio_base64": base64.b64encode(audio).decode("ascii"),
            "voice_profile": req.voice_profile,
        }
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except Exception as exc:
        logger.warning("Hosted voice preview failed (%s)", type(exc).__name__)
        raise HTTPException(status_code=502, detail="음성 미리듣기를 생성할 수 없습니다.") from exc
    finally:
        if temp_path:
            try:
                os.unlink(temp_path)
            except OSError:
                pass


@app.post("/api/hosted/workspaces/{workspace_id}/jobs/{parent_job_id}/revision")
def hosted_create_job_revision(
    workspace_id: str, parent_job_id: UUID, req: HostedJobRevisionReq, request: Request
):
    """Create a fresh render/QA job from a rejected item without reopening its approval."""
    _validate_workspace_id(workspace_id)
    topic = req.topic.strip()
    if not topic:
        raise HTTPException(status_code=422, detail="Topic is required")
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        if req.platform_ids is not None:
            if not req.platform_ids or len(set(req.platform_ids)) != len(req.platform_ids):
                raise HTTPException(status_code=422, detail="platform_ids must be non-empty and unique")
            catalog = {item["id"]: item for item in get_social_platform_catalog()}
            unknown = sorted(set(req.platform_ids) - set(catalog))
            if unknown:
                raise HTTPException(status_code=422, detail="Unsupported platform id: " + ", ".join(unknown))
            unavailable = sorted(
                platform_id for platform_id in req.platform_ids
                if not catalog[platform_id]["adapter_ready"]
            )
            if unavailable:
                raise HTTPException(
                    status_code=422,
                    detail="Platform adapters are not ready: " + ", ".join(unavailable),
                )
        if req.platform_locales:
            for platform_id, locale in req.platform_locales.items():
                if req.platform_ids is not None and platform_id not in req.platform_ids:
                    raise HTTPException(status_code=422, detail="A platform locale must match a selected platform")
                if not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", locale or ""):
                    raise HTTPException(status_code=422, detail="Platform locale must use a BCP-47 language tag")
        result = client.rpc("create_hosted_shorts_job_revision", {
            "p_workspace_id": workspace_id,
            "p_parent_job_id": str(parent_job_id),
            "p_idempotency_key": req.idempotency_key,
            "p_topic": topic,
            "p_title": req.title.strip(),
            "p_script": req.script.strip(),
            "p_platform_ids": req.platform_ids,
            "p_platform_locales": req.platform_locales or {},
        })
        if not isinstance(result, dict):
            raise HTTPException(status_code=502, detail="Revision result could not be confirmed")
        if result.get("error") == "not_found":
            raise HTTPException(status_code=404, detail="Rejected job not found")
        if result.get("error") == "not_revisable":
            raise HTTPException(status_code=409, detail="Only rejected jobs can be revised")
        if result.get("error") == "idempotency_conflict":
            raise HTTPException(status_code=409, detail="This request key was already used for different content")
        if result.get("error") == "revision_idempotency_conflict":
            raise HTTPException(status_code=409, detail="This request key belongs to a different rejected job")
        if not result.get("job", {}).get("job_id"):
            raise HTTPException(status_code=502, detail="Revision job was not created")
        return result
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/production-plan")
def hosted_production_plan(workspace_id: str, req: HostedProductionPlanReq, request: Request):
    """Calculate a tenant-scoped hybrid production target without creating jobs."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user = request.state.hosted_user
    try:
        _require_workspace_member(client, workspace_id, user["user_id"])
        catalog = get_social_platform_catalog()
        allowed = {item["id"]: item for item in catalog}
        if len(set(req.platform_ids)) != len(req.platform_ids):
            raise HTTPException(status_code=422, detail="platform_ids must be unique")
        unknown = sorted(set(req.platform_ids) - set(allowed))
        if unknown:
            raise HTTPException(status_code=422, detail="Unsupported platform id: " + ", ".join(unknown))
        from production_plan import build_daily_production_plan
        plan = build_daily_production_plan(
            req.platform_ids,
            total_target=req.total_target,
            minimum_per_site=req.minimum_per_platform,
            original_share=req.original_share,
        )
        plan["platforms"] = [
            {
                "id": platform_id,
                "label": allowed[platform_id]["label"],
                "adapter_ready": allowed[platform_id]["adapter_ready"],
                "connectable": allowed[platform_id]["connectable"],
                "status": allowed[platform_id]["status"],
                "planned_outputs": plan["site_targets"][platform_id],
            }
            for platform_id in req.platform_ids
        ]
        return plan
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


APPROVAL_PENDING_JOB_STAGE = "production_approval_pending"
QUEUED_FOR_RENDER_STATUS = "queued_for_render"


def reconcile_batch_execution_status(stored_status, job_stages=None):
    """Report the live approval state instead of a stale stored batch status.

    ``shorts_production_batches.status`` is written once when the batch is
    created, while editor jobs sit in ``production_approval_pending`` until a
    separate production-start decision. Replaying that batch with the same
    idempotency key must not report the stored value when the jobs say
    otherwise. When the live stages cannot be read, the stored status stands.
    """
    stages = [str(stage) for stage in (job_stages or []) if stage]
    requiring_approval = sum(1 for stage in stages if stage == APPROVAL_PENDING_JOB_STAGE)
    if requiring_approval:
        return APPROVAL_PENDING_JOB_STAGE, requiring_approval
    if stored_status == APPROVAL_PENDING_JOB_STAGE:
        # Nothing is waiting for approval any more; a stale approval-pending
        # batch must not keep reading as approval-pending.
        if QUEUED_FOR_RENDER_STATUS in stages:
            return QUEUED_FOR_RENDER_STATUS, 0
        if stages:
            return stored_status, 0
    return stored_status or QUEUED_FOR_RENDER_STATUS, 0


@app.post("/api/hosted/workspaces/{workspace_id}/production-batches")
def hosted_create_production_batch(
    workspace_id: str, req: HostedProductionBatchReq, request: Request
):
    """Atomically enqueue a validated hybrid batch; rendering and publishing remain separate."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user = request.state.hosted_user
    try:
        role = _require_workspace_member(client, workspace_id, user["user_id"])
        if role not in {"owner", "admin", "editor"}:
            raise HTTPException(status_code=403, detail="Workspace editor permission required")
        if len(set(req.platform_ids)) != len(req.platform_ids):
            raise HTTPException(status_code=422, detail="platform_ids must be unique")
        if len(req.platform_ids) < 2:
            raise HTTPException(status_code=422, detail="At least two ready platforms are required for hybrid adaptation")
        catalog = {item["id"]: item for item in get_social_platform_catalog()}
        unknown = sorted(set(req.platform_ids) - set(catalog))
        if unknown:
            raise HTTPException(status_code=422, detail="Unsupported platform id: " + ", ".join(unknown))
        unready = sorted(pid for pid in req.platform_ids if not catalog[pid]["adapter_ready"])
        if unready:
            raise HTTPException(status_code=422, detail="Platform adapters are not ready: " + ", ".join(unready))

        from production_plan import build_daily_production_plan
        plan = build_daily_production_plan(
            req.platform_ids,
            total_target=req.total_target,
            minimum_per_site=req.minimum_per_platform,
            original_share=req.original_share,
        )
        if len(req.jobs) != plan["original_content_count"]:
            raise HTTPException(status_code=422, detail="Batch must contain one master job per planned original item")

        channels = client.select("shorts_channels", {
            "select": "channel_id,platform,is_active",
            "workspace_id": f"eq.{workspace_id}",
            "is_active": "eq.true",
        }) or []
        active_channels = {
            str(item["channel_id"]): item
            for item in channels if item.get("channel_id") and item.get("platform")
        }
        channels_by_platform = {}
        for channel_item in active_channels.values():
            channels_by_platform.setdefault(channel_item["platform"], []).append(channel_item)
        actual_site_targets = {pid: 0 for pid in req.platform_ids}
        seen_topics = set()
        rpc_jobs = []
        variant_count = 0
        for item in req.jobs:
            topic = " ".join(item.topic.split())
            normalized_topic = " ".join(topic.casefold().split())
            if not topic or normalized_topic in seen_topics:
                raise HTTPException(status_code=422, detail="Batch topics must be non-empty and unique")
            seen_topics.add(normalized_topic)
            selected = item.platform_ids
            if len(set(selected)) != len(selected):
                raise HTTPException(status_code=422, detail="A job cannot target a platform more than once")
            if not set(selected).issubset(set(req.platform_ids)):
                raise HTTPException(status_code=422, detail="Job targets must be included in the batch platform selection")
            channel_id = str(item.channel_id)
            channel = active_channels.get(channel_id)
            if not channel:
                raise HTTPException(status_code=422, detail="Every job must use an active channel in this workspace")
            for target_platform in selected:
                if target_platform != channel["platform"] and len(channels_by_platform.get(target_platform, [])) != 1:
                    raise HTTPException(
                        status_code=422,
                        detail=f"Exactly one active target channel is required for {target_platform}",
                    )
            locales = item.platform_locales or {}
            for platform_id, locale in locales.items():
                if platform_id not in selected:
                    raise HTTPException(status_code=422, detail="A locale must match a job target")
                if not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", locale or ""):
                    raise HTTPException(status_code=422, detail="Platform locale must use a BCP-47 language tag")
            for platform_id in selected:
                actual_site_targets[platform_id] += 1
            variant_count += len(selected)
            rpc_jobs.append({
                "channel_id": channel_id,
                "topic": topic,
                "title": item.title.strip(),
                "script": item.script.strip(),
                "platform_ids": selected,
                "platform_locales": locales,
            })

        if variant_count != plan["daily_target"]:
            raise HTTPException(status_code=422, detail="Platform-variant count must equal the daily production target")
        if actual_site_targets != plan["site_targets"]:
            raise HTTPException(status_code=422, detail="Platform allocations must exactly match the plan")
        if variant_count - len(rpc_jobs) != plan["adapted_variant_count"]:
            raise HTTPException(status_code=422, detail="Platform-specific adapted variant count does not match the plan")

        result = client.rpc("create_hosted_shorts_job_batch", {
            "p_workspace_id": workspace_id,
            "p_idempotency_key": req.idempotency_key,
            "p_plan": plan,
            "p_jobs": rpc_jobs,
        })
        if not isinstance(result, dict) or not result.get("batch_id"):
            if isinstance(result, dict) and result.get("error") == "idempotency_conflict":
                raise HTTPException(status_code=409, detail="Idempotency key was already used for a different batch")
            raise HTTPException(status_code=403, detail="Workspace production batch creation was denied")
        # Editor jobs wait for a separate production-start decision; report that
        # instead of claiming they are already queued for render.
        jobs_requiring_approval = int(result.get("jobs_requiring_approval") or 0)
        execution_status = (
            "production_approval_pending" if jobs_requiring_approval > 0
            else result.get("execution_status") or "queued_for_render"
        )
        return {
            "batch": result,
            "plan": plan,
            "execution_status": execution_status,
            "jobs_requiring_approval": jobs_requiring_approval,
            "publishing_status": "requires_human_approval",
        }
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/production-batches/auto")
def hosted_generate_production_batch(
    workspace_id: str, req: HostedProductionAutoBatchReq, request: Request
):
    """Generate original scripts locally from trend seeds and atomically enqueue platform variants."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user = request.state.hosted_user
    try:
        role = _require_workspace_member(client, workspace_id, user["user_id"])
        if role not in {"owner", "admin", "editor"}:
            raise HTTPException(status_code=403, detail="Workspace editor permission required")
        if len(set(req.platform_ids)) != len(req.platform_ids):
            raise HTTPException(status_code=422, detail="platform_ids must be unique")
        catalog = {item["id"]: item for item in get_social_platform_catalog()}
        unknown = sorted(set(req.platform_ids) - set(catalog))
        if unknown:
            raise HTTPException(status_code=422, detail="Unsupported platform id: " + ", ".join(unknown))
        unready = sorted(pid for pid in req.platform_ids if not catalog[pid]["adapter_ready"])
        if unready:
            raise HTTPException(status_code=422, detail="Platform adapters are not ready: " + ", ".join(unready))

        existing = client.select("shorts_production_batches", {
            "select": "batch_id,job_ids,job_count,variant_count,status,plan",
            "workspace_id": f"eq.{workspace_id}",
            "created_by": f"eq.{user['user_id']}",
            "idempotency_key": f"eq.{req.idempotency_key}",
            "limit": "1",
        }) or []
        if existing:
            saved = existing[0]
            stored_status = saved.get("status") or QUEUED_FOR_RENDER_STATUS
            job_ids = [str(job_id) for job_id in (saved.get("job_ids") or []) if job_id]
            job_stages = None
            if job_ids:
                job_rows = client.select("shorts_jobs", {
                    "select": "job_id,stage",
                    "workspace_id": f"eq.{workspace_id}",
                    "job_id": "in.(" + ",".join(job_ids) + ")",
                }) or []
                job_stages = [row.get("stage") for row in job_rows]
            execution_status, jobs_requiring_approval = reconcile_batch_execution_status(
                stored_status, job_stages
            )
            return {
                "batch": {
                    "batch_id": saved["batch_id"],
                    "job_ids": saved.get("job_ids") or [],
                    "job_count": saved.get("job_count") or 0,
                    "variant_count": saved.get("variant_count") or 0,
                    "status": execution_status,
                    "stored_status": stored_status,
                    "idempotent_replay": True,
                },
                "plan": saved.get("plan") or {},
                "execution_status": execution_status,
                "jobs_requiring_approval": jobs_requiring_approval,
                "publishing_status": "requires_human_approval",
                "generation": {"provider": "existing_batch", "reused": True},
            }

        from production_plan import allocate_platform_targets, build_daily_production_plan
        plan = build_daily_production_plan(
            req.platform_ids,
            total_target=req.total_target,
            minimum_per_site=req.minimum_per_platform,
            original_share=req.original_share,
        )
        if plan["original_content_count"] > 100:
            raise HTTPException(status_code=422, detail="This batch size exceeds the current 100-master-job transaction limit")

        channels = client.select("shorts_channels", {
            "select": "channel_id,platform,is_active,created_at",
            "workspace_id": f"eq.{workspace_id}",
            "is_active": "eq.true",
            "order": "created_at.asc",
        }) or []
        channels_by_platform = {}
        active_channels = []
        for channel in channels:
            if channel.get("channel_id") and channel.get("platform"):
                active_channels.append(channel)
                channels_by_platform.setdefault(channel["platform"], []).append(channel)
        if req.source_channel_id:
            source_channel = next(
                (item for item in active_channels if str(item["channel_id"]) == str(req.source_channel_id)),
                None,
            )
        else:
            preferred = [
                item for platform_id in ("youtube", "tiktok")
                for item in channels_by_platform.get(platform_id, [])
            ]
            source_channel = preferred[0] if preferred else (active_channels[0] if active_channels else None)
        if not source_channel:
            raise HTTPException(status_code=422, detail="An active source channel is required to generate this batch")
        for platform_id in req.platform_ids:
            if platform_id != source_channel["platform"] and len(channels_by_platform.get(platform_id, [])) != 1:
                raise HTTPException(
                    status_code=422,
                    detail=f"Exactly one active target channel is required for {platform_id}",
                )

        from hosted_trend_store import read_shared_trends
        trend_data = read_shared_trends(client, limit=60)
        trend_seeds = trend_data.get("items") or []
        generation_source = "public_trend_signals"
        if not trend_seeds:
            saved_topics = client.select("shorts_topic_queue", {
                "select": "topic,region,source_name",
                "workspace_id": f"eq.{workspace_id}",
                "order": "created_at.desc",
                "limit": "100",
            }) or []
            if saved_topics:
                trend_seeds = saved_topics
                generation_source = "saved_topic_queue"
            else:
                trend_seeds = [
                    {"topic": "생성형 AI와 일상 업무 생산성", "region": "KR", "ai_reason": "evergreen seed"},
                    {"topic": "디지털 보안과 개인정보 보호 습관", "region": "Global", "ai_reason": "evergreen seed"},
                    {"topic": "온라인 쇼핑에서 합리적으로 비교하는 방법", "region": "Global", "ai_reason": "evergreen seed"},
                    {"topic": "원격 협업과 새로운 업무 방식", "region": "Global", "ai_reason": "evergreen seed"},
                    {"topic": "학습 습관과 기억을 돕는 기술", "region": "Global", "ai_reason": "evergreen seed"},
                    {"topic": "기후와 에너지 전환을 이해하는 기초", "region": "Global", "ai_reason": "evergreen seed"},
                    {"topic": "디지털 창작 도구의 새로운 활용", "region": "Global", "ai_reason": "evergreen seed"},
                    {"topic": "개인 재무를 관리하는 기본 원칙", "region": "Global", "ai_reason": "evergreen seed"},
                    {"topic": "여행 계획을 더 효율적으로 세우는 법", "region": "Global", "ai_reason": "evergreen seed"},
                    {"topic": "일상 속 과학 원리를 쉽게 이해하기", "region": "Global", "ai_reason": "evergreen seed"},
                ]
                generation_source = "curated_evergreen_fallback"

        recent_jobs = client.select("shorts_jobs", {
            "select": "topic,script",
            "workspace_id": f"eq.{workspace_id}",
            "order": "created_at.desc",
            "limit": "200",
        }) or []
        exclude_topics = [str(item.get("topic") or "") for item in recent_jobs if item.get("topic")]
        exclude_scripts = [str(item.get("script") or "") for item in recent_jobs if item.get("script")]

        from local_ollama import generate_short_content_batch
        generated = generate_short_content_batch(
            trend_seeds=trend_seeds,
            exclude_topics=exclude_topics,
            exclude_scripts=exclude_scripts,
            count=plan["original_content_count"],
            language=req.source_locale,
        )
        allocations = allocate_platform_targets(
            plan["site_targets"], plan["original_content_count"]
        )
        batch_req = HostedProductionBatchReq(
            idempotency_key=req.idempotency_key,
            platform_ids=req.platform_ids,
            total_target=req.total_target,
            minimum_per_platform=req.minimum_per_platform,
            original_share=req.original_share,
            jobs=[
                HostedProductionBatchJobReq(
                    channel_id=source_channel["channel_id"],
                    topic=item["topic"],
                    title=item["title"],
                    script=item["script"],
                    platform_ids=allocations[index],
                )
                for index, item in enumerate(generated)
            ],
        )
        result = hosted_create_production_batch(workspace_id, batch_req, request)
        result["generation"] = {
            "provider": "local_ollama",
            "source": generation_source,
            "language": req.source_locale,
            "master_items": len(generated),
        }
        return result
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail="Local Ollama generation is unavailable or the generated batch failed quality validation",
        ) from exc
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/social/platforms")
def hosted_social_platforms(workspace_id: str, request: Request):
    """Return the provider catalogue and per-workspace connection counts."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        memberships = client.select("workspace_members", {
            "select": "role",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user_id}",
            "limit": "1",
        }) or []
        if not memberships:
            raise HTTPException(status_code=404, detail="Workspace not found")
        connections = client.select("youtube_connections", {
            "select": "provider,status,scopes",
            "workspace_id": f"eq.{workspace_id}",
        }) or []
        counts = {}
        manual_counts = {}
        for connection in connections:
            if not isinstance(connection, dict):
                continue
            if is_manual_registration_scopes(connection.get("scopes")):
                decoded = decode_manual_connection(connection)
                if decoded:
                    manual_counts[decoded["platform"]] = manual_counts.get(decoded["platform"], 0) + 1
                continue
            if connection.get("status") == "connected":
                provider = connection.get("provider")
                counts[provider] = counts.get(provider, 0) + 1
        items = get_social_platform_catalog()
        for item in items:
            item["connected_account_count"] = counts.get(item["id"], 0)
            item["manual_registration_supported"] = item["id"] in MANUAL_PLATFORM_IDS
            item["manual_account_count"] = manual_counts.get(item["id"], 0)
        manual_platforms = []
        for definition in get_manual_channel_catalog():
            entry = dict(definition)
            entry["registered_count"] = manual_counts.get(definition["id"], 0)
            entry["connected_account_count"] = counts.get(definition["id"], 0)
            entry["registration_supported"] = True
            manual_platforms.append(entry)
        return {"items": items, "manual_platforms": manual_platforms}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/social/connections")
def hosted_social_connections(workspace_id: str, request: Request):
    """List all provider connections in the active workspace, not just YouTube."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        memberships = client.select("workspace_members", {
            "select": "role",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user_id}",
            "limit": "1",
        }) or []
        if not memberships:
            raise HTTPException(status_code=404, detail="Workspace not found")
        rows = client.select("youtube_connections", {
            "select": "connection_id,provider,provider_account_id,display_name,status,scopes,created_at,updated_at,disconnected_at",
            "workspace_id": f"eq.{workspace_id}",
            "order": "created_at.desc",
        }) or []
        items = []
        manual_count = 0
        for row in rows:
            if not isinstance(row, dict):
                continue
            decoded = decode_manual_connection(row)
            if decoded:
                manual_count += 1
                items.append(decoded)
            else:
                oauth_item = dict(row)
                oauth_item["connection_mode"] = "oauth"
                oauth_item["manual_registered"] = False
                items.append(oauth_item)
        return {"items": items, "manual_count": manual_count}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/social/manual-channels")
def hosted_manual_social_channels(workspace_id: str, request: Request):
    """List manually registered SNS channels and blogs for workspace members."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        rows = _list_manual_channel_rows(client, workspace_id)
        items = [item for item in (decode_manual_connection(row) for row in rows) if item]
        return {"items": items, "count": len(items), "connection_mode": "manual"}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/social/manual-channels")
def hosted_manual_social_channel_create(workspace_id: str, req: ManualSocialChannelReq, request: Request):
    """Register a manual SNS channel/blog for a workspace owner or admin."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    normalized = _normalize_manual_channel_request(req)
    platform = normalized["platform"]
    handle = normalized["handle"]
    carrier_provider = MANUAL_CARRIER_PROVIDERS[platform]
    provider_account_id = _manual_provider_account_id(
        platform, handle, normalized["platform_slug"]
    )
    try:
        role = _require_workspace_member(client, workspace_id, user_id)
        if role not in {"owner", "admin"}:
            raise HTTPException(
                status_code=403,
                detail="워크스페이스 소유자 또는 관리자만 수동 채널을 등록할 수 있습니다.",
            )
        existing = client.select("youtube_connections", {
            "select": "connection_id,scopes",
            "workspace_id": f"eq.{workspace_id}",
            "provider": f"eq.{carrier_provider}",
            "provider_account_id": f"eq.{provider_account_id}",
            "limit": "1",
        }) or []
        if existing:
            raise HTTPException(
                status_code=409,
                detail="이미 같은 플랫폼에 동일한 핸들/ID가 등록되어 있습니다.",
            )
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        inserted = client.insert("youtube_connections", {
            "workspace_id": workspace_id,
            "provider": carrier_provider,
            "provider_account_id": provider_account_id,
            "display_name": normalized["display_name"],
            "scopes": _manual_channel_scopes(
                platform,
                handle,
                normalized["profile_url"],
                normalized["publish_mode"],
                normalized["platform_label"],
                normalized["platform_slug"],
            ),
            "connected_by": user_id,
        }) or []
        if not inserted or not isinstance(inserted[0], dict) or not inserted[0].get("connection_id"):
            raise HTTPException(status_code=502, detail="수동 채널 등록 결과를 확인할 수 없습니다.")
        connection_id = str(inserted[0]["connection_id"])
        try:
            updated = client.update(
                "youtube_connections",
                {"workspace_id": f"eq.{workspace_id}", "connection_id": f"eq.{connection_id}"},
                # Manual registrations are stored as disconnected carrier rows so
                # OAuth workers, analytics refresh and grant revocation never treat
                # them as an active provider grant.
                {"status": "disconnected", "disconnected_at": now, "updated_at": now},
            ) or []
        except SupabaseRestError:
            try:
                client.delete(
                    "youtube_connections",
                    {"workspace_id": f"eq.{workspace_id}", "connection_id": f"eq.{connection_id}"},
                )
            except SupabaseRestError:
                logger.warning("Manual channel rollback failed workspace=%s", workspace_id)
            raise
        if not updated:
            try:
                client.delete(
                    "youtube_connections",
                    {"workspace_id": f"eq.{workspace_id}", "connection_id": f"eq.{connection_id}"},
                )
            except SupabaseRestError:
                pass
            raise HTTPException(status_code=502, detail="수동 채널 등록 상태를 확정하지 못했습니다.")
        row = {**inserted[0], **updated[0]} if isinstance(updated[0], dict) else inserted[0]
        item = decode_manual_connection(row) or decode_manual_connection(inserted[0])
        if not item:
            raise HTTPException(status_code=502, detail="수동 채널 등록 결과를 해석할 수 없습니다.")
        return {"item": item, "storage": "hosted", "connection_mode": "manual"}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.provider_code == "23505":
            raise HTTPException(status_code=409, detail="이미 같은 플랫폼에 동일한 핸들/ID가 등록되어 있습니다.") from exc
        if exc.provider_code == "23514":
            raise HTTPException(status_code=422, detail="수동 채널 등록 값이 현재 계정 저장소 스키마 제약과 호환되지 않습니다.") from exc
        if exc.status_code == 404:
            raise HTTPException(status_code=503, detail="계정 연결 저장소를 사용할 수 없어 수동 등록을 저장하지 못했습니다.") from exc
        _hosted_rest_error(exc)


@app.patch("/api/hosted/workspaces/{workspace_id}/social/manual-channels/{channel_id}")
def hosted_manual_social_channel_update(
    workspace_id: str, channel_id: UUID, req: ManualSocialChannelReq, request: Request
):
    """Edit one manually registered channel/blog in place without touching OAuth rows."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    normalized = _normalize_manual_channel_request(req)
    platform = normalized["platform"]
    handle = normalized["handle"]
    carrier_provider = MANUAL_CARRIER_PROVIDERS[platform]
    provider_account_id = _manual_provider_account_id(
        platform, handle, normalized["platform_slug"]
    )
    try:
        role = _require_workspace_member(client, workspace_id, user_id)
        if role not in {"owner", "admin"}:
            raise HTTPException(
                status_code=403,
                detail="워크스페이스 소유자 또는 관리자만 수동 채널을 수정할 수 있습니다.",
            )
        rows = client.select("youtube_connections", {
            "select": "connection_id,provider,provider_account_id,display_name,scopes,status,disconnected_at,created_at,updated_at",
            "workspace_id": f"eq.{workspace_id}",
            "connection_id": f"eq.{channel_id}",
            "limit": "1",
        }) or []
        if not rows or not isinstance(rows[0], dict) or not is_manual_registration_scopes(rows[0].get("scopes")):
            raise HTTPException(status_code=404, detail="수동 등록 채널을 찾을 수 없습니다.")
        existing_row = rows[0]
        if (
            existing_row.get("provider") != carrier_provider
            or existing_row.get("provider_account_id") != provider_account_id
        ):
            duplicates = client.select("youtube_connections", {
                "select": "connection_id",
                "workspace_id": f"eq.{workspace_id}",
                "provider": f"eq.{carrier_provider}",
                "provider_account_id": f"eq.{provider_account_id}",
                "limit": "1",
            }) or []
            if duplicates:
                raise HTTPException(
                    status_code=409,
                    detail="이미 같은 플랫폼에 동일한 핸들/ID가 등록되어 있습니다.",
                )
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        updated = client.update(
            "youtube_connections",
            {"workspace_id": f"eq.{workspace_id}", "connection_id": f"eq.{channel_id}"},
            {
                "provider": carrier_provider,
                "provider_account_id": provider_account_id,
                "display_name": normalized["display_name"],
                "scopes": _manual_channel_scopes(
                    platform,
                    handle,
                    normalized["profile_url"],
                    normalized["publish_mode"],
                    normalized["platform_label"],
                    normalized["platform_slug"],
                ),
                "status": "disconnected",
                "disconnected_at": existing_row.get("disconnected_at") or now,
                "updated_at": now,
            },
        ) or []
        if not updated or not isinstance(updated[0], dict):
            raise HTTPException(status_code=502, detail="수동 채널 수정 결과를 확인할 수 없습니다.")
        row = {**existing_row, **updated[0]}
        item = decode_manual_connection(row)
        if not item:
            raise HTTPException(status_code=502, detail="수동 채널 수정 결과를 해석할 수 없습니다.")
        return {"item": item, "storage": "hosted", "connection_mode": "manual", "updated": True}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.provider_code == "23505":
            raise HTTPException(status_code=409, detail="이미 같은 플랫폼에 동일한 핸들/ID가 등록되어 있습니다.") from exc
        if exc.provider_code == "23514":
            raise HTTPException(status_code=422, detail="수동 채널 수정 값이 현재 계정 저장소 스키마 제약과 호환되지 않습니다.") from exc
        if exc.status_code == 404:
            raise HTTPException(status_code=503, detail="계정 연결 저장소를 사용할 수 없어 수동 채널을 수정하지 못했습니다.") from exc
        _hosted_rest_error(exc)


@app.delete("/api/hosted/workspaces/{workspace_id}/social/manual-channels/{channel_id}")
def hosted_manual_social_channel_delete(workspace_id: str, channel_id: UUID, request: Request):
    """Delete one manually registered channel/blog without touching OAuth connections."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        role = _require_workspace_member(client, workspace_id, user_id)
        if role not in {"owner", "admin"}:
            raise HTTPException(
                status_code=403,
                detail="워크스페이스 소유자 또는 관리자만 수동 채널을 삭제할 수 있습니다.",
            )
        rows = client.select("youtube_connections", {
            "select": "connection_id,provider,provider_account_id,display_name,scopes,status,created_at,updated_at",
            "workspace_id": f"eq.{workspace_id}",
            "connection_id": f"eq.{channel_id}",
            "limit": "1",
        }) or []
        if not rows or not isinstance(rows[0], dict) or not is_manual_registration_scopes(rows[0].get("scopes")):
            raise HTTPException(status_code=404, detail="수동 등록 채널을 찾을 수 없습니다.")
        client.delete(
            "youtube_connections",
            {"workspace_id": f"eq.{workspace_id}", "connection_id": f"eq.{channel_id}"},
        )
        return {
            "deleted": True,
            "channel_id": str(channel_id),
            "connection_id": str(channel_id),
            "connection_mode": "manual",
        }
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=503, detail="계정 연결 저장소를 사용할 수 없어 수동 채널을 삭제하지 못했습니다.") from exc
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/youtube/connections")
def hosted_youtube_connections(workspace_id: str, request: Request):
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        rows = client.select("youtube_connections", {
            "select": "connection_id,provider,provider_account_id,display_name,status,scopes,created_at,updated_at,disconnected_at",
            "workspace_id": f"eq.{workspace_id}",
            "order": "created_at.desc",
        }) or []
        items = []
        for row in rows:
            if not isinstance(row, dict) or is_manual_registration_scopes(row.get("scopes")):
                continue
            item = dict(row)
            item["connection_mode"] = "oauth"
            items.append(item)
        return {"items": items}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/youtube/connect")
def hosted_youtube_connect(workspace_id: str, request: Request):
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user = request.state.hosted_user
    try:
        memberships = client.select("workspace_members", {
            "select": "role",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user['user_id']}",
        }) or []
        if not any(item.get("role") in {"owner", "admin"} for item in memberships):
            raise HTTPException(status_code=403, detail="Workspace owner or admin permission required")
        config = GoogleOAuthConfig.from_env()
        state, state_hash = create_oauth_state()
        verifier, challenge = create_pkce_pair()
        return_uri = f"{config.app_url}/signup"
        expires_at = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
        admin = SupabaseAdminRestClient()
        admin.store_oauth_state(
            state_hash, user["user_id"], workspace_id, config.redirect_uri,
            return_uri, verifier, expires_at,
        )
        return {"authorization_url": config.authorization_url(state, challenge)}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except GoogleOAuthError as exc:
        raise HTTPException(status_code=503, detail=_OAUTH_SETUP_REQUIRED_MESSAGE) from exc
    except SupabaseAdminError as exc:
        raise HTTPException(status_code=503, detail=_OAUTH_CONNECT_STORAGE_MESSAGE) from exc


@app.post("/api/hosted/workspaces/{workspace_id}/tiktok/connect")
def hosted_tiktok_connect(workspace_id: str, request: Request):
    """Start a server-side TikTok Login Kit flow for an owner/admin."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user = request.state.hosted_user
    try:
        memberships = client.select("workspace_members", {
            "select": "role",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user['user_id']}",
            "limit": "1",
        }) or []
        if not any(item.get("role") in {"owner", "admin"} for item in memberships):
            raise HTTPException(status_code=403, detail="Workspace owner or admin permission required")
        config = TikTokOAuthConfig.from_env()
        state, state_hash = create_oauth_state()
        verifier, _challenge = create_pkce_pair()
        return_uri = f"{config.app_url}/signup"
        expires_at = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
        SupabaseAdminRestClient().store_oauth_state(
            state_hash, user["user_id"], workspace_id, config.redirect_uri,
            return_uri, verifier, expires_at, provider="tiktok",
        )
        return {"authorization_url": config.authorization_url(state)}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except TikTokOAuthError as exc:
        raise HTTPException(status_code=503, detail=_OAUTH_SETUP_REQUIRED_MESSAGE) from exc
    except SupabaseAdminError as exc:
        raise HTTPException(status_code=503, detail=_OAUTH_CONNECT_STORAGE_MESSAGE) from exc


@app.get("/api/hosted/tiktok/callback")
def hosted_tiktok_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    error_description: str | None = None,
):
    if not state:
        raise HTTPException(status_code=400, detail="OAuth state is required")
    state_hash = hashlib.sha256(state.encode("utf-8")).hexdigest()
    try:
        admin = SupabaseAdminRestClient()
        state_data = admin.consume_oauth_state(state_hash)
        if not state_data or state_data.get("provider") != "tiktok":
            raise HTTPException(status_code=400, detail="TikTok OAuth state is invalid, expired, or already consumed")
        config = TikTokOAuthConfig.from_env()
        expected_return_uri = f"{config.app_url}/signup"
        if state_data.get("redirect_uri") != config.redirect_uri or state_data.get("return_uri") != expected_return_uri:
            raise HTTPException(status_code=400, detail="TikTok OAuth redirect configuration mismatch")
        if error:
            logger.info("TikTok OAuth was not completed (%s)", str(error)[:64])
            return RedirectResponse(f"{expected_return_uri}?tiktok=denied", status_code=303)
        if not code:
            raise HTTPException(status_code=400, detail="TikTok authorization code is missing")

        memberships = admin.list_account_user_memberships(state_data["user_id"])
        if not any(
            row.get("workspace_id") == state_data["workspace_id"]
            and row.get("role") in {"owner", "admin"}
            for row in memberships
        ):
            raise HTTPException(status_code=403, detail="Workspace owner or admin permission is no longer available")

        token_data = config.exchange_code(code)
        account = config.fetch_account(token_data["access_token"])
        if account["account_id"] != token_data.get("open_id"):
            raise TikTokOAuthError("TikTok account identity did not match the token subject")
        refresh_token = token_data.get("refresh_token")
        if not refresh_token:
            raise TikTokOAuthError("TikTok did not return a refresh token")
        encrypted = encrypt_refresh_token(refresh_token, provider="tiktok")
        scopes = [scope.strip() for scope in (token_data.get("scope") or "").split(",") if scope.strip()]
        refresh_expires_in = max(60, int(token_data.get("refresh_expires_in") or 15552000))
        token_expires_at = (
            datetime.now(timezone.utc) + timedelta(seconds=refresh_expires_in)
        ).isoformat()

        memberships = admin.list_account_user_memberships(state_data["user_id"])
        if not any(
            row.get("workspace_id") == state_data["workspace_id"]
            and row.get("role") in {"owner", "admin"}
            for row in memberships
        ):
            raise HTTPException(status_code=403, detail="Workspace owner or admin permission is no longer available")

        connections = admin.upsert_connection({
            "workspace_id": state_data["workspace_id"],
            "provider": "tiktok",
            "provider_account_id": account["account_id"],
            "display_name": account.get("display_name") or "TikTok account",
            "status": "connected",
            "scopes": scopes,
            "connected_by": state_data["user_id"],
            "disconnected_at": None,
        })
        if not connections:
            raise SupabaseAdminError("TikTok connection metadata could not be saved")
        connection_id = connections[0]["connection_id"]
        try:
            admin.upsert_credential(
                connection_id, state_data["workspace_id"], encrypted["ciphertext_hex"],
                encrypted["key_version"], scopes, token_expires_at, provider="tiktok",
            )
            admin.upsert_channel({
                "workspace_id": state_data["workspace_id"],
                "connection_id": connection_id,
                "platform": "tiktok",
                "provider_channel_id": account["account_id"],
                "display_name": account.get("display_name") or "TikTok account",
                "created_by": state_data["user_id"],
            })
        except SupabaseAdminError:
            admin.update_connection(connection_id, state_data["workspace_id"], {
                "status": "reauth_required",
                "updated_at": datetime.now(timezone.utc).isoformat(),
            })
            raise
        return RedirectResponse(f"{expected_return_uri}?tiktok=connected", status_code=303)
    except HTTPException:
        raise
    except (TikTokOAuthError, SupabaseAdminError, TokenVaultError, ValueError) as exc:
        logger.warning("TikTok OAuth callback failed (%s)", type(exc).__name__)
        try:
            config = TikTokOAuthConfig.from_env()
            return RedirectResponse(f"{config.app_url}/signup?tiktok=error", status_code=303)
        except TikTokOAuthError:
            raise HTTPException(status_code=503, detail="TikTok OAuth is not configured") from exc


@app.post("/api/hosted/workspaces/{workspace_id}/tiktok/{connection_id}/disconnect")
def hosted_tiktok_disconnect(workspace_id: str, connection_id: UUID, request: Request):
    """Revoke a TikTok grant safely, preserving rotated refresh tokens for retries."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user = request.state.hosted_user
    try:
        memberships = client.select("workspace_members", {
            "select": "role",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user['user_id']}",
            "limit": "1",
        }) or []
        if not any(item.get("role") in {"owner", "admin"} for item in memberships):
            raise HTTPException(status_code=403, detail="Workspace owner or admin permission required")
        connections = client.select("youtube_connections", {
            "select": "connection_id,status,provider,provider_account_id",
            "workspace_id": f"eq.{workspace_id}",
            "connection_id": f"eq.{connection_id}",
            "provider": "eq.tiktok",
        }) or []
        if not connections:
            raise HTTPException(status_code=404, detail="TikTok connection not found")
        admin = SupabaseAdminRestClient()
        connection_key = str(connection_id)
        credential = admin.get_credential(connection_key)
        revocation_state = admin.get_youtube_disconnect_state(connection_key)
        if credential:
            shared_grant = admin.has_other_active_connections(
                connections[0]["provider_account_id"], connection_key, provider="tiktok"
            )
            if shared_grant:
                saved = admin.set_youtube_disconnect_state(connection_key, "preserved")
                if saved != "preserved":
                    raise SupabaseAdminError("Shared TikTok grant preservation state was not persisted")
            elif revocation_state not in {"revoked", "preserved", "not_required"}:
                started = admin.set_youtube_disconnect_state(connection_key, "revocation_started")
                if started != "revocation_started":
                    raise SupabaseAdminError("TikTok token revocation intent was not durably recorded")
                refresh_token = decrypt_refresh_token(
                    credential["encrypted_refresh_token_hex"],
                    credential["encryption_key_version"],
                    provider=credential.get("encryption_provider") or "youtube",
                )
                config = TikTokOAuthConfig.from_env()
                token_data = config.refresh_access_token(refresh_token)
                rotated_refresh = token_data.get("refresh_token") or refresh_token
                encrypted = encrypt_refresh_token(rotated_refresh, provider="tiktok")
                refresh_expires_in = max(60, int(token_data.get("refresh_expires_in") or 15552000))
                admin.upsert_credential(
                    connection_key, workspace_id, encrypted["ciphertext_hex"],
                    encrypted["key_version"], token_data.get("scope", "").split(","),
                    (datetime.now(timezone.utc) + timedelta(seconds=refresh_expires_in)).isoformat(),
                    provider="tiktok",
                )
                config.revoke_access_token(token_data["access_token"])
                completed = admin.set_youtube_disconnect_state(connection_key, "revoked")
                if completed != "revoked":
                    raise SupabaseAdminError("TikTok token revocation result was not durably recorded")
        elif revocation_state == "revocation_started":
            raise SupabaseAdminError("TikTok token revocation outcome is uncertain; credential retained for safe retry")
        elif revocation_state is None:
            saved = admin.set_youtube_disconnect_state(connection_key, "not_required")
            if saved != "not_required":
                raise SupabaseAdminError("No-token disconnect state was not durably recorded")
        updated = admin.update_connection(connection_key, workspace_id, {
            "status": "disconnected",
            "disconnected_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        if not updated:
            raise SupabaseAdminError("TikTok connection could not be updated")
        admin.update_channels(workspace_id, connection_key, {
            "is_active": False,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        admin.delete_credential(connection_key)
        return {"status": "disconnected", "connection_id": connection_key}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except (TikTokOAuthError, SupabaseAdminError, TokenVaultError) as exc:
        raise HTTPException(status_code=502, detail="TikTok disconnection could not be completed safely") from exc


@app.get("/api/hosted/youtube/callback")
def hosted_youtube_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    # Correlate OAuth failures without logging authorization codes, state,
    # PKCE verifiers, provider identities, or access/refresh tokens.
    request_id = request.headers.get("x-request-id", "") or request.headers.get("cf-ray", "")
    if not re.fullmatch(r"[A-Za-z0-9:._-]{1,128}", request_id):
        request_id = "unavailable"
    stage = "validate_callback"
    if not state:
        logger.warning("YouTube OAuth callback stopped stage=%s status=400 request_id=%s", stage, request_id)
        raise HTTPException(status_code=400, detail="OAuth state is required")
    state_hash = hashlib.sha256(state.encode("utf-8")).hexdigest()
    try:
        stage = "consume_state"
        admin = SupabaseAdminRestClient()
        state_data = admin.consume_oauth_state(state_hash)
        if not state_data or state_data.get("provider") != "youtube":
            raise HTTPException(status_code=400, detail="YouTube OAuth state is invalid, expired, or already consumed")
        stage = "validate_oauth_configuration"
        config = GoogleOAuthConfig.from_env()
        expected_return_uri = f"{config.app_url}/signup"
        if state_data.get("redirect_uri") != config.redirect_uri or state_data.get("return_uri") != expected_return_uri:
            raise HTTPException(status_code=400, detail="OAuth redirect configuration mismatch")
        if error:
            logger.info("YouTube OAuth callback ended stage=provider_denied request_id=%s", request_id)
            return RedirectResponse(f"{expected_return_uri}?youtube=denied", status_code=303)
        if not code:
            raise HTTPException(status_code=400, detail="OAuth authorization code is missing")

        stage = "verify_membership_before_exchange"
        # OAuth may take several minutes. Re-check the initiating user's current
        # workspace role after the public callback returns; a previously valid
        # one-time state must not preserve admin rights after membership removal
        # or role downgrade.
        memberships = admin.list_account_user_memberships(state_data["user_id"])
        if not any(
            row.get("workspace_id") == state_data["workspace_id"]
            and row.get("role") in {"owner", "admin"}
            for row in memberships
        ):
            raise HTTPException(status_code=403, detail="Workspace owner or admin permission is no longer available")

        stage = "exchange_google_code"
        token_data = config.exchange_code(code, state_data["code_verifier"])
        refresh_token = token_data.get("refresh_token")
        if not refresh_token:
            logger.warning("YouTube OAuth callback stopped stage=refresh_token_missing request_id=%s", request_id)
            return RedirectResponse(f"{expected_return_uri}?youtube=reauth_required", status_code=303)
        stage = "verify_google_account"
        account = config.fetch_account(token_data["access_token"])
        stage = "fetch_youtube_channels"
        channels = config.fetch_channels(token_data["access_token"])
        stage = "encrypt_refresh_token"
        encrypted = encrypt_refresh_token(refresh_token)
        scopes = (token_data.get("scope") or "").split()
        expires_in = max(60, int(token_data.get("expires_in") or 3600))
        token_expires_at = (datetime.now(timezone.utc) + timedelta(seconds=expires_in)).isoformat()
        # Re-check immediately before privileged persistence as the Google round
        # trip may have outlived the initiator's workspace-admin membership.
        stage = "verify_membership_before_persist"
        memberships = admin.list_account_user_memberships(state_data["user_id"])
        if not any(
            row.get("workspace_id") == state_data["workspace_id"]
            and row.get("role") in {"owner", "admin"}
            for row in memberships
        ):
            raise HTTPException(status_code=403, detail="Workspace owner or admin permission is no longer available")

        stage = "persist_connection"
        connections = admin.upsert_connection({
            "workspace_id": state_data["workspace_id"],
            "provider": "youtube",
            "provider_account_id": account["account_id"],
            "display_name": account.get("email") or account.get("name") or "Google account",
            "status": "connected",
            "scopes": scopes,
            "connected_by": state_data["user_id"],
            "disconnected_at": None,
        })
        if not connections:
            raise SupabaseAdminError("YouTube connection metadata could not be saved")
        connection_id = connections[0]["connection_id"]
        try:
            stage = "persist_refresh_credential"
            admin.upsert_credential(
                connection_id, state_data["workspace_id"], encrypted["ciphertext_hex"],
                encrypted["key_version"], scopes, token_expires_at,
            )
            stage = "persist_youtube_channels"
            for channel in channels:
                admin.upsert_channel({
                    "workspace_id": state_data["workspace_id"],
                    "connection_id": connection_id,
                    "platform": "youtube",
                    "provider_channel_id": channel["channel_id"],
                    "display_name": channel["title"],
                    "created_by": state_data["user_id"],
                })
        except SupabaseAdminError:
            admin.update_connection(connection_id, state_data["workspace_id"], {
                "status": "reauth_required",
                "updated_at": datetime.now(timezone.utc).isoformat(),
            })
            raise
        logger.info(
            "YouTube OAuth callback completed stage=complete channel_count=%s request_id=%s",
            len(channels),
            request_id,
        )
        return RedirectResponse(f"{expected_return_uri}?youtube=connected", status_code=303)
    except HTTPException as exc:
        logger.warning(
            "YouTube OAuth callback stopped stage=%s status=%s request_id=%s",
            stage,
            exc.status_code,
            request_id,
        )
        raise
    except (GoogleOAuthError, SupabaseAdminError, TokenVaultError, ValueError) as exc:
        logger.warning(
            "YouTube OAuth callback failed stage=%s exception_type=%s request_id=%s",
            stage,
            type(exc).__name__,
            request_id,
        )
        try:
            config = GoogleOAuthConfig.from_env()
            return RedirectResponse(f"{config.app_url}/signup?youtube=error", status_code=303)
        except GoogleOAuthError:
            raise HTTPException(status_code=503, detail="YouTube OAuth is not configured") from exc


@app.post("/api/hosted/workspaces/{workspace_id}/youtube/{connection_id}/disconnect")
def hosted_youtube_disconnect(workspace_id: str, connection_id: UUID, request: Request):
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user = request.state.hosted_user
    try:
        memberships = client.select("workspace_members", {
            "select": "role",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user['user_id']}",
        }) or []
        if not any(item.get("role") in {"owner", "admin"} for item in memberships):
            raise HTTPException(status_code=403, detail="Workspace owner or admin permission required")
        connections = client.select("youtube_connections", {
            "select": "connection_id,status,provider_account_id",
            "workspace_id": f"eq.{workspace_id}",
            "connection_id": f"eq.{connection_id}",
        }) or []
        if not connections:
            raise HTTPException(status_code=404, detail="YouTube connection not found")
        admin = SupabaseAdminRestClient()
        connection_key = str(connection_id)
        credential = admin.get_credential(connection_key)
        revocation_state = admin.get_youtube_disconnect_state(connection_key)
        if credential:
            shared_grant = admin.has_other_active_connections(
                connections[0]["provider_account_id"], connection_key
            )
            target_state = "preserved" if shared_grant else revocation_state
            if shared_grant:
                saved = admin.set_youtube_disconnect_state(connection_key, "preserved")
                if saved != "preserved":
                    raise SupabaseAdminError("Shared Google grant preservation state was not persisted")
            elif target_state not in {"revoked", "preserved", "not_required"}:
                started = admin.set_youtube_disconnect_state(connection_key, "revocation_started")
                if started != "revocation_started":
                    raise SupabaseAdminError("Google token revocation intent was not durably recorded")
                refresh_token = decrypt_refresh_token(
                    credential["encrypted_refresh_token_hex"],
                    credential["encryption_key_version"],
                )
                GoogleOAuthConfig.from_env().revoke_refresh_token(refresh_token)
                completed = admin.set_youtube_disconnect_state(connection_key, "revoked")
                if completed != "revoked":
                    raise SupabaseAdminError("Google token revocation result was not durably recorded")
        elif revocation_state == "revocation_started":
            raise SupabaseAdminError("Google token revocation outcome is uncertain; credential retained for safe retry")
        elif revocation_state is None:
            saved = admin.set_youtube_disconnect_state(connection_key, "not_required")
            if saved != "not_required":
                raise SupabaseAdminError("No-token disconnect state was not durably recorded")
        updated = admin.update_connection(str(connection_id), workspace_id, {
            "status": "disconnected",
            "disconnected_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        if not updated:
            raise SupabaseAdminError("YouTube connection could not be updated")
        admin.update_channels(workspace_id, str(connection_id), {
            "is_active": False,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        admin.delete_credential(str(connection_id))
        return {"status": "disconnected", "connection_id": str(connection_id)}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except (GoogleOAuthError, SupabaseAdminError, TokenVaultError) as exc:
        raise HTTPException(status_code=502, detail="YouTube disconnection could not be completed safely") from exc


@app.get("/api/hosted/jobs/{job_id}/preview")
def hosted_job_preview(job_id: UUID, request: Request):
    client = _hosted_rest_client(request)
    try:
        rows = client.select("shorts_jobs", {
            "select": "job_id,workspace_id,output_storage_key",
            "job_id": f"eq.{job_id}",
            "limit": "1",
        }) or []
        if not rows or not rows[0].get("output_storage_key"):
            raise HTTPException(status_code=404, detail="Rendered preview is not available")
        _require_workspace_member(client, rows[0]["workspace_id"], request.state.hosted_user["user_id"])
        signed_url = SupabaseAdminRestClient().create_signed_url(rows[0]["output_storage_key"], 300)
        return {"signed_url": signed_url, "expires_in": 300}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except SupabaseAdminError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/hosted/jobs/{job_id}/platform-variants")
def hosted_job_platform_variants(job_id: UUID, request: Request):
    """Return tenant-authorized derivative metadata and short-lived private preview URLs."""
    client = _hosted_rest_client(request)
    try:
        jobs = client.select("shorts_jobs", {
            "select": "job_id,workspace_id",
            "job_id": f"eq.{job_id}",
            "limit": "1",
        }) or []
        if not jobs:
            raise HTTPException(status_code=404, detail="Job not found")
        workspace_id = jobs[0]["workspace_id"]
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        rows = client.select("shorts_job_platform_variants", {
            "select": "variant_id,platform_id,locale,status,metadata,failure_code,storage_key,created_at,updated_at",
            "workspace_id": f"eq.{workspace_id}",
            "job_id": f"eq.{job_id}",
            "order": "created_at.asc",
        }) or []
        admin = SupabaseAdminRestClient()
        items = []
        for row in rows:
            item = {
                "variant_id": row["variant_id"],
                "platform_id": row["platform_id"],
                "locale": row.get("locale"),
                "status": row["status"],
                "metadata": row.get("metadata") or {},
                "failure_code": row.get("failure_code"),
                "updated_at": row.get("updated_at"),
            }
            if row.get("status") == "review_pending" and row.get("storage_key"):
                item["signed_url"] = admin.create_signed_url(row["storage_key"], 300)
                item["expires_in"] = 300
            items.append(item)
        return {"items": items}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except SupabaseAdminError as exc:
        raise HTTPException(status_code=502, detail="Platform variant previews are temporarily unavailable") from exc



def _hosted_tiktok_inbox_variant_context(client, workspace_id, variant_id, user_id):
    memberships = client.select("workspace_members", {
        "select": "role",
        "workspace_id": f"eq.{workspace_id}",
        "user_id": f"eq.{user_id}",
        "limit": "1",
    }) or []
    if not any(item.get("role") in {"owner", "admin"} for item in memberships):
        raise HTTPException(status_code=403, detail="Workspace owner or admin permission required for TikTok transfer")

    variants = client.select("shorts_job_platform_variants", {
        "select": "variant_id,workspace_id,job_id,platform_id,target_channel_id,status,metadata,storage_key,locale",
        "workspace_id": f"eq.{workspace_id}",
        "variant_id": f"eq.{variant_id}",
        "limit": "1",
    }) or []
    if not variants:
        raise HTTPException(status_code=404, detail="TikTok platform variant not found")
    variant = variants[0]
    if variant.get("platform_id") != "tiktok" or variant.get("status") != "approved":
        raise HTTPException(status_code=409, detail="Only finally approved TikTok variants can be transferred")

    jobs = client.select("shorts_jobs", {
        "select": "job_id,approval_status",
        "workspace_id": f"eq.{workspace_id}",
        "job_id": f"eq.{variant['job_id']}",
        "limit": "1",
    }) or []
    if not jobs or jobs[0].get("approval_status") != "approved":
        raise HTTPException(status_code=409, detail="Parent content must have final human approval")

    channels = client.select("shorts_channels", {
        "select": "channel_id,connection_id",
        "workspace_id": f"eq.{workspace_id}",
        "channel_id": f"eq.{variant['target_channel_id']}",
        "limit": "1",
    }) or []
    if not channels or not channels[0].get("connection_id"):
        raise HTTPException(status_code=409, detail="TikTok destination account is unavailable")

    connections = client.select("youtube_connections", {
        "select": "connection_id,provider,display_name,status,scopes",
        "workspace_id": f"eq.{workspace_id}",
        "connection_id": f"eq.{channels[0]['connection_id']}",
        "provider": "eq.tiktok",
        "limit": "1",
    }) or []
    if not connections:
        raise HTTPException(status_code=409, detail="TikTok destination account is unavailable")
    connection = connections[0]
    scopes = connection.get("scopes") or []
    if connection.get("status") != "connected" or "video.upload" not in scopes:
        raise HTTPException(status_code=409, detail="TikTok video.upload authorization is required")
    return variant, connection


def _tiktok_verified_media_url_prefix():
    supabase_url = os.getenv("NEXUS_SUPABASE_URL", "").strip().rstrip("/")
    configured = os.getenv("NEXUS_TIKTOK_VERIFIED_MEDIA_URL_PREFIX", "").strip()
    expected = supabase_url + "/storage/v1/object/sign/nexus-shorts/"
    if not supabase_url.startswith("https://") or not configured or configured != expected:
        raise HTTPException(
            status_code=503,
            detail="TikTok verified private-media URL prefix is not configured",
        )
    return expected



@app.get("/api/hosted/workspaces/{workspace_id}/tiktok/approved-variants")
def hosted_tiktok_approved_inbox_variants(workspace_id: str, request: Request):
    """List approved TikTok variants eligible for explicit creator-inbox review."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        memberships = client.select("workspace_members", {
            "select": "role",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user_id}",
            "limit": "1",
        }) or []
        if not any(item.get("role") in {"owner", "admin"} for item in memberships):
            raise HTTPException(status_code=403, detail="Workspace owner or admin permission required")
        rows = client.select("shorts_job_platform_variants", {
            "select": "variant_id,job_id,platform_id,locale,status,metadata,storage_key",
            "workspace_id": f"eq.{workspace_id}",
            "platform_id": "eq.tiktok",
            "status": "eq.approved",
            "order": "updated_at.desc",
            "limit": "100",
        }) or []
        items = []
        for row in rows:
            try:
                snapshot = build_tiktok_inbox_consent_snapshot(row)
            except TikTokInboxConsentError:
                continue
            items.append({
                "variant_id": row["variant_id"],
                "job_id": row["job_id"],
                "locale": snapshot["locale"],
                "title": snapshot["title"],
                "description": snapshot["description"],
                "hashtags": snapshot["hashtags"],
                "content_sha256": snapshot["content_sha256"],
            })
        enabled = os.getenv("NEXUS_TIKTOK_INBOX_UPLOAD_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
        return {"items": items, "inbox_upload_enabled": enabled}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/tiktok/variants/{variant_id}/inbox-preview")
def hosted_tiktok_inbox_preview(workspace_id: str, variant_id: UUID, request: Request):
    """Return the exact private media and editable copy for an owner/admin to review."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        variant, connection = _hosted_tiktok_inbox_variant_context(
            client, workspace_id, str(variant_id), user_id
        )
        snapshot = build_tiktok_inbox_consent_snapshot(variant, connection["connection_id"])
        admin = SupabaseAdminRestClient()
        signed_url = admin.create_signed_url(variant["storage_key"], 900)
        config = TikTokOAuthConfig.from_env()
        if not config.inbox_upload_enabled:
            raise HTTPException(status_code=409, detail="TikTok inbox transfer is disabled by the operator")
        _tiktok_verified_media_url_prefix()
        return {
            "variant_id": str(variant_id),
            "connection_id": connection["connection_id"],
            "destination_account": connection.get("display_name") or "TikTok account",
            "signed_url": signed_url,
            "expires_in": 900,
            "consent_required": True,
            "publicly_published": False,
            **snapshot,
        }
    except HTTPException:
        raise
    except TikTokInboxConsentError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except (TikTokOAuthError, SupabaseAdminError) as exc:
        raise HTTPException(status_code=503, detail="TikTok inbox transfer is not configured") from exc


@app.post("/api/hosted/workspaces/{workspace_id}/tiktok/variants/{variant_id}/inbox-deliveries")
def hosted_tiktok_inbox_delivery(
    workspace_id: str, variant_id: UUID, req: HostedTikTokInboxDeliveryReq, request: Request
):
    """Transfer one reviewed variant to TikTok's creator inbox after express consent."""
    _validate_workspace_id(workspace_id)
    if req.consent_confirmed is not True:
        raise HTTPException(status_code=400, detail="Explicit per-transfer creator consent is required")
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    variant = snapshot = None
    try:
        variant, connection = _hosted_tiktok_inbox_variant_context(
            client, workspace_id, str(variant_id), user_id
        )
        preview_snapshot = build_tiktok_inbox_consent_snapshot(variant, connection["connection_id"])
        if req.preview_sha256 != preview_snapshot["content_sha256"]:
            raise HTTPException(
                status_code=409,
                detail="TikTok video or destination changed; reopen the preview and confirm again",
            )
        if any(not isinstance(tag, str) or len(tag.strip().lstrip("#")) > 64 for tag in req.hashtags):
            raise HTTPException(status_code=422, detail="TikTok hashtags must be 64 characters or fewer")
        snapshot = build_tiktok_inbox_consent_snapshot(
            variant,
            connection["connection_id"],
            reviewed_copy={
                "title": req.title,
                "description": req.description,
                "hashtags": req.hashtags,
            },
        )
        try:
            _assert_no_unresolved_coupang(snapshot["title"], snapshot["description"])
        except PublishReportError as exc:
            _report_executor_outcome(
                lambda report: _record_hosted_publish_report(client, workspace_id, user_id, report),
                post_id=str(variant_id), platform="tiktok", status="failed",
                title=snapshot["title"], category=_variant_category(variant),
                coupang_links=_extract_coupang_links(snapshot["description"]),
                error=str(exc),
            )
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        config = TikTokOAuthConfig.from_env()
        if not config.inbox_upload_enabled:
            raise HTTPException(status_code=409, detail="TikTok inbox transfer is disabled by the operator")
        verified_prefix = _tiktok_verified_media_url_prefix()
        admin = SupabaseAdminRestClient()
        signed_url = admin.create_signed_url(variant["storage_key"], 900)
        credentials = resolve_tiktok_inbox_access_token(
            admin,
            connection["connection_id"],
            workspace_id,
            config,
            decrypt_token=decrypt_refresh_token,
            encrypt_token=encrypt_refresh_token,
        )
        result = deliver_approved_variant_to_tiktok_inbox(
            admin,
            variant_id=str(variant_id),
            idempotency_key=req.idempotency_key,
            access_token=credentials["access_token"],
            granted_scopes=credentials["granted_scopes"],
            video_url=signed_url,
            verified_url_prefix=verified_prefix,
            consent_user_id=user_id,
            consent_version=TIKTOK_INBOX_CONSENT_VERSION,
            content_sha256=snapshot["content_sha256"],
        )
        if not result.get("replayed"):
            # Inbox delivery is not public publication; record it distinctly.
            _report_executor_outcome(
                lambda report: _record_hosted_publish_report(client, workspace_id, user_id, report),
                post_id=str(variant_id), platform="tiktok", status="inbox_delivered",
                title=snapshot["title"], category=_variant_category(variant),
                coupang_links=_extract_coupang_links(snapshot["description"]),
            )
        return {
            **result,
            "destination_account": connection.get("display_name") or "TikTok account",
            "requires_creator_action": True,
            "publicly_published": False,
            "reviewed_copy": {
                "title": snapshot["title"],
                "description": snapshot["description"],
                "hashtags": snapshot["hashtags"],
            },
        }
    except HTTPException:
        raise
    except TikTokInboxConsentError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except (
        TikTokOAuthError, TikTokHostedCredentialError, TikTokInboxDeliveryError,
        SupabaseAdminError, ValueError,
    ) as exc:
        if snapshot is not None:
            uncertain = isinstance(exc, TikTokInboxDeliveryError)
            _report_executor_outcome(
                lambda report: _record_hosted_publish_report(client, workspace_id, user_id, report),
                post_id=str(variant_id), platform="tiktok", status="failed",
                title=snapshot["title"], category=_variant_category(variant),
                coupang_links=_extract_coupang_links(snapshot["description"]),
                error=("outcome_unknown: " if uncertain else "") + type(exc).__name__,
            )
        logger.warning("TikTok inbox delivery stopped (%s)", type(exc).__name__)
        raise HTTPException(status_code=502, detail="TikTok inbox delivery could not be completed safely") from exc






@app.get("/api/hosted/workspaces/{workspace_id}/tiktok/inbox-deliveries")
def hosted_tiktok_inbox_delivery_history(workspace_id: str, request: Request):
    """List recent TikTok creator-inbox transfer states for a workspace owner/admin."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        memberships = client.select("workspace_members", {
            "select": "role",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user_id}",
            "limit": "1",
        }) or []
        if not any(item.get("role") in {"owner", "admin"} for item in memberships):
            raise HTTPException(status_code=403, detail="Workspace owner or admin permission required")
        rows = SupabaseAdminRestClient().list_tiktok_inbox_deliveries(workspace_id)
        return {
            "items": [
                {
                    "delivery_id": row["delivery_id"],
                    "variant_id": row["variant_id"],
                    "status": row["state"],
                    "provider_status": row.get("provider_status"),
                    "failure_code": row.get("failure_code"),
                    "created_at": row.get("created_at"),
                    "updated_at": row.get("updated_at"),
                    "reconciliation_required": row["state"] in {"initializing", "outcome_unknown"},
                    "can_reconcile": row["state"] in {"upload_initiated", "pending"},
                }
                for row in rows
            ],
        }
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except (SupabaseAdminError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="TikTok delivery history is temporarily unavailable") from exc


@app.post("/api/hosted/workspaces/{workspace_id}/tiktok/inbox-deliveries/{delivery_id}/reconcile")
def hosted_tiktok_inbox_delivery_reconcile(
    workspace_id: str, delivery_id: UUID, request: Request
):
    """Refresh and persist one authorized creator-inbox transfer status."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        memberships = client.select("workspace_members", {
            "select": "role",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user_id}",
            "limit": "1",
        }) or []
        if not any(item.get("role") in {"owner", "admin"} for item in memberships):
            raise HTTPException(status_code=403, detail="Workspace owner or admin permission required")

        admin = SupabaseAdminRestClient()
        delivery = admin.get_tiktok_inbox_delivery(str(delivery_id))
        if not delivery or delivery.get("workspace_id") != workspace_id:
            raise HTTPException(status_code=404, detail="TikTok inbox delivery not found")
        if delivery.get("state") not in {"upload_initiated", "pending"} or not delivery.get("publish_id"):
            return {
                "delivery_id": str(delivery_id),
                "status": delivery.get("state"),
                "reconciliation_required": delivery.get("state") in {"initializing", "outcome_unknown"},
                "status_persisted": False,
            }

        connections = client.select("youtube_connections", {
            "select": "connection_id,provider,status,scopes",
            "workspace_id": f"eq.{workspace_id}",
            "connection_id": f"eq.{delivery['connection_id']}",
            "provider": "eq.tiktok",
            "limit": "1",
        }) or []
        if not connections:
            raise HTTPException(status_code=409, detail="TikTok destination account is unavailable")
        connection = connections[0]
        if connection.get("status") != "connected" or "video.upload" not in (connection.get("scopes") or []):
            raise HTTPException(status_code=409, detail="TikTok video.upload authorization is required")

        config = TikTokOAuthConfig.from_env()
        credentials = resolve_tiktok_inbox_access_token(
            admin,
            delivery["connection_id"],
            workspace_id,
            config,
            decrypt_token=decrypt_refresh_token,
            encrypt_token=encrypt_refresh_token,
        )
        result = reconcile_tiktok_inbox_delivery(
            admin,
            delivery_id=str(delivery_id),
            publish_id=delivery["publish_id"],
            access_token=credentials["access_token"],
            granted_scopes=credentials["granted_scopes"],
        )
        provider_status = str(result.get("status") or "").upper()
        public_ids = result.get("publicly_available_post_ids") or []
        if provider_status == "FAILED":
            report_status, report_url, report_error = (
                "failed", "", str(result.get("fail_reason") or "tiktok_failed"))
        elif provider_status == "PUBLISH_COMPLETE" and public_ids:
            report_status = "published"
            report_url = f"https://www.tiktok.com/video/{public_ids[0]}"
            report_error = ""
        elif provider_status in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"):
            report_status, report_url, report_error = "inbox_delivered", "", ""
        else:
            report_status = ""
        if report_status:
            context = _hosted_variant_report_context(
                client, workspace_id, delivery.get("variant_id"))
            _report_executor_outcome(
                lambda report: _record_hosted_publish_report(client, workspace_id, user_id, report),
                post_id=str(delivery.get("variant_id") or delivery_id),
                platform="tiktok", status=report_status, url=report_url,
                title=context["title"], category=context["category"],
                coupang_links=context["coupang_links"], error=report_error,
            )
        return {
            **result,
            "publicly_published": bool(result.get("publicly_published", False)),
            "requires_creator_action": result.get("creator_action_required", False),
        }
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except (
        TikTokOAuthError, TikTokHostedCredentialError, TikTokInboxDeliveryError,
        SupabaseAdminError, ValueError,
    ) as exc:
        logger.warning("TikTok inbox reconciliation stopped (%s)", type(exc).__name__)
        raise HTTPException(status_code=502, detail="TikTok inbox status could not be reconciled safely") from exc


# --- Instagram Reels (Instagram API with Instagram Login) -------------------
# Publishing through the Instagram API is PUBLIC. Every post requires final
# human approval of the job and variant, plus an owner/admin's explicit,
# per-post consent bound to the exact reviewed media, account, and caption.


def _hosted_require_owner_admin(client, workspace_id, user_id, detail="Workspace owner or admin permission required"):
    memberships = client.select("workspace_members", {
        "select": "role",
        "workspace_id": f"eq.{workspace_id}",
        "user_id": f"eq.{user_id}",
        "limit": "1",
    }) or []
    if not any(item.get("role") in {"owner", "admin"} for item in memberships):
        raise HTTPException(status_code=403, detail=detail)


def _instagram_signed_media_prefix():
    supabase_url = os.getenv("NEXUS_SUPABASE_URL", "").strip().rstrip("/")
    if not supabase_url.startswith("https://"):
        raise HTTPException(status_code=503, detail="Instagram media hosting is not configured")
    return supabase_url + "/storage/v1/object/sign/nexus-shorts/"


def _instagram_publish_config():
    try:
        config = InstagramOAuthConfig.from_env()
    except InstagramOAuthError as exc:
        raise HTTPException(status_code=503, detail="Instagram publishing is not configured") from exc
    if not config.publish_enabled:
        raise HTTPException(status_code=409, detail="Instagram publishing is disabled by the operator")
    return config


def _hosted_instagram_connection(client, workspace_id, connection_id):
    connections = client.select("youtube_connections", {
        "select": "connection_id,provider,provider_account_id,display_name,status,scopes",
        "workspace_id": f"eq.{workspace_id}",
        "connection_id": f"eq.{connection_id}",
        "provider": "eq.instagram",
        "limit": "1",
    }) or []
    if not connections:
        raise HTTPException(status_code=409, detail="Instagram destination account is unavailable")
    connection = connections[0]
    if connection.get("status") != "connected" or INSTAGRAM_PUBLISH_SCOPE not in normalize_instagram_scopes(connection.get("scopes")):
        raise HTTPException(status_code=409, detail="Instagram content publish authorization is required")
    return connection


def _hosted_instagram_variant_context(client, workspace_id, variant_id, user_id):
    _hosted_require_owner_admin(client, workspace_id, user_id, "Workspace owner or admin permission required for Instagram publishing")
    variants = client.select("shorts_job_platform_variants", {
        "select": "variant_id,workspace_id,job_id,platform_id,target_channel_id,status,metadata,storage_key,locale",
        "workspace_id": f"eq.{workspace_id}",
        "variant_id": f"eq.{variant_id}",
        "limit": "1",
    }) or []
    if not variants:
        raise HTTPException(status_code=404, detail="Instagram platform variant not found")
    variant = variants[0]
    if variant.get("platform_id") != "instagram" or variant.get("status") != "approved":
        raise HTTPException(status_code=409, detail="Only finally approved Instagram variants can be published")
    jobs = client.select("shorts_jobs", {
        "select": "job_id,approval_status",
        "workspace_id": f"eq.{workspace_id}",
        "job_id": f"eq.{variant['job_id']}",
        "limit": "1",
    }) or []
    if not jobs or jobs[0].get("approval_status") != "approved":
        raise HTTPException(status_code=409, detail="Parent content must have final human approval")
    channels = client.select("shorts_channels", {
        "select": "channel_id,connection_id",
        "workspace_id": f"eq.{workspace_id}",
        "channel_id": f"eq.{variant['target_channel_id']}",
        "limit": "1",
    }) or []
    if not channels or not channels[0].get("connection_id"):
        raise HTTPException(status_code=409, detail="Instagram destination account is unavailable")
    connection = _hosted_instagram_connection(client, workspace_id, channels[0]["connection_id"])
    return variant, connection


@app.post("/api/hosted/workspaces/{workspace_id}/instagram/connect")
def hosted_instagram_connect(workspace_id: str, request: Request):
    """Start Instagram Business Login for an owner/admin."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user = request.state.hosted_user
    try:
        _hosted_require_owner_admin(client, workspace_id, user["user_id"])
        config = InstagramOAuthConfig.from_env()
        state, state_hash = create_oauth_state()
        # Instagram Login does not use PKCE; the stored verifier is unused but
        # keeps the shared one-time state record shape.
        verifier, _challenge = create_pkce_pair()
        return_uri = f"{config.app_url}/signup"
        expires_at = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
        SupabaseAdminRestClient().store_oauth_state(
            state_hash, user["user_id"], workspace_id, config.redirect_uri,
            return_uri, verifier, expires_at, provider="instagram",
        )
        return {"authorization_url": config.authorization_url(state)}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except InstagramOAuthError as exc:
        raise HTTPException(status_code=503, detail=_OAUTH_SETUP_REQUIRED_MESSAGE) from exc
    except SupabaseAdminError as exc:
        raise HTTPException(status_code=503, detail=_OAUTH_CONNECT_STORAGE_MESSAGE) from exc


@app.get("/api/hosted/instagram/callback")
def hosted_instagram_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    error_reason: str | None = None,
    error_description: str | None = None,
):
    if not state:
        raise HTTPException(status_code=400, detail="OAuth state is required")
    state_hash = hashlib.sha256(state.encode("utf-8")).hexdigest()
    try:
        admin = SupabaseAdminRestClient()
        state_data = admin.consume_oauth_state(state_hash)
        if not state_data or state_data.get("provider") != "instagram":
            raise HTTPException(status_code=400, detail="Instagram OAuth state is invalid, expired, or already consumed")
        config = InstagramOAuthConfig.from_env()
        expected_return_uri = f"{config.app_url}/signup"
        if state_data.get("redirect_uri") != config.redirect_uri or state_data.get("return_uri") != expected_return_uri:
            raise HTTPException(status_code=400, detail="Instagram OAuth redirect configuration mismatch")
        if error:
            logger.info("Instagram OAuth was not completed (%s)", str(error)[:64])
            return RedirectResponse(f"{expected_return_uri}?instagram=denied", status_code=303)
        if not code:
            raise HTTPException(status_code=400, detail="Instagram authorization code is missing")
        # Instagram appends "#_" to the code in some redirects.
        code = code.split("#", 1)[0]

        def _still_owner_admin():
            memberships = admin.list_account_user_memberships(state_data["user_id"])
            if not any(
                row.get("workspace_id") == state_data["workspace_id"]
                and row.get("role") in {"owner", "admin"}
                for row in memberships
            ):
                raise HTTPException(status_code=403, detail="Workspace owner or admin permission is no longer available")

        _still_owner_admin()
        short_lived = config.exchange_code(code)
        long_lived = config.exchange_long_lived_token(short_lived["access_token"])
        account = config.fetch_account(long_lived["access_token"])
        # Instagram may omit "permissions"; fall back to the scopes we requested.
        scopes = short_lived["scopes"] or sorted(INSTAGRAM_SCOPES)
        encrypted = encrypt_refresh_token(long_lived["access_token"], provider="instagram")
        token_expires_at = (
            datetime.now(timezone.utc) + timedelta(seconds=int(long_lived["expires_in"]))
        ).isoformat()
        _still_owner_admin()

        connections = admin.upsert_connection({
            "workspace_id": state_data["workspace_id"],
            "provider": "instagram",
            "provider_account_id": account["account_id"],
            "display_name": account["display_name"],
            "status": "connected",
            "scopes": scopes,
            "connected_by": state_data["user_id"],
            "disconnected_at": None,
        })
        if not connections:
            raise SupabaseAdminError("Instagram connection metadata could not be saved")
        connection_id = connections[0]["connection_id"]
        try:
            admin.upsert_credential(
                connection_id, state_data["workspace_id"], encrypted["ciphertext_hex"],
                encrypted["key_version"], scopes, token_expires_at, provider="instagram",
            )
            admin.upsert_channel({
                "workspace_id": state_data["workspace_id"],
                "connection_id": connection_id,
                "platform": "instagram",
                "provider_channel_id": account["account_id"],
                "display_name": account["display_name"],
                "created_by": state_data["user_id"],
            })
        except SupabaseAdminError:
            admin.update_connection(connection_id, state_data["workspace_id"], {
                "status": "reauth_required",
                "updated_at": datetime.now(timezone.utc).isoformat(),
            })
            raise
        return RedirectResponse(f"{expected_return_uri}?instagram=connected", status_code=303)
    except HTTPException:
        raise
    except (InstagramOAuthError, SupabaseAdminError, TokenVaultError, ValueError) as exc:
        logger.warning("Instagram OAuth callback failed (%s)", type(exc).__name__)
        try:
            config = InstagramOAuthConfig.from_env()
            return RedirectResponse(f"{config.app_url}/signup?instagram=error", status_code=303)
        except InstagramOAuthError:
            raise HTTPException(status_code=503, detail="Instagram OAuth is not configured") from exc


@app.post("/api/hosted/workspaces/{workspace_id}/instagram/{connection_id}/disconnect")
def hosted_instagram_disconnect(workspace_id: str, connection_id: UUID, request: Request):
    """Disconnect an Instagram account and delete its stored token.

    Instagram Login has no token revocation endpoint; the user can also remove
    the app under Instagram > Settings > Apps and websites.
    """
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user = request.state.hosted_user
    try:
        _hosted_require_owner_admin(client, workspace_id, user["user_id"])
        rows = client.select("youtube_connections", {
            "select": "connection_id,provider",
            "workspace_id": f"eq.{workspace_id}",
            "connection_id": f"eq.{connection_id}",
            "provider": "eq.instagram",
        }) or []
        if not rows:
            raise HTTPException(status_code=404, detail="Instagram connection not found")
        admin = SupabaseAdminRestClient()
        connection_key = str(connection_id)
        now_iso = datetime.now(timezone.utc).isoformat()
        updated = admin.update_connection(connection_key, workspace_id, {
            "status": "disconnected", "disconnected_at": now_iso, "updated_at": now_iso,
        })
        if not updated:
            raise SupabaseAdminError("Instagram connection could not be updated")
        admin.update_channels(workspace_id, connection_key, {"is_active": False, "updated_at": now_iso})
        admin.delete_credential(connection_key)
        return {"status": "disconnected", "connection_id": connection_key}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except SupabaseAdminError as exc:
        raise HTTPException(status_code=502, detail="Instagram disconnection could not be completed safely") from exc


@app.get("/api/hosted/workspaces/{workspace_id}/instagram/approved-variants")
def hosted_instagram_approved_variants(workspace_id: str, request: Request):
    """List finally approved Instagram variants that an owner/admin can review for publishing."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        _hosted_require_owner_admin(client, workspace_id, request.state.hosted_user["user_id"])
        rows = client.select("shorts_job_platform_variants", {
            "select": "variant_id,job_id,platform_id,locale,status,metadata,storage_key",
            "workspace_id": f"eq.{workspace_id}",
            "platform_id": "eq.instagram",
            "status": "eq.approved",
            "order": "updated_at.desc",
            "limit": "100",
        }) or []
        items = []
        for row in rows:
            try:
                snapshot = build_instagram_reels_consent_snapshot(row)
            except InstagramReelsConsentError:
                continue
            items.append({
                "variant_id": row["variant_id"],
                "job_id": row["job_id"],
                "locale": snapshot["locale"],
                "title": snapshot["title"],
                "caption": snapshot["caption"],
                "content_sha256": snapshot["content_sha256"],
            })
        enabled = os.getenv("NEXUS_INSTAGRAM_PUBLISH_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
        return {"items": items, "publish_enabled": enabled}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/instagram/variants/{variant_id}/publish-preview")
def hosted_instagram_publish_preview(workspace_id: str, variant_id: UUID, request: Request):
    """Return the exact media, account, and caption an owner/admin must confirm."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    try:
        variant, connection = _hosted_instagram_variant_context(client, workspace_id, str(variant_id), user_id)
        snapshot = build_instagram_reels_consent_snapshot(variant, connection["connection_id"])
        _instagram_publish_config()
        signed_url = SupabaseAdminRestClient().create_signed_url(variant["storage_key"], 900)
        return {
            "variant_id": str(variant_id),
            "connection_id": connection["connection_id"],
            "destination_account": connection.get("display_name") or "Instagram account",
            "signed_url": signed_url,
            "expires_in": 900,
            "consent_required": True,
            "publishes_publicly": True,
            **snapshot,
        }
    except HTTPException:
        raise
    except InstagramReelsConsentError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except (SupabaseAdminError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="Instagram publish preview is temporarily unavailable") from exc


@app.post("/api/hosted/workspaces/{workspace_id}/instagram/variants/{variant_id}/publish")
def hosted_instagram_publish(
    workspace_id: str, variant_id: UUID, req: HostedInstagramReelsPublishReq, request: Request
):
    """Start a consented public Reels publish: reserve the ledger row and create the container."""
    _validate_workspace_id(workspace_id)
    if req.consent_confirmed is not True or req.public_visibility_acknowledged is not True:
        raise HTTPException(status_code=400, detail="Explicit per-post consent to public Instagram publishing is required")
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    variant = snapshot = None
    try:
        variant, connection = _hosted_instagram_variant_context(client, workspace_id, str(variant_id), user_id)
        preview_snapshot = build_instagram_reels_consent_snapshot(variant, connection["connection_id"])
        if req.preview_sha256 != preview_snapshot["content_sha256"]:
            raise HTTPException(status_code=409, detail="Instagram video or destination changed; reopen the preview and confirm again")
        snapshot = build_instagram_reels_consent_snapshot(
            variant, connection["connection_id"],
            reviewed_copy={"description": req.description, "hashtags": req.hashtags},
        )
        try:
            _assert_no_unresolved_coupang(snapshot["caption"])
        except PublishReportError as exc:
            _report_executor_outcome(
                lambda report: _record_hosted_publish_report(client, workspace_id, user_id, report),
                post_id=str(variant_id), platform="instagram", status="failed",
                title=snapshot["title"], category=_variant_category(variant),
                coupang_links=_extract_coupang_links(snapshot["caption"]),
                error=str(exc),
            )
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        config = _instagram_publish_config()
        media_prefix = _instagram_signed_media_prefix()
        admin = SupabaseAdminRestClient()
        credentials = resolve_instagram_access_token(
            admin, connection["connection_id"], workspace_id, config,
            decrypt_token=decrypt_refresh_token, encrypt_token=encrypt_refresh_token,
        )
        quota = fetch_publishing_quota(
            credentials["access_token"], connection["provider_account_id"], graph_version=config.graph_version,
        )
        if quota and quota["quota_usage"] >= quota["quota_total"]:
            raise HTTPException(status_code=429, detail="Instagram 24-hour publishing limit reached")
        signed_url = admin.create_signed_url(variant["storage_key"], 900)
        result = start_instagram_reels_delivery(
            admin,
            variant_id=str(variant_id),
            idempotency_key=req.idempotency_key,
            consent_user_id=user_id,
            consent_version=INSTAGRAM_REELS_CONSENT_VERSION,
            content_sha256=snapshot["content_sha256"],
            access_token=credentials["access_token"],
            granted_scopes=credentials["granted_scopes"],
            ig_user_id=connection["provider_account_id"],
            video_url=signed_url,
            verified_url_prefix=media_prefix,
            caption=snapshot["caption"],
            graph_version=config.graph_version,
        )
        return {
            **result,
            "destination_account": connection.get("display_name") or "Instagram account",
            "reviewed_caption": snapshot["caption"],
        }
    except HTTPException:
        raise
    except InstagramReelsConsentError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except (
        InstagramOAuthError, InstagramHostedCredentialError, InstagramReelsDeliveryError,
        SupabaseAdminError, TokenVaultError, ValueError,
    ) as exc:
        if snapshot is not None:
            _report_executor_outcome(
                lambda report: _record_hosted_publish_report(client, workspace_id, user_id, report),
                post_id=str(variant_id), platform="instagram", status="failed",
                title=snapshot["title"], category=_variant_category(variant),
                coupang_links=_extract_coupang_links(snapshot["caption"]),
                error=type(exc).__name__,
            )
        logger.warning("Instagram publish stopped (%s)", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Instagram publishing could not be started safely") from exc


@app.get("/api/hosted/workspaces/{workspace_id}/instagram/deliveries")
def hosted_instagram_delivery_history(workspace_id: str, request: Request):
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        _hosted_require_owner_admin(client, workspace_id, request.state.hosted_user["user_id"])
        rows = SupabaseAdminRestClient().list_instagram_reels_deliveries(workspace_id)
        return {
            "items": [
                {
                    "delivery_id": row["delivery_id"],
                    "variant_id": row["variant_id"],
                    "status": row["state"],
                    "permalink": row.get("permalink"),
                    "failure_code": row.get("failure_code"),
                    "created_at": row.get("created_at"),
                    "updated_at": row.get("updated_at"),
                    "can_advance": row["state"] == "container_created",
                    "reconciliation_required": row["state"] in {"publishing", "outcome_unknown"},
                }
                for row in rows
            ],
        }
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except (SupabaseAdminError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="Instagram publish history is temporarily unavailable") from exc


@app.post("/api/hosted/workspaces/{workspace_id}/instagram/deliveries/{delivery_id}/advance")
def hosted_instagram_delivery_advance(workspace_id: str, delivery_id: UUID, request: Request):
    """Check container processing once; publish exactly once when Instagram reports FINISHED."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user_id = request.state.hosted_user["user_id"]
    delivery = None
    try:
        _hosted_require_owner_admin(client, workspace_id, user_id)
        admin = SupabaseAdminRestClient()
        delivery = admin.get_instagram_reels_delivery(str(delivery_id))
        if not delivery or delivery.get("workspace_id") != workspace_id:
            raise HTTPException(status_code=404, detail="Instagram delivery not found")
        if delivery.get("state") != "container_created":
            return advance_instagram_reels_delivery(
                admin, delivery=delivery, access_token="", granted_scopes=[], ig_user_id="",
            )
        connection = _hosted_instagram_connection(client, workspace_id, delivery["connection_id"])
        config = _instagram_publish_config()
        credentials = resolve_instagram_access_token(
            admin, delivery["connection_id"], workspace_id, config,
            decrypt_token=decrypt_refresh_token, encrypt_token=encrypt_refresh_token,
        )
        result = advance_instagram_reels_delivery(
            admin,
            delivery=delivery,
            access_token=credentials["access_token"],
            granted_scopes=credentials["granted_scopes"],
            ig_user_id=connection["provider_account_id"],
            graph_version=config.graph_version,
        )
        if result.get("status") in ("published", "failed", "outcome_unknown"):
            context = _hosted_variant_report_context(
                client, workspace_id, delivery.get("variant_id"))
            if result["status"] == "published":
                report_status, report_url, report_error = (
                    "published", str(result.get("permalink") or ""), "")
            elif result["status"] == "outcome_unknown":
                report_status, report_url = "failed", ""
                report_error = "outcome_unknown: instagram_publish"
            else:
                report_status, report_url = "failed", ""
                report_error = f"container_{str(result.get('provider_status') or 'failed').lower()}"
            _report_executor_outcome(
                lambda report: _record_hosted_publish_report(client, workspace_id, user_id, report),
                post_id=str(delivery.get("variant_id") or delivery_id),
                platform="instagram", status=report_status, url=report_url,
                title=context["title"], category=context["category"],
                coupang_links=context["coupang_links"], error=report_error,
            )
        return result
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    except (
        InstagramOAuthError, InstagramHostedCredentialError, InstagramReelsDeliveryError,
        SupabaseAdminError, TokenVaultError, ValueError,
    ) as exc:
        if (delivery is not None and delivery.get("state") == "container_created"
                and "temporarily unavailable" not in str(exc)):
            context = _hosted_variant_report_context(
                client, workspace_id, delivery.get("variant_id"))
            _report_executor_outcome(
                lambda report: _record_hosted_publish_report(client, workspace_id, user_id, report),
                post_id=str(delivery.get("variant_id") or delivery_id),
                platform="instagram", status="failed",
                title=context["title"], category=context["category"],
                coupang_links=context["coupang_links"],
                error="outcome_unknown: " + type(exc).__name__,
            )
        logger.warning("Instagram publish step stopped (%s)", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Instagram publish step could not be completed safely") from exc


@app.post("/api/hosted/workspaces/{workspace_id}/jobs/{job_id}/variants/{variant_id}/retry")
def hosted_retry_job_platform_variant(
    workspace_id: str, job_id: UUID, variant_id: UUID, request: Request
):
    """Requeue one failed derivative while preserving successful sibling variants."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    user = request.state.hosted_user
    try:
        role = _require_workspace_member(client, workspace_id, user["user_id"])
        if role not in {"owner", "admin", "editor"}:
            raise HTTPException(status_code=403, detail="Workspace editor permission required")
        result = client.rpc("retry_failed_shorts_job_platform_variant", {
            "p_workspace_id": workspace_id,
            "p_job_id": str(job_id),
            "p_variant_id": str(variant_id),
        })
        if not isinstance(result, dict):
            raise HTTPException(status_code=502, detail="Variant retry result could not be confirmed")
        if result.get("error") == "not_found":
            raise HTTPException(status_code=404, detail="Platform variant not found")
        if result.get("error") == "not_retryable":
            raise HTTPException(status_code=409, detail="Only a failed variant on a pending review job can be retried")
        if result.get("status") != "queued":
            raise HTTPException(status_code=502, detail="Platform variant was not requeued")
        return {"variant": result, "execution_status": "queued_for_render"}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.post("/api/hosted/jobs/{job_id}/approve")
def hosted_approve_job(job_id: UUID, request: Request):
    """Atomically approve a review-pending job and all its pending platform variants."""
    client = _hosted_rest_client(request)
    try:
        result = client.rpc("review_hosted_shorts_job", {
            "p_job_id": str(job_id),
            "p_decision": "approve",
        })
        if not isinstance(result, dict):
            raise HTTPException(status_code=502, detail="Review result could not be confirmed")
        if result.get("error") == "not_found":
            raise HTTPException(status_code=404, detail="Job not found")
        if result.get("error") == "not_reviewable":
            raise HTTPException(status_code=409, detail="Only jobs awaiting final review can be approved")
        return {
            "job": result.get("job"),
            "variant_status_sync": result.get("variant_status_sync", "complete"),
            "variant_count": result.get("variant_count", 0),
        }
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.post("/api/hosted/jobs/{job_id}/reject")
def hosted_reject_job(job_id: UUID, request: Request):
    """Atomically reject a review-pending job and all its pending platform variants."""
    client = _hosted_rest_client(request)
    try:
        result = client.rpc("review_hosted_shorts_job", {
            "p_job_id": str(job_id),
            "p_decision": "reject",
        })
        if not isinstance(result, dict):
            raise HTTPException(status_code=502, detail="Review result could not be confirmed")
        if result.get("error") == "not_found":
            raise HTTPException(status_code=404, detail="Job not found")
        if result.get("error") == "not_reviewable":
            raise HTTPException(status_code=409, detail="Only jobs awaiting final review can be rejected")
        return {
            "job": result.get("job"),
            "variant_status_sync": result.get("variant_status_sync", "complete"),
            "variant_count": result.get("variant_count", 0),
        }
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/schedules")
def hosted_workspace_schedules(workspace_id: str, request: Request):
    """List this workspace's durable private-publication schedule records."""
    _validate_workspace_id(workspace_id)
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        items = client.select("shorts_job_schedules", {
            "select": "schedule_id,workspace_id,job_id,scheduled_at,status,execution_status,execution_started_at,execution_completed_at,execution_error,created_at,updated_at,cancelled_at",
            "workspace_id": f"eq.{workspace_id}",
            "order": "scheduled_at.asc,schedule_id.asc",
            "limit": "100",
        }) or []
        return {"items": items}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/jobs/{job_id}/schedule")
def hosted_schedule_approved_job(
    workspace_id: str, job_id: UUID, req: HostedScheduleCreateReq, request: Request
):
    """Schedule an already-approved job; scheduling never approves or uploads it."""
    _validate_workspace_id(workspace_id)
    scheduled_at = req.scheduled_at
    if scheduled_at.tzinfo is None or scheduled_at.utcoffset() is None:
        raise HTTPException(status_code=422, detail="scheduled_at must include a timezone offset")
    scheduled_at = scheduled_at.astimezone(timezone.utc)
    now = datetime.now(timezone.utc)
    if scheduled_at <= now or scheduled_at > now + timedelta(days=365):
        raise HTTPException(status_code=422, detail="scheduled_at must be within the next 365 days")
    user = request.state.hosted_user
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, user["user_id"])
        jobs = client.select("shorts_jobs", {
            "select": "job_id,workspace_id,stage,approval_status,privacy_status",
            "job_id": f"eq.{job_id}",
            "workspace_id": f"eq.{workspace_id}",
            "limit": "1",
        }) or []
        if not jobs:
            raise HTTPException(status_code=404, detail="Job not found")
        job = jobs[0]
        if job.get("stage") != "approved" or job.get("approval_status") != "approved":
            raise HTTPException(status_code=409, detail="Only explicitly approved jobs can be scheduled")
        if job.get("privacy_status") not in ("private", "unlisted", "public"):
            raise HTTPException(status_code=409, detail="Only private, unlisted or explicitly public jobs can be scheduled")
        memberships = client.select("workspace_members", {
            "select": "role",
            "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user['user_id']}",
            "limit": "1",
        }) or []
        if not memberships or memberships[0].get("role") not in {"owner", "admin"}:
            raise HTTPException(status_code=403, detail="Workspace owner or admin permission required")
        rows = client.insert("shorts_job_schedules", {
            "workspace_id": workspace_id,
            "job_id": str(job_id),
            "scheduled_at": scheduled_at.isoformat(),
            "created_by": user["user_id"],
        }) or []
        if not rows:
            raise HTTPException(status_code=409, detail="Schedule could not be created")
        return {"schedule": rows[0], "execution_enabled": False}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.patch("/api/hosted/workspaces/{workspace_id}/schedules/{schedule_id}")
def hosted_reschedule_job(
    workspace_id: str, schedule_id: UUID, req: HostedScheduleUpdateReq, request: Request
):
    """Move a pending schedule; no provider execution is performed by this endpoint."""
    _validate_workspace_id(workspace_id)
    scheduled_at = req.scheduled_at
    if scheduled_at.tzinfo is None or scheduled_at.utcoffset() is None:
        raise HTTPException(status_code=422, detail="scheduled_at must include a timezone offset")
    scheduled_at = scheduled_at.astimezone(timezone.utc)
    now = datetime.now(timezone.utc)
    if scheduled_at <= now or scheduled_at > now + timedelta(days=365):
        raise HTTPException(status_code=422, detail="scheduled_at must be within the next 365 days")
    user = request.state.hosted_user
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, user["user_id"])
        memberships = client.select("workspace_members", {
            "select": "role", "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user['user_id']}", "limit": "1",
        }) or []
        if not memberships or memberships[0].get("role") not in {"owner", "admin"}:
            raise HTTPException(status_code=403, detail="Workspace owner or admin permission required")
        rows = client.update("shorts_job_schedules", {
            "schedule_id": f"eq.{schedule_id}",
            "workspace_id": f"eq.{workspace_id}",
            "status": "eq.scheduled",
        }, {"scheduled_at": scheduled_at.isoformat()}) or []
        if not rows:
            raise HTTPException(status_code=409, detail="Schedule is missing, cancelled, or already changed")
        return {"schedule": rows[0], "execution_enabled": False}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.delete("/api/hosted/workspaces/{workspace_id}/schedules/{schedule_id}")
def hosted_cancel_job_schedule(workspace_id: str, schedule_id: UUID, request: Request):
    """Cancel a pending schedule without changing the approved job or uploading it."""
    _validate_workspace_id(workspace_id)
    user = request.state.hosted_user
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, user["user_id"])
        memberships = client.select("workspace_members", {
            "select": "role", "workspace_id": f"eq.{workspace_id}",
            "user_id": f"eq.{user['user_id']}", "limit": "1",
        }) or []
        if not memberships or memberships[0].get("role") not in {"owner", "admin"}:
            raise HTTPException(status_code=403, detail="Workspace owner or admin permission required")
        rows = client.update("shorts_job_schedules", {
            "schedule_id": f"eq.{schedule_id}",
            "workspace_id": f"eq.{workspace_id}",
            "status": "eq.scheduled",
        }, {
            "status": "cancelled",
            "cancelled_at": datetime.now(timezone.utc).isoformat(),
        }) or []
        if not rows:
            raise HTTPException(status_code=409, detail="Schedule is missing, cancelled, or already changed")
        return {"schedule": rows[0], "execution_enabled": False}
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


# Local filesystem output is used only by the desktop/loopback studio.
# Hosted requests use Supabase Storage and must not write to the application bundle.
if not is_hosted_auth_enabled():
    os.makedirs("export", exist_ok=True)
    os.makedirs("output", exist_ok=True)
    app.mount("/output", StaticFiles(directory="output"), name="output")

RADAR_INTERVAL_SEC = 300
# Daily radar discovery must not bypass the first human trend approval.
# Keep legacy auto-enqueue disabled until it can bind a durable approved trend record.
AUTO_PRODUCE_ENABLED = False

def get_db():
    db_path = os.getenv("NEXUS_APP_DB_PATH", "data/studio_data.db")
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn

def init_app_db():
    """Create the core application tables without overwriting existing user data."""
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS channels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            platform TEXT NOT NULL DEFAULT 'YouTube',
            yt_id TEXT NOT NULL DEFAULT '',
            persona TEXT NOT NULL DEFAULT '전문가 톤',
            subs INTEGER NOT NULL DEFAULT 0,
            views INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS pipeline_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_name TEXT NOT NULL,
            title TEXT NOT NULL,
            script TEXT NOT NULL DEFAULT '',
            video_path TEXT NOT NULL DEFAULT '',
            stage TEXT NOT NULL DEFAULT '최종컨펌 대기',
            youtube_video_id TEXT,
            privacy_status TEXT,
            upload_claimed_at INTEGER,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_pipeline_jobs_created
            ON pipeline_jobs(id DESC);

        CREATE TABLE IF NOT EXISTS topic_queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            idempotency_key TEXT NOT NULL UNIQUE,
            channel_name TEXT,
            topic TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT 'api',
            status TEXT NOT NULL DEFAULT 'pending',
            attempts INTEGER NOT NULL DEFAULT 0,
            available_at INTEGER NOT NULL,
            lease_until INTEGER,
            lease_token TEXT,
            title_override TEXT,
            script_override TEXT,
            target_job_id INTEGER,
            last_error TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_topic_queue_claim
            ON topic_queue(status, available_at, lease_until, id);
        CREATE TABLE IF NOT EXISTS scheduler_runs (
            schedule_key TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0,
            lease_until INTEGER,
            lease_token TEXT,
            last_error TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS auto_produced_topics (
            topic TEXT PRIMARY KEY,
            created_at TEXT NOT NULL
        );
    """)
    queue_columns = {row["name"] for row in db.execute("PRAGMA table_info(topic_queue)")}
    if "lease_token" not in queue_columns:
        db.execute("ALTER TABLE topic_queue ADD COLUMN lease_token TEXT")
    if "title_override" not in queue_columns:
        db.execute("ALTER TABLE topic_queue ADD COLUMN title_override TEXT")
    if "script_override" not in queue_columns:
        db.execute("ALTER TABLE topic_queue ADD COLUMN script_override TEXT")
    if "target_job_id" not in queue_columns:
        db.execute("ALTER TABLE topic_queue ADD COLUMN target_job_id INTEGER")
    scheduler_columns = {row["name"] for row in db.execute("PRAGMA table_info(scheduler_runs)")}
    if "lease_token" not in scheduler_columns:
        db.execute("ALTER TABLE scheduler_runs ADD COLUMN lease_token TEXT")
    pipeline_columns = {row["name"] for row in db.execute("PRAGMA table_info(pipeline_jobs)")}
    if "youtube_video_id" not in pipeline_columns:
        db.execute("ALTER TABLE pipeline_jobs ADD COLUMN youtube_video_id TEXT")
    if "privacy_status" not in pipeline_columns:
        db.execute("ALTER TABLE pipeline_jobs ADD COLUMN privacy_status TEXT")
    if "upload_claimed_at" not in pipeline_columns:
        db.execute("ALTER TABLE pipeline_jobs ADD COLUMN upload_claimed_at INTEGER")
    db.executescript("INSERT OR IGNORE INTO channels (name, platform, yt_id, persona) VALUES\n        ('Brain Glitch', 'YouTube', '', '심리 전문가 톤'),\n        ('Silent Signals', 'YouTube', '', '인간관계 전문가 톤'),\n        ('Unseen Truth', 'YouTube', '', '팩트체크 전문가 톤'),\n        ('Dark Files Global', 'YouTube', '', '미스터리 다큐 톤'),\n        ('99% Missed', 'YouTube', '', '생활 정보 전문가 톤'),\n        ('Money Glitch', 'YouTube', '', '경제 분석가 톤'),\n        ('Secret Vault 24', 'YouTube', '', '자산·습관 전문가 톤'),\n        ('Future Leak', 'YouTube', '', 'AI·기술 분석가 톤'),\n        ('30Sec Shift', 'YouTube', '', '건강 정보 전문가 톤'),\n        ('Why Nobody Tells', 'YouTube', '', '지식 큐레이터 톤');")
    initialize_delivery_session_schema(db)
    init_publish_tables(db)
    db.commit()
    db.close()

def get_oa_key():
    db = get_db()
    try:
        r = db.execute("SELECT value FROM settings WHERE key='oa'").fetchone()
        return r["value"] if r else ""
    finally:
        db.close()

def run_make_video(ch_name: str, persona: str, topic: str, queue_id: int | None = None,
                   lease_token: str | None = None, script_override: str | None = None,
                   title_override: str | None = None, target_job_id: int | None = None):
    if not topic or not topic.strip():
        raise ValueError("topic must not be empty")
    if target_job_id is not None and queue_id is None:
        raise ValueError("target_job_id requires a claimed queue item")
    started = time.monotonic()
    record_event("render.started", entity_type="render", payload={"channel": ch_name, "topic_length": len(topic)})
    try:
        if script_override is None:
            mp4, title, script = video_maker.render_pro_short(ch_name, persona, topic, get_oa_key())
        else:
            mp4, title, script = video_maker.render_pro_short(
                ch_name, persona, topic, get_oa_key(),
                script_override=script_override, title_override=title_override,
            )
        qa = validate_video(mp4)
        record_event("qa.passed" if qa["ok"] else "qa.failed", entity_type="render",
                     payload={"channel": ch_name, "checks": qa["checks"], "errors": qa["errors"]})
        if not qa["ok"]:
            raise RuntimeError("Video QA failed: " + ", ".join(qa["errors"]))
        db = get_db()
        try:
            if queue_id is not None:
                if not lease_token:
                    raise RuntimeError("Queue lease token is required to commit a queued render")
                db.execute("BEGIN IMMEDIATE")
                lease = db.execute(
                    """SELECT topic, source, target_job_id FROM topic_queue
                       WHERE id=? AND status='running' AND lease_token=? AND lease_until>?""",
                    (queue_id, lease_token, int(time.time())),
                ).fetchone()
                if not lease:
                    db.rollback()
                    raise RuntimeError("Queue lease was lost before the render result could be committed")
            if target_job_id is not None:
                if lease["target_job_id"] != target_job_id:
                    db.rollback()
                    raise RuntimeError("Regeneration target does not match the claimed queue item")
                updated = db.execute(
                    """UPDATE pipeline_jobs SET title=?, script=?, video_path=?, stage='최종컨펌 대기',
                       youtube_video_id=NULL, privacy_status=NULL
                       WHERE id=? AND channel_name=? AND stage='재제작 대기'""",
                    (title, script, mp4, target_job_id, ch_name),
                )
                if updated.rowcount != 1:
                    db.rollback()
                    raise RuntimeError("Regeneration target is no longer awaiting a replacement render")
                job_id = target_job_id
            else:
                if queue_id is not None and lease["target_job_id"] is not None:
                    db.rollback()
                    raise RuntimeError("Queued regeneration target was not supplied to the renderer")
                cur = db.execute("INSERT INTO pipeline_jobs (channel_name, title, script, video_path, stage, created_at) VALUES (?,?,?,?,?,?)",
                                 (ch_name, title, script, mp4, "최종컨펌 대기", datetime.now().strftime("%Y-%m-%d %H:%M")))
                job_id = cur.lastrowid
            if queue_id is not None:
                finished = db.execute(
                    """UPDATE topic_queue SET status='completed', lease_until=NULL, lease_token=NULL,
                       last_error=NULL, updated_at=?
                       WHERE id=? AND status='running' AND lease_token=? AND lease_until>?""",
                    (datetime.now().isoformat(timespec="seconds"), queue_id, lease_token, int(time.time())),
                )
                if finished.rowcount != 1:
                    db.rollback()
                    raise RuntimeError("Queue lease ownership changed before render commit")
                if lease["source"] == "daily_radar":
                    db.execute(
                        "INSERT OR IGNORE INTO auto_produced_topics (topic, created_at) VALUES (?, ?)",
                        (lease["topic"], datetime.now().isoformat(timespec="seconds")),
                    )
            db.commit()
        finally:
            db.close()
        record_event("render.completed", entity_type="pipeline_job", entity_id=job_id,
                     payload={"channel": ch_name, "elapsed_seconds": round(time.monotonic() - started, 3)})
        if queue_id is not None:
            record_event("queue.completed", entity_type="topic_queue", entity_id=queue_id,
                         payload={"status": "completed", "pipeline_job_id": job_id})
        return job_id
    except Exception as exc:
        record_event("render.failed", entity_type="render",
                     payload={"channel": ch_name, "error_type": type(exc).__name__,
                              "elapsed_seconds": round(time.monotonic() - started, 3)})
        raise

def auto_produce_top_trends(count=3):
    """Legacy discovery-to-render shortcut; disabled until durable human approval is bound."""
    if not AUTO_PRODUCE_ENABLED:
        return 0
    daily_scan = trend_radar.get_scan_status("daily")
    if not daily_scan or daily_scan.get("status") == "failed":
        return 0
    fresh_sources = sorted(
        name for name, details in (daily_scan.get("source_summary") or {}).items()
        if details.get("status") == "success"
    )
    if not fresh_sources:
        return 0
    radar_db = trend_radar.init_radar_db()
    radar_db.row_factory = sqlite3.Row
    try:
        channels = {row["name"]: row["persona"] for row in radar_db.execute("SELECT name, persona FROM channels")}
    finally:
        radar_db.close()

    db = get_db()
    try:
        produced = {row[0] for row in db.execute("SELECT topic FROM auto_produced_topics")}
        queued = {row[0] for row in db.execute(
            "SELECT topic FROM topic_queue WHERE source='daily_radar' AND status IN ('pending','running')"
        )}
    finally:
        db.close()

    # Source-local rank is comparable only within its own feed. Rotate by rank and region
    # rather than inventing a cross-source "viral" score or global top-ten.
    radar_db = trend_radar.init_radar_db()
    radar_db.row_factory = sqlite3.Row
    try:
        placeholders = ",".join("?" for _ in fresh_sources)
        top_rows = [dict(row) for row in radar_db.execute(
            f"""SELECT * FROM trend_recommendations
                WHERE period_type='daily' AND source_name IN ({placeholders})
                ORDER BY source_rank ASC,
                  CASE region WHEN 'KR' THEN 0 WHEN 'US' THEN 1 WHEN 'JP' THEN 2 ELSE 3 END,
                  source_name ASC""",
            fresh_sources,
        ).fetchall()]
    finally:
        radar_db.close()

    date_key = datetime.now().strftime("%Y-%m-%d")
    queued_count = 0
    for trend in top_rows:
        if queued_count >= count:
            break
        source_name = str(trend.get("source_name") or "")
        # YouTube mostPopular supplies popular short-duration videos, not verified
        # Shorts. Keep these as discovery evidence until the video format is proven.
        if source_name.casefold().startswith("youtube mostpopular"):
            continue
        topic = trend["topic"]
        classification = classify_shorts_topic(topic)
        # Auto-discovery may enqueue only recognizable audience-interest topics.
        # Unclassified rows remain review candidates, never automatic production picks.
        if classification["content_category"] in {"public_interest", "unclassified"}:
            continue
        channel = trend["matched_channel"]
        if topic in produced or topic in queued:
            continue
        if channel not in channels:
            logger.warning("Skipping trend with unknown channel: %s", channel)
            continue
        added = enqueue_topic(
            f"{channel} | {topic}",
            source="daily_radar",
            idempotency_key=f"daily-radar:{date_key}:{topic}",
        )
        if added:
            queued.add(topic)
            queued_count += 1
    return queued_count


def enqueue_topic(topic_line: str, source: str = "api", idempotency_key: str | None = None):
    """Persist one topic per channel so retries cannot duplicate earlier channel renders."""
    import uuid
    raw = topic_line.strip()
    if not raw:
        return 0
    channel_name = None
    topic = raw
    if "|" in raw:
        channel_name, topic = [part.strip() for part in raw.split("|", 1)]
        if not channel_name or not topic:
            raise ValueError("queue lines must be 'channel | topic' or 'topic'")
    if classify_shorts_topic(topic)["content_category"] == "public_interest":
        raise ValueError("public_interest_topic_not_supported_for_shorts")
    db = get_db()
    try:
        # Serialize the active-topic check and insert to prevent concurrent double-enqueue.
        db.execute("BEGIN IMMEDIATE")
        if channel_name is None:
            channels = [row["name"] for row in db.execute("SELECT name FROM channels ORDER BY id")]
            if not channels:
                raise RuntimeError("No channels are configured")
        else:
            channels = [channel_name]
        now = int(time.time())
        stamp = datetime.now().isoformat(timespec="seconds")
        added = 0
        for name in channels:
            # Repeated UI clicks must not create concurrent copies of the same channel/topic.
            active = db.execute(
                """SELECT 1 FROM topic_queue
                   WHERE channel_name=? AND topic=? AND status IN ('pending', 'running')
                   LIMIT 1""",
                (name, topic),
            ).fetchone()
            if active:
                continue
            key = f"{idempotency_key or uuid.uuid4().hex}:{name}"
            cur = db.execute(
                """INSERT OR IGNORE INTO topic_queue
                   (idempotency_key, channel_name, topic, source, status, attempts,
                    available_at, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'pending', 0, ?, ?, ?)""",
                (key, name, topic, source, now, stamp, stamp),
            )
            added += max(0, cur.rowcount)
        db.commit()
        if added:
            record_event("queue.enqueued", entity_type="topic_queue",
                         payload={"source": source, "channel_count": added})
        return added
    finally:
        db.close()

def claim_next_topic(lease_seconds: int = 900):
    """Atomically claim one pending or expired lease so concurrent workers cannot double-run it."""
    now = int(time.time())
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            """UPDATE pipeline_jobs SET stage='재제작 실패'
               WHERE stage='재제작 대기' AND id IN (
                   SELECT target_job_id FROM topic_queue
                   WHERE status='running' AND lease_until < ? AND attempts >= 3
                     AND target_job_id IS NOT NULL
               )""",
            (now,),
        )
        db.execute(
            """UPDATE topic_queue SET status='failed', lease_until=NULL, lease_token=NULL,
               last_error=COALESCE(last_error, 'Worker lease expired after maximum attempts'),
               updated_at=?
               WHERE status='running' AND lease_until < ? AND attempts >= 3""",
            (datetime.now().isoformat(timespec="seconds"), now),
        )
        row = db.execute(
            """SELECT * FROM topic_queue
               WHERE available_at <= ? AND attempts < 3
                 AND (status='pending' OR (status='running' AND lease_until < ?))
               ORDER BY id LIMIT 1""",
            (now, now),
        ).fetchone()
        if not row:
            db.commit()
            return None
        lease_token = secrets.token_urlsafe(24)
        db.execute(
            """UPDATE topic_queue SET status='running', attempts=attempts+1,
               lease_until=?, lease_token=?, updated_at=? WHERE id=?""",
            (now + lease_seconds, lease_token, datetime.now().isoformat(timespec="seconds"), row["id"]),
        )
        claimed = dict(row)
        claimed["attempts"] += 1
        claimed["lease_token"] = lease_token
        db.commit()
        record_event("queue.claimed", entity_type="topic_queue", entity_id=claimed["id"],
                     payload={"channel": claimed["channel_name"], "attempt": claimed["attempts"]})
        return claimed
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

def renew_topic_lease(queue_id: int, lease_token: str, lease_seconds: int = 900) -> bool:
    """Extend a running job only when the caller still owns an unexpired fencing token."""
    if not lease_token or lease_seconds < 1:
        return False
    db = get_db()
    try:
        now = int(time.time())
        cur = db.execute(
            """UPDATE topic_queue SET lease_until=?, updated_at=?
               WHERE id=? AND status='running' AND lease_token=? AND lease_until>?""",
            (now + lease_seconds, datetime.now().isoformat(timespec="seconds"),
             queue_id, lease_token, now),
        )
        db.commit()
        return cur.rowcount == 1
    finally:
        db.close()


def _topic_lease_heartbeat(queue_id: int, lease_token: str, stop_event: threading.Event,
                           lease_seconds: int = 900):
    interval = max(1, lease_seconds // 3)
    while not stop_event.wait(interval):
        try:
            if not renew_topic_lease(queue_id, lease_token, lease_seconds):
                logger.warning("Queue lease ownership lost for item %s", queue_id)
                return
        except Exception:
            logger.exception("Could not renew queue lease for item %s", queue_id)


def finish_topic(queue_id: int, lease_token: str, error: str | None = None, max_attempts: int = 3):
    """Finish only the current lease owner; stale workers cannot overwrite a newer attempt."""
    if not lease_token:
        return False
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT attempts, topic, source, target_job_id FROM topic_queue WHERE id=? AND status='running' AND lease_token=? AND lease_until>?",
            (queue_id, lease_token, int(time.time())),
        ).fetchone()
        if not row:
            db.rollback()
            return False
        now = int(time.time())
        stamp = datetime.now().isoformat(timespec="seconds")
        if error is None:
            db.execute(
                "UPDATE topic_queue SET status='completed', lease_until=NULL, lease_token=NULL, last_error=NULL, updated_at=? WHERE id=? AND lease_token=?",
                (stamp, queue_id, lease_token),
            )
        elif row["attempts"] >= max_attempts:
            db.execute(
                "UPDATE topic_queue SET status='failed', lease_until=NULL, lease_token=NULL, last_error=?, updated_at=? WHERE id=? AND lease_token=?",
                (error[:2000], stamp, queue_id, lease_token),
            )
            if row["target_job_id"] is not None:
                db.execute(
                    "UPDATE pipeline_jobs SET stage='재제작 실패' WHERE id=? AND stage='재제작 대기'",
                    (row["target_job_id"],),
                )
        else:
            delay = min(3600, 30 * (2 ** max(0, row["attempts"] - 1)))
            db.execute(
                """UPDATE topic_queue SET status='pending', lease_until=NULL, lease_token=NULL,
                   available_at=?, last_error=?, updated_at=? WHERE id=? AND lease_token=?""",
                (now + delay, error[:2000], stamp, queue_id, lease_token),
            )
        if error is None and row["source"] == "daily_radar":
            db.execute(
                "INSERT OR IGNORE INTO auto_produced_topics (topic, created_at) VALUES (?, ?)",
                (row["topic"], stamp),
            )
        db.commit()
        if error is None:
            event_type = "queue.completed"
            payload = {"status": "completed"}
        elif row["attempts"] >= max_attempts:
            event_type = "queue.failed"
            payload = {"status": "failed", "error_type": "processing_error"}
        else:
            event_type = "queue.retry_scheduled"
            payload = {"status": "pending", "attempt": row["attempts"]}
        record_event(event_type, entity_type="topic_queue", entity_id=queue_id, payload=payload)
        if error is not None and row["attempts"] >= max_attempts and row["target_job_id"] is not None:
            record_event("review.regeneration_failed", entity_type="pipeline_job",
                         entity_id=row["target_job_id"],
                         payload={"queue_id": queue_id, "error_type": "render_error"})
        return True
    finally:
        db.close()

def import_legacy_topics_file():
    """Import the legacy OneDrive topics.txt without losing content on worker crashes."""
    path = "topics.txt"
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as handle:
        snapshot = handle.read()
    lines = [line.strip() for line in snapshot.splitlines() if line.strip()]
    if not lines:
        return
    import hashlib
    digest = hashlib.sha256(snapshot.encode("utf-8")).hexdigest()
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        stamp = datetime.now().isoformat(timespec="seconds")
        channels = [row["name"] for row in db.execute("SELECT name FROM channels ORDER BY id")]
        added = 0
        rejected_public_interest = 0
        for index, line in enumerate(lines):
            key = hashlib.sha256(f"{digest}:{index}:{line}".encode("utf-8")).hexdigest()
            channel_name, topic = (line.split("|", 1) if "|" in line else (None, line))
            channel_name = channel_name.strip() if channel_name else None
            topic = topic.strip()
            if classify_shorts_topic(topic)["content_category"] == "public_interest":
                rejected_public_interest += 1
                continue
            targets = [channel_name] if channel_name else channels
            for target in targets:
                if topic and target:
                    cursor = db.execute(
                        """INSERT OR IGNORE INTO topic_queue
                           (idempotency_key, channel_name, topic, source, status, attempts,
                            available_at, created_at, updated_at)
                           VALUES (?, ?, ?, 'topics.txt', 'pending', 0, ?, ?, ?)""",
                        (f"{key}:{target}", target, topic, int(time.time()), stamp, stamp),
                    )
                    added += max(0, cursor.rowcount)
        db.commit()
        if added or rejected_public_interest:
            record_event(
                "queue.imported",
                entity_type="topic_queue",
                payload={
                    "source": "topics.txt",
                    "queued_count": added,
                    "rejected_public_interest_count": rejected_public_interest,
                },
            )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    # Clear only if no external edit occurred after the snapshot was read.
    with open(path, "r", encoding="utf-8") as handle:
        current = handle.read()
    if current == snapshot:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("")

def configured_queue_worker_count():
    """Bound local render concurrency to protect CPU/memory while allowing parallel jobs."""
    try:
        requested = int(os.getenv("NEXUS_QUEUE_WORKERS", "1"))
    except (TypeError, ValueError):
        requested = 1
    return max(1, min(requested, 4))


def watch_legacy_topics_loop():
    """Keep the legacy OneDrive text-file bridge single-writer and separate from render workers."""
    while True:
        try:
            import_legacy_topics_file()
        except Exception:
            logger.exception("Legacy topics bridge failed")
        time.sleep(5)


def watch_topics_loop(worker_id: int = 1):
    """One durable queue consumer; SQLite leases fence competing worker threads/instances."""
    logger.info("Queue worker %s started", worker_id)
    while True:
        item = None
        try:
            item = claim_next_topic()
            if item:
                db = get_db()
                try:
                    channel = db.execute("SELECT * FROM channels WHERE name=?", (item["channel_name"],)).fetchone()
                    if not channel:
                        raise ValueError(f"Unknown channel: {item['channel_name']}")
                    heartbeat_stop = threading.Event()
                    heartbeat = threading.Thread(
                        target=_topic_lease_heartbeat,
                        args=(item["id"], item["lease_token"], heartbeat_stop),
                        daemon=True,
                    )
                    heartbeat.start()
                    try:
                        run_make_video(channel["name"], channel["persona"], item["topic"],
                           queue_id=item["id"], lease_token=item["lease_token"],
                           script_override=item.get("script_override"),
                           title_override=item.get("title_override"),
                           target_job_id=item.get("target_job_id"))
                    finally:
                        heartbeat_stop.set()
                        heartbeat.join(timeout=2)
                finally:
                    db.close()
        except Exception as exc:
            logger.exception("Topic queue worker %s failed", worker_id)
            if "item" in locals() and item:
                try:
                    finish_topic(item["id"], item["lease_token"], str(exc))
                except Exception:
                    logger.exception("Could not update failed queue item")
        time.sleep(2)


def claim_daily_schedule(schedule_key: str, lease_seconds: int = 21600, max_attempts: int = 3):
    """Persistently claim one daily production run and return its fencing token."""
    now = int(time.time())
    stamp = datetime.now().isoformat(timespec="seconds")
    lease_token = secrets.token_urlsafe(24)
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM scheduler_runs WHERE schedule_key=?", (schedule_key,)).fetchone()
        if row and row["status"] == "completed":
            db.commit()
            return None
        if row and row["status"] == "running" and row["lease_until"] and row["lease_until"] > now:
            db.commit()
            return None
        if row and row["attempts"] >= max_attempts:
            db.execute(
                "UPDATE scheduler_runs SET status='failed', lease_until=NULL, lease_token=NULL, updated_at=? WHERE schedule_key=?",
                (stamp, schedule_key),
            )
            db.commit()
            return None
        if row:
            db.execute(
                """UPDATE scheduler_runs SET status='running', attempts=attempts+1,
                   lease_until=?, lease_token=?, last_error=NULL, updated_at=? WHERE schedule_key=?""",
                (now + lease_seconds, lease_token, stamp, schedule_key),
            )
        else:
            db.execute(
                """INSERT INTO scheduler_runs
                   (schedule_key, status, attempts, lease_until, lease_token, created_at, updated_at)
                   VALUES (?, 'running', 1, ?, ?, ?, ?)""",
                (schedule_key, now + lease_seconds, lease_token, stamp, stamp),
            )
        db.commit()
        record_event("scheduler.started", entity_type="scheduler_run", entity_id=schedule_key,
                     payload={"attempt": (row["attempts"] + 1) if row else 1})
        return lease_token
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

def finish_daily_schedule(schedule_key: str, lease_token: str, error: str | None = None):
    """Finish only the currently leased scheduler attempt."""
    if not lease_token:
        return False
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT attempts FROM scheduler_runs WHERE schedule_key=? AND status='running' AND lease_token=? AND lease_until>?",
            (schedule_key, lease_token, int(time.time())),
        ).fetchone()
        if not row:
            db.rollback()
            return False
        stamp = datetime.now().isoformat(timespec="seconds")
        if error is None:
            db.execute(
                "UPDATE scheduler_runs SET status='completed', lease_until=NULL, lease_token=NULL, last_error=NULL, updated_at=? WHERE schedule_key=? AND lease_token=?",
                (stamp, schedule_key, lease_token),
            )
        else:
            db.execute(
                "UPDATE scheduler_runs SET status='failed', lease_until=NULL, lease_token=NULL, last_error=?, updated_at=? WHERE schedule_key=? AND lease_token=?",
                (error[:2000], stamp, schedule_key, lease_token),
            )
        db.commit()
        record_event("scheduler.failed" if error else "scheduler.completed",
                     entity_type="scheduler_run", entity_id=schedule_key,
                     payload={"error_type": "scheduler_error"} if error else {"status": "completed"})
        return True
    finally:
        db.close()

def auto_radar_and_scheduler_loop():
    time.sleep(5)
    while True:
        try:
            trend_radar.scan_global_trends("daily")
            trend_radar.scan_global_trends("weekly")
            now = datetime.now()
            today_str = now.strftime("%Y-%m-%d")
            schedule_token = claim_daily_schedule(today_str) if AUTO_PRODUCE_ENABLED and now.hour >= 8 else None
            if schedule_token:
                try:
                    auto_produce_top_trends(count=3)
                    finish_daily_schedule(today_str, schedule_token)
                except Exception as exc:
                    finish_daily_schedule(today_str, schedule_token, str(exc))
                    raise
        except Exception:
            logger.exception("Radar scheduler failed")
        time.sleep(RADAR_INTERVAL_SEC)

@app.on_event("startup")
def startup_event():
    if is_hosted_auth_enabled():
        logger.warning("Hosted auth is enabled; local SQLite initialization, queue workers, and radar scheduler are disabled.")
        return
    init_app_db()
    recovery = reconcile_pending_delivery_sessions()
    logger.info(
        "Delivery-session startup reconciliation checked=%s invalidated=%s",
        recovery["checked"], recovery["invalidated"],
    )
    stuck_uploads = reconcile_stale_uploads()
    if stuck_uploads:
        logger.warning(
            "Interrupted upload claims quarantined for operator review ids=%s", stuck_uploads,
        )
    radar_db = trend_radar.init_radar_db()
    radar_db.close()
    threading.Thread(
        target=watch_legacy_topics_loop, daemon=True, name="nexus-legacy-topics-bridge"
    ).start()
    worker_count = configured_queue_worker_count()
    for worker_id in range(1, worker_count + 1):
        threading.Thread(
            target=watch_topics_loop, args=(worker_id,), daemon=True,
            name=f"nexus-queue-worker-{worker_id}",
        ).start()
    logger.info("Started %s durable queue worker(s)", worker_count)
    threading.Thread(
        target=auto_radar_and_scheduler_loop, daemon=True, name="nexus-radar-scheduler"
    ).start()

class LoginReq(BaseModel):
    password: str

class CreateReq(BaseModel):
    channel_name: str
    topic: str

class QueueReq(BaseModel):
    topics_text: str

class BulkDelReq(BaseModel):
    job_ids: list[int]

class UpdateJobReq(BaseModel):
    title: str
    script: str

class RejectReq(BaseModel):
    note: str = ""

class DeliverySessionCreateReq(BaseModel):
    job_id: int = Field(gt=0)
    platform: str = Field(min_length=1, max_length=64)
    destination_id: str = Field(min_length=1, max_length=256)

@app.get("/")
def serve_home():
    # Resolve UI files relative to this module, not the process working directory.
    # Hosted runtimes and local test runners may start from different directories;
    # resolve page assets relative to this module.
    app_dir = Path(__file__).resolve().parent
    # Hosted SaaS users enter through the Supabase-authenticated workspace UI.
    # The legacy single-operator dashboard remains available only in local mode.
    if is_hosted_auth_enabled():
        workspace_page = app_dir / "workspace.html"
        if workspace_page.is_file():
            return FileResponse(str(workspace_page), media_type="text/html; charset=utf-8")
        return RedirectResponse(url="/signup", status_code=307)
    legacy_page = app_dir / "index.html"
    if legacy_page.is_file():
        return FileResponse(str(legacy_page))
    return {"status": "OK"}

@app.get("/healthz")
def healthz():
    """Return process liveness without exposing configuration or account state."""
    return {"status": "ok"}


@app.get("/api/health")
def api_health():
    """Return hosted API liveness without exposing configuration or account state."""
    return {"status": "ok"}


@app.get("/api/session/status")
def session_status(request: Request):
    required = auth_is_required()
    authenticated = (not required) or verify_session_cookie(request.cookies.get(SESSION_COOKIE_NAME))
    return {"configured": auth_is_configured(), "authenticated": authenticated, "required": required}

def session_cookie_is_secure(request: Request) -> bool:
    """Use Secure cookies automatically on HTTPS while preserving local HTTP development."""
    configured = os.getenv("NEXUS_COOKIE_SECURE", "auto").strip().lower()
    if configured == "auto":
        return request.url.scheme == "https"
    return configured in ("1", "true", "yes", "on")


@app.post("/api/session/login")
def session_login(req: LoginReq, request: Request):
    if not auth_is_configured():
        raise HTTPException(status_code=503, detail="서버 설정에 NEXUS_API_PASSWORD(12자 이상)와 NEXUS_SESSION_SECRET(32자 이상)을 지정해야 합니다.")
    if not hmac.compare_digest(req.password, API_PASSWORD):
        raise HTTPException(status_code=401, detail="비밀번호가 올바르지 않습니다.")
    response = JSONResponse({"ok": True})
    response.set_cookie(key=SESSION_COOKIE_NAME, value=create_session_cookie(), max_age=SESSION_TTL_SECONDS, httponly=True, secure=session_cookie_is_secure(request), samesite="strict", path="/")
    return response

@app.post("/api/session/logout")
def session_logout(request: Request):
    response = JSONResponse({"ok": True})
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/", httponly=True, secure=session_cookie_is_secure(request), samesite="strict")
    return response
@app.get("/api/events")
def get_events(limit: int = 50, event_type: str | None = None):
    if limit < 1 or limit > 200:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 200")
    return {"items": list_events(limit=limit, event_type=event_type)}

@app.get("/api/analytics/summary")
def analytics_summary(refresh: bool = False):
    db = get_db()
    try:
        total_jobs = db.execute("SELECT COUNT(*) FROM pipeline_jobs").fetchone()[0]
        channel_names = [row[0] for row in db.execute("SELECT name FROM channels ORDER BY name").fetchall()]
        by_stage = {
            row[0]: row[1] for row in db.execute(
                "SELECT stage, COUNT(*) FROM pipeline_jobs GROUP BY stage"
            ).fetchall()
        }
        by_channel = [
            dict(row) for row in db.execute(
                """SELECT channel_name, COUNT(*) AS jobs_total,
                          SUM(CASE WHEN stage='최종컨펌 대기' THEN 1 ELSE 0 END) AS review_pending,
                          SUM(CASE WHEN stage='업로드 완료(비공개)' THEN 1 ELSE 0 END) AS uploaded_private,
                          SUM(CASE WHEN youtube_video_id IS NOT NULL AND youtube_video_id != '' THEN 1 ELSE 0 END) AS provider_video_ids
                   FROM pipeline_jobs GROUP BY channel_name ORDER BY jobs_total DESC, channel_name"""
            ).fetchall()
        ]
        publishing = {
            "private_uploads": by_stage.get("업로드 완료(비공개)", 0),
            "upload_in_progress": by_stage.get("업로드 진행 중", 0),
            "privacy_unverified": by_stage.get("업로드 상태 확인 필요", 0),
            "regeneration_pending": by_stage.get("재제작 대기", 0),
            "regeneration_failed": by_stage.get("재제작 실패", 0),
        }
    finally:
        db.close()
    daily_scan = trend_radar.get_scan_status("daily")
    weekly_scan = trend_radar.get_scan_status("weekly")
    source_health = trend_radar.get_source_health()
    platform_metrics = youtube_analytics.get_platform_metrics(channel_names, force_refresh=refresh)
    return {
        "production": {"jobs_total": total_jobs, "by_stage": by_stage, "by_channel": by_channel},
        "publishing": publishing,
        "discovery": {
            "daily_scan": daily_scan,
            "weekly_scan": weekly_scan,
            "source_health": source_health,
            "global_ranking_available": False,
        },
        "platform_metrics": platform_metrics,
    }


@app.get("/api/ops/metrics")
def ops_metrics():
    return get_ops_metrics()

@app.get("/api/overview")
def overview():
    db = get_db()
    try:
        chs = [dict(r) for r in db.execute("SELECT * FROM channels").fetchall()]
        jobs = [dict(r) for r in db.execute("SELECT * FROM pipeline_jobs ORDER BY id DESC").fetchall()]
    finally:
        db.close()
    queue_db = get_db()
    try:
        pending = queue_db.execute(
            "SELECT channel_name, topic FROM topic_queue WHERE status IN ('pending','running') ORDER BY id"
        ).fetchall()
    finally:
        queue_db.close()
    q_txt = "\n".join(
        (f"{row['channel_name']} | " if row["channel_name"] else "") + row["topic"]
        for row in pending
    )
    return {"channels": chs, "jobs": jobs, "topics_text": q_txt, "auto_produce": AUTO_PRODUCE_ENABLED,
            "queue_pending": len(pending)}

@app.get("/api/radar/{period}")
def get_radar(period: str = "daily"):
    if period not in ("daily", "weekly"):
        raise HTTPException(status_code=400, detail="period must be daily or weekly")
    conn = trend_radar.init_radar_db()
    conn.row_factory = sqlite3.Row
    try:
        rows = [dict(r) for r in conn.execute(
            """SELECT * FROM trend_recommendations WHERE period_type=?
               ORDER BY region, source_name, source_rank""",
            (period,),
        ).fetchall()]
    finally:
        conn.close()
    scan = trend_radar.get_scan_status(period)
    source_health = trend_radar.get_source_health()
    source_summary = (scan or {}).get("source_summary") or {}
    for row in rows:
        source_state = source_summary.get(row.get("source_name"), {})
        row["source_status"] = source_state.get("status", "unknown")
        row["source_error"] = source_state.get("error")
        row["source_is_stale"] = row["source_status"] != "success"
        source_name = str(row.get("source_name") or "")
        is_youtube_performance_feed = source_name.casefold().startswith("youtube mostpopular")
        # The radar table is the persisted discovery boundary. Enrich its API
        # response here so consumers receive the same interest/safety contract
        # as the live discovery adapter, without requiring a schema migration.
        row.update(classify_shorts_topic(
            row.get("topic"),
            has_video_performance_evidence=is_youtube_performance_feed,
            video_format_verified=False,
        ))
    data_status = "not_scanned" if not scan else (
        "fresh" if scan["status"] == "success" else ("partial" if scan["status"] == "partial" else "stale")
    )
    return {
        "period": period,
        "items": rows,
        "scan": scan,
        "source_health": source_health,
        "data_status": data_status,
        "global_ranking_available": False,
        "ranking_note": "Source-local order only; cross-source popularity is not comparable.",
    }

@app.post("/api/radar/scan/{period}")
def run_radar_scan(period: str = "daily"):
    if period not in ("daily", "weekly"):
        raise HTTPException(status_code=400, detail="period must be daily or weekly")
    items = trend_radar.scan_global_trends(period)
    scan = trend_radar.get_scan_status(period)
    return {
        "ok": bool(scan and scan["status"] in ("success", "partial")),
        "fetched_count": len(items),
        "scan": scan,
        "msg": f"Discovery scan finished: {len(items)} source-attributed items",
    }

def _require_loopback_identity_review(request: Request):
    host = getattr(getattr(request, "client", None), "host", "")
    if host not in {"127.0.0.1", "::1"}:
        raise HTTPException(status_code=403, detail="Identity candidate review is available only from the local machine")


@app.get("/api/radar/identity-candidates")
def get_radar_identity_candidates(request: Request, status: str = "pending_human_review", limit: int = 100):
    _require_loopback_identity_review(request)
    if status not in ("pending_human_review", "approved", "rejected", "all"):
        raise HTTPException(status_code=400, detail="Invalid candidate review status")
    try:
        candidates = trend_radar.get_identity_candidates(status=status, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"items": candidates, "count": len(candidates), "review_required": True}


@app.post("/api/radar/identity-candidates/{candidate_id}/review")
def review_radar_identity_candidate(candidate_id: str, req: RadarIdentityCandidateReviewReq, request: Request):
    _require_loopback_identity_review(request)
    try:
        result = trend_radar.review_identity_candidate(
            candidate_id=candidate_id,
            decision=req.decision,
            reviewer_id=req.reviewer_id,
            review_note=req.review_note,
            canonical_topic_id=req.canonical_topic_id,
            canonical_topic_label=req.canonical_topic_label,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "result": result}


@app.post("/api/radar/auto-produce-now")
def trigger_auto_produce(bg: BackgroundTasks):
    # Keep the legacy manual shortcut closed too: it has no durable approval ID.
    return {"ok": False, "enabled": False, "msg": "사람의 트렌드 승인을 거친 뒤 제작을 시작해야 합니다."}

@app.post("/api/radar/toggle-auto/{enabled}")
def toggle_auto_produce(enabled: int):
    global AUTO_PRODUCE_ENABLED
    # Do not allow this legacy setting endpoint to reopen the approval bypass.
    AUTO_PRODUCE_ENABLED = False
    return {"ok": True, "enabled": False, "msg": "사람의 트렌드 승인 연결 전까지 자동 제작은 비활성화됩니다."}

@app.post("/api/radar/interval/{minutes}")
def set_radar_interval(minutes: int):
    global RADAR_INTERVAL_SEC
    if minutes < 1 or minutes > 1440:
        raise HTTPException(status_code=400, detail="minutes must be between 1 and 1440")
    RADAR_INTERVAL_SEC = minutes * 60
    return {"ok": True, "msg": f"자동 수집 주기가 {minutes}분으로 변경되었습니다."}

@app.post("/api/create")
def create_single(req: CreateReq):
    if not req.channel_name.strip() or not req.topic.strip():
        raise HTTPException(status_code=400, detail="channel_name and topic are required")
    db = get_db()
    try:
        ch = db.execute("SELECT * FROM channels WHERE name=?", (req.channel_name,)).fetchone()
    finally:
        db.close()
    if not ch:
        raise HTTPException(status_code=404, detail="Unknown channel")
    if classify_shorts_topic(req.topic)["content_category"] == "public_interest":
        raise HTTPException(status_code=400, detail="public_interest_topic_not_supported_for_shorts")
    queued = enqueue_topic(f"{req.channel_name} | {req.topic}", source="api_create")
    return {"ok": True, "queued": queued, "msg": f"[{req.channel_name}] 제작 요청을 내구성 큐에 등록했습니다."}

@app.post("/api/create-all")
def create_all():
    # This legacy bulk shortcut invents a generic topic for every channel and
    # has no durable per-trend approval record. Keep it closed so it cannot
    # bypass the mandatory first human approval gate.
    return {
        "ok": False,
        "enabled": False,
        "queued": 0,
        "msg": "각 트렌드의 첫 사람 승인 후 제작을 시작해야 합니다.",
    }

@app.post("/api/queue")
def save_queue(req: QueueReq):
    topics_text = req.topics_text or ""
    if len(topics_text) > 20000:
        raise HTTPException(status_code=413, detail="Queue payload exceeds 20,000 characters")
    lines = [line.strip() for line in topics_text.splitlines() if line.strip()]
    if len(lines) > 100:
        raise HTTPException(status_code=400, detail="A single queue request may contain at most 100 topics")
    db = get_db()
    try:
        known_channels = {row["name"] for row in db.execute("SELECT name FROM channels")}
    finally:
        db.close()
    for line in lines:
        if "|" in line:
            channel_name, topic = [part.strip() for part in line.split("|", 1)]
            if not channel_name or not topic:
                raise HTTPException(status_code=400, detail="Queue lines must be 'channel | topic' or 'topic'")
            if channel_name not in known_channels:
                raise HTTPException(status_code=400, detail=f"Unknown channel: {channel_name}")
        if len(line) > 2000:
            raise HTTPException(status_code=400, detail="Each topic must be 2,000 characters or fewer")
        topic = line.split("|", 1)[1].strip() if "|" in line else line
        if classify_shorts_topic(topic)["content_category"] == "public_interest":
            raise HTTPException(status_code=400, detail="public_interest_topic_not_supported_for_shorts")
    try:
        added = sum(enqueue_topic(line, source="api") for line in lines)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "queued": added, "msg": f"{added}건을 채널별 내구성 제작 큐에 등록했습니다."}

def _upload_result_metadata(ok: bool, message: str):
    """Extract only the provider-confirmed video ID and privacy state from the upload adapter result."""
    parsed = parse_upload_result(message)
    video_id = parsed["video_id"]
    if ok:
        return video_id, ("private" if video_id else "unknown")
    if parsed["outcome"] == "uncertain" or parsed["privacy_unverified"]:
        return video_id, parsed["privacy_status"] or "unknown"
    return None, None



def _sha256_file(path: str) -> str | None:
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as media:
            for chunk in iter(lambda: media.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError:
        return None
    return digest.hexdigest()


def reconcile_pending_delivery_sessions():
    """Invalidate local plans when their job or immutable media no longer exists."""
    db = get_db()
    checked = 0
    invalidated = 0
    try:
        output_root = os.path.realpath("output")
        cursor = None
        while True:
            page = list_delivery_sessions(db, state="planned", limit=100, cursor=cursor)
            for session in page["items"]:
                checked += 1
                try:
                    job_id = int(session["job_id"])
                except (TypeError, ValueError):
                    job_id = -1
                job = db.execute(
                    "SELECT video_path FROM pipeline_jobs WHERE id=?", (job_id,)
                ).fetchone() if job_id > 0 else None
                media_path = os.path.realpath(job["video_path"]) if job else ""
                try:
                    inside_output = bool(media_path) and os.path.commonpath(
                        [output_root, media_path]
                    ) == output_root
                except ValueError:
                    inside_output = False
                actual_sha256 = (
                    _sha256_file(media_path)
                    if inside_output and os.path.isfile(media_path) else None
                )
                if actual_sha256 and hmac.compare_digest(session["media_sha256"], actual_sha256):
                    continue
                failed = advance_delivery_session(
                    session, "failed",
                    evidence="startup_reconciliation_job_or_media_missing_or_changed",
                    error_code="media_missing_or_changed",
                )
                update_delivery_session(db, failed, expected_state="planned")
                invalidated += 1
                record_event(
                    "delivery.plan_invalidated", entity_type="pipeline_job",
                    entity_id=job_id if job_id > 0 else None,
                    payload={"reason": "media_missing_or_changed"},
                )
            cursor = page["next_cursor"]
            if not cursor:
                break
        return {"checked": checked, "invalidated": invalidated}
    finally:
        db.close()


def reconcile_stale_uploads():
    """Quarantine upload claims that a restarted local app can no longer own.

    A local upload that was interrupted leaves the job in ``업로드 진행 중``
    forever, which blocks both upload and delete. Recovery moves it to
    ``업로드 상태 확인 필요`` so an operator checks the provider first: the job is
    never re-uploaded automatically and never deleted.
    """
    db = get_db()
    try:
        recovered = recover_stale_uploads(db)
        db.commit()
    finally:
        db.close()
    for job_id in recovered:
        record_event(
            "upload.stuck_claim_quarantined", entity_type="pipeline_job",
            entity_id=job_id,
            payload={"reason": "stale_upload_claim", "target_stage": "업로드 상태 확인 필요"},
        )
    return recovered


@app.post("/api/delivery-sessions")
def create_platform_delivery_session(req: DeliverySessionCreateReq):
    """Create an immutable local delivery plan; never contact a provider."""
    allowed_platforms = {
        "YouTube Shorts", "TikTok", "Instagram Reels", "Facebook Reels", "LinkedIn"
    }
    platform = (req.platform or "").strip()
    destination_id = (req.destination_id or "").strip()
    if platform not in allowed_platforms or not destination_id:
        raise HTTPException(status_code=400, detail="지원하지 않는 플랫폼 또는 목적지 식별자입니다.")
    db = get_db()
    try:
        job = db.execute(
            "SELECT id, stage, video_path FROM pipeline_jobs WHERE id=?", (req.job_id,)
        ).fetchone()
        if not job:
            raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
        if job["stage"] != "최종컨펌 대기":
            raise HTTPException(status_code=409, detail="최종 검수 대기 상태의 작업만 전달 계획을 만들 수 있습니다.")
        output_root = os.path.realpath("output")
        media_path = os.path.realpath(job["video_path"] or "")
        try:
            inside_output = os.path.commonpath([output_root, media_path]) == output_root
        except ValueError:
            inside_output = False
        if not inside_output or not os.path.isfile(media_path):
            raise HTTPException(status_code=400, detail="output 폴더 안의 실제 영상 파일만 계획할 수 있습니다.")
        media_sha256 = _sha256_file(media_path)
        if not media_sha256:
            raise HTTPException(status_code=409, detail="영상 파일 지문을 계산할 수 없어 전달 계획을 차단했습니다.")
        session = new_delivery_session(
            job_id=str(req.job_id), platform=platform,
            destination_id=destination_id, media_sha256=media_sha256,
        )
        try:
            stored = create_delivery_session(db, session)
        except DeliverySessionConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        record_event(
            "delivery.plan_created", entity_type="pipeline_job", entity_id=req.job_id,
            payload={"platform": platform, "state": stored["state"]},
        )
        return {
            "ok": True, "session": stored,
            "network_request_performed": False,
            "upload_authorized": False, "publish_authorized": False,
        }
    finally:
        db.close()


@app.get("/api/delivery-sessions")
def list_platform_delivery_sessions(
    state: str | None = None, limit: int = 50, cursor: str | None = None
):
    """Return one bounded, authenticated keyset-paginated page of local plans."""
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=400, detail="limit은 1~100 범위여야 합니다.")
    db = get_db()
    try:
        try:
            page = list_delivery_sessions(db, state=state, limit=limit, cursor=cursor)
        except ValueError as exc:
            raise HTTPException(
                status_code=400, detail="유효하지 않은 전달 세션 필터 또는 커서입니다."
            ) from exc
        return {
            "items": page["items"], "count": len(page["items"]),
            "state_filter": state, "limit": limit,
            "next_cursor": page["next_cursor"],
            "network_request_performed": False,
            "upload_authorized": False, "publish_authorized": False,
        }
    finally:
        db.close()


@app.get("/api/delivery-sessions/summary")
def summarize_platform_delivery_sessions():
    """Return read-only aggregate counts for every local delivery state."""
    db = get_db()
    try:
        counts = count_delivery_sessions_by_state(db)
        return {
            "counts_by_state": counts, "total": sum(counts.values()),
            "network_request_performed": False,
            "upload_authorized": False, "publish_authorized": False,
        }
    finally:
        db.close()


@app.get("/api/delivery-sessions/{idempotency_key}")
def read_platform_delivery_session(idempotency_key: str):
    if len(idempotency_key) != 64 or any(
        char not in "0123456789abcdef" for char in idempotency_key.lower()
    ):
        raise HTTPException(status_code=400, detail="유효하지 않은 전달 세션 키입니다.")
    db = get_db()
    try:
        session = get_delivery_session(db, idempotency_key)
        if session is None:
            raise HTTPException(status_code=404, detail="전달 세션을 찾을 수 없습니다.")
        return {
            "session": session,
            "network_request_performed": False,
            "upload_authorized": False,
            "publish_authorized": False,
        }
    finally:
        db.close()


@app.post("/api/approve/{job_id}")
def approve_job(job_id: int):
    db = get_db()
    try:
        jb = db.execute("SELECT * FROM pipeline_jobs WHERE id=?", (job_id,)).fetchone()
    finally:
        db.close()
    if not jb:
        raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
    if jb["stage"] != "최종컨펌 대기":
        raise HTTPException(status_code=409, detail="이미 처리됐거나 업로드 상태 확인이 필요한 작업입니다.")
    output_root = os.path.realpath("output")
    video_path = os.path.realpath(jb["video_path"])
    try:
        inside_output = os.path.commonpath([output_root, video_path]) == output_root
    except ValueError:
        inside_output = False
    if not inside_output or not os.path.isfile(video_path):
        raise HTTPException(status_code=400, detail="output 폴더 안의 실제 영상 파일만 업로드할 수 있습니다.")
    qa = validate_video(video_path)
    if not qa.get("ok"):
        record_event("upload.blocked_qa", entity_type="pipeline_job", entity_id=job_id,
                     payload={"errors": qa.get("errors", [])})
        raise HTTPException(status_code=409, detail="업로드 직전 영상 품질검사에 실패했습니다.")
    # QA is bound to the inspected bytes: refuse to upload a file that changed
    # after the final quality check (fail closed when the digest is unavailable).
    qa_digest = (qa.get("metadata") or {}).get("sha256")
    if qa_digest:
        current_digest = _sha256_file(video_path)
        if current_digest != qa_digest:
            record_event("upload.blocked_qa", entity_type="pipeline_job", entity_id=job_id,
                         payload={"errors": ["video_file_changed_after_qa"]})
            raise HTTPException(
                status_code=409,
                detail="품질검사 이후 영상 파일이 변경되어 업로드를 차단했습니다. 다시 검수해 주세요.",
            )
    # Coupang propagation: fill issued links into the description; an
    # unresolved placeholder blocks the upload instead of going public.
    done_links = _done_coupang_links_local(f"pipeline-{job_id}", str(job_id))
    try:
        description = _resolve_coupang_placeholders(jb["script"] or "", done_links)
    except PublishReportError as exc:
        _report_executor_outcome(
            _record_local_publish_report,
            post_id=f"pipeline-{job_id}", platform="youtube", status="failed",
            title=jb["title"],
            coupang_links=_extract_coupang_links(jb["script"]),
            error=str(exc),
        )
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db = get_db()
    try:
        if not claim_upload(db, job_id):
            raise HTTPException(status_code=409, detail="다른 요청에서 이미 검수 또는 업로드를 처리하고 있습니다.")
        db.commit()
    finally:
        db.close()
    record_event("review.approved", entity_type="pipeline_job", entity_id=job_id,
                 payload={"channel": jb["channel_name"], "approval_source": "api"})
    ok, msg = yt_uploader.upload_to_youtube(jb["channel_name"], video_path, jb["title"], description)
    privacy_unverified = msg.startswith("UPLOAD_CREATED_PRIVACY_UNVERIFIED:") or msg.startswith("UPLOAD_RESULT_UNCERTAIN:")
    video_id, privacy_status = _upload_result_metadata(ok, msg)
    if ok and (not video_id or privacy_status != "private"):
        ok = False
        privacy_unverified = True
        privacy_status = privacy_status or "unknown"
        msg = f"UPLOAD_CREATED_PRIVACY_UNVERIFIED:{video_id or 'unknown'}:{privacy_status}"
    event_type = "upload.completed" if ok else ("upload.privacy_unverified" if privacy_unverified else "upload.failed")
    record_event(event_type, entity_type="pipeline_job", entity_id=job_id,
                 payload={"channel": jb["channel_name"], "video_id": video_id,
                          "privacy_status": privacy_status})
    db = get_db()
    try:
        db.execute(
            "UPDATE pipeline_jobs SET stage=?, youtube_video_id=?, privacy_status=?, upload_claimed_at=NULL WHERE id=?",
            (upload_result_stage(ok, privacy_unverified), video_id, privacy_status, job_id),
        )
        db.commit()
    finally:
        db.close()
    # Private upload is not publication; record it under its own status.
    if ok:
        _report_executor_outcome(
            _record_local_publish_report,
            post_id=f"pipeline-{job_id}", platform="youtube", status="uploaded_private",
            title=jb["title"], url=f"https://www.youtube.com/watch?v={video_id}",
            coupang_links=_extract_coupang_links(description),
        )
    else:
        _report_executor_outcome(
            _record_local_publish_report,
            post_id=f"pipeline-{job_id}", platform="youtube", status="failed",
            title=jb["title"],
            coupang_links=_extract_coupang_links(description),
            error=("outcome_unknown: " if privacy_unverified else "") + msg[:200],
        )
    return {"ok": ok, "msg": msg, "video_id": video_id, "privacy_status": privacy_status}

@app.post("/api/reject/{job_id}")
def reject_job(job_id: int, req: RejectReq):
    note = (req.note or "").strip()
    if len(note) > 2000:
        raise HTTPException(status_code=400, detail="반려 사유는 2000자 이하여야 합니다.")
    db = get_db()
    try:
        job = db.execute("SELECT stage, channel_name FROM pipeline_jobs WHERE id=?", (job_id,)).fetchone()
        if not job:
            raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
        if job["stage"] != "최종컨펌 대기":
            raise HTTPException(status_code=409, detail="검수 대기 상태의 작업만 반려할 수 있습니다.")
        cur = db.execute("UPDATE pipeline_jobs SET stage='반려(수정 필요)' WHERE id=? AND stage='최종컨펌 대기'", (job_id,))
        if cur.rowcount != 1:
            raise HTTPException(status_code=409, detail="다른 요청에서 이미 검수 또는 업로드를 처리하고 있습니다.")
        db.commit()
    finally:
        db.close()
    record_event("review.rejected", entity_type="pipeline_job", entity_id=job_id,
                 payload={"channel": job["channel_name"], "note": note, "source": "browser_studio"})
    return {"ok": True, "msg": "반려 및 수정 요청이 기록되었습니다."}

def enqueue_job_regeneration(job_id: int, title: str, script: str):
    """Atomically move an editable review job to regeneration and enqueue its exact revision."""
    sentences = split_manual_script(script)
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        job = db.execute(
            "SELECT stage, channel_name FROM pipeline_jobs WHERE id=?", (job_id,)
        ).fetchone()
        if not job:
            raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
        allowed_stages = ("최종컨펌 대기", "반려(수정 필요)", "재제작 실패")
        if job["stage"] not in allowed_stages:
            raise HTTPException(status_code=409, detail="검수 대기, 반려 또는 재제작 실패 상태의 작업만 수정할 수 있습니다.")
        cur = db.execute(
            "UPDATE pipeline_jobs SET stage='재제작 대기' WHERE id=? AND stage=?",
            (job_id, job["stage"]),
        )
        if cur.rowcount != 1:
            raise HTTPException(status_code=409, detail="작업 상태가 변경되어 재제작을 등록하지 못했습니다.")
        stamp = datetime.now().isoformat(timespec="seconds")
        queue_key = f"review-edit:{job_id}:{secrets.token_urlsafe(12)}"
        queued = db.execute(
            """INSERT INTO topic_queue
               (idempotency_key, channel_name, topic, source, status, attempts, available_at,
                title_override, script_override, target_job_id, created_at, updated_at)
               VALUES (?, ?, ?, 'review_regeneration', 'pending', 0, ?, ?, ?, ?, ?, ?)""",
            (queue_key, job["channel_name"], title, int(time.time()), title, script,
             job_id, stamp, stamp),
        )
        queue_id = queued.lastrowid
        db.commit()
        record_event("review.regeneration_queued", entity_type="pipeline_job", entity_id=job_id,
                     payload={"channel": job["channel_name"], "queue_id": queue_id,
                              "sentence_count": len(sentences)})
        return queue_id
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@app.put("/api/jobs/{job_id}")
def update_job(job_id: int, req: UpdateJobReq):
    title = (req.title or "").strip()
    script = (req.script or "").strip()
    title = " ".join(title.split())
    if not title or len(title) > 100:
        raise HTTPException(status_code=400, detail="title must contain 1 to 100 characters")
    if len(script) > 20000:
        raise HTTPException(status_code=400, detail="script exceeds the 20,000 character limit")
    try:
        queue_id = enqueue_job_regeneration(job_id, title, script)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "queued": True, "queue_id": queue_id,
            "msg": "수정한 대본으로 재제작을 등록했습니다. 새 영상의 품질검수 후 다시 최종 승인을 요청합니다."}

@app.post("/api/jobs/bulk-delete")
def bulk_delete_jobs(req: BulkDelReq):
    job_ids = sorted(set(req.job_ids or []))
    if not job_ids:
        return {"ok": False, "deleted": 0, "skipped": 0, "msg": "선택된 항목이 없습니다."}
    if len(job_ids) > 100 or any(job_id < 1 for job_id in job_ids):
        raise HTTPException(status_code=400, detail="Select at most 100 valid job IDs")
    db = get_db()
    try:
        placeholders = ",".join("?" for _ in job_ids)
        cur = db.execute(
            f"DELETE FROM pipeline_jobs WHERE id IN ({placeholders}) AND stage NOT IN ('업로드 진행 중','재제작 대기')",
            job_ids,
        )
        db.commit()
        deleted = cur.rowcount
        skipped = len(job_ids) - deleted
        return {"ok": True, "deleted": deleted, "skipped": skipped,
                "msg": f"{deleted}건 삭제, 진행 중인 작업 {skipped}건은 보호했습니다."}
    finally:
        db.close()

@app.delete("/api/jobs/{job_id}")
def delete_job(job_id: int):
    db = get_db()
    try:
        job = db.execute("SELECT stage FROM pipeline_jobs WHERE id=?", (job_id,)).fetchone()
        if not job:
            raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
        if job["stage"] in ("업로드 진행 중", "재제작 대기"):
            raise HTTPException(status_code=409, detail="업로드 또는 재제작이 진행 중인 작업은 삭제할 수 없습니다.")
        cur = db.execute("DELETE FROM pipeline_jobs WHERE id=? AND stage NOT IN ('업로드 진행 중','재제작 대기')", (job_id,))
        db.commit()
        if cur.rowcount != 1:
            raise HTTPException(status_code=409, detail="작업 상태가 변경되어 삭제하지 못했습니다.")
        return {"ok": True, "msg": "삭제 완료"}
    finally:
        db.close()

_GDELT_DOC_CLIENT = None
_GDELT_DOC_CLIENT_LOCK = threading.Lock()


def _get_gdelt_doc_client():
    """Return one process-local paced client so concurrent workspace requests share its limit."""
    global _GDELT_DOC_CLIENT
    with _GDELT_DOC_CLIENT_LOCK:
        if _GDELT_DOC_CLIENT is None:
            from gdelt_doc import GDELTDocClient
            _GDELT_DOC_CLIENT = GDELTDocClient()
        return _GDELT_DOC_CLIENT


@app.get("/api/hosted/workspaces/{workspace_id}/intelligence/news-evidence")
def hosted_workspace_gdelt_news_evidence(
    workspace_id: str, request: Request, query: str, timespan: str = "24h", limit: int = 20
):
    """Fetch optional, user-requested GDELT article evidence without persisting it."""
    _validate_workspace_id(workspace_id)
    if os.getenv("NEXUS_GDELT_EVIDENCE_ENABLED", "false").strip().lower() not in {"1", "true", "yes", "on"}:
        raise HTTPException(status_code=404, detail="GDELT evidence lookup is disabled")
    if not query.strip() or len(query) > 500:
        raise HTTPException(status_code=422, detail="query must contain 1 to 500 characters")
    if limit < 1 or limit > 50:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 50")
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        from gdelt_doc import GDELTDocError
        try:
            items = _get_gdelt_doc_client().search_articles(
                query, timespan=timespan, max_records=limit
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except GDELTDocError as exc:
            raise HTTPException(status_code=502, detail="GDELT returned an unusable response") from exc
        except Exception as exc:
            # Provider/network exceptions are deliberately not exposed to clients.
            import requests
            if isinstance(exc, requests.RequestException):
                raise HTTPException(status_code=502, detail="GDELT evidence provider is temporarily unavailable") from exc
            raise
        return {
            "provider": "GDELT DOC 2.0",
            "scope": "selected_topic_external_news_evidence",
            "query": query.strip(),
            "timespan": timespan,
            "count": len(items),
            "items": items,
            "persisted": False,
            "causal_propagation_claimed": False,
        }
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/intelligence/naver-datalab")
def hosted_workspace_naver_datalab_trends(
    workspace_id: str, request: Request, payload: NaverDataLabTrendRequest
):
    """Run an explicitly enabled NAVER query for a verified workspace member.

    Provider ratios are returned only to the caller and are never persisted or cached.
    A durable service-role monthly budget reservation must succeed before any request.
    """
    _validate_workspace_id(workspace_id)
    if os.getenv("NEXUS_NAVER_DATALAB_ENABLED", "false").strip().lower() not in {"1", "true", "yes", "on"}:
        raise HTTPException(status_code=404, detail="NAVER DataLab lookup is disabled")
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        from naver_datalab import NaverDataLabError, fetch_naver_datalab_trends_with_supabase_budget
        try:
            return fetch_naver_datalab_trends_with_supabase_budget(
                payload.keyword_groups,
                start_date=payload.start_date.isoformat(),
                end_date=payload.end_date.isoformat(),
                time_unit=payload.time_unit,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except NaverDataLabError as exc:
            message = str(exc)
            if "disabled" in message.lower():
                raise HTTPException(status_code=404, detail="NAVER DataLab lookup is disabled") from exc
            if "credentials" in message.lower():
                raise HTTPException(status_code=503, detail="NAVER API HUB credentials are not configured") from exc
            raise HTTPException(status_code=503, detail="NAVER DataLab request could not be completed safely") from exc
        except Exception as exc:
            # In particular, a missing/unavailable durable budget RPC fails closed.
            raise HTTPException(status_code=503, detail="NAVER monthly request budget is unavailable") from exc
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


_HOSTED_TREND_SNAPSHOT_CACHE = {}
_HOSTED_TREND_SNAPSHOT_CACHE_LOCK = threading.Lock()
_HOSTED_TREND_SNAPSHOT_CACHE_TTL_SECONDS = 20
_HOSTED_TREND_SNAPSHOT_CACHE_MAX_ENTRIES = 256
_GLOBAL_FIRST_CACHE = {}
_GLOBAL_FIRST_CACHE_LOCK = threading.Lock()
_GLOBAL_FIRST_CACHE_TTL_SECONDS = 300
_GLOBAL_FIRST_CACHE_MAX_ENTRIES = 64


def _cached_hosted_global_first(client, workspace_id: str, *, days: int, min_markets: int,
                                limit: int, include_auto_music: bool) -> dict:
    """Cache the observation-window aggregation per workspace and parameter set."""
    now = time.monotonic()
    cache_key = (str(workspace_id), int(days), int(min_markets), int(limit), bool(include_auto_music))
    with _GLOBAL_FIRST_CACHE_LOCK:
        cached = _GLOBAL_FIRST_CACHE.get(cache_key)
        if cached and now - cached[0] < _GLOBAL_FIRST_CACHE_TTL_SECONDS:
            return copy.deepcopy(cached[1])
    result = read_global_first(
        client, days=days, min_markets=min_markets, limit=limit,
        include_auto_music=include_auto_music,
    )
    # Only a real answer is cached; a missing migration must retry after it is applied.
    if result.get("available"):
        with _GLOBAL_FIRST_CACHE_LOCK:
            _GLOBAL_FIRST_CACHE[cache_key] = (time.monotonic(), copy.deepcopy(result))
            while len(_GLOBAL_FIRST_CACHE) > _GLOBAL_FIRST_CACHE_MAX_ENTRIES:
                _GLOBAL_FIRST_CACHE.pop(next(iter(_GLOBAL_FIRST_CACHE)), None)
    return result


def _cached_hosted_workspace_trends(workspace_id: str, request: Request, period: str = "daily") -> dict:
    """Reuse a workspace-scoped public trend snapshot across its country-panel requests.

    The caller must verify the requesting user's workspace membership first.
    Even though the returned trend rows are public/shared, keep cache entries
    workspace-scoped so a future workspace-specific fallback cannot cross tenants.
    Expired entries are pruned on access to keep the process-local cache bounded.
    """
    now = time.monotonic()
    cache_key = (str(workspace_id), str(period))
    with _HOSTED_TREND_SNAPSHOT_CACHE_LOCK:
        expired = [
            key for key, value in _HOSTED_TREND_SNAPSHOT_CACHE.items()
            if now - value[0] >= _HOSTED_TREND_SNAPSHOT_CACHE_TTL_SECONDS
        ]
        for key in expired:
            _HOSTED_TREND_SNAPSHOT_CACHE.pop(key, None)
        cached = _HOSTED_TREND_SNAPSHOT_CACHE.get(cache_key)
        if cached:
            # Dict insertion order provides a small process-local LRU policy.
            _HOSTED_TREND_SNAPSHOT_CACHE.pop(cache_key, None)
            _HOSTED_TREND_SNAPSHOT_CACHE[cache_key] = cached
            return copy.deepcopy(cached[1])
    result = hosted_workspace_trends(workspace_id, request, period=period)
    with _HOSTED_TREND_SNAPSHOT_CACHE_LOCK:
        _HOSTED_TREND_SNAPSHOT_CACHE[cache_key] = (time.monotonic(), copy.deepcopy(result))
        while len(_HOSTED_TREND_SNAPSHOT_CACHE) > _HOSTED_TREND_SNAPSHOT_CACHE_MAX_ENTRIES:
            _HOSTED_TREND_SNAPSHOT_CACHE.pop(next(iter(_HOSTED_TREND_SNAPSHOT_CACHE)), None)
    return result


def _cached_hosted_region_trends(
    workspace_id: str, request: Request, region: str, period: str = "daily", limit: int = 100,
) -> list:
    """Reuse one market's own signal inventory for its selected-market panel.

    The caller must verify the requesting user's workspace membership first. The
    global intelligence slice stops at 100 signals across every market, leaving a
    busy market with one or two rows; selecting that market reads its own top
    signals instead so the panel matches the market's observed fresh count.
    """
    normalized_region = str(region or "").strip().upper()
    if not normalized_region:
        return []
    now = time.monotonic()
    cache_key = (str(workspace_id), str(period), "region", normalized_region, int(limit))
    with _HOSTED_TREND_SNAPSHOT_CACHE_LOCK:
        cached = _HOSTED_TREND_SNAPSHOT_CACHE.get(cache_key)
        if cached and now - cached[0] < _HOSTED_TREND_SNAPSHOT_CACHE_TTL_SECONDS:
            return copy.deepcopy(cached[1])
    client = _hosted_rest_client(request)
    from hosted_trend_store import read_region_shared_trends
    items = read_region_shared_trends(
        client, normalized_region, limit=limit, period_type=period,
    )
    if not isinstance(items, list):
        items = []
    with _HOSTED_TREND_SNAPSHOT_CACHE_LOCK:
        _HOSTED_TREND_SNAPSHOT_CACHE[cache_key] = (time.monotonic(), copy.deepcopy(items))
        while len(_HOSTED_TREND_SNAPSHOT_CACHE) > _HOSTED_TREND_SNAPSHOT_CACHE_MAX_ENTRIES:
            _HOSTED_TREND_SNAPSHOT_CACHE.pop(next(iter(_HOSTED_TREND_SNAPSHOT_CACHE)), None)
    return items


@app.get("/api/hosted/workspaces/{workspace_id}/translate")
def hosted_workspace_translate(
    workspace_id: str,
    request: Request,
    q: list[str] | None = Query(default=None),
    target: str = "ko",
):
    """Translate short live trend titles for a verified workspace member.

    The dashboard calls this for titles the intelligence response left in their
    original language. It is cache-first with parallel provider calls: up to 25
    short texts per request inside a shared time budget and a process-local TTL
    cache.
    """
    _validate_workspace_id(workspace_id)
    from hosted_translation import MAX_BATCH, SUPPORTED_TARGETS, translate_texts
    if target not in SUPPORTED_TARGETS:
        raise HTTPException(status_code=422, detail="target must be one of ko, en, ja")
    texts = [str(item) for item in (q or []) if str(item).strip()]
    if not texts:
        raise HTTPException(status_code=422, detail="at least one q parameter is required")
    if len(texts) > MAX_BATCH:
        raise HTTPException(status_code=422, detail=f"at most {MAX_BATCH} texts per request")
    if any(len(text) > 240 for text in texts):
        raise HTTPException(status_code=422, detail="each text must be 240 characters or fewer")
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)
    items = translate_texts(texts, target, budget_seconds=2.5, max_items=MAX_BATCH)
    return {
        "target": target,
        "provider": "google_translate_gtx",
        "items": items,
        "persisted": False,
    }


def _hosted_kr_search_shopping_snapshot() -> dict:
    """Non-blocking KR 검색·쇼핑 snapshot for the intelligence endpoint.

    In hosted tests ``trend_radar`` may be a minimal stub without this helper,
    so a missing attribute degrades to no KR items instead of an error.  The
    live Google Trends KR feed is cached/refreshed in the background, while the
    curated fallback is always available instantly.
    """
    if os.getenv("NEXUS_KR_SEARCH_SHOPPING_ENABLED", "true").strip().lower() in {"0", "false", "no", "off"}:
        return {}
    loader = getattr(trend_radar, "get_kr_search_shopping_snapshot_nonblocking", None)
    if not callable(loader):
        return {}
    try:
        return loader("daily") or {}
    except Exception:  # noqa: BLE001 - additive feature, never fatal
        return {}


@app.get("/api/hosted/workspaces/{workspace_id}/intelligence/history")
def hosted_workspace_intelligence_history(
    workspace_id: str, request: Request, date_from: str = Query("", alias="from"),
    date_to: str = Query("", alias="to"), granularity: str = "day", region: str = "",
    source: str = "", q: str = "",
):
    """Read-only collected-observation history for the collection dashboard.

    Counts are collected observation rows (never mention counts or ratios). Empty
    buckets are null (unknown). Nothing is written, cached or merged across sources.
    """
    _validate_workspace_id(workspace_id)
    import hosted_history
    try:
        end = hosted_history.parse_day(date_to, "to") if date_to else datetime.now(timezone(timedelta(hours=9))).date()
        start = hosted_history.parse_day(date_from, "from") if date_from else end - timedelta(days=6)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    selected_region = str(region or "").strip().upper()
    if selected_region and not (2 <= len(selected_region) <= 8 and selected_region.isalnum()):
        raise HTTPException(status_code=422, detail="region is not valid")
    if len(str(source or "")) > 120:
        raise HTTPException(status_code=422, detail="source is too long")
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        try:
            return hosted_history.load_history(
                client, start, end, str(granularity or "day").strip().lower(),
                region=selected_region, source=str(source or "").strip(), q=q,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/intelligence")
def hosted_workspace_global_intelligence(
    workspace_id: str, request: Request, limit: int = 100, region: str = "",
    include_news: bool = False, revenue_category: str = "", opportunity_only: bool = False,
):
    """Return source-attributed shared trend signals to authenticated workspace members."""
    _validate_workspace_id(workspace_id)
    if limit < 1 or limit > 500:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 500")
    from revenue_taxonomy import REVENUE_CATEGORY_KEYS
    selected_revenue = str(revenue_category or "").strip()
    if selected_revenue and selected_revenue not in REVENUE_CATEGORY_KEYS:
        raise HTTPException(status_code=422, detail="revenue_category is not a configured revenue category")
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])
        selected_region = str(region or "").strip().upper()
        configured_regions = {
            str(item[0]).strip().upper()
            for item in getattr(trend_radar, "MARKET_REGIONS", ())
            if item and str(item[0]).strip()
        }
        # GLOBAL is a source scope (for example, Hacker News), not a country
        # market. It is intentionally selectable in Discovery but excluded from
        # configured-market coverage and country-map statistics.
        if selected_region and selected_region not in (configured_regions | {"GLOBAL"}):
            raise HTTPException(status_code=422, detail="region is not a configured market or GLOBAL scope")
        from hosted_intelligence import build_intelligence_snapshot
        # Use the same membership-checked trend reader as the workspace Trends
        # view so the global dashboard receives the opt-in public-feed fallback
        # when no fresh shared signals exist for a market.
        trend_data = _cached_hosted_workspace_trends(workspace_id, request, period="daily")
        region_items = []
        if selected_region:
            # A selected market reads its own signal inventory: the global top-100
            # slice only holds one or two rows per market, which made the right
            # market panel disagree with the market's fresh_signal_count.
            try:
                region_items = _cached_hosted_region_trends(
                    workspace_id, request, selected_region, period="daily", limit=limit,
                )
            except Exception:  # noqa: BLE001 - additive read; fall back to the global slice
                region_items = []
        # Directional map routes are read only from the dedicated evidence table.
        # Exact-title overlap and observation chronology never create relationships.
        relationships = []
        try:
            relationship_query = {
                "select": "from_region,to_region,relationship_kind,relationship_status,evidence_observation_ids,evidence_url",
                "order": "created_at.desc",
                "limit": "100",
            }
            if selected_region:
                # Apply the selected-market filter before the 100-row cap so older
                # but relevant evidence is not hidden by unrelated recent markets.
                relationship_query["or"] = (
                    f"(from_region.eq.{selected_region},to_region.eq.{selected_region})"
                )
            relationship_rows = client.select(
                "public_trend_market_relationships", relationship_query
            ) or []
            if not isinstance(relationship_rows, list):
                relationship_rows = []
            for relationship in relationship_rows:
                if not isinstance(relationship, dict):
                    continue
                from_market = str(relationship.get("from_region") or "").strip().upper()
                to_market = str(relationship.get("to_region") or "").strip().upper()
                kind = str(relationship.get("relationship_kind") or "").strip()
                status = str(relationship.get("relationship_status") or "").strip()
                raw_evidence_ids = relationship.get("evidence_observation_ids")
                evidence_ids = []
                if isinstance(raw_evidence_ids, list) and 2 <= len(raw_evidence_ids) <= 20:
                    try:
                        # PostgREST should return canonical UUID strings for the
                        # uuid[] column. Reject malformed, duplicate, or oversized
                        # evidence lists rather than forwarding unverifiable IDs.
                        evidence_ids = [str(UUID(value)) for value in raw_evidence_ids]
                        if (len(set(evidence_ids)) != len(evidence_ids)
                                or any(str(UUID(value)) != value.lower() for value in raw_evidence_ids)):
                            evidence_ids = []
                    except (TypeError, ValueError, AttributeError):
                        evidence_ids = []
                evidence_url = str(relationship.get("evidence_url") or "")
                try:
                    parsed_evidence_url = urlparse(evidence_url)
                    _ = parsed_evidence_url.port  # Reject malformed port numbers.
                    safe_evidence_url = (
                        len(evidence_url) <= 2048
                        and evidence_url == evidence_url.strip()
                        and parsed_evidence_url.scheme.lower() == "https"
                        and bool(parsed_evidence_url.hostname)
                        and parsed_evidence_url.username is None
                        and parsed_evidence_url.password is None
                        and chr(92) not in evidence_url
                        and not any(
                            char.isspace() or ord(char) < 0x20 or ord(char) == 0x7f
                            for char in evidence_url
                        )
                    )
                except ValueError:
                    safe_evidence_url = False
                if selected_region and selected_region not in {from_market, to_market}:
                    continue
                if (from_market in configured_regions and to_market in configured_regions
                        and from_market != to_market
                        and kind in ("source_link", "documented_association")
                        and status == "observed_relationship"
                        and len(evidence_ids) >= 2
                        and safe_evidence_url):
                    relationships.append({
                        "from_market": from_market,
                        "to_market": to_market,
                        "kind": kind,
                        "status": status,
                        "evidence_ids": evidence_ids,
                        "evidence_url": evidence_url,
                    })
        except SupabaseRestError as exc:
            # The additive migration may not yet be installed in hosted Supabase.
            # Keep the dashboard available, but fail closed with no directional arcs.
            # A confirmed missing-column response is also migration drift; do not
            # hide unrelated PostgREST 400s such as malformed filters.
            missing_relationship_column = (
                exc.status_code == 400
                and exc.provider_code in {"42703", "PGRST204"}
                and exc.table == "public_trend_market_relationships"
                and exc.operation == "GET"
            )
            if exc.status_code != 404 and not missing_relationship_column:
                raise
        items = trend_data.get("items") or []
        if isinstance(region_items, list) and region_items:
            items = region_items
        rows = [{
            **item,
            "category": item.get("category") or item.get("matched_channel") or "",
            "country_code": item.get("region"),
            "velocity_pct": item.get("growth_pct"),
            "observed_at": item.get("observed_at"),
            "created_at": None,
        } for item in items if isinstance(item, dict)
            and (not selected_region or str(item.get("region") or "").strip().upper() == selected_region)]
        # KR 검색·쇼핑 source: live Google Trends KR public RSS (cached/async) plus
        # a clearly flagged NEXUS curated fallback. Never blocks the request.
        kr_snapshot = _hosted_kr_search_shopping_snapshot() if selected_region in ("", "KR") else {}
        kr_rows = [{
            **item,
            "category": item.get("category") or "검색·쇼핑",
            "country_code": "KR",
            "velocity_pct": item.get("growth_pct"),
            "observed_at": item.get("observed_at") or kr_snapshot.get("updated_at"),
            "source": item.get("source_name"),
            "source_status": item.get("source_status") or "success",
            "stale": False,
            "created_at": kr_snapshot.get("updated_at"),
        } for item in (kr_snapshot.get("items") or []) if isinstance(item, dict) and item.get("topic")]
        rows = kr_rows + rows
        if opportunity_only:
            from revenue_taxonomy import filter_trend_items as _filter_opportunity_rows
            rows = _filter_opportunity_rows(
                rows, include_news=include_news, revenue_category=selected_revenue, opportunity_only=True,
            )
        snapshot = build_intelligence_snapshot(
            rows, limit=limit, include_news=include_news, revenue_category=selected_revenue,
        )
        snapshot["opportunity_only"] = bool(opportunity_only)
        # Live public feeds arrive in the market's own language. Fill Korean titles for
        # the top non-Korean trends inside a short budget; the dashboard fetches the
        # rest in the background so the first paint is never blocked.
        try:
            from hosted_translation import enrich_snapshot as _enrich_translations
            _enrich_translations(snapshot, target="ko", budget_seconds=1.5, max_items=6)
        except Exception:  # noqa: BLE001 - translation is additive, never fatal
            pass
        snapshot["selected_region"] = selected_region or None
        snapshot["include_news"] = bool(include_news)
        snapshot["revenue_category"] = selected_revenue or None
        snapshot["kr_search_shopping"] = {
            "enabled": bool(kr_snapshot.get("enabled", bool(kr_snapshot))),
            "region": "KR",
            "category": "검색·쇼핑",
            "live_available": bool(kr_snapshot.get("live_available")),
            "fallback_active": bool(kr_snapshot.get("fallback_active", bool(kr_rows))),
            "sources": kr_snapshot.get("sources") or {},
            "updated_at": kr_snapshot.get("updated_at"),
            "item_count": len(kr_rows),
            "note": kr_snapshot.get("note"),
            "collection_policy": kr_snapshot.get("collection_policy"),
        }
        snapshot["scan"] = trend_data.get("scan") or {}
        snapshot["fallback_scan"] = trend_data.get("fallback_scan")
        snapshot["fallback_scanned_regions"] = trend_data.get("fallback_scanned_regions") or []
        snapshot["fallback_regions"] = trend_data.get("fallback_regions") or []
        snapshot["global_summary"] = trend_data.get("global_summary") or {}
        snapshot["market_summary"] = trend_data.get("market_summary") or {}
        snapshot["cross_market_topics"] = trend_data.get("cross_market_topics") or []
        snapshot["relationships"] = relationships
        snapshot["cross_language_topics"] = trend_data.get("cross_language_topics") or []
        snapshot["identity_candidates"] = trend_data.get("identity_candidates") or []
        snapshot["identity_candidate_count"] = int(trend_data.get("identity_candidate_count") or 0)
        snapshot["canonical_identity_metadata_available"] = bool(trend_data.get("canonical_identity_metadata_available", False))
        snapshot["category_summary"] = trend_data.get("category_summary") or []
        snapshot["market_timeseries"] = trend_data.get("market_timeseries") or []
        snapshot["global_timeseries"] = trend_data.get("global_timeseries") or []
        snapshot["country_coverage"] = trend_data.get("country_coverage") or []
        snapshot["scope"] = trend_data.get("scope") or "shared_public_signals"
        snapshot["gdelt_evidence_enabled"] = os.getenv("NEXUS_GDELT_EVIDENCE_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
        snapshot["naver_datalab_enabled"] = os.getenv("NEXUS_NAVER_DATALAB_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
        try:
            from hosted_intelligence import build_source_inventory as _build_source_inventory
            from youtube_shorts_discovery import youtube_shorts_discovery_enabled as _youtube_shorts_enabled
            _youtube_connected = bool(_youtube_shorts_enabled())
        except Exception:  # noqa: BLE001 - inventory is additive, never fatal
            _build_source_inventory = None
            _youtube_connected = False
        if _build_source_inventory is not None:
            try:
                snapshot["source_inventory"] = _build_source_inventory(snapshot.get("trends") or [], kr_snapshot, _youtube_connected)
            except Exception:  # noqa: BLE001
                snapshot["source_inventory"] = []
        return snapshot
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _hosted_rest_error(exc)


# ---------------------------------------------------------------------------
# Naver / Tistory blog drafts & publish registration status (issue #7886)
#
# The home-PC watcher (downloads/naver_blog_auto_poster.py) expects two stable
# paths:
#   GET  /api/naver-blog/manifest   -> pending blog drafts in manifest shape
#   POST /api/publish/report        -> {post_id, channel, status, title, editor_url, saved_at, error}
#   GET  /api/publish/report        -> latest registration status per draft/channel
# In hosted mode a verified Supabase bearer token is used and the workspace is
# resolved from ?workspace_id= or X-Nexus-Workspace.  Workspace-scoped UI
# routes live under /api/hosted/workspaces/{workspace_id}/... as well.
# ---------------------------------------------------------------------------
PUBLISH_REPORT_STATUSES = ("draft_saved", "published", "uploaded_private", "uploaded_unlisted", "inbox_delivered", "failed")
PUBLISH_STATUS_LABELS = {
    "draft_saved": "임시저장", "published": "발행", "uploaded_private": "비공개 업로드",
    "uploaded_unlisted": "일부 공개 업로드",
    "inbox_delivered": "인박스 전달", "failed": "실패",
}
PUBLISH_CHANNELS = ("tistory", "naver_blog", "youtube", "tiktok", "instagram", "threads")
PUBLISH_CHANNEL_LABELS = {
    "tistory": "티스토리", "naver_blog": "네이버 블로그", "youtube": "YouTube",
    "tiktok": "TikTok", "instagram": "Instagram", "threads": "Threads",
}
NAVER_BLOG_PENDING_STATUSES = ("pending", "queued", "ready", "draft", "approved")
NAVER_BLOG_DRAFT_STATUSES = NAVER_BLOG_PENDING_STATUSES + (
    "draft_saved", "published", "failed", "cancelled",
)
_PUBLISH_CHANNEL_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")
# Publish report history is read in pages so the registration-status panel can
# page through 1,000+ records (offset/limit) without a single capped query.
PUBLISH_REPORT_ROW_PAGE = 500
PUBLISH_REPORT_MAX_ROWS = 10000


def _ensure_local_column(db, table: str, column: str, ddl: str):
    """Add a column to an existing local SQLite table without touching its rows."""
    columns = {str(row["name"]) for row in db.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in columns:
        db.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")


def init_publish_tables(db):
    """Create local-mode SQLite tables for blog drafts and publish reports."""
    db.executescript("""
        CREATE TABLE IF NOT EXISTS naver_blog_drafts (
            post_id TEXT PRIMARY KEY,
            workspace_id TEXT NOT NULL DEFAULT '',
            channel TEXT NOT NULL DEFAULT 'naver_blog',
            title TEXT NOT NULL,
            body_lines_json TEXT NOT NULL DEFAULT '[]',
            markdown TEXT NOT NULL DEFAULT '',
            html TEXT NOT NULL DEFAULT '',
            images_json TEXT NOT NULL DEFAULT '[]',
            tags_json TEXT NOT NULL DEFAULT '[]',
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_naver_blog_drafts_status
            ON naver_blog_drafts (channel, status, created_at);
        CREATE TABLE IF NOT EXISTS publish_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id TEXT NOT NULL DEFAULT '',
            post_id TEXT NOT NULL,
            channel TEXT NOT NULL DEFAULT 'naver_blog',
            status TEXT NOT NULL,
            title TEXT NOT NULL DEFAULT '',
            editor_url TEXT NOT NULL DEFAULT '',
            saved_at TEXT NOT NULL DEFAULT '',
            error TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_publish_reports_recent
            ON publish_reports (saved_at DESC, id DESC);
    """)
    _ensure_local_column(db, "naver_blog_drafts", "html", "html TEXT NOT NULL DEFAULT ''")
    _ensure_local_column(db, "publish_reports", "category", "category TEXT NOT NULL DEFAULT ''")
    _ensure_local_column(db, "publish_reports", "coupang_links_json", "coupang_links_json TEXT NOT NULL DEFAULT '[]'")
    _ensure_local_column(db, "publish_reports", "published_at", "published_at TEXT NOT NULL DEFAULT ''")


def _local_publish_db():
    db = get_db()
    init_publish_tables(db)
    return db


def _publish_channel(value) -> str:
    """Whitelist: only the six dashboard channels may report or queue."""
    channel = str(value or "naver_blog").strip().lower()
    if channel not in PUBLISH_CHANNELS:
        raise HTTPException(
            status_code=422,
            detail="channel must be one of " + ", ".join(PUBLISH_CHANNELS),
        )
    return channel


def _publish_platform(req) -> str:
    """platform alias wins over channel so every channel can report uniformly."""
    return _publish_channel(getattr(req, "platform", "") or req.channel)


def _clean_coupang_links(values) -> list[str]:
    links = []
    for value in (values or [])[:50]:
        link = str(value or "").strip()[:500]
        if link and link not in links:
            links.append(link)
    return links


def _publish_report_status(value) -> str:
    status = str(value or "").strip().lower()
    if status not in PUBLISH_REPORT_STATUSES:
        raise HTTPException(
            status_code=422,
            detail="status must be one of " + ", ".join(PUBLISH_REPORT_STATUSES),
        )
    return status


def _validate_publish_report(status: str, editor_url: str) -> None:
    """A record claiming a reachable artifact must carry its URL."""
    if status in ("published", "uploaded_private", "uploaded_unlisted") and not str(editor_url or "").strip():
        raise HTTPException(status_code=422, detail=f"url is required for status {status}")


def _safe_editor_url(value) -> str:
    url = str(value or "").strip()
    if not url:
        return ""
    if len(url) > 2048 or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in url) or chr(92) in url:
        raise HTTPException(status_code=422, detail="editor_url must be a clean URL")
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ("https", "http") or not parsed.hostname:
        raise HTTPException(status_code=422, detail="editor_url must be an http(s) URL")
    return url


def _report_saved_at(value) -> str:
    raw = str(value or "").strip()
    if not raw:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="saved_at must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat(timespec="seconds")


def _json_list(value):
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value or "[]")
        except (TypeError, ValueError):
            return []
        return parsed if isinstance(parsed, list) else []
    return []


def _unresolved_coupang_links(*texts) -> list[str]:
    """Return {{LINK_n}} placeholders still waiting for a Coupang link, in link order."""
    found = set()
    for value in texts:
        for chunk in (value if isinstance(value, list) else [value]):
            for match in _LINK_PLACEHOLDER.finditer(str(chunk or "")):
                number = int(match.group(1))
                if 1 <= number <= 50:
                    found.add(number)
    return [f"LINK_{number}" for number in sorted(found)]


def _manifest_item_from_row(row: dict) -> dict:
    """Normalize one draft row (SQLite or Supabase) into the watcher manifest shape."""
    body_lines = [str(line) for line in _json_list(row.get("body_lines") if "body_lines" in row else row.get("body_lines_json"))]
    markdown = str(row.get("markdown") or "")
    html = str(row.get("html") or "")
    return {
        "post_id": str(row.get("post_id") or ""),
        "channel": str(row.get("channel") or "naver_blog"),
        "title": str(row.get("title") or ""),
        "body_lines": body_lines,
        "markdown": markdown,
        "html": html,
        "unresolved_links": _unresolved_coupang_links(body_lines, markdown, html),
        "images": [item for item in _json_list(row.get("images") if "images" in row else row.get("images_json")) if isinstance(item, dict)],
        "tags": [str(tag) for tag in _json_list(row.get("tags") if "tags" in row else row.get("tags_json"))],
        "status": str(row.get("status") or "pending"),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def _manifest_response(channel: str, items: list[dict], workspace_id: str | None = None) -> dict:
    response = {
        "channel": channel,
        "count": len(items),
        "items": items,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "pending_statuses": list(NAVER_BLOG_PENDING_STATUSES),
    }
    if workspace_id:
        response["workspace_id"] = workspace_id
    return response


def _normalize_report_row(row: dict) -> dict:
    return {
        "report_id": str(row.get("report_id") or ""),
        "post_id": str(row.get("post_id") or ""),
        "channel": str(row.get("channel") or "naver_blog"),
        "status": str(row.get("status") or ""),
        "status_label": PUBLISH_STATUS_LABELS.get(str(row.get("status") or ""), str(row.get("status") or "")),
        "title": str(row.get("title") or ""),
        "editor_url": str(row.get("editor_url") or ""),
        "saved_at": str(row.get("saved_at") or row.get("created_at") or ""),
        "error": str(row.get("error") or ""),
        "created_at": row.get("created_at"),
        "platform": str(row.get("channel") or "naver_blog"),
        "url": str(row.get("editor_url") or ""),
        "category": str(row.get("category") or ""),
        "coupang_links": _clean_coupang_links(
            _json_list(row.get("coupang_links") if "coupang_links" in row else row.get("coupang_links_json"))
        ),
        "published_at": str(row.get("published_at") or row.get("saved_at") or row.get("created_at") or ""),
    }


def _latest_reports_by_post_channel(rows: list[dict]) -> list[dict]:
    """Collapse report history to the latest status per (post_id, channel)."""
    latest: dict[tuple[str, str], dict] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        normalized = _normalize_report_row(row)
        key = (normalized["post_id"], normalized["channel"])
        current = latest.get(key)
        stamp = (normalized["saved_at"] or "", str(normalized.get("created_at") or ""))
        current_stamp = (current["saved_at"] or "", str(current.get("created_at") or "")) if current else None
        if current is None or stamp >= current_stamp:
            latest[key] = normalized
    items = list(latest.values())
    items.sort(key=lambda item: (item["saved_at"] or "", item["post_id"], item["channel"]), reverse=True)
    return items


def _publish_report_summary(items: list[dict]) -> dict:
    summary = {status: 0 for status in PUBLISH_REPORT_STATUSES}
    summary["total"] = len(items)
    by_channel = {
        channel: {"label": PUBLISH_CHANNEL_LABELS[channel],
                  **{status: 0 for status in PUBLISH_REPORT_STATUSES},
                  "total": 0, "today_published": 0, "today_failed": 0,
                  "today_uploaded_private": 0, "today_uploaded_unlisted": 0,
                  "today_inbox_delivered": 0}
        for channel in PUBLISH_CHANNELS
    }
    today = datetime.now(timezone(timedelta(hours=9))).date().isoformat()
    today_summary = {"published": 0, "failed": 0, "uploaded_private": 0,
                     "uploaded_unlisted": 0, "inbox_delivered": 0, "total": 0}
    for item in items:
        status = item.get("status")
        if status in PUBLISH_REPORT_STATUSES:
            summary[status] += 1
        channel = item.get("channel") or "naver_blog"
        bucket = by_channel.setdefault(
            channel, {"label": channel, **{status: 0 for status in PUBLISH_REPORT_STATUSES},
                      "total": 0, "today_published": 0, "today_failed": 0,
                      "today_uploaded_private": 0, "today_uploaded_unlisted": 0,
                      "today_inbox_delivered": 0})
        bucket["total"] += 1
        if status in PUBLISH_REPORT_STATUSES:
            bucket[status] += 1
        stamp = str(item.get("published_at") or item.get("saved_at") or "")
        try:
            day = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(
                timezone(timedelta(hours=9))).date().isoformat()
        except ValueError:
            day = stamp[:10]
        if day == today:
            today_summary["total"] += 1
            if status in today_summary and status != "total":
                today_summary[status] += 1
                if f"today_{status}" in bucket:
                    bucket[f"today_{status}"] += 1
    return {"summary": summary, "by_channel": by_channel, "today": today_summary, "today_date": today}


def _publish_report_list_response(
    rows: list[dict],
    limit: int,
    history_count: int | None = None,
    offset: int = 0,
) -> dict:
    latest = _latest_reports_by_post_channel(rows)
    total = len(latest)
    start = max(0, int(offset or 0))
    page = latest[start:start + limit]
    payload = {
        "items": page,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "history_count": int(history_count if history_count is not None else len(rows)),
        "total": total,
        "offset": start,
        "limit": limit,
        "has_more": start + len(page) < total,
    }
    # Counts cover every latest record, not just the requested page.
    payload.update(_publish_report_summary(latest))
    return payload


def _validate_publish_report_offset(offset: int) -> int:
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0 or offset > 100000:
        raise HTTPException(status_code=422, detail="offset must be between 0 and 100000")
    return offset


def _hosted_publish_report_rows(client, workspace_id: str, channel: str = "") -> list[dict]:
    """Read publish_reports history in pages instead of a single 500-row cap."""
    base_query = {
        "select": "report_id,post_id,channel,status,title,editor_url,saved_at,error,created_at,category,coupang_links,published_at",
        "workspace_id": f"eq.{workspace_id}",
        "order": "saved_at.desc,created_at.desc,report_id.desc",
    }
    if channel:
        base_query["channel"] = f"eq.{channel}"
    rows: list[dict] = []
    start = 0
    while start < PUBLISH_REPORT_MAX_ROWS:
        page_size = min(PUBLISH_REPORT_ROW_PAGE, PUBLISH_REPORT_MAX_ROWS - start)
        query = dict(base_query)
        query["limit"] = str(page_size)
        query["offset"] = str(start)
        batch = [row for row in (client.select("publish_reports", query) or []) if isinstance(row, dict)]
        rows.extend(batch)
        if len(batch) < page_size:
            break
        start += page_size
    return rows


def _coupang_candidate_ids(*values) -> list[str]:
    """Draft ids that may own done Coupang links for one publish record.

    Blog post ids look like ``<draft_id>:<channel>`` while the link queue is
    keyed by the bare draft id, so both spellings are candidates.
    """
    candidates: list[str] = []
    for value in values:
        text = str(value or "").strip()
        for candidate in (text, text.split(":", 1)[0]):
            if candidate and candidate not in candidates and _COUPANG_DRAFT_KEY.fullmatch(candidate):
                candidates.append(candidate)
    return candidates[:8]


def _done_coupang_links_hosted(client, workspace_id: str, *ids) -> dict[int, str]:
    """Issued (status=done) Coupang links by slot for the given draft ids."""
    links: dict[int, str] = {}
    for draft_id in _coupang_candidate_ids(*ids):
        try:
            rows = client.select("coupang_link_requests", {
                "select": "slot_index,short_url,status",
                "workspace_id": f"eq.{workspace_id}",
                "draft_id": f"eq.{draft_id}",
                "status": "eq.done",
                "order": "slot_index.asc",
                "limit": "50",
            }) or []
        except Exception:  # noqa: BLE001 - propagation is best-effort
            continue
        for row in rows:
            if not isinstance(row, dict):
                continue
            try:
                slot = int(row.get("slot_index"))
            except (TypeError, ValueError):
                continue
            url = str(row.get("short_url") or "").strip()
            if 1 <= slot <= 50 and url and slot not in links:
                links[slot] = url
    return links


def _done_coupang_links_local(*ids) -> dict[int, str]:
    links: dict[int, str] = {}
    candidates = _coupang_candidate_ids(*ids)
    if not candidates:
        return links
    db = _local_coupang_db()
    try:
        for draft_id in candidates:
            rows = db.execute(
                "SELECT slot_index, short_url FROM coupang_link_requests "
                "WHERE draft_id=? AND status='done' ORDER BY slot_index ASC",
                (draft_id,),
            ).fetchall()
            for row in rows:
                slot = int(row["slot_index"])
                url = str(row["short_url"] or "").strip()
                if url and slot not in links:
                    links[slot] = url
    finally:
        db.close()
    return links


def _done_coupang_link_list_hosted(client, workspace_id: str, *ids) -> list[str]:
    links = _done_coupang_links_hosted(client, workspace_id, *ids)
    return _clean_coupang_links([links[slot] for slot in sorted(links)])


def _done_coupang_link_list_local(*ids) -> list[str]:
    links = _done_coupang_links_local(*ids)
    return _clean_coupang_links([links[slot] for slot in sorted(links)])


def _with_done_coupang_links(report: dict, done_links: dict[int, str]) -> dict:
    """Propagate done queue links into a record that carries none yet."""
    if report.get("coupang_links") or not done_links:
        return report
    merged = dict(report)
    merged["coupang_links"] = _clean_coupang_links(
        [done_links[slot] for slot in sorted(done_links)]
    )
    return merged


def _record_hosted_publish_report(client, workspace_id: str, user_id: str, report: dict) -> bool:
    report = _with_done_coupang_links(
        report, _done_coupang_links_hosted(client, workspace_id, report.get("post_id"))
    )
    rows = client.insert("publish_reports", {
        "workspace_id": workspace_id,
        "user_id": user_id,
        "post_id": report["post_id"],
        "channel": report["channel"],
        "status": report["status"],
        "title": report["title"],
        "editor_url": report["editor_url"],
        "saved_at": report["saved_at"],
        "error": report["error"],
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "category": report["category"],
        "coupang_links": report["coupang_links"],
        "published_at": report["published_at"],
    }) or []
    return bool(rows)


def _record_local_publish_report(report: dict) -> bool:
    report = _with_done_coupang_links(
        report, _done_coupang_links_local(report.get("post_id"))
    )
    req = PublishReportReq(
        post_id=report["post_id"], channel=report["channel"], status=report["status"],
        title=report["title"], editor_url=report["editor_url"],
        saved_at=report["saved_at"], error=report["error"],
        platform=report["platform"], url=report["url"], category=report["category"],
        coupang_links=report["coupang_links"], published_at=report["published_at"],
    )
    item = _local_publish_report_save(
        req, report["channel"], report["status"], report["editor_url"], report["saved_at"]
    )
    return bool(item)


def _report_executor_outcome(sink, **kwargs) -> bool:
    """Build + persist one executor outcome; never break the publish."""
    def _send(_report):
        return sink(_build_publish_report(**kwargs))

    return _record_publish_safely(_send, {"platform": kwargs.get("platform"),
                                          "status": kwargs.get("status")})


def _variant_category(variant) -> str:
    metadata = variant.get("metadata") if isinstance(variant, dict) else None
    content = metadata.get("content") if isinstance(metadata, dict) else None
    for source in (content, metadata, variant):
        if isinstance(source, dict):
            for key in ("category", "topic"):
                value = str(source.get(key) or "").strip()
                if value:
                    return value[:120]
    return ""


def _hosted_variant_report_context(client, workspace_id: str, variant_id) -> dict:
    """Title/category/Coupang links for a variant, best-effort for reporting."""
    context = {"title": "", "category": "", "coupang_links": []}
    if not variant_id:
        return context
    try:
        rows = client.select("shorts_job_platform_variants", {
            "select": "variant_id,job_id,metadata",
            "workspace_id": f"eq.{workspace_id}",
            "variant_id": f"eq.{variant_id}",
            "limit": "1",
        }) or []
    except SupabaseRestError:
        return context
    if not rows or not isinstance(rows[0], dict):
        return context
    variant = rows[0]
    metadata = variant.get("metadata") if isinstance(variant.get("metadata"), dict) else {}
    content = metadata.get("content") if isinstance(metadata.get("content"), dict) else {}
    context["title"] = str(content.get("title") or "")[:300]
    context["category"] = _variant_category(variant)
    context["coupang_links"] = _extract_coupang_links(
        content.get("description"), content.get("caption"), content.get("title"),
    ) or _done_coupang_link_list_hosted(
        client, workspace_id, str(variant_id), str(variant.get("job_id") or "")
    )
    return context


def _local_naver_blog_manifest(channel: str, limit: int) -> dict:
    db = _local_publish_db()
    try:
        placeholders = ",".join("?" for _ in NAVER_BLOG_PENDING_STATUSES)
        rows = db.execute(
            f"SELECT * FROM naver_blog_drafts WHERE channel=? AND status IN ({placeholders}) "
            "ORDER BY created_at ASC, post_id ASC LIMIT ?",
            (channel, *NAVER_BLOG_PENDING_STATUSES, limit),
        ).fetchall()
        items = [_manifest_item_from_row(dict(row)) for row in rows]
        return _manifest_response(channel, items)
    finally:
        db.close()


def _local_publish_report_save(req: PublishReportReq, channel: str, status: str, editor_url: str, saved_at: str) -> dict:
    db = _local_publish_db()
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    post_id = req.post_id.strip()
    title = " ".join(req.title.split())[:300]
    error = str(req.error or "").strip()[:1000]
    try:
        cursor = db.execute(
            "INSERT INTO publish_reports (workspace_id, post_id, channel, status, title, editor_url, saved_at, error, created_at, category, coupang_links_json, published_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("", post_id, channel, status, title, editor_url, saved_at, error, now,
             str(getattr(req, "category", "") or "").strip()[:120],
             json.dumps(_clean_coupang_links(getattr(req, "coupang_links", []))
                        or _done_coupang_link_list_local(post_id), ensure_ascii=False),
             _report_saved_at(getattr(req, "published_at", "")) if str(getattr(req, "published_at", "") or "").strip() else saved_at),
        )
        if status in ("draft_saved", "published", "failed"):
            db.execute(
                "UPDATE naver_blog_drafts SET status=?, updated_at=? WHERE post_id=? AND channel=?",
                (status, now, post_id, channel),
            )
        db.commit()
        row = db.execute("SELECT * FROM publish_reports WHERE id=?", (cursor.lastrowid,)).fetchone()
        return _normalize_report_row(dict(row)) if row else {}
    finally:
        db.close()


def _local_publish_report_list(channel: str, limit: int, offset: int = 0) -> dict:
    db = _local_publish_db()
    try:
        if channel:
            rows = [dict(row) for row in db.execute(
                "SELECT * FROM publish_reports WHERE channel=? ORDER BY saved_at DESC, id DESC LIMIT ?",
                (channel, PUBLISH_REPORT_MAX_ROWS),
            ).fetchall()]
            total_rows = db.execute("SELECT COUNT(*) FROM publish_reports WHERE channel=?", (channel,)).fetchone()[0]
        else:
            rows = [dict(row) for row in db.execute(
                "SELECT * FROM publish_reports ORDER BY saved_at DESC, id DESC LIMIT ?",
                (PUBLISH_REPORT_MAX_ROWS,),
            ).fetchall()]
            total_rows = db.execute("SELECT COUNT(*) FROM publish_reports").fetchone()[0]
        return _publish_report_list_response(rows, limit, history_count=total_rows, offset=offset)
    finally:
        db.close()


def _hosted_workspace_role(client, workspace_id: str, user_id: str) -> str:
    return _require_workspace_member(client, workspace_id, user_id)


def _require_publish_editor_role(role: str):
    if str(role or "").lower() not in {"owner", "admin", "editor"}:
        raise HTTPException(status_code=403, detail="Workspace editor permission is required")


def _resolve_hosted_watcher_workspace(request: Request, workspace_id: str = ""):
    """Resolve the workspace for token-authenticated watcher endpoints."""
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    candidate = str(workspace_id or "").strip()
    if not candidate:
        candidate = str(
            request.headers.get("x-nexus-workspace") or request.headers.get("x-workspace-id") or ""
        ).strip()
    if candidate:
        _validate_workspace_id(candidate)
        role = _require_workspace_member(client, candidate, user_id)
        return candidate, client, role
    memberships = client.select("workspace_members", {
        "select": "workspace_id,role",
        "user_id": f"eq.{user_id}",
        "limit": "5",
    }) or []
    rows = [row for row in memberships if isinstance(row, dict) and row.get("workspace_id")]
    if len(rows) == 1:
        return str(rows[0]["workspace_id"]), client, str(rows[0].get("role") or "")
    if not rows:
        raise HTTPException(status_code=403, detail="Workspace membership is required")
    raise HTTPException(
        status_code=422,
        detail="workspace_id is required when the account belongs to multiple workspaces",
    )


def _watcher_publish_rpc_error(exc: SupabaseRestError):
    """Translate SQLSTATE/PostgREST codes for the X-Api-Key publish watcher RPCs."""
    code = exc.provider_code
    if code == "28000":
        raise HTTPException(status_code=401, detail="Valid X-Api-Key required") from exc
    if code == "22023":
        raise HTTPException(status_code=422, detail="Publish watcher request is invalid") from exc
    if code == "42501":
        raise HTTPException(status_code=403, detail="Workspace access denied") from exc
    if code in ("PGRST202", "PGRST205", "42P01", "42883") or (code is None and exc.status_code == 404):
        raise HTTPException(status_code=503, detail="발행 대기열 API 키 마이그레이션이 아직 적용되지 않았습니다.") from exc
    _hosted_rest_error(exc)


def _validated_watcher_api_key(request: Request) -> str:
    key = str(getattr(request.state, "watcher_api_key", None) or "")
    if not _COUPANG_API_KEY_PATTERN.fullmatch(key):
        raise HTTPException(status_code=401, detail="Valid X-Api-Key required")
    return key


def _hosted_naver_blog_manifest_by_api_key(watcher_key: str, channel: str, limit: int) -> dict:
    try:
        result = SupabaseAnonRpcClient().rpc("naver_blog_manifest_by_api_key", {
            "p_key": watcher_key, "p_channel": channel, "p_limit": limit,
        })
    except SupabaseRestError as exc:
        _watcher_publish_rpc_error(exc)
    payload = result if isinstance(result, dict) else {}
    rows = [row for row in (payload.get("items") or []) if isinstance(row, dict)]
    items = [_manifest_item_from_row(row) for row in rows]
    response = _manifest_response(channel, items, workspace_id=payload.get("workspace_id"))
    response["auth"] = "api_key"
    response["storage"] = "server"
    return response


def _hosted_publish_report_create_by_api_key(
    watcher_key: str, post_id: str, channel: str, status: str, title: str,
    editor_url: str, saved_at: str, error: str,
    category: str = "", coupang_links=None, published_at: str = "",
) -> dict:
    try:
        result = SupabaseAnonRpcClient().rpc("publish_report_create_by_api_key", {
            "p_key": watcher_key,
            "p_post_id": post_id,
            "p_channel": channel,
            "p_status": status,
            "p_title": " ".join(str(title or "").split())[:300],
            "p_editor_url": editor_url,
            "p_saved_at": saved_at,
            "p_error": str(error or "").strip()[:1000],
            "p_category": str(category or "").strip()[:120],
            "p_coupang_links": _clean_coupang_links(coupang_links),
            "p_published_at": published_at or saved_at,
        })
    except SupabaseRestError as exc:
        _watcher_publish_rpc_error(exc)
    payload = result if isinstance(result, dict) else {}
    item = payload.get("item") if isinstance(payload.get("item"), dict) else {}
    return {
        "auth": "api_key",
        "item": _normalize_report_row(item),
        "storage": "server",
        "workspace_id": payload.get("workspace_id"),
    }


def _hosted_publish_reports_by_api_key(watcher_key: str, channel: str, limit: int, offset: int = 0) -> dict:
    # The RPC returns the newest ``p_limit`` rows, so ask for enough to reach the offset.
    rpc_limit = min(200, offset + limit)
    try:
        result = SupabaseAnonRpcClient().rpc("publish_reports_by_api_key", {
            "p_key": watcher_key, "p_channel": channel, "p_limit": rpc_limit,
        })
    except SupabaseRestError as exc:
        _watcher_publish_rpc_error(exc)
    payload = result if isinstance(result, dict) else {}
    rows = [row for row in (payload.get("items") or []) if isinstance(row, dict)]
    response = _publish_report_list_response(rows, limit, offset=offset)
    response["auth"] = "api_key"
    response["workspace_id"] = payload.get("workspace_id")
    return response


def _hosted_naver_blog_manifest(client, workspace_id: str, channel: str, limit: int) -> dict:
    rows = client.select("naver_blog_drafts", {
        "select": "post_id,channel,title,body_lines,markdown,html,images,tags,status,created_at,updated_at",
        "workspace_id": f"eq.{workspace_id}",
        "channel": f"eq.{channel}",
        "status": "in.(" + ",".join(NAVER_BLOG_PENDING_STATUSES) + ")",
        "order": "created_at.asc,post_id.asc",
        "limit": str(limit),
    }) or []
    items = [_manifest_item_from_row(row) for row in rows if isinstance(row, dict)]
    return _manifest_response(channel, items, workspace_id=workspace_id)


@app.get("/api/hosted/workspaces/{workspace_id}/naver-blog/manifest")
def hosted_naver_blog_manifest(workspace_id: str, request: Request, channel: str = "naver_blog", limit: int = 20):
    _validate_workspace_id(workspace_id)
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100")
    normalized_channel = _publish_channel(channel)
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, user_id)
        return _hosted_naver_blog_manifest(client, workspace_id, normalized_channel, limit)
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(
                status_code=503,
                detail="네이버 블로그 초안 저장소 마이그레이션이 아직 적용되지 않았습니다.",
            ) from exc
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/naver-blog/drafts")
def hosted_naver_blog_drafts_list(workspace_id: str, request: Request, limit: int = 50):
    _validate_workspace_id(workspace_id)
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100")
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, user_id)
        rows = client.select("naver_blog_drafts", {
            "select": "post_id,channel,title,body_lines,markdown,html,images,tags,status,created_at,updated_at",
            "workspace_id": f"eq.{workspace_id}",
            "order": "created_at.desc,post_id.desc",
            "limit": str(limit),
        }) or []
        items = [_manifest_item_from_row(row) for row in rows if isinstance(row, dict)]
        return {"items": items, "count": len(items), "storage": "server"}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(
                status_code=503,
                detail="네이버 블로그 초안 저장소 마이그레이션이 아직 적용되지 않았습니다.",
            ) from exc
        _hosted_rest_error(exc)


def _save_hosted_blog_draft(client, workspace_id: str, user_id: str, req: NaverBlogDraftReq):
    channel = _publish_channel(req.channel)
    title = " ".join(req.title.split())[:300]
    if not title:
        raise HTTPException(status_code=422, detail="title is required")
    status = str(req.status or "pending").strip().lower()
    if status not in NAVER_BLOG_DRAFT_STATUSES:
        raise HTTPException(status_code=422, detail="status is not a supported draft status")
    post_id = str(req.post_id or "").strip() or f"nexus-{uuid4().hex[:12]}"
    if not _PUBLISH_CHANNEL_PATTERN.fullmatch(post_id) and not re.fullmatch(r"[A-Za-z0-9._:-]{1,200}", post_id):
        raise HTTPException(status_code=422, detail="post_id contains unsupported characters")
    body_lines = [str(line)[:2000] for line in (req.body_lines or [])][:2000]
    images = []
    for image in (req.images or [])[:100]:
        if not isinstance(image, dict):
            continue
        clean = {}
        for key in ("placeholder", "filename", "url", "alt", "caption", "label"):
            if key in image and image[key] is not None:
                clean[key] = str(image[key])[:2048]
        # 2026-12-31: keep the AI virtual person flag so the approval preview can show the
        # "광고, 가상 인물" label after the draft round-trips through the server.
        for key in ("ai_virtual_person", "virtual_person"):
            if key in image and isinstance(image[key], bool):
                clean[key] = image[key]
        if clean:
            images.append(clean)
    tags = [str(tag).lstrip("#")[:60] for tag in (req.tags or []) if str(tag).strip()][:100]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        payload = {
            "post_id": post_id,
            "channel": channel,
            "title": title,
            "body_lines": body_lines,
            "markdown": str(req.markdown or "")[:200000],
            "html": str(req.html or "")[:400000],
            "images": images,
            "tags": tags,
            "status": status,
            "updated_at": now,
        }
        existing = client.select("naver_blog_drafts", {
            "select": "post_id",
            "workspace_id": f"eq.{workspace_id}",
            "post_id": f"eq.{post_id}",
            "limit": "1",
        }) or []
        if existing:
            rows = client.update(
                "naver_blog_drafts",
                {"workspace_id": f"eq.{workspace_id}", "post_id": f"eq.{post_id}"},
                payload,
            ) or []
        else:
            rows = client.insert("naver_blog_drafts", {
                "workspace_id": workspace_id,
                "user_id": user_id,
                "created_at": now,
                **payload,
            }) or []
        if not rows:
            raise HTTPException(status_code=403, detail="Workspace blog draft write was denied")
        return {"item": _manifest_item_from_row(rows[0]), "storage": "server", "created": not existing}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(
                status_code=503,
                detail="네이버 블로그 초안 저장소 마이그레이션이 아직 적용되지 않았습니다.",
            ) from exc
        _hosted_rest_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/naver-blog/drafts")
def hosted_naver_blog_draft_save(workspace_id: str, req: NaverBlogDraftReq, request: Request):
    _validate_workspace_id(workspace_id)
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    try:
        role = _hosted_workspace_role(client, workspace_id, user_id)
        _require_publish_editor_role(role)
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(
                status_code=503,
                detail="네이버 블로그 초안 저장소 마이그레이션이 아직 적용되지 않았습니다.",
            ) from exc
        _hosted_rest_error(exc)
    return _save_hosted_blog_draft(client, workspace_id, user_id, req)


@app.delete("/api/hosted/workspaces/{workspace_id}/naver-blog/drafts/{post_id}")
def hosted_naver_blog_draft_delete(workspace_id: str, post_id: str, request: Request):
    _validate_workspace_id(workspace_id)
    if not re.fullmatch(r"[A-Za-z0-9._:-]{1,200}", post_id or ""):
        raise HTTPException(status_code=422, detail="post_id is invalid")
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    try:
        role = _hosted_workspace_role(client, workspace_id, user_id)
        _require_publish_editor_role(role)
        client.delete("naver_blog_drafts", {
            "workspace_id": f"eq.{workspace_id}",
            "post_id": f"eq.{post_id}",
        })
        return {"deleted": True, "post_id": post_id}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(
                status_code=503,
                detail="네이버 블로그 초안 저장소 마이그레이션이 아직 적용되지 않았습니다.",
            ) from exc
        _hosted_rest_error(exc)


BLOG_EDITOR_TEMPLATES = ("compare", "lookbook")
BLOG_EDITOR_BLOCK_TYPES = (
    "hero", "ai_notice", "intro", "summary", "price_date", "section", "table", "picks",
    "product", "look", "caution", "checklist", "cta", "disclosure",
)
BLOG_EDITOR_BLOCK_FIELDS = (
    "src", "alt", "caption", "text", "items", "heading", "columns", "rows", "name", "spec",
    "points", "cons", "verdict", "quote", "title", "product", "keyword", "slot", "url", "note",
)
_BLOG_EDITOR_DOC_KEY = re.compile(r"[A-Za-z0-9._:-]{1,200}")
_BLOG_EDITOR_MIGRATION_DETAIL = "블로그 에디터 초안 저장소 마이그레이션이 아직 적용되지 않았습니다."


def _blog_editor_doc_key(doc_key: str) -> str:
    key = str(doc_key or "").strip()
    if not _BLOG_EDITOR_DOC_KEY.fullmatch(key):
        raise HTTPException(status_code=422, detail="doc_key is invalid")
    return key


def _clean_blog_editor_blocks(blocks) -> list[dict]:
    """Keep only known block types and string fields; the browser escapes them when rendering."""
    cleaned = []
    for block in (blocks or [])[:120]:
        if not isinstance(block, dict):
            continue
        kind = str(block.get("type") or "")
        if kind not in BLOG_EDITOR_BLOCK_TYPES:
            continue
        item = {"type": kind}
        for key in BLOG_EDITOR_BLOCK_FIELDS:
            value = block.get(key)
            if value is None or isinstance(value, (dict, list)):
                continue
            item[key] = str(value)[:20000]
        cleaned.append(item)
    return cleaned


def _blog_editor_doc_view(row: dict) -> dict:
    return {
        "doc_key": row.get("doc_key"),
        "title": row.get("title") or "",
        "template": row.get("template") or "compare",
        "blocks": _clean_blog_editor_blocks(row.get("blocks") if isinstance(row.get("blocks"), list) else []),
        "updated_at": row.get("updated_at"),
        "updated_by": row.get("updated_by"),
    }


@app.get("/api/hosted/workspaces/{workspace_id}/blog-editor/docs/{doc_key}")
def hosted_blog_editor_doc_get(workspace_id: str, doc_key: str, request: Request):
    _validate_workspace_id(workspace_id)
    key = _blog_editor_doc_key(doc_key)
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, user_id)
        rows = client.select("blog_editor_docs", {
            "select": "doc_key,title,template,blocks,updated_at,updated_by",
            "workspace_id": f"eq.{workspace_id}",
            "doc_key": f"eq.{key}",
            "limit": "1",
        }) or []
        doc = _blog_editor_doc_view(rows[0]) if rows and isinstance(rows[0], dict) else None
        return {"doc": doc, "storage": "server"}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=503, detail=_BLOG_EDITOR_MIGRATION_DETAIL) from exc
        _hosted_rest_error(exc)


@app.put("/api/hosted/workspaces/{workspace_id}/blog-editor/docs/{doc_key}")
def hosted_blog_editor_doc_put(workspace_id: str, doc_key: str, req: BlogEditorDocReq, request: Request):
    _validate_workspace_id(workspace_id)
    key = _blog_editor_doc_key(doc_key)
    template = str(req.template or "").strip().lower()
    if template not in BLOG_EDITOR_TEMPLATES:
        raise HTTPException(status_code=422, detail="template is not supported")
    blocks = _clean_blog_editor_blocks(req.blocks)
    title = " ".join(str(req.title or "").split())[:300]
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        role = _hosted_workspace_role(client, workspace_id, user_id)
        _require_publish_editor_role(role)
        payload = {"title": title, "template": template, "blocks": blocks, "updated_by": user_id, "updated_at": now}
        existing = client.select("blog_editor_docs", {
            "select": "doc_key",
            "workspace_id": f"eq.{workspace_id}",
            "doc_key": f"eq.{key}",
            "limit": "1",
        }) or []
        if existing:
            rows = client.update(
                "blog_editor_docs",
                {"workspace_id": f"eq.{workspace_id}", "doc_key": f"eq.{key}"},
                payload,
            ) or []
        else:
            rows = client.insert("blog_editor_docs", {
                "workspace_id": workspace_id,
                "doc_key": key,
                "created_at": now,
                **payload,
            }) or []
        if not rows:
            raise HTTPException(status_code=403, detail="Workspace blog editor write was denied")
        return {"doc": _blog_editor_doc_view(rows[0]), "storage": "server", "created": not existing}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=503, detail=_BLOG_EDITOR_MIGRATION_DETAIL) from exc
        _hosted_rest_error(exc)

@app.post("/api/hosted/workspaces/{workspace_id}/publish/report")
def hosted_publish_report_create(workspace_id: str, req: PublishReportReq, request: Request):
    _validate_workspace_id(workspace_id)
    channel = _publish_platform(req)
    status = _publish_report_status(req.status)
    editor_url = _safe_editor_url(req.editor_url or req.url)
    saved_at = _report_saved_at(req.saved_at)
    post_id = req.post_id.strip()
    if not post_id:
        raise HTTPException(status_code=422, detail="post_id is required")
    title = " ".join(req.title.split())[:300]
    error = str(req.error or "").strip()[:1000]
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        role = _hosted_workspace_role(client, workspace_id, user_id)
        _require_publish_editor_role(role)
        _validate_publish_report(status, editor_url)
        rows = client.insert("publish_reports", {
            "workspace_id": workspace_id,
            "user_id": user_id,
            "post_id": post_id,
            "channel": channel,
            "status": status,
            "title": title,
            "editor_url": editor_url,
            "saved_at": saved_at,
            "error": error,
            "created_at": now,
            "category": str(req.category or "").strip()[:120],
            "coupang_links": _clean_coupang_links(req.coupang_links)
            or _done_coupang_link_list_hosted(client, workspace_id, post_id),
            "published_at": _report_saved_at(req.published_at) if str(req.published_at or "").strip() else saved_at,
        }) or []
        if not rows:
            raise HTTPException(status_code=403, detail="Publish report write was denied")
        try:
            client.update(
                "naver_blog_drafts",
                {"workspace_id": f"eq.{workspace_id}", "post_id": f"eq.{post_id}", "channel": f"eq.{channel}"},
                {"status": status, "updated_at": now},
            )
        except SupabaseRestError:
            # The report is the source of truth for registration status; a
            # missing/draftless row must not fail the watcher's callback.
            pass
        return {"item": _normalize_report_row(rows[0]), "storage": "server"}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(
                status_code=503,
                detail="발행 상태 저장소 마이그레이션이 아직 적용되지 않았습니다.",
            ) from exc
        _hosted_rest_error(exc)


@app.get("/api/hosted/workspaces/{workspace_id}/publish/report")
def hosted_publish_report_list(
    workspace_id: str,
    request: Request,
    channel: str = "",
    limit: int = 50,
    offset: int = 0,
):
    _validate_workspace_id(workspace_id)
    if limit < 1 or limit > 200:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 200")
    _validate_publish_report_offset(offset)
    normalized_channel = _publish_channel(channel) if str(channel or "").strip() else ""
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, user_id)
        rows = _hosted_publish_report_rows(client, workspace_id, normalized_channel)
        return _publish_report_list_response(rows, limit, offset=offset)
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if exc.status_code == 404:
            raise HTTPException(
                status_code=503,
                detail="발행 상태 저장소 마이그레이션이 아직 적용되지 않았습니다.",
            ) from exc
        _hosted_rest_error(exc)


@app.get("/api/naver-blog/drafts")
def naver_blog_drafts_list(request: Request, workspace_id: str = "", limit: int = 50):
    """List blog drafts (local SQLite or hosted workspace)."""
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100")
    if is_hosted_auth_enabled():
        resolved_workspace, _client, _role = _resolve_hosted_watcher_workspace(request, workspace_id)
        return hosted_naver_blog_drafts_list(resolved_workspace, request, limit=limit)
    db = _local_publish_db()
    try:
        rows = db.execute(
            "SELECT * FROM naver_blog_drafts ORDER BY created_at DESC, post_id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        items = [_manifest_item_from_row(dict(row)) for row in rows]
        return {"items": items, "count": len(items), "storage": "local"}
    finally:
        db.close()


@app.post("/api/naver-blog/drafts")
def naver_blog_draft_save(req: NaverBlogDraftReq, request: Request, workspace_id: str = ""):
    """Create or update one publish-ready blog draft (local or hosted)."""
    if is_hosted_auth_enabled():
        try:
            resolved_workspace, client, role = _resolve_hosted_watcher_workspace(request, workspace_id)
            _require_publish_editor_role(role)
            return _save_hosted_blog_draft(client, resolved_workspace, request.state.hosted_user["user_id"], req)
        except HTTPException:
            raise
        except SupabaseRestError as exc:
            if exc.status_code == 404:
                raise HTTPException(
                    status_code=503,
                    detail="네이버 블로그 초안 저장소 마이그레이션이 아직 적용되지 않았습니다.",
                ) from exc
            _hosted_rest_error(exc)
    channel = _publish_channel(req.channel)
    title = " ".join(req.title.split())[:300]
    if not title:
        raise HTTPException(status_code=422, detail="title is required")
    status = str(req.status or "pending").strip().lower()
    if status not in NAVER_BLOG_DRAFT_STATUSES:
        raise HTTPException(status_code=422, detail="status is not a supported draft status")
    post_id = str(req.post_id or "").strip() or f"nexus-{uuid4().hex[:12]}"
    if not re.fullmatch(r"[A-Za-z0-9._:-]{1,200}", post_id):
        raise HTTPException(status_code=422, detail="post_id contains unsupported characters")
    body_lines = [str(line)[:2000] for line in (req.body_lines or [])][:2000]
    images = []
    for image in (req.images or [])[:100]:
        if not isinstance(image, dict):
            continue
        clean = {}
        for key in ("placeholder", "filename", "url", "alt", "caption", "label"):
            if key in image and image[key] is not None:
                clean[key] = str(image[key])[:2048]
        # 2026-12-31: keep the AI virtual person flag so the approval preview can show the
        # "광고, 가상 인물" label after the draft round-trips through the server.
        for key in ("ai_virtual_person", "virtual_person"):
            if key in image and isinstance(image[key], bool):
                clean[key] = image[key]
        if clean:
            images.append(clean)
    tags = [str(tag).lstrip("#")[:60] for tag in (req.tags or []) if str(tag).strip()][:100]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    db = _local_publish_db()
    try:
        existing = db.execute(
            "SELECT post_id, created_at FROM naver_blog_drafts WHERE post_id=?", (post_id,)
        ).fetchone()
        if existing:
            db.execute(
                "UPDATE naver_blog_drafts SET channel=?, title=?, body_lines_json=?, markdown=?, html=?, "
                "images_json=?, tags_json=?, status=?, updated_at=? WHERE post_id=?",
                (channel, title, json.dumps(body_lines, ensure_ascii=False), str(req.markdown or "")[:200000],
                 str(req.html or "")[:400000], json.dumps(images, ensure_ascii=False), json.dumps(tags, ensure_ascii=False), status, now, post_id),
            )
        else:
            db.execute(
                "INSERT INTO naver_blog_drafts (post_id, workspace_id, channel, title, body_lines_json, "
                "markdown, html, images_json, tags_json, status, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (post_id, "", channel, title, json.dumps(body_lines, ensure_ascii=False),
                 str(req.markdown or "")[:200000], str(req.html or "")[:400000], json.dumps(images, ensure_ascii=False),
                 json.dumps(tags, ensure_ascii=False), status, now, now),
            )
        db.commit()
        row = db.execute("SELECT * FROM naver_blog_drafts WHERE post_id=?", (post_id,)).fetchone()
        return {"item": _manifest_item_from_row(dict(row)), "storage": "local", "created": not existing}
    finally:
        db.close()


@app.get("/api/naver-blog/manifest")
def naver_blog_manifest(request: Request, workspace_id: str = "", channel: str = "naver_blog", limit: int = 20):
    """Stable manifest path used by the home-PC Naver/Tistory watcher."""
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100")
    normalized_channel = _publish_channel(channel)
    if is_hosted_auth_enabled():
        if getattr(request.state, "watcher_api_key", None):
            return _hosted_naver_blog_manifest_by_api_key(
                _validated_watcher_api_key(request), normalized_channel, limit
            )
        try:
            resolved_workspace, client, _role = _resolve_hosted_watcher_workspace(request, workspace_id)
            return _hosted_naver_blog_manifest(client, resolved_workspace, normalized_channel, limit)
        except HTTPException:
            raise
        except SupabaseRestError as exc:
            if exc.status_code == 404:
                raise HTTPException(
                    status_code=503,
                    detail="네이버 블로그 초안 저장소 마이그레이션이 아직 적용되지 않았습니다.",
                ) from exc
            _hosted_rest_error(exc)
    return _local_naver_blog_manifest(normalized_channel, limit)


@app.post("/api/publish/report")
def publish_report_create(req: PublishReportReq, request: Request, workspace_id: str = ""):
    """Receive a publish callback from any channel watcher (all six channels)."""
    channel = _publish_platform(req)
    status = _publish_report_status(req.status)
    editor_url = _safe_editor_url(req.editor_url or req.url)
    saved_at = _report_saved_at(req.saved_at)
    post_id = req.post_id.strip()
    if not post_id:
        raise HTTPException(status_code=422, detail="post_id is required")
    if is_hosted_auth_enabled():
        if getattr(request.state, "watcher_api_key", None):
            _validate_publish_report(status, editor_url)
            return _hosted_publish_report_create_by_api_key(
                _validated_watcher_api_key(request), post_id, channel, status,
                req.title, editor_url, saved_at, req.error,
                category=req.category, coupang_links=req.coupang_links,
                published_at=_report_saved_at(req.published_at) if str(req.published_at or "").strip() else saved_at,
            )
        try:
            resolved_workspace, client, role = _resolve_hosted_watcher_workspace(request, workspace_id)
            user_id = request.state.hosted_user["user_id"]
            _require_publish_editor_role(role)
            _validate_publish_report(status, editor_url)
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            rows = client.insert("publish_reports", {
                "workspace_id": resolved_workspace,
                "user_id": user_id,
                "post_id": post_id,
                "channel": channel,
                "status": status,
                "title": " ".join(req.title.split())[:300],
                "editor_url": editor_url,
                "saved_at": saved_at,
                "error": str(req.error or "").strip()[:1000],
                "created_at": now,
                "category": str(req.category or "").strip()[:120],
                "coupang_links": _clean_coupang_links(req.coupang_links)
                or _done_coupang_link_list_hosted(client, resolved_workspace, post_id),
                "published_at": _report_saved_at(req.published_at) if str(req.published_at or "").strip() else saved_at,
            }) or []
            if not rows:
                raise HTTPException(status_code=403, detail="Publish report write was denied")
            try:
                client.update(
                    "naver_blog_drafts",
                    {"workspace_id": f"eq.{resolved_workspace}", "post_id": f"eq.{post_id}", "channel": f"eq.{channel}"},
                    {"status": status, "updated_at": now},
                )
            except SupabaseRestError:
                pass
            return {"item": _normalize_report_row(rows[0]), "storage": "server", "workspace_id": resolved_workspace}
        except HTTPException:
            raise
        except SupabaseRestError as exc:
            if exc.status_code == 404:
                raise HTTPException(
                    status_code=503,
                    detail="발행 상태 저장소 마이그레이션이 아직 적용되지 않았습니다.",
                ) from exc
            _hosted_rest_error(exc)
    _validate_publish_report(status, editor_url)
    item = _local_publish_report_save(req, channel, status, editor_url, saved_at)
    return {"item": item, "storage": "local"}


@app.get("/api/publish/report")
def publish_report_list(request: Request, workspace_id: str = "", channel: str = "", limit: int = 50, offset: int = 0):
    """Latest registration status per draft/channel for the dashboard and watcher."""
    if limit < 1 or limit > 200:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 200")
    _validate_publish_report_offset(offset)
    normalized_channel = _publish_channel(channel) if str(channel or "").strip() else ""
    if is_hosted_auth_enabled():
        if getattr(request.state, "watcher_api_key", None):
            return _hosted_publish_reports_by_api_key(
                _validated_watcher_api_key(request), normalized_channel, limit, offset
            )
        try:
            resolved_workspace, client, _role = _resolve_hosted_watcher_workspace(request, workspace_id)
            rows = _hosted_publish_report_rows(client, resolved_workspace, normalized_channel)
            return _publish_report_list_response(rows, limit, offset=offset)
        except HTTPException:
            raise
        except SupabaseRestError as exc:
            if exc.status_code == 404:
                raise HTTPException(
                    status_code=503,
                    detail="발행 상태 저장소 마이그레이션이 아직 적용되지 않았습니다.",
                ) from exc
            _hosted_rest_error(exc)
    return _local_publish_report_list(normalized_channel, limit, offset)


# ---------------------------------------------------------------------------
# Coupang Partners link queue, external watcher API keys (X-Api-Key) and
# JTRENDS blog publish queue (issue #262 follow-up)
#
#   GET  /api/hosted/workspaces/{ws}/coupang-link-requests   -> queue + status per {{LINK_n}}
#   POST /api/hosted/workspaces/{ws}/coupang-link-requests   -> queue search keywords (editor+)
#   GET  /api/hosted/workspaces/{ws}/api-keys                -> list keys (owner/admin)
#   POST /api/hosted/workspaces/{ws}/api-keys                -> issue key once (owner/admin)
#   POST /api/hosted/workspaces/{ws}/api-keys/{id}/revoke    -> revoke key (owner/admin)
#   POST /api/hosted/workspaces/{ws}/api-keys/{id}/reveal    -> re-view/copy active key (owner/admin, no-store)
#   GET  /api/coupang-targets?status=pending  (X-Api-Key or Supabase bearer) -> bot targets
#   POST /api/coupang-links                   (X-Api-Key or Supabase bearer) -> short_url + fill drafts
# Local mode (NEXUS_HOSTED_AUTH_ENABLED=false) keeps the same two watcher paths
# against SQLite with the optional NEXUS_WATCHER_API_KEY header check.
# ---------------------------------------------------------------------------
WORKSPACE_API_KEY_COLUMNS = "id,workspace_id,name,key_prefix,scopes,created_by,created_at,last_used_at,revoked_at"
# Ciphertext columns added by 20270102200000_nexus_workspace_api_key_reveal.sql. The list and
# reveal endpoints fall back to WORKSPACE_API_KEY_COLUMNS while the migration is not applied yet.
WORKSPACE_API_KEY_REVEAL_COLUMNS = WORKSPACE_API_KEY_COLUMNS + ",encrypted_key,encrypted_key_version"
WORKSPACE_API_KEY_MISSING_COLUMNS = {"42703", "PGRST204"}
_WORKSPACE_API_KEY_ID_RE = re.compile(r"[0-9a-fA-F-]{36}")
_WORKSPACE_API_KEY_RE = re.compile(r"nxk_[A-Za-z0-9_-]{40,}")


def _workspace_api_key_view(row) -> dict:
    """Safe client view: never returns key_hash or the encrypted copy."""
    if not isinstance(row, dict):
        return {}
    item = {key: value for key, value in row.items()
            if key not in {"key_hash", "encrypted_key", "encrypted_key_version"}}
    item["can_reveal"] = bool(
        row.get("encrypted_key") and row.get("encrypted_key_version") and not row.get("revoked_at")
    )
    return item


def _workspace_api_key_missing_column(exc: SupabaseRestError) -> bool:
    return exc.provider_code in WORKSPACE_API_KEY_MISSING_COLUMNS


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _coupang_link_request_view(row) -> dict:
    item = dict(row) if isinstance(row, dict) else {}
    try:
        slot = int(item.get("slot_index"))
    except (TypeError, ValueError):
        slot = 0
    return {
        "id": str(item.get("id") or ""),
        "draft_id": str(item.get("draft_id") or ""),
        "slot_index": slot,
        "link_variable": f"LINK_{slot}" if 1 <= slot <= 50 else "",
        "keyword": str(item.get("keyword") or ""),
        "product_name": str(item.get("product_name") or ""),
        "short_url": str(item.get("short_url") or ""),
        "status": str(item.get("status") or "pending"),
        "error": str(item.get("error") or ""),
        "created_at": item.get("created_at"),
        "updated_at": item.get("updated_at"),
    }


def _coupang_rpc_error(exc: SupabaseRestError):
    """Translate stable SQLSTATE/PostgREST codes for the Coupang link APIs."""
    code = exc.provider_code
    if code == "28000":
        raise HTTPException(status_code=401, detail="Valid X-Api-Key required") from exc
    if code == "P0002":
        raise HTTPException(status_code=404, detail="Coupang link request was not found") from exc
    if code == "22023":
        raise HTTPException(status_code=422, detail="Coupang link request is invalid") from exc
    if code == "42501":
        raise HTTPException(status_code=403, detail="Workspace access denied") from exc
    if code in ("PGRST202", "PGRST205", "42P01", "42883") or (code is None and exc.status_code == 404):
        raise HTTPException(status_code=503, detail="쿠팡 링크 저장소 마이그레이션이 아직 적용되지 않았습니다.") from exc
    _hosted_rest_error(exc)


def _clean_coupang_short_url(value) -> str:
    url = str(value or "").strip()
    if not url:
        return ""
    if len(url) > 500 or chr(92) in url or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in url):
        raise HTTPException(status_code=422, detail="short_url must be a link.coupang.com URL")
    parsed = urlparse(url)
    if (
        parsed.scheme != "https"
        or (parsed.hostname or "").lower() != "link.coupang.com"
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port is not None
        or not parsed.path
        or parsed.path == "/"
    ):
        raise HTTPException(status_code=422, detail="short_url must be a link.coupang.com URL")
    return url


def _validate_coupang_draft_id(value) -> str:
    draft_id = str(value or "").strip()
    if not _COUPANG_DRAFT_KEY.fullmatch(draft_id):
        raise HTTPException(status_code=422, detail="draft_id is invalid")
    return draft_id


def _normalize_coupang_queue_items(items) -> list[dict]:
    cleaned = []
    seen_slots = set()
    for item in items or []:
        slot = int(item.slot_index)
        keyword = " ".join(str(item.keyword or "").split())[:120]
        product_name = " ".join(str(item.product_name or "").split())[:200]
        if not keyword:
            raise HTTPException(status_code=422, detail="keyword is required")
        if slot in seen_slots:
            raise HTTPException(status_code=422, detail="slot_index must be unique per request")
        seen_slots.add(slot)
        cleaned.append({"slot_index": slot, "keyword": keyword, "product_name": product_name})
    if not cleaned:
        raise HTTPException(status_code=422, detail="At least one link item is required")
    return cleaned


def _replace_coupang_link_placeholder(text: str, slot_index: int, short_url: str) -> str:
    if not text:
        return text
    return re.sub(
        r"\{\{\s*(?:COUPANG_)?LINK_" + str(int(slot_index)) + r"\s*\}\}",
        lambda _m: short_url, str(text),
    )


def _apply_coupang_link_to_hosted_drafts(client, workspace_id: str, user_id: str, draft_id: str, slot_index: int, short_url: str, now: str) -> dict:
    """Fill one issued link.coupang.com URL into the linked blog editor doc and queue drafts."""
    applied = {"editor_docs": 0, "publish_drafts": 0}
    if not draft_id or not slot_index:
        return applied
    docs = client.select("blog_editor_docs", {
        "select": "doc_key,blocks",
        "workspace_id": f"eq.{workspace_id}",
        "doc_key": f"eq.{draft_id}",
        "limit": "5",
    }) or []
    for doc in docs:
        if not isinstance(doc, dict):
            continue
        blocks = doc.get("blocks") if isinstance(doc.get("blocks"), list) else []
        changed = False
        new_blocks = []
        for block in blocks:
            if not isinstance(block, dict):
                new_blocks.append(block)
                continue
            updated = dict(block)
            if str(block.get("type") or "") == "cta":
                match = re.match(r"^(?:(?:COUPANG_)?LINK_)?(\d{1,2})$", str(block.get("slot") or "").strip(), re.I)
                if match and int(match.group(1)) == int(slot_index):
                    updated["url"] = short_url
                    changed = True
            new_blocks.append(updated)
        if not changed:
            continue
        client.update(
            "blog_editor_docs",
            {"workspace_id": f"eq.{workspace_id}", "doc_key": f"eq.{doc.get('doc_key') or draft_id}"},
            {"blocks": new_blocks, "updated_by": user_id, "updated_at": now},
        )
        applied["editor_docs"] += 1
    post_ids = [draft_id, f"{draft_id}:naver_blog", f"{draft_id}:tistory"]
    post_filter = "in.(" + ",".join('"' + post_id + '"' for post_id in post_ids) + ")"
    drafts = client.select("naver_blog_drafts", {
        "select": "post_id,channel,body_lines,markdown,html",
        "workspace_id": f"eq.{workspace_id}",
        "post_id": post_filter,
        "limit": "10",
    }) or []
    for draft in drafts:
        if not isinstance(draft, dict):
            continue
        body_lines = [str(line) for line in _json_list(draft.get("body_lines"))]
        markdown = str(draft.get("markdown") or "")
        html = str(draft.get("html") or "")
        new_body = [_replace_coupang_link_placeholder(line, slot_index, short_url) for line in body_lines]
        new_markdown = _replace_coupang_link_placeholder(markdown, slot_index, short_url)
        new_html = _replace_coupang_link_placeholder(html, slot_index, short_url)
        if new_body == body_lines and new_markdown == markdown and new_html == html:
            continue
        client.update(
            "naver_blog_drafts",
            {"workspace_id": f"eq.{workspace_id}", "post_id": f"eq.{draft.get('post_id')}"},
            {"body_lines": new_body, "markdown": new_markdown, "html": new_html, "updated_at": now},
        )
        applied["publish_drafts"] += 1
    return applied


def init_coupang_tables(db):
    """Local-mode SQLite store for the Coupang link queue."""
    db.executescript("""
        CREATE TABLE IF NOT EXISTS coupang_link_requests (
            id TEXT PRIMARY KEY,
            workspace_id TEXT NOT NULL DEFAULT '',
            user_id TEXT NOT NULL DEFAULT '',
            draft_id TEXT NOT NULL,
            slot_index INTEGER NOT NULL,
            keyword TEXT NOT NULL,
            product_name TEXT NOT NULL DEFAULT '',
            short_url TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'pending',
            error TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE (draft_id, slot_index)
        );
        CREATE INDEX IF NOT EXISTS idx_coupang_link_requests_status
            ON coupang_link_requests (status, created_at);
    """)


def _local_coupang_db():
    db = _local_publish_db()
    init_coupang_tables(db)
    return db


def coupang_link_requests_queue_local(req: CoupangLinkRequestsReq) -> dict:
    """Queue Coupang search keywords into the local SQLite store (single-user studio)."""
    draft_id = _validate_coupang_draft_id(req.draft_id)
    items = _normalize_coupang_queue_items(req.items)
    now = _utc_now_iso()
    db = _local_coupang_db()
    try:
        for item in items:
            row = db.execute(
                "SELECT id, keyword, product_name, status FROM coupang_link_requests WHERE draft_id=? AND slot_index=?",
                (draft_id, item["slot_index"]),
            ).fetchone()
            if not row:
                db.execute(
                    "INSERT INTO coupang_link_requests (id, workspace_id, user_id, draft_id, slot_index, keyword, product_name, short_url, status, error, created_at, updated_at) "
                    "VALUES (?, '', '', ?, ?, ?, ?, '', 'pending', '', ?, ?)",
                    (uuid4().hex, draft_id, item["slot_index"], item["keyword"], item["product_name"], now, now),
                )
                continue
            same = str(row["keyword"]) == item["keyword"] and str(row["product_name"]) == item["product_name"]
            requeue_failed = str(row["status"]) == "failed" and str(row["keyword"]) == item["keyword"]
            if not same or requeue_failed:
                db.execute(
                    "UPDATE coupang_link_requests SET keyword=?, product_name=?, short_url='', status='pending', error='', updated_at=? WHERE id=?",
                    (item["keyword"], item["product_name"], now, row["id"]),
                )
        rows = db.execute(
            "SELECT * FROM coupang_link_requests WHERE draft_id=? ORDER BY slot_index ASC", (draft_id,)
        ).fetchall()
        db.commit()
        out = [_coupang_link_request_view(dict(r)) for r in rows]
        return {"items": out, "count": len(out), "storage": "local"}
    finally:
        db.close()


def _local_coupang_targets(status: str, limit: int, draft_id: str = "") -> list[dict]:
    db = _local_coupang_db()
    try:
        if draft_id:
            rows = db.execute(
                "SELECT * FROM coupang_link_requests WHERE status=? AND draft_id=? ORDER BY created_at ASC, slot_index ASC LIMIT ?",
                (status, draft_id, limit),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT * FROM coupang_link_requests WHERE status=? ORDER BY created_at ASC, slot_index ASC LIMIT ?",
                (status, limit),
            ).fetchall()
        return [_coupang_link_request_view(dict(r)) for r in rows]
    finally:
        db.close()


def _local_coupang_report(req: CoupangLinkReportReq, status: str, short_url: str, error: str) -> dict:
    request_id = str(req.id or "").strip()
    draft_id = str(req.draft_id or "").strip()
    now = _utc_now_iso()
    db = _local_coupang_db()
    try:
        if request_id:
            row = db.execute("SELECT * FROM coupang_link_requests WHERE id=?", (request_id,)).fetchone()
        else:
            row = db.execute(
                "SELECT * FROM coupang_link_requests WHERE draft_id=? AND slot_index=?",
                (draft_id, int(req.slot_index or 0)),
            ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Coupang link request was not found")
        request_row = dict(row)
        db.execute(
            "UPDATE coupang_link_requests SET short_url=?, status=?, error=?, updated_at=? WHERE id=?",
            (short_url, status, error, now, request_row["id"]),
        )
        applied = {"editor_docs": 0, "publish_drafts": 0}
        if status == "done" and short_url:
            slot = int(request_row["slot_index"])
            base_draft = str(request_row["draft_id"])
            drafts = db.execute(
                "SELECT post_id, body_lines_json, markdown, html FROM naver_blog_drafts WHERE post_id IN (?,?,?)",
                (base_draft, f"{base_draft}:naver_blog", f"{base_draft}:tistory"),
            ).fetchall()
            for draft in drafts:
                body_lines = [str(line) for line in _json_list(draft["body_lines_json"])]
                markdown = str(draft["markdown"] or "")
                html = str(draft["html"] or "")
                new_body = [_replace_coupang_link_placeholder(line, slot, short_url) for line in body_lines]
                new_markdown = _replace_coupang_link_placeholder(markdown, slot, short_url)
                new_html = _replace_coupang_link_placeholder(html, slot, short_url)
                if new_body == body_lines and new_markdown == markdown and new_html == html:
                    continue
                db.execute(
                    "UPDATE naver_blog_drafts SET body_lines_json=?, markdown=?, html=?, updated_at=? WHERE post_id=?",
                    (json.dumps(new_body, ensure_ascii=False), new_markdown, new_html, now, draft["post_id"]),
                )
                applied["publish_drafts"] += 1
        db.commit()
        updated = db.execute("SELECT * FROM coupang_link_requests WHERE id=?", (request_row["id"],)).fetchone()
        return {"auth": "local", "item": _coupang_link_request_view(dict(updated)), "applied": applied}
    finally:
        db.close()


@app.get("/api/hosted/workspaces/{workspace_id}/coupang-link-requests")
def hosted_coupang_link_requests_list(workspace_id: str, request: Request, draft_id: str = "", limit: int = 100):
    _validate_workspace_id(workspace_id)
    if limit < 1 or limit > 200:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 200")
    draft_key = _validate_coupang_draft_id(draft_id) if str(draft_id or "").strip() else ""
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    try:
        _require_workspace_member(client, workspace_id, user_id)
        query = {
            "select": "id,draft_id,slot_index,keyword,product_name,short_url,status,error,created_at,updated_at",
            "workspace_id": f"eq.{workspace_id}",
            "order": "slot_index.asc,created_at.asc",
            "limit": str(limit),
        }
        if draft_key:
            query["draft_id"] = f"eq.{draft_key}"
        rows = client.select("coupang_link_requests", query) or []
        items = [_coupang_link_request_view(row) for row in rows if isinstance(row, dict)]
        return {"items": items, "count": len(items), "storage": "server"}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _coupang_rpc_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/coupang-link-requests")
def hosted_coupang_link_requests_queue(workspace_id: str, req: CoupangLinkRequestsReq, request: Request):
    _validate_workspace_id(workspace_id)
    draft_id = _validate_coupang_draft_id(req.draft_id)
    items = _normalize_coupang_queue_items(req.items)
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    now = _utc_now_iso()
    try:
        role = _hosted_workspace_role(client, workspace_id, user_id)
        _require_publish_editor_role(role)
        for item in items:
            existing = client.select("coupang_link_requests", {
                "select": "id,keyword,product_name,status,short_url",
                "workspace_id": f"eq.{workspace_id}",
                "draft_id": f"eq.{draft_id}",
                "slot_index": f"eq.{item['slot_index']}",
                "limit": "1",
            }) or []
            row = existing[0] if existing and isinstance(existing[0], dict) else None
            if row is None:
                client.insert("coupang_link_requests", {
                    "workspace_id": workspace_id,
                    "user_id": user_id,
                    "draft_id": draft_id,
                    "slot_index": item["slot_index"],
                    "keyword": item["keyword"],
                    "product_name": item["product_name"],
                    "short_url": "",
                    "status": "pending",
                    "error": "",
                    "created_at": now,
                    "updated_at": now,
                })
                continue
            same = str(row.get("keyword") or "") == item["keyword"] and str(row.get("product_name") or "") == item["product_name"]
            requeue_failed = str(row.get("status") or "") == "failed" and str(row.get("keyword") or "") == item["keyword"]
            if not same:
                client.update(
                    "coupang_link_requests",
                    {"workspace_id": f"eq.{workspace_id}", "draft_id": f"eq.{draft_id}", "slot_index": f"eq.{item['slot_index']}"},
                    {"keyword": item["keyword"], "product_name": item["product_name"], "short_url": "", "status": "pending", "error": "", "updated_at": now},
                )
            elif requeue_failed:
                client.update(
                    "coupang_link_requests",
                    {"workspace_id": f"eq.{workspace_id}", "draft_id": f"eq.{draft_id}", "slot_index": f"eq.{item['slot_index']}"},
                    {"short_url": "", "status": "pending", "error": "", "updated_at": now},
                )
        rows = client.select("coupang_link_requests", {
            "select": "id,draft_id,slot_index,keyword,product_name,short_url,status,error,created_at,updated_at",
            "workspace_id": f"eq.{workspace_id}",
            "draft_id": f"eq.{draft_id}",
            "order": "slot_index.asc,created_at.asc",
            "limit": "100",
        }) or []
        out = [_coupang_link_request_view(row) for row in rows if isinstance(row, dict)]
        return {"items": out, "count": len(out), "storage": "server"}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _coupang_rpc_error(exc)


@app.get("/api/coupang-link-requests")
def coupang_link_requests_list_local(request: Request, draft_id: str = "", limit: int = 200):
    """Local-mode queue list for the block editor (hosted mode uses the workspace route)."""
    if is_hosted_auth_enabled():
        raise HTTPException(status_code=503, detail="Hosted workspace route required")
    if limit < 1 or limit > 200:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 200")
    draft_key = _validate_coupang_draft_id(draft_id) if str(draft_id or "").strip() else ""
    db = _local_coupang_db()
    try:
        if draft_key:
            rows = db.execute("SELECT * FROM coupang_link_requests WHERE draft_id=? ORDER BY slot_index ASC LIMIT ?", (draft_key, limit)).fetchall()
        else:
            rows = db.execute("SELECT * FROM coupang_link_requests ORDER BY created_at ASC, slot_index ASC LIMIT ?", (limit,)).fetchall()
        items = [_coupang_link_request_view(dict(r)) for r in rows]
        return {"items": items, "count": len(items), "storage": "local"}
    finally:
        db.close()


@app.post("/api/coupang-link-requests")
def coupang_link_requests_queue_endpoint(req: CoupangLinkRequestsReq, request: Request):
    if is_hosted_auth_enabled():
        raise HTTPException(status_code=503, detail="Hosted workspace route required")
    return coupang_link_requests_queue_local(req)


@app.get("/api/coupang-targets")
def coupang_targets(request: Request, status: str = "pending", limit: int = 20, draft_id: str = "", workspace_id: str = ""):
    """Pending {{LINK_n}} keywords for the home-PC Coupang link bot.

    Auth: X-Api-Key (hosted: hashed workspace key via RPC, local: NEXUS_WATCHER_API_KEY)
    or a verified Supabase bearer token (hosted watcher).
    """
    normalized = str(status or "pending").strip().lower()
    if normalized not in _COUPANG_STATUSES:
        raise HTTPException(status_code=422, detail="status must be one of pending, done, failed")
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100")
    draft_key = _validate_coupang_draft_id(draft_id) if str(draft_id or "").strip() else ""
    watcher_key = getattr(request.state, "watcher_api_key", None)
    if is_hosted_auth_enabled():
        if watcher_key:
            if not _COUPANG_API_KEY_PATTERN.fullmatch(str(watcher_key)):
                raise HTTPException(status_code=401, detail="Valid X-Api-Key required")
            try:
                result = SupabaseAnonRpcClient().rpc("coupang_targets_by_api_key", {"p_key": watcher_key, "p_status": normalized, "p_limit": limit})
            except SupabaseRestError as exc:
                _coupang_rpc_error(exc)
            payload = result if isinstance(result, dict) else {}
            rows = [row for row in (payload.get("items") or []) if isinstance(row, dict)]
            if draft_key:
                rows = [row for row in rows if str(row.get("draft_id") or "") == draft_key]
            items = [_coupang_link_request_view(row) for row in rows]
            return {"auth": "api_key", "workspace_id": payload.get("workspace_id"), "status": normalized, "count": len(items), "items": items}
        resolved_workspace, client, _role = _resolve_hosted_watcher_workspace(request, workspace_id)
        query = {
            "select": "id,draft_id,slot_index,keyword,product_name,short_url,status,error,created_at,updated_at",
            "workspace_id": f"eq.{resolved_workspace}",
            "status": f"eq.{normalized}",
            "order": "created_at.asc,slot_index.asc",
            "limit": str(limit),
        }
        if draft_key:
            query["draft_id"] = f"eq.{draft_key}"
        try:
            rows = client.select("coupang_link_requests", query) or []
        except SupabaseRestError as exc:
            _coupang_rpc_error(exc)
        items = [_coupang_link_request_view(row) for row in rows if isinstance(row, dict)]
        return {"auth": "session", "workspace_id": resolved_workspace, "status": normalized, "count": len(items), "items": items}
    items = _local_coupang_targets(normalized, limit, draft_key)
    return {"auth": "local", "status": normalized, "count": len(items), "items": items}


@app.post("/api/coupang-links")
def coupang_link_report(req: CoupangLinkReportReq, request: Request, workspace_id: str = ""):
    """Store one issued link.coupang.com short_url and fill the linked drafts' {{LINK_n}}."""
    status = str(req.status or "done").strip().lower()
    if status not in _COUPANG_STATUSES:
        raise HTTPException(status_code=422, detail="status must be one of pending, done, failed")
    short_url = _clean_coupang_short_url(req.short_url)
    if status == "done" and not short_url:
        raise HTTPException(status_code=422, detail="short_url is required when status is done")
    error = str(req.error or "").strip()[:1000]
    request_id = str(req.id or "").strip()
    draft_id = str(req.draft_id or "").strip()
    if request_id and not re.fullmatch(r"[A-Za-z0-9-]{1,64}", request_id):
        raise HTTPException(status_code=422, detail="id is invalid")
    if draft_id:
        draft_id = _validate_coupang_draft_id(draft_id)
    if not request_id and not (draft_id and req.slot_index):
        raise HTTPException(status_code=422, detail="id or draft_id and slot_index are required")
    watcher_key = getattr(request.state, "watcher_api_key", None)
    if is_hosted_auth_enabled():
        if watcher_key:
            if not _COUPANG_API_KEY_PATTERN.fullmatch(str(watcher_key)):
                raise HTTPException(status_code=401, detail="Valid X-Api-Key required")
            try:
                result = SupabaseAnonRpcClient().rpc("coupang_link_report_by_api_key", {
                    "p_key": watcher_key,
                    "p_short_url": short_url,
                    "p_status": status,
                    "p_id": request_id or None,
                    "p_draft_id": draft_id or None,
                    "p_slot_index": req.slot_index,
                    "p_error": error,
                })
            except SupabaseRestError as exc:
                _coupang_rpc_error(exc)
            payload = result if isinstance(result, dict) else {}
            item = _coupang_link_request_view(payload.get("item")) if isinstance(payload.get("item"), dict) else None
            applied = payload.get("applied") if isinstance(payload.get("applied"), dict) else {"editor_docs": 0, "publish_drafts": 0}
            return {"auth": "api_key", "workspace_id": payload.get("workspace_id"), "item": item, "applied": applied}
        resolved_workspace, client, role = _resolve_hosted_watcher_workspace(request, workspace_id)
        _require_publish_editor_role(role)
        user_id = request.state.hosted_user["user_id"]
        now = _utc_now_iso()
        filters = {"workspace_id": f"eq.{resolved_workspace}"}
        if request_id:
            filters["id"] = f"eq.{request_id}"
        else:
            filters["draft_id"] = f"eq.{draft_id}"
            filters["slot_index"] = f"eq.{req.slot_index}"
        try:
            updated_rows = client.update("coupang_link_requests", filters, {
                "short_url": short_url, "status": status, "error": error, "updated_at": now,
            }) or []
        except SupabaseRestError as exc:
            _coupang_rpc_error(exc)
        if not updated_rows or not isinstance(updated_rows[0], dict):
            raise HTTPException(status_code=404, detail="Coupang link request was not found")
        row = updated_rows[0]
        applied = {"editor_docs": 0, "publish_drafts": 0}
        if status == "done" and short_url:
            try:
                row_slot = int(row.get("slot_index") or req.slot_index or 0)
            except (TypeError, ValueError):
                row_slot = int(req.slot_index or 0)
            try:
                applied = _apply_coupang_link_to_hosted_drafts(
                    client, resolved_workspace, user_id, str(row.get("draft_id") or draft_id or ""), row_slot, short_url, now
                )
            except SupabaseRestError as exc:
                _coupang_rpc_error(exc)
        return {"auth": "session", "workspace_id": resolved_workspace, "item": _coupang_link_request_view(row), "applied": applied}
    return _local_coupang_report(req, status, short_url, error)


def _require_workspace_api_key_admin(client, workspace_id: str, user_id: str):
    try:
        role = _hosted_workspace_role(client, workspace_id, user_id)
    except SupabaseRestError as exc:
        _coupang_rpc_error(exc)
    if str(role or "").lower() not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Workspace owner or admin permission is required")
    return role


@app.get("/api/hosted/workspaces/{workspace_id}/api-keys")
def hosted_workspace_api_keys_list(workspace_id: str, request: Request):
    _validate_workspace_id(workspace_id)
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    try:
        _require_workspace_api_key_admin(client, workspace_id, user_id)
        query = {
            "workspace_id": f"eq.{workspace_id}",
            "order": "created_at.desc",
            "limit": "100",
        }
        try:
            rows = client.select("workspace_api_keys", {"select": WORKSPACE_API_KEY_REVEAL_COLUMNS, **query}) or []
        except SupabaseRestError as exc:
            if not _workspace_api_key_missing_column(exc):
                raise
            # Migration not applied yet: every key behaves like a hash-only legacy key.
            rows = client.select("workspace_api_keys", {"select": WORKSPACE_API_KEY_COLUMNS, **query}) or []
        items = [_workspace_api_key_view(row) for row in rows if isinstance(row, dict)]
        return {"items": items, "count": len(items)}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _coupang_rpc_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/api-keys")
def hosted_workspace_api_key_create(workspace_id: str, req: WorkspaceApiKeyReq, request: Request):
    _validate_workspace_id(workspace_id)
    name = " ".join(str(req.name or "").split())[:60]
    if not name:
        raise HTTPException(status_code=422, detail="name is required")
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    try:
        _require_workspace_api_key_admin(client, workspace_id, user_id)
        key = "nxk_" + secrets.token_urlsafe(32)
        key_hash = hashlib.sha256(key.encode("utf-8")).hexdigest()
        key_prefix = key[:12]
        # Encrypted copy for the owner/admin reveal endpoint (AES-GCM, server-side key).
        # Without a configured token vault the key is still issued hash-only, like before.
        try:
            encrypted = encrypt_workspace_api_key(key)
        except TokenVaultError as exc:
            logger.warning("workspace api key encrypted copy was not stored: %s", exc)
            encrypted = None
        payload = {
            "workspace_id": workspace_id,
            "name": name,
            "key_prefix": key_prefix,
            "key_hash": key_hash,
            "scopes": ["coupang", "publish"],
            "created_by": user_id,
        }
        # workspace_api_keys grants the authenticated role SELECT only on the safe
        # columns (key_hash is insert-only), so PostgREST's return=representation
        # (INSERT ... RETURNING *) is rejected with 42501. Write without a
        # representation and read the safe columns back explicitly.
        stored_encrypted = False
        if encrypted:
            try:
                client.insert("workspace_api_keys", {
                    **payload,
                    "encrypted_key": encrypted["ciphertext_hex"],
                    "encrypted_key_version": encrypted["key_version"],
                }, prefer="return=minimal")
                stored_encrypted = True
            except SupabaseRestError as exc:
                if not _workspace_api_key_missing_column(exc):
                    raise
        if not stored_encrypted:
            # Legacy behavior when the reveal migration is not applied or the vault is off.
            client.insert("workspace_api_keys", payload, prefer="return=minimal")
        rows = client.select("workspace_api_keys", {
            "select": WORKSPACE_API_KEY_COLUMNS,
            "workspace_id": f"eq.{workspace_id}",
            "key_prefix": f"eq.{key_prefix}",
            "order": "created_at.desc",
            "limit": "1",
        }) or []
        if not rows:
            raise HTTPException(status_code=502, detail="Workspace API key was created but could not be read back")
        item = rows[0] if isinstance(rows[0], dict) else {}
        if stored_encrypted:
            item = {**item, "encrypted_key": encrypted["ciphertext_hex"],
                    "encrypted_key_version": encrypted["key_version"]}
        return {"item": _workspace_api_key_view(item), "key": key}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _coupang_rpc_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/api-keys/{key_id}/revoke")
def hosted_workspace_api_key_revoke(workspace_id: str, key_id: str, request: Request):
    _validate_workspace_id(workspace_id)
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", key_id or ""):
        raise HTTPException(status_code=422, detail="key id is invalid")
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    try:
        _require_workspace_api_key_admin(client, workspace_id, user_id)
        client.update(
            "workspace_api_keys",
            {"workspace_id": f"eq.{workspace_id}", "id": f"eq.{key_id}"},
            {"revoked_at": _utc_now_iso()},
            prefer="return=minimal",
        )
        rows = client.select("workspace_api_keys", {
            "select": WORKSPACE_API_KEY_COLUMNS,
            "workspace_id": f"eq.{workspace_id}",
            "id": f"eq.{key_id}",
            "limit": "1",
        }) or []
        if not rows:
            raise HTTPException(status_code=404, detail="API key was not found")
        item = _workspace_api_key_view(rows[0])
        return {"item": item}
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        _coupang_rpc_error(exc)


@app.post("/api/hosted/workspaces/{workspace_id}/api-keys/{key_id}/reveal")
def hosted_workspace_api_key_reveal(workspace_id: str, key_id: str, request: Request):
    """Owner/admin re-view or copy of an active API key (decrypted from its stored copy)."""
    _validate_workspace_id(workspace_id)
    if not _WORKSPACE_API_KEY_ID_RE.fullmatch(key_id or ""):
        raise HTTPException(status_code=422, detail="key id is invalid")
    user_id = request.state.hosted_user["user_id"]
    client = _hosted_rest_client(request)
    try:
        _require_workspace_api_key_admin(client, workspace_id, user_id)
        rows = client.select("workspace_api_keys", {
            "select": WORKSPACE_API_KEY_REVEAL_COLUMNS,
            "workspace_id": f"eq.{workspace_id}",
            "id": f"eq.{key_id}",
            "limit": "1",
        }) or []
        if not rows:
            raise HTTPException(status_code=404, detail="API key was not found")
        row = rows[0] if isinstance(rows[0], dict) else {}
        if row.get("revoked_at"):
            raise HTTPException(status_code=409, detail="Revoked API keys cannot be revealed")
        ciphertext = str(row.get("encrypted_key") or "")
        key_version = str(row.get("encrypted_key_version") or "")
        if not ciphertext or not key_version:
            raise HTTPException(
                status_code=409,
                detail="This key was issued before encrypted storage was added; revoke it and issue a new key to reveal it again",
            )
        try:
            validate_token_vault_config()
        except TokenVaultError as exc:
            raise HTTPException(status_code=503, detail="API key encryption is not configured on the server") from exc
        try:
            key = decrypt_workspace_api_key(ciphertext, key_version)
        except TokenVaultError as exc:
            raise HTTPException(status_code=409, detail="Stored API key could not be verified") from exc
        prefix = str(row.get("key_prefix") or "")
        if not _WORKSPACE_API_KEY_RE.fullmatch(key) or (prefix and not key.startswith(prefix)):
            raise HTTPException(status_code=409, detail="Stored API key could not be verified")
        return JSONResponse(
            content={"item": _workspace_api_key_view(row), "key": key},
            headers={"Cache-Control": "no-store", "Pragma": "no-cache", "Vary": "Authorization"},
        )
    except HTTPException:
        raise
    except SupabaseRestError as exc:
        if _workspace_api_key_missing_column(exc):
            raise HTTPException(status_code=503, detail="API key reveal migration is not applied") from exc
        _coupang_rpc_error(exc)
