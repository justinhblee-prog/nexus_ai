"""Opt-in YouTube upload worker.

Only explicitly approved jobs are eligible. Upload visibility is private by
default. Unlisted or public visibility is used only when the job
(``privacy_status``) or the worker setting
(``NEXUS_HOSTED_UPLOAD_PRIVACY_STATUS``) explicitly selects it; without an
explicit public selection nothing is uploaded publicly. The connected
channel and the returned visibility are verified before completion.
"""
from __future__ import annotations

import logging
import os
import socket
import threading
import time

from supabase_admin import SupabaseAdminError, SupabaseAdminRestClient
from token_vault import TokenVaultError, decrypt_refresh_token, validate_token_vault_config
from youtube_oauth import (
    GoogleOAuthConfig, GoogleOAuthError, GoogleOAuthReauthRequired,
    normalize_upload_privacy_status,
)
from publish_reporting import (
    PublishReportError, build_publish_report, extract_coupang_links,
    record_safely, resolve_coupang_placeholders,
)


logger = logging.getLogger("nexus.hosted_upload_worker")
DEFAULT_LEASE_SECONDS = 600
DEFAULT_MAX_ATTEMPTS = 2
DEFAULT_DAILY_LIMIT = 30
MAX_DAILY_LIMIT = 2_147_483_647
MAX_UPLOAD_BYTES = 100 * 1024 * 1024


def _load_job_media(admin, storage_key):
    """Load rendered media from Storage, or directly from an https URL.

    The manifest dispatch falls back to the manifest file URL when the
    Storage object upload is rejected (for example a project-wide upload
    size limit below the bucket limit), so an https key is downloaded
    here with the same size cap instead of going through Storage.
    """
    key = str(storage_key or "")
    if not key.startswith("https://"):
        return admin.download_storage_object(key)
    import requests

    chunks, total = [], 0
    with requests.get(key, stream=True, timeout=180,
                      headers={"User-Agent": "nexus-youtube-dispatch"}) as response:
        response.raise_for_status()
        for chunk in response.iter_content(chunk_size=1024 * 1024):
            total += len(chunk)
            if total > MAX_UPLOAD_BYTES:
                raise RuntimeError("rendered media size is outside the upload limit")
            chunks.append(chunk)
    return b"".join(chunks)


def _heartbeat_loop(admin, job_id, lease_token, stop_event, lost_event, lease_seconds):
    # Renew within one third of the lease, even when the configured lease is short.
    interval = max(0.1, float(lease_seconds) / 3)
    while not stop_event.wait(interval):
        try:
            if not admin.heartbeat_shorts_upload_job(job_id, lease_token, lease_seconds):
                lost_event.set()
                return
        except Exception as exc:
            logger.warning("YouTube upload heartbeat failed (%s)", type(exc).__name__)
            lost_event.set()
            return


def _report_upload_outcome(admin, job, status, *, video_id=None, error="", description=""):
    """Record the outcome in publish_reports; never break the upload flow.

    A private upload is recorded as ``uploaded_private``, an unlisted
    (link-only) upload as ``uploaded_unlisted``, and an explicitly public
    upload as ``published``.
    """
    recorder = getattr(admin, "record_publish_report", None)
    if recorder is None or not isinstance(job, dict):
        return False

    def _send(_report):
        return recorder(
            str(job.get("workspace_id") or ""),
            build_publish_report(
                post_id=str(job.get("job_id") or ""),
                platform="youtube",
                status=status,
                title=str(job.get("title") or ""),
                url=f"https://www.youtube.com/watch?v={video_id}" if video_id else "",
                category=str(job.get("topic") or ""),
                coupang_links=extract_coupang_links(description or job.get("script")),
                error=error,
            ),
            job_id=str(job.get("job_id") or ""),
        )

    return record_safely(_send, {"platform": "youtube", "status": status})


def _job_privacy_status(job):
    """Resolve upload visibility: worker setting, then job field, then private.

    ``NEXUS_HOSTED_UPLOAD_PRIVACY_STATUS`` (when set) is the operator override
    for this worker; otherwise the job's ``privacy_status`` field decides and
    legacy jobs without the field stay private. 'public' passes only as an
    explicit job/worker selection; any other value raises before any
    provider call.
    """
    configured = os.getenv("NEXUS_HOSTED_UPLOAD_PRIVACY_STATUS", "").strip()
    if configured:
        return normalize_upload_privacy_status(configured)
    raw = job.get("privacy_status") if isinstance(job, dict) else None
    return normalize_upload_privacy_status(raw)


def _configured_daily_limit(raw_value=None):
    """Read the internal capacity setting without overriding provider quotas."""
    value = os.getenv("NEXUS_HOSTED_UPLOAD_DAILY_LIMIT", str(DEFAULT_DAILY_LIMIT)) if raw_value is None else raw_value
    try:
        return max(1, min(MAX_DAILY_LIMIT, int(value)))
    except (TypeError, ValueError):
        return DEFAULT_DAILY_LIMIT


def process_one_upload(
    admin,
    worker_id,
    oauth_config_factory=None,
    decrypt_token=decrypt_refresh_token,
    lease_seconds=DEFAULT_LEASE_SECONDS,
    max_attempts=DEFAULT_MAX_ATTEMPTS,
    daily_limit=DEFAULT_DAILY_LIMIT,
):
    # Scheduled jobs are claimed only by the database function that enforces due time.
    # The immediate queue explicitly excludes every job with a schedule record.
    scheduled_claim = getattr(admin, "claim_next_due_scheduled_shorts_job", None)
    job = scheduled_claim(worker_id, lease_seconds, max_attempts, daily_limit) if scheduled_claim else None
    if not job:
        job = admin.claim_next_approved_shorts_job(worker_id, lease_seconds, max_attempts, daily_limit)
    if not job:
        return False
    job_id = str(job["job_id"])
    lease_token = str(job["lease_token"])
    stop_event = threading.Event()
    lost_event = threading.Event()

    try:
        if not admin.heartbeat_shorts_upload_job(job_id, lease_token, lease_seconds):
            raise RuntimeError("upload lease was not accepted")
    except Exception as exc:
        try:
            admin.finish_shorts_upload(job_id, lease_token, False, error=type(exc).__name__, max_attempts=max_attempts)
        except Exception:
            pass
        _report_upload_outcome(admin, job, "failed", error=type(exc).__name__)
        logger.warning("Approved job %s lost upload lease before transfer", job_id)
        return True

    heartbeat = threading.Thread(
        target=_heartbeat_loop,
        args=(admin, job_id, lease_token, stop_event, lost_event, lease_seconds),
        daemon=True,
    )
    heartbeat.start()
    upload_may_exist = False
    description = str(job.get("script") or "")
    try:
        # Fail closed on an invalid visibility before any provider I/O.
        privacy_status = _job_privacy_status(job)
        report_privacy = privacy_status
        video_id = job.get("provider_video_id")
        if video_id and job.get("recorded_privacy_status"):
            # Finalizing a previously recorded upload: report the visibility
            # verified at upload time, not today's setting.
            report_privacy = normalize_upload_privacy_status(
                job.get("recorded_privacy_status")
            )
        if not video_id:
            credential = admin.get_credential(str(job["connection_id"]))
            if not credential:
                raise SupabaseAdminError("YouTube refresh token is not available")
            refresh_token = decrypt_token(
                credential["encrypted_refresh_token_hex"],
                credential["encryption_key_version"],
            )
            config = (oauth_config_factory or GoogleOAuthConfig.from_env)()
            access_token = config.refresh_access_token(refresh_token)
            # Coupang propagation: fill issued links into the description;
            # an unresolved placeholder blocks the upload (definite failure).
            done_links = {}
            list_done = getattr(admin, "list_done_coupang_links", None)
            if list_done is not None:
                try:
                    done_links = list_done(
                        str(job.get("workspace_id") or ""), [job_id]
                    ) or {}
                except Exception:  # noqa: BLE001 - placeholder check still runs
                    done_links = {}
            description = resolve_coupang_placeholders(description, done_links)
            content = _load_job_media(admin, job["output_storage_key"])
            if not content or len(content) > MAX_UPLOAD_BYTES:
                raise RuntimeError("rendered media size is outside the upload limit")
            if lost_event.is_set():
                raise RuntimeError("upload lease was lost before transfer")
            # From this point onward, a timeout or lost response cannot prove
            # that YouTube did not create the video. Never automatically retry.
            upload_may_exist = True
            uploaded = config.upload_private_video(
                access_token,
                content,
                job.get("title") or "NEXUS Shorts",
                description,
                job["provider_channel_id"],
                privacy_status=privacy_status,
            )
            if uploaded["privacy_status"] != privacy_status or uploaded["channel_id"] != job["provider_channel_id"]:
                raise GoogleOAuthError("YouTube upload verification failed")
            video_id = uploaded["video_id"]
            recorded = admin.record_shorts_upload_video_id(
                job_id,
                lease_token,
                video_id,
                uploaded["channel_id"],
                uploaded["privacy_status"],
            )
            if recorded is not True:
                raise SupabaseAdminError("YouTube upload identity could not be recorded")
            report_privacy = uploaded["privacy_status"]
        if lost_event.is_set():
            raise RuntimeError("upload lease was lost before completion")
        result = admin.finish_shorts_upload(
            job_id, lease_token, True, video_id=video_id, max_attempts=max_attempts
        )
        if result not in ("published", {"finish_shorts_upload": "published"}):
            raise SupabaseAdminError("YouTube upload did not finalize")
        _report_upload_outcome(
            admin, job,
            {"public": "published", "unlisted": "uploaded_unlisted"}.get(
                report_privacy, "uploaded_private"),
            video_id=video_id, description=description,
        )
        logger.info(
            "Approved Shorts job %s uploaded to YouTube (%s)", job_id, report_privacy
        )
        return True
    except GoogleOAuthReauthRequired as exc:
        if upload_may_exist:
            _report_upload_outcome(
                admin, job, "failed", description=description,
                error="outcome_unknown: " + type(exc).__name__,
            )
            logger.error(
                "YouTube upload outcome for job %s is uncertain; leaving lease to expire for quarantine",
                job_id,
            )
            return True
        try:
            admin.update_connection(
                str(job["connection_id"]),
                str(job["workspace_id"]),
                {"status": "reauth_required"},
            )
            admin.delete_credential(str(job["connection_id"]))
        except Exception as state_exc:
            logger.warning("Could not mark YouTube connection for reauthorization (%s)", type(state_exc).__name__)
        try:
            admin.finish_shorts_upload(
                job_id, lease_token, False, error=type(exc).__name__, max_attempts=max_attempts
            )
        except Exception as finish_exc:
            logger.warning("Could not finalize reauthorization failure for %s (%s)", job_id, type(finish_exc).__name__)
        _report_upload_outcome(
            admin, job, "failed", description=description, error=type(exc).__name__
        )
        logger.warning("YouTube connection for job %s requires reauthorization", job_id)
        return True
    except Exception as exc:
        if upload_may_exist:
            _report_upload_outcome(
                admin, job, "failed", description=description,
                error="outcome_unknown: " + type(exc).__name__,
            )
            # Do not transition back to approved: that could duplicate a video
            # when YouTube accepted the request but persistence/verification failed.
            logger.error(
                "YouTube upload outcome for job %s is uncertain (%s); leaving lease to expire for quarantine",
                job_id,
                type(exc).__name__,
            )
            return True
        try:
            admin.finish_shorts_upload(
                job_id, lease_token, False, error=type(exc).__name__, max_attempts=max_attempts
            )
        except Exception as finish_exc:
            logger.warning("Could not finalize YouTube upload failure for %s (%s)", job_id, type(finish_exc).__name__)
        _report_upload_outcome(
            admin, job, "failed", description=description,
            error=(str(exc)[:200] if isinstance(exc, PublishReportError)
                   else type(exc).__name__),
        )
        logger.warning("YouTube upload for job %s failed (%s)", job_id, type(exc).__name__)
        return True
    finally:
        stop_event.set()
        heartbeat.join(timeout=2)


def run_worker():
    if os.getenv("NEXUS_HOSTED_UPLOAD_ENABLED", "false").strip().lower() not in {"1", "true", "yes", "on"}:
        logger.info("Hosted YouTube upload worker is disabled; no uploads will be attempted.")
        return
    try:
        admin = SupabaseAdminRestClient()
        GoogleOAuthConfig.from_env()
        validate_token_vault_config()
    except (SupabaseAdminError, GoogleOAuthError, TokenVaultError) as exc:
        logger.error("Hosted upload worker configuration is invalid (%s)", type(exc).__name__)
        return
    worker_id = os.getenv("NEXUS_HOSTED_UPLOAD_WORKER_ID", "").strip() or f"{socket.gethostname()}-upload-{os.getpid()}"
    try:
        poll_seconds = max(5, min(120, int(os.getenv("NEXUS_HOSTED_UPLOAD_POLL_SECONDS", "15"))))
        max_attempts = max(1, min(3, int(os.getenv("NEXUS_HOSTED_UPLOAD_MAX_ATTEMPTS", "2"))))
    except ValueError:
        poll_seconds, max_attempts = 15, 2
    daily_limit = _configured_daily_limit()
    logger.info("Hosted YouTube upload worker started (private default; unlisted/public only when explicitly selected, daily cap=%s).", daily_limit)
    while True:
        try:
            claimed = process_one_upload(
                admin, worker_id, max_attempts=max_attempts, daily_limit=daily_limit
            )
            if not claimed:
                time.sleep(poll_seconds)
        except KeyboardInterrupt:
            logger.info("Hosted YouTube upload worker stopped.")
            return
        except Exception as exc:
            logger.warning("YouTube upload worker loop recovered from %s", type(exc).__name__)
            time.sleep(poll_seconds)


if __name__ == "__main__":
    logging.basicConfig(level=os.getenv("NEXUS_LOG_LEVEL", "INFO").upper())
    run_worker()
