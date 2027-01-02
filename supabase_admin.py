"""Server-only Supabase admin REST adapter for privileged Supabase operations.

Accepts the current opaque sb_secret_* key or a legacy service_role JWT.
Opaque secret keys are sent only in the apikey header; legacy JWT keys are
also sent as Authorization: Bearer for backward compatibility. Never expose
either key to browser code or return it from this module.
"""
from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
import os
import re
from typing import Mapping
from urllib.parse import quote

import requests

from social_platforms import is_manual_registration_scopes


class SupabaseAdminError(RuntimeError):
    def __init__(self, message: str, status_code: int = 502,
                 provider_status: int | None = None, provider_code: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        # HTTP status and short error code from the server, for logs only.
        self.provider_status = provider_status
        self.provider_code = provider_code


def _error_code(response) -> str | None:
    """PostgREST/SQLSTATE code only; messages and details can quote row data."""
    try:
        code = response.json().get("code")
    except (ValueError, AttributeError):
        return None
    return code if isinstance(code, str) and re.fullmatch(r"[A-Za-z0-9]{1,12}", code) else None


_ALLOWED_RPCS = {
    "store_youtube_oauth_state",
    "consume_youtube_oauth_state",
    "upsert_youtube_oauth_credential",
    "get_youtube_oauth_credential",
    "upsert_social_oauth_credential",
    "get_social_oauth_credential",
    "delete_youtube_oauth_credential",
    "claim_next_shorts_job",
    "claim_next_shorts_job_for_workspace",
    "heartbeat_shorts_job",
    "finish_shorts_job",
    "claim_next_approved_shorts_job",
    "claim_next_due_scheduled_shorts_job",
    "quarantine_expired_shorts_uploads",
    "heartbeat_shorts_upload_job",
    "record_shorts_upload_video_id",
    "finish_shorts_upload",
    "list_account_deletion_storage_objects",
    "list_account_deletion_active_leases",
    "mark_account_deletion_tombstone",
    "enqueue_account_deletion",
    "get_account_deletion_request",
    "claim_next_account_deletion_request",
    "heartbeat_account_deletion_request",
    "mark_account_deletion_sessions_revoked",
    "heartbeat_account_deletion_worker",
    "is_account_deletion_worker_online",
    "update_account_deletion_request",
    "delete_account_deletion_private_user_rows",
    "count_account_deletion_private_user_rows",
    "get_account_deletion_oauth_state",
    "set_account_deletion_oauth_state",
    "get_youtube_disconnect_state",
    "set_youtube_disconnect_state",
    "reserve_tiktok_inbox_init_with_consent",
    "record_tiktok_inbox_init_result",
    "mark_tiktok_inbox_init_unknown",
    "reserve_tiktok_inbox_status_poll",
    "record_tiktok_inbox_status",
    "get_tiktok_inbox_delivery",
    "list_tiktok_inbox_deliveries",
    "reserve_instagram_reels_publish",
    "record_instagram_reels_container",
    "mark_instagram_reels_failed",
    "begin_instagram_reels_media_publish",
    "record_instagram_reels_published",
    "mark_instagram_reels_outcome_unknown",
    "get_instagram_reels_delivery",
    "list_instagram_reels_deliveries",
    "reserve_naver_search_trend_request",
    "finish_hosted_studio_asset_cleanup",
    "purge_public_trend_video_runs",
    "list_public_trend_videos_to_recheck",
    "plan_public_trend_candidates",
    "save_public_trend_candidates",
    "get_public_trend_video_map",
    "get_public_trend_expert_points",
    "list_auto_make_plans",
    "place_auto_make_orders",
}


def _is_service_role_jwt(value: str) -> bool:
    parts = value.split(".")
    if len(parts) != 3:
        return False
    try:
        payload = parts[1] + ("=" * (-len(parts[1]) % 4))
        claims = json.loads(base64.urlsafe_b64decode(payload.encode("ascii")))
        return isinstance(claims, dict) and claims.get("role") == "service_role"
    except Exception:
        return False


def _is_supabase_secret_key(value: str) -> bool:
    # Supabase opaque secret keys are API keys, not JWTs. Never put them in
    # Authorization: Bearer: the hosted gateway accepts them via apikey only.
    return value.startswith("sb_secret_") and len(value) > len("sb_secret_")




class SupabaseAdminRestClient:
    def __init__(self, env: Mapping[str, str] | None = None, http_request=None):
        values = os.environ if env is None else env
        self.base_url = values.get("NEXUS_SUPABASE_URL", "").strip().rstrip("/")
        self.service_key = (
            values.get("NEXUS_SUPABASE_SECRET_KEY", "").strip()
            or values.get("NEXUS_SUPABASE_SERVICE_ROLE_KEY", "").strip()
        )
        self.uses_opaque_secret_key = _is_supabase_secret_key(self.service_key)
        if not self.base_url.startswith("https://") or not self.service_key:
            raise SupabaseAdminError("Server-side Supabase admin configuration is missing", 503)
        if not self.uses_opaque_secret_key and not _is_service_role_jwt(self.service_key):
            raise SupabaseAdminError(
                "NEXUS_SUPABASE_SECRET_KEY must be an sb_secret_* key or a legacy service_role JWT",
                503,
            )
        self.http_request = http_request or requests.request

    def _authorization_header(self) -> dict[str, str]:
        if self.uses_opaque_secret_key:
            return {}
        return {"Authorization": f"Bearer {self.service_key}"}

    def _call(self, method: str, path: str, params=None, payload=None, prefer=None, timeout=8):
        headers = {
            "apikey": self.service_key,
            **self._authorization_header(),
            "Accept": "application/json",
        }
        if payload is not None:
            headers["Content-Type"] = "application/json"
        if prefer:
            headers["Prefer"] = prefer
        try:
            response = self.http_request(
                method,
                f"{self.base_url}/rest/v1/{path}",
                params=params,
                json=payload,
                headers=headers,
                timeout=timeout,
            )
        except requests.RequestException as exc:
            raise SupabaseAdminError("Supabase admin service is temporarily unavailable") from exc
        if response.status_code == 204:
            return None
        if not 200 <= response.status_code < 300:
            raise SupabaseAdminError(
                "Supabase admin operation failed",
                response.status_code if 400 <= response.status_code < 500 else 502,
                provider_status=response.status_code,
                provider_code=_error_code(response),
            )
        try:
            return response.json()
        except ValueError:
            return None

    def rpc(self, name: str, payload: dict, timeout=8):
        if name not in _ALLOWED_RPCS:
            raise ValueError("Unsupported Supabase admin RPC")
        if timeout == 8:  # keep the default call shape for existing callers/tests
            return self._call("POST", f"rpc/{quote(name, safe='')}", payload=payload)
        return self._call("POST", f"rpc/{quote(name, safe='')}", payload=payload, timeout=timeout)


    def finish_hosted_studio_asset_cleanup(self, cleanup_id, success, error_code=None):
        value = str(cleanup_id)
        if not re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value):
            raise ValueError("Studio cleanup ID is invalid")
        if not isinstance(success, bool):
            raise ValueError("Studio cleanup outcome must be boolean")
        if error_code is not None and (
            not isinstance(error_code, str) or not re.fullmatch(r"[a-z0-9_]{1,64}", error_code)
        ):
            raise ValueError("Studio cleanup error code is invalid")
        return self.rpc("finish_hosted_studio_asset_cleanup", {
            "p_cleanup_id": value,
            "p_success": success,
            "p_error_code": error_code,
        }) is True

    def reserve_naver_search_trend_request(self, month, budget):
        if not isinstance(month, str) or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
            raise ValueError("NAVER trend budget month is invalid")
        if isinstance(budget, bool) or not isinstance(budget, int) or not 1 <= budget <= 50000:
            raise ValueError("NAVER trend monthly budget is invalid")
        return self.rpc("reserve_naver_search_trend_request", {
            "p_month": month,
            "p_budget": budget,
        }) is True

    def store_oauth_state(self, state_hash, user_id, workspace_id, redirect_uri, return_uri, code_verifier, expires_at, provider="youtube"):
        if provider not in {"youtube", "tiktok", "instagram", "facebook", "linkedin"}:
            raise ValueError("Unsupported social OAuth provider")
        return self.rpc("store_youtube_oauth_state", {
            "p_state_hash": state_hash,
            "p_user_id": user_id,
            "p_workspace_id": workspace_id,
            "p_provider": provider,
            "p_redirect_uri": redirect_uri,
            "p_return_uri": return_uri,
            "p_code_verifier": code_verifier,
            "p_expires_at": expires_at,
        })

    def consume_oauth_state(self, state_hash):
        rows = self.rpc("consume_youtube_oauth_state", {"p_state_hash": state_hash}) or []
        return rows[0] if rows else None

    def upsert_connection(self, payload):
        return self._call(
            "POST",
            "youtube_connections",
            params={"on_conflict": "workspace_id,provider,provider_account_id"},
            payload=payload,
            prefer="resolution=merge-duplicates,return=representation",
        ) or []

    def upsert_channel(self, payload):
        return self._call(
            "POST",
            "shorts_channels",
            params={"on_conflict": "workspace_id,platform,provider_channel_id"},
            payload=payload,
            prefer="resolution=merge-duplicates,return=representation",
        ) or []

    def save_analytics_snapshot(self, workspace_id, channel_id, metrics, period="month"):
        """Persist provider-fetched metrics for a workspace channel without exposing service credentials."""
        workspace = str(workspace_id or "")
        channel = str(channel_id or "")
        if not re.fullmatch(r"wsp_[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", workspace):
            raise ValueError("Analytics workspace ID is invalid")
        if not re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", channel):
            raise ValueError("Analytics channel ID is invalid")
        if period not in {"day", "week", "month"} or not isinstance(metrics, dict):
            raise ValueError("Analytics snapshot payload is invalid")
        return self._call(
            "POST",
            "shorts_analytics_snapshots",
            payload={
                "workspace_id": workspace,
                "channel_id": channel,
                "period": period,
                "metrics": metrics,
            },
            prefer="return=minimal",
        )

    def upsert_public_trend_signals(self, rows):
        if not isinstance(rows, list) or not rows:
            return []
        if len(rows) > 100:
            raise ValueError("Public trend upsert batches may contain at most 100 rows")
        return self._call(
            "POST",
            "public_trend_signals",
            params={"on_conflict": "period_type,region,source_name,topic"},
            payload=rows,
            prefer="resolution=merge-duplicates,return=minimal",
        ) or []

    def delete_stale_public_trend_signals(self, period_type, source_name, created_before):
        if period_type not in ("daily", "weekly"):
            raise ValueError("Public trend period is invalid")
        if not isinstance(source_name, str) or not source_name.strip() or len(source_name) > 120:
            raise ValueError("Public trend source name is invalid")
        if not isinstance(created_before, str) or not created_before.strip():
            raise ValueError("Public trend cutoff timestamp is invalid")
        return self._call(
            "DELETE",
            "public_trend_signals",
            params={
                "period_type": f"eq.{period_type}",
                "source_name": f"eq.{source_name.strip()}",
                "created_at": f"lt.{created_before}",
            },
            prefer="return=minimal",
        )

    def latest_public_trend_signal_created_at(self, period_type: str = "daily"):
        """Newest created_at in public_trend_signals for one period, or None.

        Used by the scheduled collector's freshness guard: a retry slot skips
        collection when the latest daily write is recent enough.
        """
        if period_type not in ("daily", "weekly"):
            raise ValueError("Public trend period is invalid")
        rows = self._call(
            "GET", "public_trend_signals",
            params={
                "period_type": f"eq.{period_type}",
                "select": "created_at",
                "order": "created_at.desc",
                "limit": "1",
            },
        )
        if isinstance(rows, list) and rows and isinstance(rows[0], dict):
            value = rows[0].get("created_at")
            return str(value) if value else None
        return None

    def insert_public_trend_observations(self, rows):
        if not isinstance(rows, list) or not rows:
            return []
        if len(rows) > 100:
            raise ValueError("Trend observation batches may contain at most 100 rows")
        return self._call(
            "POST", "public_trend_signal_observations",
            params={"on_conflict": "period_type,region,source_name,topic,observed_at"},
            payload=rows,
            prefer="resolution=ignore-duplicates,return=minimal",
        ) or []

    def insert_public_trend_video_run(self, scan, videos):
        """Store one wide-discovery run: the scan row first, then its videos in batches."""
        if not isinstance(scan, dict) or not scan.get("run_at") or not scan.get("regions"):
            raise ValueError("Trend video scan payload is invalid")
        if not videos or any(video.get("run_at") != scan["run_at"] for video in videos):
            raise ValueError("Trend video rows must belong to the scan")
        self._call("POST", "public_trend_video_scans", params={"on_conflict": "run_at"}, payload=scan,
                   prefer="resolution=merge-duplicates,return=minimal")
        for start in range(0, len(videos), 500):
            self._call("POST", "public_trend_video_runs", params={"on_conflict": "run_at,video_id"},
                       payload=videos[start:start + 500], prefer="resolution=ignore-duplicates,return=minimal")

    def list_public_trend_videos_to_recheck(self, run_at):
        rows = self.rpc("list_public_trend_videos_to_recheck", {"p_run_at": str(run_at)})
        return [value for value in rows if isinstance(value, str)] if isinstance(rows, list) else []

    def plan_public_trend_candidates(self, run_at):
        # Aggregates a week of chart runs; the default 8s client timeout is too tight.
        plan = self._candidate_rpc("plan_public_trend_candidates", {"p_run_at": str(run_at)})
        if not isinstance(plan, dict) or not isinstance(plan.get("channels"), list) or not isinstance(plan.get("measure"), list):
            raise ValueError("Trend candidate plan is invalid")
        return plan

    def _candidate_rpc(self, name, payload):
        """Candidate plan/save with a longer timeout and one retry.

        Both are safe to retry: plan is read-only and save is idempotent for the
        same run stamp (ON CONFLICT DO NOTHING on candidates, views and the scan).
        A single 8s attempt used to lose the whole run silently.
        """
        for attempt in (1, 2):
            try:
                return self.rpc(name, payload, timeout=30)
            except SupabaseAdminError as exc:
                if attempt == 2 or not (exc.provider_status is None or exc.provider_status >= 500):
                    raise

    def save_public_trend_candidates(self, run_at, scan, candidates, views, channels):
        return self._candidate_rpc("save_public_trend_candidates", {
            "p_run_at": str(run_at), "p_scan": scan, "p_candidates": candidates, "p_views": views, "p_channels": channels})

    def purge_public_trend_video_runs(self, days):
        return self.rpc("purge_public_trend_video_runs", {"p_days": int(days)})

    def upsert_public_trend_scan(self, payload):
        if not isinstance(payload, dict) or payload.get("period_type") not in ("daily", "weekly"):
            raise ValueError("Public trend scan payload is invalid")
        return self._call(
            "POST",
            "public_trend_scans",
            params={"on_conflict": "period_type"},
            payload=payload,
            prefer="resolution=merge-duplicates,return=minimal",
        )

    def update_channels(self, workspace_id, connection_id, payload):
        return self._call(
            "PATCH",
            "shorts_channels",
            params={"workspace_id": f"eq.{workspace_id}", "connection_id": f"eq.{connection_id}"},
            payload=payload,
            prefer="return=representation",
        ) or []

    def claim_next_due_scheduled_shorts_job(self, worker_id, lease_seconds=600, max_attempts=2, daily_limit=30):
        self.rpc("quarantine_expired_shorts_uploads", {})
        rows = self.rpc("claim_next_due_scheduled_shorts_job", {
            "p_worker_id": worker_id,
            "p_lease_seconds": lease_seconds,
            "p_max_attempts": max_attempts,
            "p_daily_limit": daily_limit,
        }) or []
        return rows[0] if rows else None

    def claim_next_approved_shorts_job(self, worker_id, lease_seconds=600, max_attempts=2, daily_limit=30):
        # Expired leases without a persisted provider ID are ambiguous: YouTube
        # may have accepted the upload before the worker lost its response.
        # Quarantine those jobs before claiming more work to prevent duplicates.
        self.rpc("quarantine_expired_shorts_uploads", {})
        rows = self.rpc("claim_next_approved_shorts_job", {
            "p_worker_id": worker_id,
            "p_lease_seconds": lease_seconds,
            "p_max_attempts": max_attempts,
            "p_daily_limit": daily_limit,
        }) or []
        return rows[0] if rows else None

    def heartbeat_shorts_upload_job(self, job_id, lease_token, lease_seconds=600):
        return self.rpc("heartbeat_shorts_upload_job", {
            "p_job_id": job_id,
            "p_lease_token": lease_token,
            "p_lease_seconds": lease_seconds,
        })

    def record_shorts_upload_video_id(self, job_id, lease_token, video_id, channel_id, privacy_status):
        return self.rpc("record_shorts_upload_video_id", {
            "p_job_id": job_id,
            "p_lease_token": lease_token,
            "p_provider_video_id": video_id,
            "p_verified_channel_id": channel_id,
            "p_privacy_status": privacy_status,
        })

    def finish_shorts_upload(self, job_id, lease_token, success, video_id=None, error=None, max_attempts=2):
        return self.rpc("finish_shorts_upload", {
            "p_job_id": job_id,
            "p_lease_token": lease_token,
            "p_success": success,
            "p_provider_video_id": video_id,
            "p_error": error,
            "p_max_attempts": max_attempts,
        })

    def reserve_tiktok_inbox_init(
        self, variant_id, idempotency_key, consent_user_id, consent_version, content_sha256
    ):
        uuid_pattern = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
        if not re.fullmatch(uuid_pattern, str(variant_id or "")):
            raise ValueError("TikTok variant ID is invalid")
        if not isinstance(idempotency_key, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{16,128}", idempotency_key):
            raise ValueError("TikTok delivery idempotency key is invalid")
        if not re.fullmatch(uuid_pattern, str(consent_user_id or "")):
            raise ValueError("TikTok consent actor ID is invalid")
        if consent_version != "tiktok-inbox-v1":
            raise ValueError("TikTok consent version is invalid")
        if not isinstance(content_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", content_sha256):
            raise ValueError("TikTok reviewed-content digest is invalid")
        rows = self.rpc("reserve_tiktok_inbox_init_with_consent", {
            "p_variant_id": variant_id,
            "p_idempotency_key": idempotency_key,
            "p_consent_user_id": consent_user_id,
            "p_consent_version": consent_version,
            "p_content_sha256": content_sha256,
        })
        return rows if isinstance(rows, dict) else None

    def record_tiktok_inbox_init_result(self, delivery_id, publish_id):
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", str(delivery_id or "")):
            raise ValueError("TikTok delivery ID is invalid")
        if not isinstance(publish_id, str) or not 1 <= len(publish_id.strip()) <= 64:
            raise ValueError("TikTok publish ID is invalid")
        return self.rpc("record_tiktok_inbox_init_result", {
            "p_delivery_id": delivery_id,
            "p_publish_id": publish_id.strip(),
        }) is True

    def mark_tiktok_inbox_init_unknown(self, delivery_id, failure_code="transport_outcome_unknown"):
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", str(delivery_id or "")):
            raise ValueError("TikTok delivery ID is invalid")
        safe_code = str(failure_code or "transport_outcome_unknown")[:80]
        return self.rpc("mark_tiktok_inbox_init_unknown", {
            "p_delivery_id": delivery_id,
            "p_failure_code": safe_code,
        }) is True

    def reserve_tiktok_inbox_status_poll(self, delivery_id):
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", str(delivery_id or "")):
            raise ValueError("TikTok delivery ID is invalid")
        return self.rpc("reserve_tiktok_inbox_status_poll", {
            "p_delivery_id": delivery_id,
        }) is True



    def list_tiktok_inbox_deliveries(self, workspace_id):
        """List recent private TikTok delivery states for one workspace via service RPC."""
        value = str(workspace_id or "")
        if not re.fullmatch(r"wsp_[0-9a-fA-F-]{36}", value):
            raise ValueError("Workspace ID is invalid")
        return self.rpc("list_tiktok_inbox_deliveries", {"p_workspace_id": value}) or []

    def get_tiktok_inbox_delivery(self, delivery_id):
        """Read one private TikTok delivery record through the service-only RPC."""
        value = str(delivery_id or "")
        if not re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value):
            raise ValueError("TikTok delivery ID is invalid")
        rows = self.rpc("get_tiktok_inbox_delivery", {"p_delivery_id": value}) or []
        return rows[0] if rows else None

    def record_tiktok_inbox_status(self, delivery_id, provider_status, failure_code=None):
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", str(delivery_id or "")):
            raise ValueError("TikTok delivery ID is invalid")
        if provider_status not in {"PROCESSING_UPLOAD", "PROCESSING_DOWNLOAD", "SEND_TO_USER_INBOX", "PUBLISH_COMPLETE", "FAILED"}:
            raise ValueError("TikTok provider status is invalid")
        return self.rpc("record_tiktok_inbox_status", {
            "p_delivery_id": delivery_id,
            "p_provider_status": provider_status,
            "p_failure_code": str(failure_code or "")[:80] or None,
        }) is True

    # --- Instagram Reels publish ledger (service-only RPCs) -----------------

    _UUID_RE = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"

    def _instagram_delivery_id(self, delivery_id):
        value = str(delivery_id or "")
        if not re.fullmatch(self._UUID_RE, value):
            raise ValueError("Instagram delivery ID is invalid")
        return value

    def reserve_instagram_reels_publish(
        self, variant_id, idempotency_key, consent_user_id, consent_version, content_sha256
    ):
        if not re.fullmatch(self._UUID_RE, str(variant_id or "")):
            raise ValueError("Instagram variant ID is invalid")
        if not isinstance(idempotency_key, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{16,128}", idempotency_key):
            raise ValueError("Instagram delivery idempotency key is invalid")
        if not re.fullmatch(self._UUID_RE, str(consent_user_id or "")):
            raise ValueError("Instagram consent actor ID is invalid")
        if consent_version != "instagram-reels-v1":
            raise ValueError("Instagram consent version is invalid")
        if not isinstance(content_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", content_sha256):
            raise ValueError("Instagram reviewed-content digest is invalid")
        result = self.rpc("reserve_instagram_reels_publish", {
            "p_variant_id": variant_id,
            "p_idempotency_key": idempotency_key,
            "p_consent_user_id": consent_user_id,
            "p_consent_version": consent_version,
            "p_content_sha256": content_sha256,
        })
        return result if isinstance(result, dict) else None

    def record_instagram_reels_container(self, delivery_id, container_id):
        if not isinstance(container_id, str) or not re.fullmatch(r"[0-9]{1,32}", container_id):
            raise ValueError("Instagram container ID is invalid")
        return self.rpc("record_instagram_reels_container", {
            "p_delivery_id": self._instagram_delivery_id(delivery_id),
            "p_container_id": container_id,
        }) is True

    def mark_instagram_reels_failed(self, delivery_id, failure_code="provider_failed"):
        return self.rpc("mark_instagram_reels_failed", {
            "p_delivery_id": self._instagram_delivery_id(delivery_id),
            "p_failure_code": str(failure_code or "provider_failed")[:80],
        }) is True

    def begin_instagram_reels_media_publish(self, delivery_id):
        return self.rpc("begin_instagram_reels_media_publish", {
            "p_delivery_id": self._instagram_delivery_id(delivery_id),
        }) is True

    def record_instagram_reels_published(self, delivery_id, media_id, permalink=None):
        if not isinstance(media_id, str) or not re.fullmatch(r"[0-9]{1,32}", media_id):
            raise ValueError("Instagram media ID is invalid")
        return self.rpc("record_instagram_reels_published", {
            "p_delivery_id": self._instagram_delivery_id(delivery_id),
            "p_media_id": media_id,
            "p_permalink": (permalink or None) if isinstance(permalink, str) else None,
        }) is True

    def mark_instagram_reels_outcome_unknown(self, delivery_id, failure_code="publish_outcome_unknown"):
        return self.rpc("mark_instagram_reels_outcome_unknown", {
            "p_delivery_id": self._instagram_delivery_id(delivery_id),
            "p_failure_code": str(failure_code or "publish_outcome_unknown")[:80],
        }) is True

    def get_instagram_reels_delivery(self, delivery_id):
        rows = self.rpc("get_instagram_reels_delivery", {
            "p_delivery_id": self._instagram_delivery_id(delivery_id),
        }) or []
        return rows[0] if rows else None

    def list_instagram_reels_deliveries(self, workspace_id):
        value = str(workspace_id or "")
        if not re.fullmatch(r"wsp_[0-9a-fA-F-]{36}", value):
            raise ValueError("Workspace ID is invalid")
        return self.rpc("list_instagram_reels_deliveries", {"p_workspace_id": value}) or []

    # --- All-channel publish records (publish_reports) ---------------------

    def list_done_coupang_links(self, workspace_id, draft_ids):
        """Issued Coupang links by slot for the given draft/job ids."""
        workspace = str(workspace_id or "")
        if not re.fullmatch(r"wsp_[0-9a-fA-F-]{36}", workspace):
            raise ValueError("Workspace ID is invalid")
        links = {}
        for draft_id in list(draft_ids or [])[:8]:
            value = str(draft_id or "").strip()
            if not re.fullmatch(r"[A-Za-z0-9._:-]{1,200}", value):
                continue
            rows = self._call("GET", "coupang_link_requests", params={
                "select": "slot_index,short_url",
                "workspace_id": f"eq.{workspace}",
                "draft_id": f"eq.{value}",
                "status": "eq.done",
                "order": "slot_index.asc",
                "limit": "50",
            }) or []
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

    def record_publish_report(self, workspace_id, report, job_id=None):
        """Insert one executor outcome into publish_reports (service role).

        ``report`` is a publish_reporting.build_publish_report payload. The
        row owner is the job creator when a job id is known, otherwise the
        workspace owner, because publish_reports.user_id is NOT NULL.
        """
        workspace = str(workspace_id or "")
        if not re.fullmatch(r"wsp_[0-9a-fA-F-]{36}", workspace):
            raise ValueError("Workspace ID is invalid")
        if not isinstance(report, dict):
            raise ValueError("Publish report is invalid")
        user_id = None
        if job_id:
            rows = self._call("GET", "shorts_jobs", params={
                "select": "created_by",
                "workspace_id": f"eq.{workspace}",
                "job_id": f"eq.{job_id}",
                "limit": "1",
            }) or []
            if rows and isinstance(rows[0], dict):
                user_id = rows[0].get("created_by")
        if not user_id:
            rows = self._call("GET", "workspaces", params={
                "select": "owner_id",
                "workspace_id": f"eq.{workspace}",
                "limit": "1",
            }) or []
            if rows and isinstance(rows[0], dict):
                user_id = rows[0].get("owner_id")
        if not user_id:
            raise SupabaseAdminError("Publish report owner could not be resolved")
        coupang_links = report.get("coupang_links") or []
        if not coupang_links:
            done = self.list_done_coupang_links(
                workspace, [report.get("post_id"), str(job_id or "")]
            )
            coupang_links = [done[slot] for slot in sorted(done)]
        rows = self._call("POST", "publish_reports", payload={
            "workspace_id": workspace,
            "user_id": user_id,
            "post_id": str(report.get("post_id") or "")[:200],
            "channel": str(report.get("channel") or report.get("platform") or ""),
            "status": str(report.get("status") or ""),
            "title": str(report.get("title") or "")[:300],
            "editor_url": str(report.get("editor_url") or report.get("url") or "")[:2048],
            "saved_at": report.get("saved_at"),
            "error": str(report.get("error") or "")[:1000],
            "category": str(report.get("category") or "")[:120],
            "coupang_links": list(coupang_links)[:50],
            "published_at": report.get("published_at") or report.get("saved_at"),
        }, prefer="return=representation") or []
        return bool(rows)

    def download_storage_object(self, storage_key):
        if not re.fullmatch(r"wsp_[0-9a-fA-F-]{36}/[0-9a-fA-F-]{36}/[0-9a-f]{32}(?:\.mp4|-source\.(?:mp4|png|jpg|mp3|wav))", storage_key):
            raise ValueError("Storage key is invalid")
        url_path = quote(storage_key, safe="/")
        headers = {
            "apikey": self.service_key,
            **self._authorization_header(),
        }
        try:
            response = self.http_request(
                "GET",
                f"{self.base_url}/storage/v1/object/authenticated/nexus-shorts/{url_path}",
                headers=headers,
                timeout=60,
            )
        except requests.RequestException as exc:
            raise SupabaseAdminError("Supabase private media download is temporarily unavailable") from exc
        if response.status_code != 200:
            raise SupabaseAdminError("Private render media could not be downloaded", response.status_code if 400 <= response.status_code < 500 else 502)
        return response.content

    def claim_next_shorts_job(self, worker_id, lease_seconds=600, max_attempts=3, workspace_id=None):
        if workspace_id:
            # Scope the claim to one workspace when a short-lived or single-tenant
            # worker must not pick up another tenant's queued job.
            rows = self.rpc("claim_next_shorts_job_for_workspace", {
                "p_worker_id": worker_id,
                "p_workspace_id": workspace_id,
                "p_lease_seconds": lease_seconds,
                "p_max_attempts": max_attempts,
            }) or []
            return rows[0] if rows else None
        rows = self.rpc("claim_next_shorts_job", {
            "p_worker_id": worker_id,
            "p_lease_seconds": lease_seconds,
            "p_max_attempts": max_attempts,
        }) or []
        return rows[0] if rows else None

    def heartbeat_shorts_job(self, job_id, lease_token, lease_seconds=600):
        return self.rpc("heartbeat_shorts_job", {
            "p_job_id": job_id,
            "p_lease_token": lease_token,
            "p_lease_seconds": lease_seconds,
        })

    def finish_shorts_job(
        self, job_id, lease_token, success, output_storage_key=None,
        title=None, script=None, error=None, max_attempts=3,
    ):
        return self.rpc("finish_shorts_job", {
            "p_job_id": job_id,
            "p_lease_token": lease_token,
            "p_success": success,
            "p_output_storage_key": output_storage_key,
            "p_title": title,
            "p_script": script,
            "p_error": error,
            "p_max_attempts": max_attempts,
        })

    def upload_storage_object(self, storage_key, content, content_type="video/mp4"):
        if not re.fullmatch(r"wsp_[0-9a-fA-F-]{36}/[0-9a-fA-F-]{36}/[0-9a-f]{32}(?:\.mp4|-source\.(?:mp4|png|jpg|mp3|wav))", storage_key):
            raise ValueError("Storage key is invalid")
        url_path = quote(storage_key, safe="/")
        headers = {
            "apikey": self.service_key,
            **self._authorization_header(),
            "Content-Type": content_type,
            "x-upsert": "true",
        }
        try:
            response = self.http_request(
                "POST",
                f"{self.base_url}/storage/v1/object/nexus-shorts/{url_path}",
                data=content,
                headers=headers,
                timeout=60,
            )
        except requests.RequestException as exc:
            raise SupabaseAdminError("Supabase media storage is temporarily unavailable") from exc
        if response.status_code not in (200, 201):
            detail = ""
            try:
                detail = str(response.text or "")[:200]
            except Exception:
                detail = ""
            raise SupabaseAdminError(
                f"Rendered media could not be stored (HTTP {response.status_code}: {detail})",
                response.status_code if 400 <= response.status_code < 500 else 502)
        return storage_key

    def get_job_studio_project(self, job_id, workspace_id):
        rows = self._call(
            "GET", "shorts_job_studio_projects",
            params={
                "select": "document,revision,project_id",
                "job_id": f"eq.{job_id}",
                "workspace_id": f"eq.{workspace_id}",
                "limit": "1",
            },
        ) or []
        if not rows:
            return None
        document = rows[0].get("document")
        return document if isinstance(document, dict) else None

    def get_studio_asset(self, asset_id, workspace_id, job_id=None):
        rows = self._call(
            "GET", "shorts_assets",
            params={
                "select": "asset_id,storage_key,media_type,size_bytes",
                "asset_id": f"eq.{asset_id}",
                "workspace_id": f"eq.{workspace_id}",
                "deleted_at": "is.null",
                "limit": "1",
            },
        ) or []
        if not rows:
            raise SupabaseAdminError("Studio media asset is unavailable", 404)
        row = rows[0]
        storage_key = str(row.get("storage_key") or "")
        if job_id is not None and not storage_key.startswith(f"{workspace_id}/{job_id}/"):
            raise SupabaseAdminError("Studio media asset is outside the requested job", 403)
        row["content"] = self.download_storage_object(storage_key)
        return row

    def get_job_studio_project(self, job_id, workspace_id):
        rows = self._call(
            "GET", "shorts_job_studio_projects",
            params={
                "select": "document,revision,project_id",
                "job_id": f"eq.{job_id}",
                "workspace_id": f"eq.{workspace_id}",
                "limit": "1",
            },
        ) or []
        if not rows:
            return None
        document = rows[0].get("document")
        return document if isinstance(document, dict) else None

    def get_studio_asset(self, asset_id, workspace_id, job_id=None):
        rows = self._call(
            "GET", "shorts_assets",
            params={
                "select": "asset_id,storage_key,media_type,size_bytes",
                "asset_id": f"eq.{asset_id}",
                "workspace_id": f"eq.{workspace_id}",
                "deleted_at": "is.null",
                "limit": "1",
            },
        ) or []
        if not rows:
            raise SupabaseAdminError("Studio media asset is unavailable", 404)
        row = rows[0]
        storage_key = str(row.get("storage_key") or "")
        if job_id is not None and not storage_key.startswith(f"{workspace_id}/{job_id}/"):
            raise SupabaseAdminError("Studio media asset is outside the requested job", 403)
        row["content"] = self.download_storage_object(storage_key)
        return row

    def get_job_studio_settings(self, job_id, workspace_id):
        try:
            rows = self._call(
                "GET", "shorts_job_studio_settings",
                params={
                    "select": "settings",
                    "job_id": f"eq.{job_id}",
                    "workspace_id": f"eq.{workspace_id}",
                    "limit": "1",
                },
            ) or []
        except SupabaseAdminError as exc:
            # Older local databases may not have the optional settings migration yet.
            # Default rendering remains safe; explicit settings are applied only when read succeeds.
            logger.warning("Studio settings are unavailable for job %s (%s)", job_id, type(exc).__name__)
            return {}
        settings = rows[0].get("settings") if rows else None
        return settings if isinstance(settings, dict) else {}

    def list_job_studio_settings(self, workspace_id, job_ids):
        """Settings rows for already-authorized jobs; errors propagate to the caller."""
        return self._call(
            "GET", "shorts_job_studio_settings",
            params={
                "select": "job_id,settings",
                "workspace_id": f"eq.{workspace_id}",
                "job_id": "in.(" + ",".join(str(value) for value in job_ids) + ")",
                "limit": "100",
            },
        ) or []

    def get_job_creator(self, job_id, workspace_id):
        rows = self._call(
            "GET",
            "shorts_jobs",
            params={
                "select": "created_by",
                "job_id": f"eq.{job_id}",
                "workspace_id": f"eq.{workspace_id}",
                "limit": "1",
            },
        ) or []
        return rows[0]["created_by"] if rows else None

    def delete_asset(self, storage_key):
        return self._call(
            "DELETE",
            "shorts_assets",
            params={"storage_key": f"eq.{storage_key}"},
            prefer="return=minimal",
        )

    _LIPSYNC_KEY = re.compile(r"wsp_[0-9a-fA-F-]{36}/lipsync/[0-9a-fA-F-]{36}/(?:video\.mp4|subtitles\.srt)")

    def upload_lipsync_object(self, storage_key, content, content_type):
        """Store one lip-sync result file (mp4 or srt) in the private nexus-shorts bucket."""
        if not self._LIPSYNC_KEY.fullmatch(storage_key):
            raise ValueError("Storage key is invalid")
        url_path = quote(storage_key, safe="/")
        headers = {
            "apikey": self.service_key,
            **self._authorization_header(),
            "Content-Type": content_type,
            "x-upsert": "true",
        }
        try:
            response = self.http_request(
                "POST",
                f"{self.base_url}/storage/v1/object/nexus-shorts/{url_path}",
                data=content,
                headers=headers,
                timeout=120,
            )
        except requests.RequestException as exc:
            raise SupabaseAdminError("Supabase media storage is temporarily unavailable") from exc
        if response.status_code not in (200, 201):
            raise SupabaseAdminError("Lip-sync file could not be stored", response.status_code if 400 <= response.status_code < 500 else 502)
        return storage_key

    def create_lipsync_signed_url(self, storage_key, expires_in=300):
        """Short-lived signed download URL for one lip-sync result file."""
        if not self._LIPSYNC_KEY.fullmatch(storage_key):
            raise ValueError("Storage key is invalid")
        path = quote(storage_key, safe="/")
        headers = {
            "apikey": self.service_key,
            **self._authorization_header(),
            "Content-Type": "application/json",
        }
        try:
            response = self.http_request(
                "POST",
                f"{self.base_url}/storage/v1/object/sign/nexus-shorts/{path}",
                json={"expiresIn": max(60, min(900, int(expires_in)))},
                headers=headers,
                timeout=timeout,
            )
        except requests.RequestException as exc:
            raise SupabaseAdminError("Supabase signed media service is temporarily unavailable") from exc
        if response.status_code not in (200, 201):
            raise SupabaseAdminError("Lip-sync file link could not be created", response.status_code if 400 <= response.status_code < 500 else 502)
        try:
            signed = response.json().get("signedURL")
        except ValueError as exc:
            raise SupabaseAdminError("Supabase returned an invalid signed media URL") from exc
        if not isinstance(signed, str) or not signed:
            raise SupabaseAdminError("Supabase did not return a signed media URL")
        if signed.startswith("https://"):
            return signed
        return f"{self.base_url}/storage/v1" + (signed if signed.startswith("/") else "/" + signed)

    def create_signed_url(self, storage_key, expires_in=300):
        if not re.fullmatch(r"wsp_[0-9a-fA-F-]{36}/[0-9a-fA-F-]{36}/[0-9a-f]{32}(?:\.mp4|-source\.(?:mp4|png|jpg|mp3|wav))", storage_key):
            raise ValueError("Storage key is invalid")
        path = quote(storage_key, safe="/")
        headers = {
            "apikey": self.service_key,
            **self._authorization_header(),
            "Content-Type": "application/json",
        }
        try:
            response = self.http_request(
                "POST",
                f"{self.base_url}/storage/v1/object/sign/nexus-shorts/{path}",
                json={"expiresIn": max(60, min(900, int(expires_in)))},
                headers=headers,
                timeout=timeout,
            )
        except requests.RequestException as exc:
            raise SupabaseAdminError("Supabase signed media service is temporarily unavailable") from exc
        if response.status_code not in (200, 201):
            raise SupabaseAdminError("Private media preview could not be created", response.status_code if 400 <= response.status_code < 500 else 502)
        try:
            signed = response.json().get("signedURL")
        except ValueError as exc:
            raise SupabaseAdminError("Supabase returned an invalid signed media URL") from exc
        if not isinstance(signed, str) or not signed:
            raise SupabaseAdminError("Supabase did not return a signed media URL")
        if signed.startswith("https://"):
            return signed
        return f"{self.base_url}/storage/v1" + (signed if signed.startswith("/") else "/" + signed)

    def delete_storage_object(self, storage_key):
        if not re.fullmatch(r"wsp_[0-9a-fA-F-]{36}/[0-9a-fA-F-]{36}/[0-9a-f]{32}(?:\.mp4|-source\.(?:mp4|png|jpg|mp3|wav))", storage_key):
            raise ValueError("Storage key is invalid")
        headers = {
            "apikey": self.service_key,
            **self._authorization_header(),
            "Content-Type": "application/json",
        }
        try:
            response = self.http_request(
                "DELETE",
                f"{self.base_url}/storage/v1/object/nexus-shorts",
                json={"prefixes": [storage_key]},
                headers=headers,
                timeout=20,
            )
        except requests.RequestException as exc:
            raise SupabaseAdminError("Supabase media cleanup is temporarily unavailable") from exc
        # DELETE is idempotent for our exact object key: a prior successful
        # request may have removed the object before its queue acknowledgement
        # was persisted, so a subsequent retry treats 404 as already complete.
        if response.status_code not in (200, 204, 404):
            raise SupabaseAdminError("Supabase media cleanup failed", response.status_code if 400 <= response.status_code < 500 else 502)
        return True


    def mark_account_deletion_tombstone(self, user_id):
        """Persist an identity tombstone before revoking sessions and deleting Auth."""
        value = str(user_id)
        if not re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value):
            raise ValueError("User ID is invalid")
        return self.rpc("mark_account_deletion_tombstone", {
            "p_user_id": value,
        })

    def _account_user_id(self, user_id):
        value = str(user_id)
        if not re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value):
            raise ValueError("User ID is invalid")
        return value

    def _account_workspace_ids(self, workspace_ids):
        ids = [str(item) for item in (workspace_ids or [])]
        if len(ids) > 100 or any(not re.fullmatch(r"wsp_[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", item) for item in ids):
            raise ValueError("Workspace ID list is invalid")
        return ids

    def list_account_user_memberships(self, user_id):
        value = self._account_user_id(user_id)
        return self._call("GET", "workspace_members", params={
            "select": "workspace_id,role", "user_id": f"eq.{value}", "order": "created_at.asc",
        }) or []

    def list_account_owned_workspaces(self, user_id):
        value = self._account_user_id(user_id)
        return self._call("GET", "workspaces", params={
            "select": "workspace_id,workspace_name,owner_id", "owner_id": f"eq.{value}", "order": "created_at.asc",
        }) or []

    def list_account_workspace_members(self, workspace_id):
        ids = self._account_workspace_ids([workspace_id])
        return self._call("GET", "workspace_members", params={
            "select": "user_id,role", "workspace_id": f"eq.{ids[0]}", "order": "created_at.asc",
        }) or []

    def delete_account_profile(self, user_id):
        value = self._account_user_id(user_id)
        self._call("DELETE", "profiles", params={"id": f"eq.{value}"}, prefer="return=minimal")
        return True

    def delete_account_workspace(self, workspace_id):
        ids = self._account_workspace_ids([workspace_id])
        self._call("DELETE", "workspaces", params={"workspace_id": f"eq.{ids[0]}"}, prefer="return=minimal")
        return True

    def delete_account_workspace_membership(self, user_id, workspace_id):
        value = self._account_user_id(user_id)
        ids = self._account_workspace_ids([workspace_id])
        self._call("DELETE", "workspace_members", params={
            "user_id": f"eq.{value}", "workspace_id": f"eq.{ids[0]}",
        }, prefer="return=minimal")
        return True

    def delete_account_workspace_generation_jobs(self, workspace_ids):
        ids = self._account_workspace_ids(workspace_ids)
        if ids:
            self._call("DELETE", "generation_jobs", params={
                "workspace_id": "in.(" + ",".join(ids) + ")",
            }, prefer="return=minimal")
        return True

    def list_account_personal_gallery_images(self, user_id):
        value = self._account_user_id(user_id)
        return self._call("GET", "gallery_images", params={
            "select": "image_id,storage_key,thumbnail_key",
            "owner_id": f"eq.{value}",
            "order": "created_at.asc",
        }) or []

    def count_account_private_user_rows(self, user_id):
        value = self._account_user_id(user_id)
        rows = self.rpc("count_account_deletion_private_user_rows", {"p_user_id": value}) or []
        return rows[0] if rows else {"idempotency_rows": 0, "oauth_state_rows": 0}

    def delete_account_personal_rows(self, user_id):
        value = self._account_user_id(user_id)
        # Personal gallery and idempotency rows are not workspace-shared assets.
        self._call("DELETE", "gallery_images", params={"owner_id": f"eq.{value}"}, prefer="return=minimal")
        self.rpc("delete_account_deletion_private_user_rows", {"p_user_id": value})
        return True

    def anonymize_account_authorship(self, user_id, deleting_workspace_ids):
        value = self._account_user_id(user_id)
        ids = self._account_workspace_ids(deleting_workspace_ids)
        shared_filter = {"workspace_id": "not.in.(" + ",".join(ids) + ")"} if ids else {}
        for table, owner_column in (
            ("assets", "owner_id"),
            ("characters", "owner_id"),
            ("generation_jobs", "owner_id"),
            ("character_bundle_imports", "user_id"),
            ("youtube_connections", "connected_by"),
            ("shorts_channels", "created_by"),
            ("shorts_jobs", "created_by"),
            ("shorts_jobs", "approved_by"),
            ("shorts_assets", "created_by"),
            ("shorts_job_events", "actor_id"),
        ):
            params = {owner_column: f"eq.{value}", **shared_filter}
            if table == "generation_jobs" and ids:
                params.pop("workspace_id", None)
                params["or"] = "(workspace_id.is.null,workspace_id.not.in.(" + ",".join(ids) + "))"
            self._call("PATCH", table, params=params, payload={owner_column: None}, prefer="return=minimal")
        return True

    def account_user_reference_counts(self, user_id):
        value = self._account_user_id(user_id)
        checks = (
            ("workspace_members", "user_id"),
            ("workspaces", "owner_id"),
            ("assets", "owner_id"),
            ("characters", "owner_id"),
            ("generation_jobs", "owner_id"),
            ("character_bundle_imports", "user_id"),
            ("gallery_images", "owner_id"),
            ("profiles", "id"),
            ("youtube_connections", "connected_by"),
            ("shorts_channels", "created_by"),
            ("shorts_jobs", "created_by"),
            ("shorts_jobs", "approved_by"),
            ("shorts_assets", "created_by"),
            ("shorts_job_events", "actor_id"),
        )
        counts = {}
        for table, column in checks:
            rows = self._call("GET", table, params={
                "select": column, column: f"eq.{value}", "limit": "1",
            }) or []
            counts[table] = len(rows)
        return counts

    def enqueue_account_deletion(self, user_id, preflight_snapshot):
        """Atomically persist the account tombstone and durable cleanup request."""
        value = str(user_id)
        if not re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value):
            raise ValueError("User ID is invalid")
        if not isinstance(preflight_snapshot, dict):
            raise ValueError("Account deletion snapshot must be an object")
        rows = self.rpc("enqueue_account_deletion", {
            "p_user_id": value,
            "p_preflight_snapshot": preflight_snapshot,
        }) or []
        return rows[0] if rows else None

    def _youtube_connection_uuid(self, connection_id):
        value = str(connection_id)
        if not re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value):
            raise ValueError("YouTube connection ID is invalid")
        return value

    def get_youtube_disconnect_state(self, connection_id):
        value = self._youtube_connection_uuid(connection_id)
        rows = self.rpc("get_youtube_disconnect_state", {"p_connection_id": value}) or []
        return rows[0].get("state") if rows else None

    def set_youtube_disconnect_state(self, connection_id, state):
        value = self._youtube_connection_uuid(connection_id)
        if state not in {"revocation_started", "revoked", "preserved", "not_required"}:
            raise ValueError("YouTube disconnect state is invalid")
        rows = self.rpc("set_youtube_disconnect_state", {
            "p_connection_id": value,
            "p_state": state,
        }) or []
        return rows[0].get("state") if rows else None

    def get_account_deletion_request(self, user_id):
        """Read only an already-existing durable deletion request for safe retry."""
        value = self._account_user_id(user_id)
        rows = self.rpc("get_account_deletion_request", {"p_user_id": value}) or []
        return rows[0] if rows else None

    def claim_next_account_deletion_request(self, worker_id, lease_seconds=180):
        if not isinstance(worker_id, str) or not 1 <= len(worker_id) <= 128:
            raise ValueError("Account deletion worker ID is invalid")
        rows = self.rpc("claim_next_account_deletion_request", {
            "p_worker_id": worker_id,
            "p_lease_seconds": max(30, min(int(lease_seconds), 900)),
        }) or []
        return rows[0] if rows else None

    def heartbeat_account_deletion_worker(self, worker_id):
        if not isinstance(worker_id, str) or not 1 <= len(worker_id) <= 128:
            raise ValueError("Account deletion worker ID is invalid")
        return self.rpc("heartbeat_account_deletion_worker", {"p_worker_id": worker_id})

    def is_account_deletion_worker_online(self):
        return bool(self.rpc("is_account_deletion_worker_online", {}))

    def mark_account_deletion_sessions_revoked(self, user_id):
        value = self._account_user_id(user_id)
        return self.rpc("mark_account_deletion_sessions_revoked", {"p_user_id": value})

    def heartbeat_account_deletion_request(self, user_id, worker_id, lease_seconds=180):
        value = self._account_user_id(user_id)
        if not isinstance(worker_id, str) or not 1 <= len(worker_id) <= 128:
            raise ValueError("Account deletion worker ID is invalid")
        return self.rpc("heartbeat_account_deletion_request", {
            "p_user_id": value,
            "p_worker_id": worker_id,
            "p_lease_seconds": max(30, min(int(lease_seconds), 900)),
        })

    def update_account_deletion_request(self, user_id, worker_id, status, phase, error_code=None, retry_seconds=60):
        value = str(user_id)
        if not re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value):
            raise ValueError("User ID is invalid")
        if status not in {"retry", "blocked", "completed", "failed"}:
            raise ValueError("Account deletion status is invalid")
        if not isinstance(phase, str) or not re.fullmatch(r"[a-z_]{1,64}", phase):
            raise ValueError("Account deletion phase is invalid")
        if error_code is not None and (not isinstance(error_code, str) or not re.fullmatch(r"[a-zA-Z0-9_]{1,64}", error_code)):
            raise ValueError("Account deletion error code is invalid")
        return self.rpc("update_account_deletion_request", {
            "p_user_id": value,
            "p_worker_id": worker_id,
            "p_status": status,
            "p_phase": phase,
            "p_error_code": error_code,
            "p_retry_seconds": max(5, min(int(retry_seconds), 86400)),
        })

    def get_account_deletion_oauth_state(self, user_id, provider_account_hash):
        value = self._account_user_id(user_id)
        if not isinstance(provider_account_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", provider_account_hash):
            raise ValueError("OAuth provider account fingerprint is invalid")
        rows = self.rpc("get_account_deletion_oauth_state", {
            "p_user_id": value,
            "p_provider_account_hash": provider_account_hash,
        }) or []
        if not rows:
            return None
        row = rows[0]
        return row.get("state") if isinstance(row, dict) else row

    def set_account_deletion_oauth_state(self, user_id, provider_account_hash, state):
        value = self._account_user_id(user_id)
        if not isinstance(provider_account_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", provider_account_hash):
            raise ValueError("OAuth provider account fingerprint is invalid")
        if state not in {"revocation_started", "revoked", "preserved", "not_required"}:
            raise ValueError("OAuth deletion state is invalid")
        rows = self.rpc("set_account_deletion_oauth_state", {
            "p_user_id": value,
            "p_provider_account_hash": provider_account_hash,
            "p_state": state,
        }) or []
        if not rows:
            return None
        row = rows[0]
        return row.get("state") if isinstance(row, dict) else row

    def list_account_deletion_storage_objects(self, user_id, limit=1000, offset=0, workspace_ids=None):
        """List Storage objects owned by one verified account via a service-only RPC."""
        value = str(user_id)
        if not re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value):
            raise ValueError("User ID is invalid")
        workspace_values = [str(item) for item in (workspace_ids or [])]
        if len(workspace_values) > 100 or any(
            not re.fullmatch(r"wsp_[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", item)
            for item in workspace_values
        ):
            raise ValueError("Workspace Storage inventory request is invalid")
        rows = self.rpc("list_account_deletion_storage_objects", {
            "p_user_id": value,
            "p_limit": max(1, min(int(limit), 1000)),
            "p_offset": max(0, int(offset)),
            "p_workspace_ids": workspace_values,
        }) or []
        return rows

    def list_account_deletion_active_leases(self, workspace_ids):
        """List unexpired render/upload leases for workspaces scheduled for deletion."""
        ids = [str(value) for value in workspace_ids]
        if len(ids) > 100 or any(not re.fullmatch(r"wsp_[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value) for value in ids):
            raise ValueError("Workspace lease inventory request is invalid")
        return self.rpc("list_account_deletion_active_leases", {
            "p_workspace_ids": ids,
        }) or []

    def delete_storage_object_in_bucket(self, bucket_id, object_name):
        """Delete one exact object through the Storage API, never storage.objects SQL."""
        if bucket_id not in {"acs-assets", "acs-gallery", "acs-outputs", "nexus-shorts"}:
            raise ValueError("Storage bucket is not an approved NEXUS bucket")
        if (
            not isinstance(object_name, str)
            or not object_name
            or len(object_name) > 1024
            or object_name.startswith("/")
            or any(part in {"", ".", ".."} for part in object_name.split("/"))
            or chr(92) in object_name
        ):
            raise ValueError("Storage object path is invalid")
        headers = {
            "apikey": self.service_key,
            **self._authorization_header(),
            "Content-Type": "application/json",
        }
        try:
            response = self.http_request(
                "DELETE",
                f"{self.base_url}/storage/v1/object/{quote(bucket_id, safe='')}",
                json={"prefixes": [object_name]},
                headers=headers,
                timeout=20,
            )
        except requests.RequestException as exc:
            raise SupabaseAdminError("Supabase account media cleanup is temporarily unavailable") from exc
        if response.status_code not in (200, 204, 404):
            raise SupabaseAdminError("Supabase account media cleanup failed", response.status_code if 400 <= response.status_code < 500 else 502)
        return True

    def revoke_user_sessions(self, access_token):
        """Revoke all refresh sessions using the authenticated user's own token."""
        if not isinstance(access_token, str) or not access_token.strip():
            raise ValueError("A verified user access token is required")
        try:
            response = self.http_request(
                "POST",
                f"{self.base_url}/auth/v1/logout",
                params={"scope": "global"},
                headers={
                    "apikey": self.service_key,
                    "Authorization": f"Bearer {access_token.strip()}",
                },
                timeout=12,
            )
        except requests.RequestException as exc:
            raise SupabaseAdminError("Supabase session revocation is temporarily unavailable") from exc
        # Supabase documents 401/403/404 as successful global sign-out outcomes
        # when the submitted session has already been revoked or no longer exists.
        if response.status_code not in (200, 204, 401, 403, 404):
            raise SupabaseAdminError("Supabase sessions could not be revoked", response.status_code if 400 <= response.status_code < 500 else 502)
        return True

    def delete_auth_user(self, user_id):
        """Delete a Supabase Auth user after all external cleanup is verified."""
        value = str(user_id)
        if not re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value):
            raise ValueError("User ID is invalid")
        try:
            response = self.http_request(
                "DELETE",
                f"{self.base_url}/auth/v1/admin/users/{quote(value, safe='')}",
                headers={
                    "apikey": self.service_key,
                    **self._authorization_header(),
                    "Accept": "application/json",
                },
                timeout=12,
            )
        except requests.RequestException as exc:
            raise SupabaseAdminError("Supabase Auth account deletion is temporarily unavailable") from exc
        if response.status_code not in (200, 204, 404):
            raise SupabaseAdminError("Supabase Auth account deletion failed", response.status_code if 400 <= response.status_code < 500 else 502)
        return True

    def list_job_platform_variants(self, job_id, workspace_id):
        """List only the target variants belonging to the claimed tenant job."""
        return self._call(
            "GET",
            "shorts_job_platform_variants",
            params={
                "select": "variant_id,workspace_id,job_id,platform_id,target_channel_id,locale,status,metadata",
                "job_id": f"eq.{job_id}",
                "workspace_id": f"eq.{workspace_id}",
                "status": "eq.queued",
                "order": "created_at.asc",
            },
        ) or []

    def update_job_platform_variant(self, variant_id, job_id, workspace_id, payload):
        """Persist a derivative state transition within the exact job and workspace."""
        return self._call(
            "PATCH",
            "shorts_job_platform_variants",
            params={
                "variant_id": f"eq.{variant_id}",
                "job_id": f"eq.{job_id}",
                "workspace_id": f"eq.{workspace_id}",
            },
            payload=payload,
            prefer="return=representation",
        ) or []

    def update_job_platform_variants_status(self, job_id, workspace_id, from_status, to_status):
        """Synchronize derivative review state after an owner/admin parent-job decision."""
        if (from_status, to_status) not in {
            ("review_pending", "approved"),
            ("review_pending", "rejected"),
        }:
            raise ValueError("Platform variant status transition is invalid")
        return self._call(
            "PATCH",
            "shorts_job_platform_variants",
            params={
                "job_id": f"eq.{job_id}",
                "workspace_id": f"eq.{workspace_id}",
                "status": f"eq.{from_status}",
            },
            payload={
                "status": to_status,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
            prefer="return=representation",
        ) or []

    def create_asset(self, payload):
        return self._call(
            "POST",
            "shorts_assets",
            payload=payload,
            prefer="return=representation",
        ) or []

    def create_job_event(self, workspace_id, job_id, event_type, details):
        """Append one bounded operational event for a tenant-owned Shorts job."""
        if not re.fullmatch(r"wsp_[0-9a-fA-F-]{36}", str(workspace_id or "")):
            raise ValueError("Job event workspace ID is invalid")
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", str(job_id or "")):
            raise ValueError("Job event job ID is invalid")
        if not re.fullmatch(r"[a-z][a-z0-9_.-]{0,79}", str(event_type or "")):
            raise ValueError("Job event type is invalid")
        if not isinstance(details, dict) or len(details) > 20:
            raise ValueError("Job event details must be a bounded object")
        return self._call(
            "POST",
            "shorts_job_events",
            payload={
                "workspace_id": str(workspace_id),
                "job_id": str(job_id),
                "event_type": event_type,
                "details": details,
            },
            prefer="return=representation",
        ) or []

    def list_youtube_connections_for_workspaces(self, workspace_ids):
        """List workspace-scoped YouTube connection metadata, never token material."""
        ids = [str(value) for value in workspace_ids]
        if len(ids) > 100 or any(not re.fullmatch(r"wsp_[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value) for value in ids):
            raise ValueError("Workspace connection inventory request is invalid")
        if not ids:
            return []
        rows = self._call(
            "GET",
            "youtube_connections",
            params={
                "select": "connection_id,workspace_id,provider,provider_account_id,status,scopes",
                "workspace_id": "in.(" + ",".join(ids) + ")",
                "provider": "eq.youtube",
                "order": "created_at.asc",
            },
        ) or []
        return [row for row in rows if not is_manual_registration_scopes((row or {}).get("scopes"))]

    def list_social_connections_for_workspaces(self, workspace_ids):
        """List provider-neutral social connection metadata without token material."""
        ids = [str(value) for value in workspace_ids]
        if len(ids) > 100 or any(not re.fullmatch(r"wsp_[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value) for value in ids):
            raise ValueError("Workspace connection inventory request is invalid")
        if not ids:
            return []
        rows = self._call(
            "GET",
            "youtube_connections",
            params={
                "select": "connection_id,workspace_id,provider,provider_account_id,status,scopes",
                "workspace_id": "in.(" + ",".join(ids) + ")",
                "order": "created_at.asc",
            },
        ) or []
        return [row for row in rows if not is_manual_registration_scopes((row or {}).get("scopes"))]

    def has_active_connection_outside_workspaces(self, provider_account_id, workspace_ids, provider="youtube"):
        """Check whether a provider grant is still used outside workspaces being deleted."""
        if provider not in {"youtube", "tiktok", "instagram", "facebook", "linkedin"}:
            raise ValueError("Unsupported social provider")
        ids = [str(value) for value in workspace_ids]
        if len(ids) > 100 or any(not re.fullmatch(r"wsp_[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", value) for value in ids):
            raise ValueError("Workspace connection inventory request is invalid")
        if not provider_account_id:
            return False
        params = {
            "select": "connection_id",
            "provider": f"eq.{provider}",
            "provider_account_id": f"eq.{provider_account_id}",
            "status": "eq.connected",
            "limit": "1",
        }
        if ids:
            params["workspace_id"] = "not.in.(" + ",".join(ids) + ")"
        rows = self._call("GET", "youtube_connections", params=params) or []
        return bool(rows)

    def has_other_active_connections(self, provider_account_id, connection_id, provider="youtube"):
        if provider not in {"youtube", "tiktok", "instagram", "facebook", "linkedin"}:
            raise ValueError("Unsupported social provider")
        rows = self._call(
            "GET",
            "youtube_connections",
            params={
                "select": "connection_id",
                "provider": f"eq.{provider}",
                "provider_account_id": f"eq.{provider_account_id}",
                "status": "eq.connected",
                "connection_id": f"neq.{connection_id}",
                "limit": "1",
            },
        ) or []
        return bool(rows)

    def update_connection(self, connection_id, workspace_id, payload):
        return self._call(
            "PATCH",
            "youtube_connections",
            params={"connection_id": f"eq.{connection_id}", "workspace_id": f"eq.{workspace_id}"},
            payload=payload,
            prefer="return=representation",
        ) or []

    def upsert_credential(
        self, connection_id, workspace_id, ciphertext_hex, key_version,
        scopes, expires_at, provider="youtube",
    ):
        return self.rpc("upsert_social_oauth_credential", {
            "p_connection_id": connection_id,
            "p_workspace_id": workspace_id,
            "p_provider": provider,
            "p_encrypted_refresh_token": "\\x" + ciphertext_hex,
            "p_encryption_key_version": key_version,
            "p_scopes": scopes,
            "p_token_expires_at": expires_at,
        })

    def get_credential(self, connection_id):
        rows = self.rpc("get_social_oauth_credential", {"p_connection_id": connection_id}) or []
        if not rows:
            return None
        row = rows[0]
        value = row.get("encrypted_refresh_token", "")
        if isinstance(value, str) and value.startswith("\\x"):
            row["encrypted_refresh_token_hex"] = value[2:]
        elif isinstance(value, str):
            row["encrypted_refresh_token_hex"] = value
        else:
            row["encrypted_refresh_token_hex"] = bytes(value).hex()
        row.pop("encrypted_refresh_token", None)
        return row

    def delete_credential(self, connection_id):
        return self.rpc("delete_youtube_oauth_credential", {"p_connection_id": connection_id})
