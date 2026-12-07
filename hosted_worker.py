"""Tenant-aware Shorts render worker.

The worker is opt-in and uses only the server-side service_role client. It renders
with the free local fallback (no OpenAI/DALL-E API calls), stores media privately,
and stops at human review; it never uploads to YouTube.
"""

from __future__ import annotations

import hashlib
import json
import logging
import shutil
import stat
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
import os
import socket
import tempfile
import threading
import time
import uuid
from datetime import datetime, timezone

from supabase_admin import SupabaseAdminError, SupabaseAdminRestClient
from video_qa import validate_video
from voice_profiles import voice_settings_for_locale


logger = logging.getLogger("nexus.hosted_worker")
MAX_RENDER_BYTES = 100 * 1024 * 1024
DEFAULT_LEASE_SECONDS = 600
DEFAULT_MAX_ATTEMPTS = 3
MAX_RENDER_WORKERS = 8
WORKER_TEMP_DIR_PREFIX = "nexus-worker-assets-"
PLATFORM_VARIANT_TEMP_DIR_PREFIX = "nexus-platform-variant-"
WORKER_TEMP_DIR_PREFIXES = (WORKER_TEMP_DIR_PREFIX, PLATFORM_VARIANT_TEMP_DIR_PREFIX)
WORKER_TEMP_OWNER_FILENAME = ".nexus-worker-owner.json"
DEFAULT_ORPHAN_TEMP_MIN_AGE_SECONDS = 24 * 60 * 60


def _worker_pid_is_running(pid):
    """Return True when a PID exists; unknown permission/platform errors fail safe."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return True
    return True


def _create_worker_temp_dir(temp_root=None, hostname=None, pid=None, prefix=WORKER_TEMP_DIR_PREFIX):
    """Create a private per-job directory with a small crash-recovery ownership marker."""
    root = temp_root or tempfile.gettempdir()
    directory = tempfile.mkdtemp(prefix=prefix, dir=root)
    marker = {
        "version": 1,
        "hostname": hostname or socket.gethostname(),
        "pid": int(pid if pid is not None else os.getpid()),
        "created_at": time.time(),
    }
    marker_path = os.path.join(directory, WORKER_TEMP_OWNER_FILENAME)
    try:
        descriptor = os.open(marker_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(marker, handle, separators=(",", ":"))
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        shutil.rmtree(directory, ignore_errors=True)
        raise
    return directory


@contextmanager
def _managed_worker_temp_dir(prefix):
    directory = _create_worker_temp_dir(prefix=prefix)
    try:
        yield directory
    finally:
        try:
            shutil.rmtree(directory)
        except FileNotFoundError:
            pass
        except OSError:
            logger.warning("Could not remove temporary worker directory %s", os.path.basename(directory))


def _cleanup_orphan_worker_temp_dirs(
    temp_root=None,
    min_age_seconds=DEFAULT_ORPHAN_TEMP_MIN_AGE_SECONDS,
    now=None,
    hostname=None,
    pid_is_running=None,
):
    """Remove only aged, marked job dirs owned by a dead process on this host."""
    root = temp_root or tempfile.gettempdir()
    current_time = time.time() if now is None else float(now)
    current_host = hostname or socket.gethostname()
    is_running = pid_is_running or _worker_pid_is_running
    removed = 0
    try:
        entries = os.scandir(root)
    except OSError:
        logger.warning("Could not scan worker temp root for orphaned job directories")
        return 0
    with entries:
        for entry in entries:
            if not entry.name.startswith(WORKER_TEMP_DIR_PREFIXES):
                continue
            try:
                if not entry.is_dir(follow_symlinks=False):
                    continue
                directory_stat = entry.stat(follow_symlinks=False)
                if current_time - directory_stat.st_mtime < max(0, min_age_seconds):
                    continue
                marker_path = os.path.join(entry.path, WORKER_TEMP_OWNER_FILENAME)
                marker_stat = os.lstat(marker_path)
                if not stat.S_ISREG(marker_stat.st_mode):
                    continue
                with open(marker_path, "r", encoding="utf-8") as handle:
                    marker = json.load(handle)
                if not isinstance(marker, dict) or marker.get("version") != 1:
                    continue
                if marker.get("hostname") != current_host:
                    continue
                pid = marker.get("pid")
                if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
                    continue
                if is_running(pid):
                    continue
                # mkdtemp creates a private directory; rmtree does not follow
                # symlink entries inside it. Invalid or uncertain ownership is kept.
                shutil.rmtree(entry.path)
                removed += 1
            except FileNotFoundError:
                continue
            except (OSError, ValueError, TypeError, json.JSONDecodeError):
                logger.warning("Could not safely reconcile worker temp directory %s", entry.name)
    return removed



def _configured_worker_concurrency(raw_value=None):
    """Return a conservative bounded render concurrency (default remains serial)."""
    value = os.getenv("NEXUS_HOSTED_WORKER_CONCURRENCY", "1") if raw_value is None else raw_value
    try:
        return max(1, min(MAX_RENDER_WORKERS, int(value)))
    except (TypeError, ValueError):
        return 1


def _claim_render_batch(pool, admin, worker_id, concurrency):
    """Keep slots busy while work exists, then return when every slot is idle."""
    active = {
        pool.submit(process_one_job, admin, f"{worker_id}-{slot + 1}"): slot
        for slot in range(concurrency)
    }
    claimed_count = 0
    while active:
        completed, _ = wait(active, return_when=FIRST_COMPLETED)
        for future in completed:
            slot = active.pop(future)
            try:
                claimed = bool(future.result())
            except Exception as exc:
                logger.warning("Concurrent render slot recovered from %s", type(exc).__name__)
                claimed = False
            if claimed:
                claimed_count += 1
                active[pool.submit(process_one_job, admin, f"{worker_id}-{slot + 1}")] = slot
    return claimed_count


class RenderQualityError(RuntimeError):
    pass


class LeaseLostError(RuntimeError):
    pass


def _safe_render_failure_code(exc):
    """Expose deterministic QA codes without leaking arbitrary exception text."""
    if not isinstance(exc, RenderQualityError):
        return type(exc).__name__[:80]
    raw = str(exc.args[0]) if exc.args else ""
    codes = [part.strip() for part in raw.split(",")]
    safe = [code for code in codes if code and len(code) <= 40 and all(char.isascii() and (char.isalnum() or char in "._-") for char in code)]
    return ",".join(safe)[:80] if safe else "render_quality_failed"


def _safe_qa_summary(qa):
    """Reduce QA output to bounded counts and deterministic, non-sensitive codes."""
    checks = qa.get("checks") if isinstance(qa.get("checks"), dict) else {}
    errors = qa.get("errors") if isinstance(qa.get("errors"), list) else []
    codes = []
    for error in errors:
        if not isinstance(error, str):
            continue
        code = error.strip()
        if code and len(code) <= 40 and all(char.isascii() and (char.isalnum() or char in "._-") for char in code):
            codes.append(code)
    failed_count = sum(value is False for value in checks.values())
    passed_count = sum(value is True for value in checks.values())
    failed_count = max(failed_count, len(codes), 0 if qa.get("ok") else 1)
    return {"qa_status": "passed" if qa.get("ok") else "failed", "qa_passed_count": passed_count, "qa_failed_count": failed_count, "qa_error_codes": codes[:20]}


def _record_job_event(admin, job, event_type, details):
    recorder = getattr(admin, "create_job_event", None)
    if not callable(recorder):
        return
    try:
        recorder(str(job["workspace_id"]), str(job["job_id"]), event_type, details)
    except Exception as exc:
        # Operational telemetry must not turn a valid render into a failed job.
        logger.warning("Could not record job event for job %s (%s)", job.get("job_id"), type(exc).__name__)


def _record_qa_event(admin, job, qa):
    details = _safe_qa_summary(qa)
    event_type = "render.qa_passed" if details["qa_status"] == "passed" else "render.qa_failed"
    _record_job_event(admin, job, event_type, details)


def _heartbeat_loop(admin, job_id, lease_token, stop_event, lost_event, lease_seconds):
    # Renew within one third of the lease, even when the configured lease is short.
    interval = max(0.1, float(lease_seconds) / 3)
    while not stop_event.wait(interval):
        try:
            if not admin.heartbeat_shorts_job(job_id, lease_token, lease_seconds):
                lost_event.set()
                return
        except Exception as exc:
            logger.warning("Hosted worker heartbeat failed (%s)", type(exc).__name__)
            lost_event.set()
            return


def _process_platform_variant(admin, job, variant, creator_id, validator, renderer):
    """Render a source-original or a genuinely rewritten private platform edition."""
    from local_ollama import adapt_short_content_for_platform, translate_with_ollama
    from platform_adaptation import build_platform_metadata, render_platform_variant, validate_platform_variant

    job_id = str(job["job_id"])
    workspace_id = str(job["workspace_id"])
    variant_id = str(variant["variant_id"])
    platform_id = str(variant["platform_id"])
    storage_key = None
    asset_created = False
    persistence_attempted = False
    adapted_source_path = None
    master_title = str(job.get("_generated_title") or job.get("title") or job.get("topic") or "NEXUS")
    master_script = str(job.get("_generated_script") or job.get("script") or "")
    creative_adaptation = {"source_master_job_id": job_id, "source_platform_id": str((variant.get("metadata") or {}).get("source_channel_platform_id") or ""), "target_platform_id": platform_id}

    with tempfile.TemporaryDirectory(prefix="nexus-platform-variant-") as folder:
        output_path = os.path.join(folder, f"{platform_id}.mp4")
        try:
            output_role = str((variant.get("metadata") or {}).get("output_role") or "")
            if output_role not in {"original", "adaptation"}:
                raise RenderQualityError("platform_variant_output_role_missing")
            if output_role == "original":
                render_source_path = job["_master_video_path"]
                variant_title = master_title
                variant_script = master_script
                creative_adaptation.update({"type": "original_master", "transformation_type": "source_original", "requires_creative_rewrite": False})
            else:
                # A cross-platform output is not eligible merely because it was cropped.
                # Require a genuinely distinct local-model script before rendering it.
                adaptation = adapt_short_content_for_platform(title=master_title, script=master_script, platform_id=platform_id, target_locale=variant.get("locale"))
                variant_title = adaptation["title"]
                variant_script = adaptation["script"]
                creative_adaptation = {**creative_adaptation, **adaptation}
                adapted_source_path, _, _ = renderer(
                    job.get("channel_name") or "NEXUS",
                    job.get("persona") or "전문가 톤",
                    job.get("topic") or variant_title,
                    openai_key="",
                    script_override=variant_script,
                    title_override=variant_title,
                    voice_settings=voice_settings_for_locale(job.get("_studio_settings") or {}, variant.get("locale")),
                    scene_plan=(job.get("_studio_settings") or {}).get("scene_plan"),
                    caption_style=(job.get("_studio_settings") or {}).get("caption_style", "nexus"),
                )
                if not isinstance(adapted_source_path, str) or not os.path.isfile(adapted_source_path):
                    raise RenderQualityError("creative_variant_render_missing")
                render_source_path = adapted_source_path

            rendered = render_platform_variant(render_source_path, output_path, platform_id)
            qa = validate_platform_variant(output_path, platform_id, validator)
            if not qa.get("ok"):
                raise RenderQualityError(",".join(qa.get("errors") or ["platform_variant_quality_failed"]))
            size_bytes = os.path.getsize(output_path)
            if size_bytes <= 1024 or size_bytes > MAX_RENDER_BYTES:
                raise RenderQualityError("platform_variant_size_out_of_range")
            with open(output_path, "rb") as handle:
                content = handle.read()
            storage_key = f"{workspace_id}/{job_id}/{uuid.uuid4().hex}.mp4"
            admin.upload_storage_object(storage_key, content, "video/mp4")
            assets = admin.create_asset({"workspace_id": workspace_id, "created_by": creator_id, "asset_kind": "rendered_video", "storage_key": storage_key, "media_type": "video/mp4", "size_bytes": size_bytes, "checksum_sha256": hashlib.sha256(content).hexdigest()})
            if not assets or not assets[0].get("asset_id"):
                raise SupabaseAdminError("Platform variant asset metadata could not be saved")
            asset_created = True
            platform_metadata = build_platform_metadata(
                platform_id, title=variant_title, description=variant_script, locale=variant.get("locale") if output_role == "original" else None, translator=(translate_with_ollama if output_role == "original" and variant.get("locale") and os.getenv("NEXUS_OLLAMA_BASE_URL") else None)
            )
            if output_role == "adaptation" and variant.get("locale"):
                platform_metadata["requested_locale"] = variant.get("locale")
                platform_metadata["localization_status"] = "translated_requires_review"
            metadata = {
                "platform_id": platform_id,
                "content": platform_metadata,
                "creative_adaptation": creative_adaptation,
                "lineage": {
                    "source_master_job_id": job_id,
                    "source_master_script_sha256": hashlib.sha256(master_script.encode("utf-8")).hexdigest(),
                    "variant_script_sha256": hashlib.sha256(variant_script.encode("utf-8")).hexdigest(),
                    "output_role": output_role,
                    "is_creatively_distinct": output_role == "original" or bool(creative_adaptation.get("source_script_sha256")),
                },
                "width": rendered["width"],
                "height": rendered["height"],
                "video_codec": rendered["video_codec"],
                "audio_codec": rendered["audio_codec"],
                "qa": {"ok": True, "errors": [], "checks": qa.get("checks") or {}},
                "requires_human_review": True,
                "upload_status": "not_uploaded",
            }
            persistence_attempted = True
            rows = admin.update_job_platform_variant(variant_id, job_id, workspace_id, {"status": "review_pending", "asset_id": assets[0]["asset_id"], "storage_key": storage_key, "metadata": metadata, "failure_code": None, "updated_at": datetime.now(timezone.utc).isoformat()})
            if not rows:
                raise SupabaseAdminError("Platform variant inventory update was not confirmed")
            return {"platform_id": platform_id, "status": "review_pending"}
        except Exception as exc:
            if not persistence_attempted:
                if asset_created and storage_key:
                    try:
                        admin.delete_asset(storage_key)
                    except Exception:
                        logger.warning("Could not remove failed platform variant asset for job %s", job_id)
                if storage_key:
                    try:
                        admin.delete_storage_object(storage_key)
                    except Exception:
                        logger.warning("Could not remove failed platform variant media for job %s", job_id)
            else:
                logger.error("Platform variant persistence outcome for job %s is uncertain; preserving private media (%s)", job_id, type(exc).__name__)
            try:
                admin.update_job_platform_variant(variant_id, job_id, workspace_id, {"status": "failed", "failure_code": type(exc).__name__[:80]})
            except Exception as update_exc:
                logger.warning("Could not record platform variant failure (%s)", type(update_exc).__name__)
            logger.warning("Platform variant %s failed for job %s (%s)", platform_id, job_id, type(exc).__name__)
            return {"platform_id": platform_id, "status": "failed", "error": type(exc).__name__}
        finally:
            if adapted_source_path and adapted_source_path != job.get("_master_video_path") and os.path.isfile(adapted_source_path):
                try:
                    os.remove(adapted_source_path)
                except OSError:
                    logger.warning("Could not remove temporary creative variant source for job %s", job_id)


def process_one_job(admin, worker_id, renderer=None, validator=None, lease_seconds=DEFAULT_LEASE_SECONDS, max_attempts=DEFAULT_MAX_ATTEMPTS):
    if renderer is None:
        # Import the full media stack only in the actual worker process.
        from video_maker import render_pro_short

        renderer = render_pro_short
    validator = validator or validate_video
    job = admin.claim_next_shorts_job(worker_id, lease_seconds, max_attempts)
    if not job:
        return False

    job_id = str(job["job_id"])
    workspace_id = str(job["workspace_id"])
    lease_token = str(job["lease_token"])
    stop_event = threading.Event()
    lost_event = threading.Event()
    try:
        if not admin.heartbeat_shorts_job(job_id, lease_token, lease_seconds):
            raise LeaseLostError("worker lease was not accepted")
    except Exception as exc:
        try:
            admin.finish_shorts_job(job_id, lease_token, False, error=type(exc).__name__, max_attempts=max_attempts)
        except Exception:
            pass
        logger.warning("Hosted Shorts job %s lost its lease before rendering", job_id)
        return True
    heartbeat = threading.Thread(target=_heartbeat_loop, args=(admin, job_id, lease_token, stop_event, lost_event, lease_seconds), daemon=True)
    heartbeat.start()

    video_path = None
    worker_temp_dir = None
    project_asset_paths = []
    storage_key = None
    uploaded = False
    asset_created = False
    finish_attempted = False
    job_started_at = time.perf_counter()
    phase_started_at = job_started_at
    try:
        worker_temp_dir = _create_worker_temp_dir()
        _record_job_event(admin, job, "render.started", {"stage": "drafting", "attempt": job.get("attempts")})
        _record_job_event(admin, job, "render.phase", {"phase": "generating"})
        # Settings are loaded through the server-only adapter; user JWTs never receive service credentials.
        settings_reader = getattr(admin, "get_job_studio_settings", None)
        if callable(settings_reader):
            settings = settings_reader(job_id, workspace_id)
            if isinstance(settings, dict):
                job["_studio_settings"] = settings
        project_document = None
        project_assets = {}
        project_reader = getattr(admin, "get_job_studio_project", None)
        if callable(project_reader):
            try:
                project_document = project_reader(job_id, workspace_id)
            except SupabaseAdminError as exc:
                logger.warning("Studio project is unavailable for job %s (%s)", job_id, type(exc).__name__)
        if isinstance(project_document, dict):
            media_clips = [clip for track in project_document.get("tracks", []) if track.get("kind") in {"video", "image", "audio"} for clip in track.get("clips", [])]
            asset_ids = sorted({str(clip.get("asset_id") or "") for clip in media_clips})
            if len(asset_ids) > 32:
                raise SupabaseAdminError("Studio timeline references too many unique media assets", 413)
            total_asset_bytes = 0
            for asset_id in asset_ids:
                if not asset_id:
                    raise SupabaseAdminError("Studio timeline asset reference is invalid")
                asset = admin.get_studio_asset(asset_id, workspace_id)
                extension = {"video/mp4": ".mp4", "image/png": ".png", "image/jpeg": ".jpg", "audio/mpeg": ".mp3", "audio/wav": ".wav"}.get(asset.get("media_type"))
                if not extension:
                    raise SupabaseAdminError("Studio timeline media type is unsupported")
                content = asset.get("content") or b""
                total_asset_bytes += len(content)
                if len(content) > 100 * 1024 * 1024 or total_asset_bytes > 500 * 1024 * 1024:
                    raise SupabaseAdminError("Studio timeline source media exceeds the render worker budget", 413)
                with tempfile.NamedTemporaryFile(prefix="nexus-studio-asset-", suffix=extension, delete=False, dir=worker_temp_dir) as handle:
                    # Register ownership before writing so a partial/failed write is
                    # still covered by the worker's finally cleanup.
                    project_asset_paths.append(handle.name)
                    handle.write(content)
                    project_assets[asset_id] = handle.name
        # Empty key is deliberate: hosted free tier must not trigger paid OpenAI/DALL-E calls.
        render_kwargs = {}
        if isinstance(job.get("_studio_settings"), dict):
            render_kwargs = {"voice_settings": job["_studio_settings"], "scene_plan": job["_studio_settings"].get("scene_plan"), "caption_style": job["_studio_settings"].get("caption_style", "nexus")}
        if project_assets:
            render_kwargs["project_document"] = project_document
            render_kwargs["project_assets"] = project_assets
        phase_started_at = time.perf_counter()
        video_path, title, script = renderer(job.get("channel_name") or "NEXUS", job.get("persona") or "전문가 톤", job["topic"], openai_key="", script_override=job.get("script") or None, title_override=job.get("title") or None, **render_kwargs)
        if lost_event.is_set():
            raise LeaseLostError("worker lease was lost during rendering")
        _record_job_event(admin, job, "render.phase", {"phase": "quality_check", "previous_phase_elapsed_ms": max(0, round((time.perf_counter() - phase_started_at) * 1000))})
        phase_started_at = time.perf_counter()
        qa = validator(video_path)
        _record_qa_event(admin, job, qa if isinstance(qa, dict) else {})
        if not qa.get("ok"):
            safe_codes = _safe_qa_summary(qa).get("qa_error_codes") or ["video_quality_failed"]
            raise RenderQualityError(",".join(safe_codes))
        _record_job_event(admin, job, "render.phase", {"phase": "persisting_media", "previous_phase_elapsed_ms": max(0, round((time.perf_counter() - phase_started_at) * 1000))})
        phase_started_at = time.perf_counter()
        size_bytes = os.path.getsize(video_path)
        if size_bytes <= 1024 or size_bytes > MAX_RENDER_BYTES:
            raise RenderQualityError("rendered_video_size_out_of_range")
        with open(video_path, "rb") as handle:
            content = handle.read()
        if lost_event.is_set():
            raise LeaseLostError("worker lease was lost before media upload")

        storage_key = f"{workspace_id}/{job_id}/{uuid.uuid4().hex}.mp4"
        admin.upload_storage_object(storage_key, content, "video/mp4")
        uploaded = True
        creator_id = admin.get_job_creator(job_id, workspace_id)
        if not creator_id:
            raise SupabaseAdminError("Shorts job owner could not be resolved")
        asset_rows = admin.create_asset({"workspace_id": workspace_id, "created_by": creator_id, "asset_kind": "rendered_video", "storage_key": storage_key, "media_type": "video/mp4", "size_bytes": size_bytes, "checksum_sha256": hashlib.sha256(content).hexdigest()})
        if not asset_rows:
            raise SupabaseAdminError("Rendered media metadata could not be saved")
        asset_created = True
        if lost_event.is_set():
            raise LeaseLostError("worker lease was lost before render completion")
        # Variants are independently rendered and persisted. A single derivative
        # failure is recorded on that variant and does not discard successful siblings.
        job["_master_video_path"] = video_path
        job["_generated_title"] = str(title)[:200]
        job["_generated_script"] = str(script)[:12000]
        variants = admin.list_job_platform_variants(job_id, workspace_id)
        for variant in variants:
            if lost_event.is_set():
                raise LeaseLostError("worker lease was lost during platform adaptation")
            _process_platform_variant(admin, job, variant, creator_id, validator, renderer)
        # Once the completion RPC is sent, a transport error is ambiguous: the
        # database may have committed review_pending even if its response was lost.
        # Preserve the referenced private media and asset for reconciliation.
        finish_attempted = True
        result = admin.finish_shorts_job(job_id, lease_token, True, output_storage_key=storage_key, title=str(title)[:200], script=str(script)[:12000], max_attempts=max_attempts)
        if result not in ("review_pending", {"finish_shorts_job": "review_pending"}):
            raise SupabaseAdminError("Rendered job did not enter human review")
        completed_at = time.perf_counter()
        _record_job_event(admin, job, "render.completed", {
            "status": "review_pending",
            "persisting_media_elapsed_ms": max(0, round((completed_at - phase_started_at) * 1000)),
            "total_elapsed_ms": max(0, round((completed_at - job_started_at) * 1000)),
        })
        logger.info("Hosted Shorts job %s rendered and queued for human review", job_id)
        return True
    except Exception as exc:
        _record_job_event(admin, job, "render.failed", {"failure_code": _safe_render_failure_code(exc), "total_elapsed_ms": max(0, round((time.perf_counter() - job_started_at) * 1000))})
        if not finish_attempted and asset_created and storage_key:
            try:
                admin.delete_asset(storage_key)
            except Exception:
                logger.warning("Could not remove orphan asset for job %s", job_id)
        if not finish_attempted and uploaded and storage_key:
            try:
                admin.delete_storage_object(storage_key)
            except Exception:
                logger.warning("Could not remove orphan media for job %s", job_id)
        if not finish_attempted:
            try:
                admin.finish_shorts_job(job_id, lease_token, False, error=_safe_render_failure_code(exc), max_attempts=max_attempts)
            except Exception as finish_exc:
                logger.warning("Could not finalize failed job %s (%s)", job_id, type(finish_exc).__name__)
        else:
            logger.error("Render completion outcome for job %s is uncertain; preserving private media for reconciliation (%s)", job_id, type(exc).__name__)
        logger.warning("Hosted Shorts job %s failed (%s)", job_id, type(exc).__name__)
        return True
    finally:
        stop_event.set()
        heartbeat.join(timeout=2)
        if video_path and os.path.isfile(video_path):
            try:
                os.remove(video_path)
            except OSError:
                logger.warning("Could not remove local render artifact for job %s", job_id)
        for asset_path in project_asset_paths:
            if os.path.isfile(asset_path):
                try:
                    os.remove(asset_path)
                except OSError:
                    logger.warning("Could not remove local Studio source asset for job %s", job_id)
        if worker_temp_dir and os.path.isdir(worker_temp_dir):
            try:
                shutil.rmtree(worker_temp_dir)
            except OSError:
                logger.warning("Could not remove worker temp directory for job %s", job_id)


def run_worker():
    if os.getenv("NEXUS_HOSTED_WORKER_ENABLED", "false").strip().lower() not in {"1", "true", "yes", "on"}:
        logger.info("Hosted Shorts worker is disabled; no jobs will be claimed.")
        return
    try:
        admin = SupabaseAdminRestClient()
    except SupabaseAdminError as exc:
        logger.error("Hosted render worker configuration is invalid (%s)", type(exc).__name__)
        return
    recovered_temp_dirs = _cleanup_orphan_worker_temp_dirs()
    if recovered_temp_dirs:
        logger.info("Removed %s orphaned hosted-worker temp directories", recovered_temp_dirs)
    worker_id = os.getenv("NEXUS_HOSTED_WORKER_ID", "").strip() or f"{socket.gethostname()}-{os.getpid()}"
    try:
        poll_seconds = max(1, min(60, int(os.getenv("NEXUS_HOSTED_WORKER_POLL_SECONDS", "5"))))
    except ValueError:
        poll_seconds = 5
    concurrency = _configured_worker_concurrency()
    logger.info("Hosted Shorts render worker started (concurrency=%s).", concurrency)
    if concurrency == 1:
        # Preserve the existing serial execution path unless parallelism is
        # explicitly configured by the operator.
        while True:
            try:
                claimed = process_one_job(admin, worker_id)
                if not claimed:
                    time.sleep(poll_seconds)
            except KeyboardInterrupt:
                logger.info("Hosted Shorts render worker stopped.")
                return
            except Exception as exc:
                logger.warning("Hosted worker loop recovered from %s", type(exc).__name__)
                time.sleep(poll_seconds)

    # Each concurrent call claims through the database's atomic lease RPC.
    # Unique worker IDs make lease ownership and operational logs distinguishable.
    with ThreadPoolExecutor(max_workers=concurrency, thread_name_prefix="nexus-render") as pool:
        while True:
            try:
                claimed_count = _claim_render_batch(pool, admin, worker_id, concurrency)
                if claimed_count == 0:
                    time.sleep(poll_seconds)
            except KeyboardInterrupt:
                logger.info("Hosted Shorts render worker stopping after active render slots finish.")
                return
            except Exception as exc:
                logger.warning("Hosted worker pool recovered from %s", type(exc).__name__)
                time.sleep(poll_seconds)


if __name__ == "__main__":
    logging.basicConfig(level=os.getenv("NEXUS_LOG_LEVEL", "INFO").upper())
    run_worker()
