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

    async def gate(request, call_next):
        if request.url.path == INTERNAL_YOUTUBE_UPLOAD_PATH and request.method == "POST":
            try:
                return JSONResponse(internal_youtube_upload_run_once(request))
            except HTTPException as exc:
                return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
        return await call_next(request)

    app.middleware("http")(gate)
    return gate
