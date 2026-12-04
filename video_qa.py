"""Deterministic ffprobe-based checks for generated vertical Shorts."""

import json
import os
import shutil
import subprocess
import re
import hashlib
import tempfile


def _resolve_ffmpeg_binary():
    binary = shutil.which("ffmpeg")
    if binary:
        return binary
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, OSError, RuntimeError):
        return None


def analyze_media_signals(path, duration, ffmpeg_bin=None, timeout=30):
    """Report-only decoded-media signals; never reject solely on heuristic warnings."""
    result = {"available": False, "warnings": [], "metrics": {}}
    binary = ffmpeg_bin or _resolve_ffmpeg_binary()
    if not binary:
        result["warnings"].append("media_signal_analysis_unavailable")
        return result
    filters = "blackdetect=d=2:pix_th=0.10,freezedetect=n=-50dB:d=5,fps=1,scdet=threshold=10,signalstats,metadata=print"
    audio_filters = "silencedetect=noise=-50dB:d=2,volumedetect"
    command = [
        binary,
        "-hide_banner",
        "-nostats",
        "-i",
        path,
        "-vf",
        filters,
        "-af",
        audio_filters,
        "-f",
        "null",
        "-",
    ]
    try:
        probe = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        result["warnings"].append(
            "media_signal_analysis_timeout"
            if isinstance(exc, subprocess.TimeoutExpired)
            else "media_signal_analysis_failed"
        )
        return result
    if probe.returncode != 0:
        result["warnings"].append("media_signal_analysis_failed")
        return result

    log = getattr(probe, "stderr", "") or ""
    black_durations = [float(value) for value in re.findall(r"black_duration:\s*([0-9.]+)", log)]
    freeze_durations = [float(value) for value in re.findall(r"freeze_duration:\s*([0-9.]+)", log)]
    silence_durations = [float(value) for value in re.findall(r"silence_duration:\s*([0-9.]+)", log)]
    mean_match = re.search(r"mean_volume:\s*(-?inf|-?[0-9.]+)\s*dB", log, re.IGNORECASE)
    max_match = re.search(r"max_volume:\s*(-?inf|-?[0-9.]+)\s*dB", log, re.IGNORECASE)
    mean_volume = mean_match.group(1) if mean_match else None
    max_volume = max_match.group(1) if max_match else None
    total_silence = round(sum(silence_durations), 3)
    longest_silence = round(max(silence_durations, default=0.0), 3)
    longest_black = round(max(black_durations, default=0.0), 3)
    longest_freeze = round(max(freeze_durations, default=0.0), 3)
    frame_luminance = [float(value) for value in re.findall(r"lavfi\.signalstats\.YAVG=([0-9.]+)", log)]
    scene_scores = [float(value) for value in re.findall(r"lavfi\.scd\.score=([0-9.]+)", log)]
    scene_change_count = sum(1 for value in scene_scores if value >= 10.0)
    mean_luminance = round(sum(frame_luminance) / len(frame_luminance), 2) if frame_luminance else None
    sorted_luminance = sorted(frame_luminance)

    def percentile(values, fraction):
        if not values:
            return None
        index = max(0, min(len(values) - 1, int(round((len(values) - 1) * fraction))))
        return round(values[index], 2)

    dark_sample_ratio = (
        round(sum(value < 16.0 for value in frame_luminance) / len(frame_luminance), 3) if frame_luminance else None
    )
    bright_sample_ratio = (
        round(sum(value > 235.0 for value in frame_luminance) / len(frame_luminance), 3) if frame_luminance else None
    )
    result["available"] = True
    result["metrics"] = {
        "longest_black_seconds": longest_black,
        "longest_freeze_seconds": longest_freeze,
        "total_silence_seconds": total_silence,
        "longest_silence_seconds": longest_silence,
        "mean_volume_db": mean_volume,
        "max_volume_db": max_volume,
        "sampled_frame_count": len(frame_luminance),
        "mean_frame_luminance": mean_luminance,
        "frame_luminance_p10": percentile(sorted_luminance, 0.10),
        "frame_luminance_p50": percentile(sorted_luminance, 0.50),
        "frame_luminance_p90": percentile(sorted_luminance, 0.90),
        "dark_frame_sample_ratio": dark_sample_ratio,
        "bright_frame_sample_ratio": bright_sample_ratio,
        "scene_change_sample_count": len(scene_scores),
        "scene_change_count": scene_change_count,
    }
    safe_duration = max(float(duration or 0), 1.0)
    if longest_black >= max(2.0, safe_duration * 0.35):
        result["warnings"].append("prolonged_black_frames_detected")
    if longest_freeze >= max(5.0, safe_duration * 0.35):
        result["warnings"].append("prolonged_frozen_frames_detected")
    if mean_luminance is not None and mean_luminance < 12.0:
        result["warnings"].append("overall_picture_very_dark_review_exposure")
    if mean_luminance is not None and mean_luminance > 235.0:
        result["warnings"].append("overall_picture_very_bright_review_exposure")
    if dark_sample_ratio is not None and dark_sample_ratio >= 0.25:
        result["warnings"].append("frequent_dark_frames_review_exposure")
    if bright_sample_ratio is not None and bright_sample_ratio >= 0.25:
        result["warnings"].append("frequent_bright_frames_review_exposure")
    if total_silence >= max(3.0, safe_duration * 0.5):
        result["warnings"].append("prolonged_audio_silence_detected")
    if longest_silence >= 3.0:
        result["warnings"].append("long_single_audio_silence_review_pacing")
    if max_volume == "-inf":
        result["warnings"].append("audio_signal_is_silent")
    if mean_volume not in (None, "-inf") and float(mean_volume) < -35.0:
        result["warnings"].append("audio_mean_volume_too_low")
    if max_volume not in (None, "-inf") and float(max_volume) > -1.0:
        result["warnings"].append("audio_peak_clipping_risk")
    return result


def _validate_video_snapshot(path, ffprobe_bin=None, timeout=30, ffmpeg_bin=None, signal_timeout=30):
    result = {
        "ok": False,
        "path": path,
        "checks": {},
        "errors": [],
        "metadata": {},
    }
    if not isinstance(path, str) or not path.strip() or not os.path.isfile(path):
        result["errors"].append("video_file_missing")
        return result
    before = os.stat(path)
    size = before.st_size
    result["checks"]["file_nonempty"] = size > 1024
    result["metadata"]["size_bytes"] = size
    if size <= 1024:
        result["errors"].append("video_file_empty_or_too_small")
        return result

    binary = ffprobe_bin or shutil.which("ffprobe") or "ffprobe"
    command = [
        binary,
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=codec_type,codec_name,width,height,pix_fmt,sample_rate,channels",
        "-of",
        "json",
        path,
    ]
    try:
        probe = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
    except FileNotFoundError:
        result["errors"].append("ffprobe_not_installed")
        return result
    except subprocess.TimeoutExpired:
        result["errors"].append("ffprobe_timeout")
        return result
    if probe.returncode != 0:
        result["errors"].append("ffprobe_failed")
        return result
    try:
        data = json.loads(probe.stdout or "{}")
    except (TypeError, ValueError):
        result["errors"].append("ffprobe_invalid_json")
        return result

    streams = data.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"), {})
    try:
        duration = float((data.get("format") or {}).get("duration", 0))
    except (TypeError, ValueError):
        duration = 0.0

    try:
        audio_sample_rate = int(audio.get("sample_rate", 0))
    except (TypeError, ValueError):
        audio_sample_rate = 0
    try:
        audio_channels = int(audio.get("channels", 0))
    except (TypeError, ValueError):
        audio_channels = 0
    pixel_format = video.get("pix_fmt")
    checks = {
        "video_stream_present": bool(video),
        "audio_stream_present": bool(audio),
        "vertical_1080x1920": video.get("width") == 1080 and video.get("height") == 1920,
        "h264_video": video.get("codec_name") == "h264",
        "mobile_compatible_pixel_format": pixel_format in {"yuv420p", "yuvj420p", "nv12"},
        "aac_audio": audio.get("codec_name") == "aac",
        "audio_sample_rate_compatible": 32000 <= audio_sample_rate <= 96000,
        "audio_channel_count_present": audio_channels >= 1,
        "duration_in_shorts_range": 1.0 <= duration <= 180.0,
    }
    result["checks"].update(checks)
    result["metadata"].update(
        {
            "duration_seconds": duration,
            "width": video.get("width"),
            "height": video.get("height"),
            "video_codec": video.get("codec_name"),
            "audio_codec": audio.get("codec_name"),
            "pixel_format": pixel_format,
            "audio_sample_rate": audio_sample_rate,
            "audio_channels": audio_channels,
        }
    )
    result["errors"].extend(name for name, passed in checks.items() if not passed)
    # Heuristic picture/audio signals are advisory: black intros, intentional
    # pauses, and still-frame explainers can be valid editorial choices.
    if result["errors"]:
        signals = {
            "available": False,
            "warnings": ["media_signal_analysis_skipped_structural_qa_failed"],
            "metrics": {},
        }
    else:
        signals = analyze_media_signals(path, duration, ffmpeg_bin=ffmpeg_bin, timeout=signal_timeout)
    result["signal_analysis"] = signals
    result["warnings"] = list(signals.get("warnings") or [])

    result["ok"] = not result["errors"]
    return result


def validate_video(path, ffprobe_bin=None, timeout=30, ffmpeg_bin=None, signal_timeout=30):
    """Validate an immutable private snapshot and bind QA to the exact inspected bytes."""
    if not isinstance(path, str) or not path.strip() or not os.path.isfile(path):
        return _validate_video_snapshot(
            path,
            ffprobe_bin=ffprobe_bin,
            timeout=timeout,
            ffmpeg_bin=ffmpeg_bin,
            signal_timeout=signal_timeout,
        )

    original_path = path
    try:
        before = os.stat(original_path)
    except OSError:
        return {
            "ok": False,
            "path": original_path,
            "checks": {},
            "errors": ["video_file_unreadable_before_qa"],
            "metadata": {},
        }
    if before.st_size <= 1024:
        return _validate_video_snapshot(
            original_path,
            ffprobe_bin=ffprobe_bin,
            timeout=timeout,
            ffmpeg_bin=ffmpeg_bin,
            signal_timeout=signal_timeout,
        )

    descriptor = None
    snapshot_path = None
    digest = hashlib.sha256()
    try:
        descriptor, snapshot_path = tempfile.mkstemp(
            prefix="nexus-video-qa-", suffix=os.path.splitext(original_path)[1] or ".mp4"
        )
        with os.fdopen(descriptor, "wb") as snapshot, open(original_path, "rb") as source:
            descriptor = None
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
                snapshot.write(chunk)

        after_copy = os.stat(original_path)
        if (
            before.st_size != after_copy.st_size
            or before.st_mtime_ns != after_copy.st_mtime_ns
            or before.st_ino != after_copy.st_ino
        ):
            return {
                "ok": False,
                "path": original_path,
                "checks": {},
                "errors": ["video_file_changed_during_qa"],
                "metadata": {},
            }

        result = _validate_video_snapshot(
            snapshot_path,
            ffprobe_bin=ffprobe_bin,
            timeout=timeout,
            ffmpeg_bin=ffmpeg_bin,
            signal_timeout=signal_timeout,
        )
        after_qa = os.stat(original_path)
        if (
            before.st_size != after_qa.st_size
            or before.st_mtime_ns != after_qa.st_mtime_ns
            or before.st_ino != after_qa.st_ino
        ):
            result["errors"].append("video_file_changed_during_qa")
            result["metadata"].pop("sha256", None)
            result["metadata"].pop("verified_size_bytes", None)
        elif not result["errors"]:
            result["metadata"]["sha256"] = digest.hexdigest()
            result["metadata"]["verified_size_bytes"] = os.path.getsize(snapshot_path)
        result["path"] = original_path
        result["ok"] = not result["errors"]
        return result
    except OSError:
        return {
            "ok": False,
            "path": original_path,
            "checks": {},
            "errors": ["video_file_unreadable_after_qa"],
            "metadata": {},
        }
    finally:
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError:
                pass
        if snapshot_path and os.path.exists(snapshot_path):
            try:
                os.unlink(snapshot_path)
            except OSError:
                pass
