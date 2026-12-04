"""Create deterministic, platform-shaped derivatives from an approved master MP4.

This layer only renders local media variants and metadata packages. It never
uploads, schedules, or approves content.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
import logging

from video_encoding import resolve_ffmpeg_binary, select_video_encoder


@dataclass(frozen=True)
class PlatformVideoProfile:
    width: int
    height: int
    max_duration_seconds: int = 180
    audio_loudness_i: int = -16


PROFILES = {
    "youtube": PlatformVideoProfile(1080, 1920),
    "tiktok": PlatformVideoProfile(1080, 1920),
    "instagram": PlatformVideoProfile(1080, 1920),
    "facebook": PlatformVideoProfile(1080, 1920),
    "linkedin": PlatformVideoProfile(1080, 1350),
}


# Conservative NEXUS editorial targets, not claims about provider hard limits.
# Provider APIs may change; a later publish adapter must revalidate against live specs.
EDITORIAL_LIMITS = {
    "youtube": {"title": 100, "body": 5000, "hashtags": 15, "text_field": "description"},
    "tiktok": {"title": 150, "body": 2200, "hashtags": 5, "text_field": "caption"},
    "instagram": {"title": 150, "body": 2200, "hashtags": 30, "text_field": "caption"},
    "facebook": {"title": 200, "body": 5000, "hashtags": 5, "text_field": "post_text"},
    "linkedin": {"title": 150, "body": 3000, "hashtags": 5, "text_field": "post_text"},
}


def _truncate_editorial_text(value: str, limit: int) -> tuple[str, bool]:
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text, False
    clipped = text[: max(1, limit - 1)]
    if " " in clipped:
        clipped = clipped.rsplit(" ", 1)[0]
    return clipped.rstrip(" ,;:-") + "…", True


def build_platform_metadata(
    platform_id: str,
    *,
    title: str,
    description: str = "",
    hashtags: list[str] | None = None,
    locale: str | None = None,
    translator=None,
) -> dict:
    """Build conservative platform copy; never invent claims or silently claim translation."""
    if platform_id not in PROFILES:
        raise ValueError("unsupported platform_id")
    source_title = " ".join(str(title or "").split())
    if not source_title:
        raise ValueError("title is required")
    source_description = str(description or "").strip()
    clean_title, title_truncated = _truncate_editorial_text(source_title, EDITORIAL_LIMITS[platform_id]["title"])
    clean_description, body_truncated = _truncate_editorial_text(
        source_description, EDITORIAL_LIMITS[platform_id]["body"]
    )

    localization_status = "not_requested"
    requested_locale = str(locale).strip()[:32] if locale else None
    if requested_locale and translator is None:
        localization_status = "translation_unavailable_source_preserved"
    elif requested_locale and callable(translator):
        try:
            translated = translator(
                title=source_title,
                description=source_description,
                target_locale=requested_locale,
                platform_id=platform_id,
            )
            if not isinstance(translated, dict):
                raise ValueError("translator_result_invalid")
            translated_title = str(translated.get("title") or "").strip()
            translated_description = str(translated.get("description") or "").strip()
            if not translated_title:
                raise ValueError("translator_title_missing")
            clean_title, title_truncated = _truncate_editorial_text(
                translated_title, EDITORIAL_LIMITS[platform_id]["title"]
            )
            clean_description, body_truncated = _truncate_editorial_text(
                translated_description, EDITORIAL_LIMITS[platform_id]["body"]
            )
            localization_status = "translated_requires_review"
        except Exception:
            clean_title, title_truncated = _truncate_editorial_text(
                source_title, EDITORIAL_LIMITS[platform_id]["title"]
            )
            clean_description, body_truncated = _truncate_editorial_text(
                source_description, EDITORIAL_LIMITS[platform_id]["body"]
            )
            localization_status = "translation_failed_source_preserved"

    clean_tags = []
    seen_tags = set()
    for tag in hashtags or []:
        normalized = str(tag).strip().lstrip("#")[:64]
        key = normalized.casefold()
        if normalized and key not in seen_tags:
            clean_tags.append(normalized)
            seen_tags.add(key)
        if len(clean_tags) >= EDITORIAL_LIMITS[platform_id]["hashtags"]:
            break

    return {
        "platform_id": platform_id,
        "title": clean_title,
        "description": clean_description,
        "hashtags": clean_tags,
        "text_field": EDITORIAL_LIMITS[platform_id]["text_field"],
        "copy_text": clean_description,
        "source_title": source_title,
        "source_description": source_description,
        "requested_locale": requested_locale,
        "localization_status": localization_status,
        "editorial": {
            "title_truncated": title_truncated,
            "body_truncated": body_truncated,
            "hashtag_limit": EDITORIAL_LIMITS[platform_id]["hashtags"],
            "uses_conservative_internal_limits": True,
        },
        "requires_human_review": True,
    }


def validate_platform_variant(path: str, platform_id: str, validator):
    """Apply common codec/audio/duration QA with the selected platform's dimensions."""
    if platform_id not in PROFILES:
        raise ValueError("unsupported platform_id")
    result = validator(path)
    metadata = result.get("metadata") or {}
    profile = PROFILES[platform_id]
    dimensions_ok = metadata.get("width") == profile.width and metadata.get("height") == profile.height
    checks = result.setdefault("checks", {})
    checks.pop("vertical_1080x1920", None)
    checks["platform_dimensions"] = dimensions_ok
    errors = [error for error in result.get("errors", []) if error != "vertical_1080x1920"]
    if not dimensions_ok and "platform_dimensions" not in errors:
        errors.append("platform_dimensions")
    result["errors"] = errors
    result["ok"] = not errors
    return result


def _platform_render_command(binary, source, target, scale_crop, profile, encoder):
    if encoder == "h264_nvenc":
        video_options = ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "22", "-b:v", "0"]
    else:
        video_options = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "22"]
    return [
        binary,
        "-hide_banner",
        "-nostdin",
        "-n",
        "-i",
        source,
        "-map",
        "0:v:0",
        "-map",
        "0:a?",
        "-vf",
        scale_crop,
        *video_options,
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-af",
        f"loudnorm=I={profile.audio_loudness_i}:TP=-1.5:LRA=11",
        "-movflags",
        "+faststart",
        target,
    ]


def render_platform_variant(
    source_path: str, output_path: str, platform_id: str, *, ffmpeg_bin: str | None = None, timeout: int = 900
) -> dict:
    """Transcode a master into the platform profile, using NVENC with safe CPU fallback."""
    if platform_id not in PROFILES:
        raise ValueError("unsupported platform_id")
    if not isinstance(source_path, str) or not os.path.isfile(source_path):
        raise FileNotFoundError("source video does not exist")
    if not isinstance(output_path, str) or not output_path.strip():
        raise ValueError("output_path is required")
    source = os.path.realpath(source_path)
    target = os.path.realpath(output_path)
    if source == target:
        raise ValueError("source and output paths must be different")
    if os.path.exists(target):
        raise FileExistsError("output video already exists")
    binary = resolve_ffmpeg_binary(ffmpeg_bin)
    if not binary:
        raise RuntimeError("ffmpeg_not_installed")
    profile = PROFILES[platform_id]
    scale_crop = (
        f"scale={profile.width}:{profile.height}:force_original_aspect_ratio=increase,"
        f"crop={profile.width}:{profile.height},setsar=1"
    )
    os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
    requested = os.getenv("NEXUS_VIDEO_ENCODER", "auto").strip().lower()
    encoder = select_video_encoder(requested, ffmpeg_binary=binary)
    command = _platform_render_command(binary, source, target, scale_crop, profile, encoder)
    completed = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
    if completed.returncode != 0 and requested == "auto" and encoder == "h264_nvenc":
        logging.getLogger("nexus.video").warning(
            "NVENC platform transcode failed; retrying with libx264 (%s)", platform_id
        )
        try:
            if os.path.exists(target):
                os.remove(target)
        except OSError:
            pass
        encoder = "libx264"
        command = _platform_render_command(binary, source, target, scale_crop, profile, encoder)
        completed = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
    if completed.returncode != 0:
        raise RuntimeError("ffmpeg_variant_failed")
    if not os.path.isfile(target) or os.path.getsize(target) <= 1024:
        raise RuntimeError("variant_output_missing_or_empty")
    logging.getLogger("nexus.video").info("platform_variant_encoder=%s platform=%s", encoder, platform_id)
    return {
        "platform_id": platform_id,
        "source_path": source,
        "output_path": target,
        "width": profile.width,
        "height": profile.height,
        "video_codec": encoder,
        "audio_codec": "aac",
        "requires_video_qa": True,
        "requires_human_review": True,
        "upload_status": "not_uploaded",
    }


def render_platform_variants(
    source_path: str, output_dir: str, platform_ids: list[str], *, ffmpeg_bin: str | None = None, timeout: int = 900
) -> dict:
    """Render each requested derivative independently; one failure won't hide others."""
    if not isinstance(platform_ids, list) or not platform_ids:
        raise ValueError("platform_ids must be a non-empty list")
    if len(set(platform_ids)) != len(platform_ids):
        raise ValueError("platform_ids must be unique")
    os.makedirs(output_dir, exist_ok=True)
    results = {}
    for platform_id in platform_ids:
        if platform_id not in PROFILES:
            results[platform_id] = {"status": "failed", "error": "unsupported_platform"}
            continue
        output_path = os.path.join(output_dir, f"{platform_id}.mp4")
        try:
            results[platform_id] = {
                "status": "ready",
                **render_platform_variant(
                    source_path,
                    output_path,
                    platform_id,
                    ffmpeg_bin=ffmpeg_bin,
                    timeout=timeout,
                ),
            }
        except Exception as exc:
            results[platform_id] = {
                "status": "failed",
                "error": str(exc)[:200],
            }
    return {
        "source_path": os.path.realpath(source_path),
        "variants": results,
        "ready_count": sum(item["status"] == "ready" for item in results.values()),
        "failed_count": sum(item["status"] == "failed" for item in results.values()),
        "upload_status": "not_uploaded",
        "requires_human_review": True,
    }
