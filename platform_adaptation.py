"""Create deterministic, platform-shaped derivatives from an approved master MP4.

This layer only renders local media variants and metadata packages. It never
uploads, schedules, or approves content.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass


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


def build_platform_metadata(platform_id: str, *, title: str, description: str = "",
                            hashtags: list[str] | None = None) -> dict:
    """Build a safe per-platform metadata envelope without inventing claims."""
    if platform_id not in PROFILES:
        raise ValueError("unsupported platform_id")
    clean_title = " ".join(str(title or "").split())
    if not clean_title:
        raise ValueError("title is required")
    clean_description = str(description or "").strip()
    clean_tags = []
    for tag in hashtags or []:
        normalized = str(tag).strip().lstrip("#")
        if normalized and normalized not in clean_tags:
            clean_tags.append(normalized[:64])
    return {
        "platform_id": platform_id,
        "title": clean_title[:200],
        "description": clean_description[:5000],
        "hashtags": clean_tags[:30],
        "source_title": clean_title,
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


def render_platform_variant(source_path: str, output_path: str, platform_id: str,
                            *, ffmpeg_bin: str | None = None,
                            timeout: int = 900) -> dict:
    """Transcode a master video into the target platform's aspect profile."""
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
    binary = ffmpeg_bin or shutil.which("ffmpeg")
    if not binary:
        raise RuntimeError("ffmpeg_not_installed")
    profile = PROFILES[platform_id]
    scale_crop = (
        f"scale={profile.width}:{profile.height}:force_original_aspect_ratio=increase,"
        f"crop={profile.width}:{profile.height},setsar=1"
    )
    os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
    command = [
        binary, "-hide_banner", "-nostdin", "-n", "-i", source,
        "-map", "0:v:0", "-map", "0:a?",
        "-vf", scale_crop,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
        "-af", f"loudnorm=I={profile.audio_loudness_i}:TP=-1.5:LRA=11",
        "-movflags", "+faststart", target,
    ]
    completed = subprocess.run(
        command, capture_output=True, text=True, timeout=timeout, check=False
    )
    if completed.returncode != 0:
        raise RuntimeError("ffmpeg_variant_failed")
    if not os.path.isfile(target) or os.path.getsize(target) <= 1024:
        raise RuntimeError("variant_output_missing_or_empty")
    return {
        "platform_id": platform_id,
        "source_path": source,
        "output_path": target,
        "width": profile.width,
        "height": profile.height,
        "video_codec": "h264",
        "audio_codec": "aac",
        "requires_video_qa": True,
        "requires_human_review": True,
        "upload_status": "not_uploaded",
    }


def render_platform_variants(source_path: str, output_dir: str, platform_ids: list[str],
                             *, ffmpeg_bin: str | None = None,
                             timeout: int = 900) -> dict:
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
                    source_path, output_path, platform_id,
                    ffmpeg_bin=ffmpeg_bin, timeout=timeout,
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
