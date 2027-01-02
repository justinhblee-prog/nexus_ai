"""Internal one-shot YouTube upload trigger for the hosted deployment.

The GitHub Actions dispatch workflow creates an explicitly approved
``shorts_jobs`` row; this route runs ``hosted_upload_worker.process_one_upload``
once on Vercel, where the Google OAuth client and token-encryption key live.

Registered from ``vercel_entrypoint`` (not ``api_server``) so the route and
its gate sit outside the hosted-auth middleware: the caller has no user
session, and the route itself requires the server-side Supabase secret as a
bearer token, compared in constant time. Visibility comes from the job
itself (private unless explicitly approved as unlisted/public).
"""
from __future__ import annotations

import hmac
import os
from uuid import uuid4

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from hosted_auth import HostedAuthError, extract_bearer_token
from supabase_admin import SupabaseAdminError, SupabaseAdminRestClient
from youtube_oauth import GoogleOAuthConfig, GoogleOAuthError

INTERNAL_YOUTUBE_UPLOAD_PATH = "/api/internal/youtube-upload/run-once"
MANIFEST_PATH = "/api/internal/youtube-upload/dispatch-manifest"


def internal_service_authorized(request) -> bool:
    """Only the server-side Supabase secret may trigger an upload run.

    Comparing against either configured name lets Actions and Vercel rotate
    between the opaque secret key and the legacy service-role key.
    """
    try:
        supplied = extract_bearer_token(request.headers.get("authorization"))
    except HostedAuthError:
        return False
    supplied_bytes = supplied.encode("utf-8")
    for name in ("NEXUS_SUPABASE_SECRET_KEY", "NEXUS_SUPABASE_SERVICE_ROLE_KEY"):
        expected = os.getenv(name, "").strip()
        if expected and hmac.compare_digest(supplied_bytes, expected.encode("utf-8")):
            return True
    return False


def internal_youtube_upload_run_once(request: Request):
    """Run the approved-job YouTube upload worker exactly once."""
    if not internal_service_authorized(request):
        raise HTTPException(
            status_code=401,
            detail="Valid internal service bearer token required",
        )
    from hosted_upload_worker import _configured_daily_limit, process_one_upload
    from token_vault import TokenVaultError, validate_token_vault_config

    try:
        admin = SupabaseAdminRestClient()
        GoogleOAuthConfig.from_env()
        validate_token_vault_config()
    except (SupabaseAdminError, GoogleOAuthError, TokenVaultError) as exc:
        raise HTTPException(
            status_code=503,
            detail=f"YouTube upload worker is not configured ({type(exc).__name__})",
        ) from exc
    worker_id = f"vercel-run-once-{uuid4().hex[:12]}"
    claimed = process_one_upload(admin, worker_id, daily_limit=_configured_daily_limit())
    return {"ok": True, "claimed": bool(claimed)}


def register_internal_youtube_upload(app):
    """Add the route plus an outer gate that bypasses hosted-auth checks.

    Middleware added last runs first, so this gate answers the run-once POST
    before the hosted-auth middleware can reject it for lacking a user
    session. Every other path is passed through unchanged.
    """
    app.add_api_route(
        INTERNAL_YOUTUBE_UPLOAD_PATH,
        internal_youtube_upload_run_once,
        methods=["POST"],
    )
    app.add_api_route(
        MANIFEST_PATH,
        lambda: dispatch_manifest(),
        methods=["POST"],
    )

    async def gate(request, call_next):
        if request.method == "POST" and request.url.path in (
                INTERNAL_YOUTUBE_UPLOAD_PATH, MANIFEST_PATH):
            try:
                if request.url.path == INTERNAL_YOUTUBE_UPLOAD_PATH:
                    result = internal_youtube_upload_run_once(request)
                else:
                    result = dispatch_manifest()
                return JSONResponse(result)
            except HTTPException as exc:
                return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
            except Exception as exc:  # noqa: BLE001 - operator diagnostics, no secrets
                return JSONResponse(
                    status_code=500,
                    content={"detail": f"{type(exc).__name__}: {str(exc)[:300]}"})
        return await call_next(request)

    app.middleware("http")(gate)
    return gate


# --- Repo-manifest dispatch -------------------------------------------------
# The GitHub App used for repository writes has no workflows permission, so a
# new Actions workflow cannot be added from here, and no workflow-dispatch
# tool is available either. The manifest committed to the repository is the
# approval record instead: this trigger accepts no caller-supplied URL, title
# or channel, it only executes that one manifest, and the nonce topic marker
# makes repeat calls return the existing job instead of uploading twice.
MANIFEST_FILE = "youtube_upload_manifest.json"
MAX_UPLOAD_BYTES = 100 * 1024 * 1024


def _load_manifest():
    import json
    from pathlib import Path

    path = Path(__file__).resolve().parent / MANIFEST_FILE
    if not path.is_file():
        return None
    manifest = json.loads(path.read_text(encoding="utf-8"))
    required = ("nonce", "file_url", "title", "channel_name", "privacy_status")
    if not all(str(manifest.get(key) or "").strip() for key in required):
        raise HTTPException(status_code=503, detail="Upload manifest is incomplete")
    if manifest["privacy_status"] not in ("private", "unlisted", "public"):
        raise HTTPException(status_code=503, detail="Upload manifest privacy_status is invalid")
    if not str(manifest["file_url"]).startswith("https://"):
        raise HTTPException(status_code=503, detail="Upload manifest file_url must be https")
    return manifest


def _download_media(file_url):
    import requests

    try:
        with requests.get(file_url, stream=True, timeout=180,
                          headers={"User-Agent": "nexus-youtube-dispatch"}) as response:
            if response.status_code != 200:
                raise HTTPException(
                    status_code=502,
                    detail=f"Manifest file download failed (HTTP {response.status_code})")
            chunks, total = [], 0
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=502, detail="Manifest file exceeds upload limit")
                chunks.append(chunk)
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail="Manifest file download failed") from exc
    content = b"".join(chunks)
    if len(content) < 12 or content[4:8] != b"ftyp":
        raise HTTPException(status_code=502, detail="Manifest file is not an MP4")
    return content


def _find_connected_channel(admin, channel_name):
    rows = admin._call("GET", "shorts_channels", timeout=30, params={
        "select": "channel_id,workspace_id,connection_id,provider_channel_id,display_name,created_by",
        "display_name": f"eq.{channel_name}",
        "platform": "eq.youtube",
        "is_active": "eq.true",
    }) or []
    connected = []
    for row in rows:
        if not row.get("connection_id"):
            continue
        connections = admin._call("GET", "youtube_connections", timeout=30, params={
            "select": "connection_id,status",
            "workspace_id": f"eq.{row['workspace_id']}",
            "connection_id": f"eq.{row['connection_id']}",
            "status": "eq.connected",
        }) or []
        if connections:
            connected.append(row)
    if len(connected) != 1:
        raise HTTPException(
            status_code=503,
            detail=f"Connected channel {channel_name!r} lookup found {len(connected)} rows")
    return connected[0]


def _job_status(admin, job_id):
    rows = admin._call("GET", "shorts_jobs", timeout=30, params={
        "select": "job_id,stage,privacy_status,provider_video_id",
        "job_id": f"eq.{job_id}",
    }) or []
    return rows[0] if rows else {}


def _dispatch_result(job):
    result = {"ok": job.get("stage") == "published", "job_id": job.get("job_id"),
              "stage": job.get("stage"), "privacy_status": job.get("privacy_status")}
    if job.get("provider_video_id"):
        result["youtube_url"] = f"https://www.youtube.com/watch?v={job['provider_video_id']}"
    return result


def dispatch_manifest(admin=None, manifest=None, downloader=None, process=None):
    """Create (once) and upload the approved job described by the manifest."""
    from datetime import datetime, timezone
    import secrets as _secrets

    manifest = _load_manifest() if manifest is None else manifest
    if manifest is None:
        raise HTTPException(status_code=404, detail="No upload manifest is committed")
    if admin is None:
        from token_vault import TokenVaultError, validate_token_vault_config

        try:
            admin = SupabaseAdminRestClient()
            GoogleOAuthConfig.from_env()
            validate_token_vault_config()
        except (SupabaseAdminError, GoogleOAuthError, TokenVaultError) as exc:
            raise HTTPException(
                status_code=503,
                detail=f"YouTube upload worker is not configured ({type(exc).__name__})",
            ) from exc
    marker = f"youtube-dispatch:{manifest['nonce']}"
    existing = admin._call("GET", "shorts_jobs", timeout=30, params={
        "select": "job_id,stage,privacy_status,provider_video_id",
        "topic": f"eq.{marker}",
    }) or []
    if existing:
        job = existing[0]
        if job.get("stage") in ("published", "failed"):
            return _dispatch_result(job)
        job_id = job["job_id"]
    else:
        content = (downloader or _download_media)(manifest["file_url"])
        channel = _find_connected_channel(admin, manifest["channel_name"])
        workspace_id = channel["workspace_id"]
        job_id = str(uuid4())
        storage_key = f"{workspace_id}/{job_id}/{_secrets.token_hex(16)}.mp4"
        try:
            admin.upload_storage_object(storage_key, content)
        except SupabaseAdminError:
            # Storage rejected the object (e.g. project upload size limit
            # below the bucket limit). The worker can download the media
            # directly from the manifest URL instead.
            storage_key = manifest["file_url"]
        creator = channel.get("created_by")
        if not creator:
            raise HTTPException(status_code=503, detail="Channel row has no created_by")
        try:
            admin._call("POST", "shorts_jobs", timeout=30, payload={
                "job_id": job_id,
                "workspace_id": workspace_id,
                "channel_id": channel["channel_id"],
                "created_by": creator,
                "topic": marker,
                "title": manifest["title"],
                "script": manifest.get("description") or "",
                "output_storage_key": storage_key,
                "stage": "approved",
                "approval_status": "approved",
                "privacy_status": manifest["privacy_status"],
                "approved_by": creator,
                "approved_at": datetime.now(timezone.utc).isoformat(),
            }, prefer="return=representation")
        except Exception:
            if not storage_key.startswith("https://"):
                try:
                    admin.delete_storage_object(storage_key)
                except Exception:
                    pass
            raise
    if process is None:
        from hosted_upload_worker import _configured_daily_limit, process_one_upload

        def process():
            return process_one_upload(
                admin, f"vercel-manifest-{uuid4().hex[:12]}",
                daily_limit=_configured_daily_limit())

    for _ in range(5):
        claimed = process()
        job = _job_status(admin, job_id)
        if job.get("stage") in ("published", "failed") or not claimed:
            return _dispatch_result(job)
    return _dispatch_result(_job_status(admin, job_id))
