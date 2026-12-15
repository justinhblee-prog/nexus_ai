"""Safe CPU/NVIDIA video encoding selection for local NEXUS rendering."""
import logging
import os
import shutil
import subprocess


_ALLOWED = {"auto", "libx264", "h264_nvenc"}


def resolve_ffmpeg_binary(ffmpeg_binary=None):
    """Resolve the same bundled FFmpeg binary used by MoviePy before PATH fallback."""
    if ffmpeg_binary:
        return ffmpeg_binary
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, OSError, RuntimeError):
        return shutil.which("ffmpeg")


def _available_encoders(ffmpeg_binary=None, runner=subprocess.run):
    binary = resolve_ffmpeg_binary(ffmpeg_binary)
    if not binary:
        return set()
    try:
        result = runner(
            [binary, "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return set()
    if result.returncode != 0:
        return set()
    names = set()
    for line in (result.stdout or "").splitlines():
        fields = line.split()
        if len(fields) >= 2 and fields[0][:1] in {"V", "."}:
            names.add(fields[1])
    return names


def _nvenc_runtime_available(ffmpeg_binary=None, runner=subprocess.run):
    """Check that NVENC can actually encode, not merely that FFmpeg was compiled with it."""
    binary = resolve_ffmpeg_binary(ffmpeg_binary)
    if not binary:
        return False
    try:
        result = runner(
            [
                binary, "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "color=c=black:s=16x16:d=0.04",
                "-frames:v", "1", "-an", "-c:v", "h264_nvenc",
                "-f", "null", "-",
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def select_video_encoder(mode=None, ffmpeg_binary=None, runner=subprocess.run):
    requested = (mode or os.getenv("NEXUS_VIDEO_ENCODER", "auto")).strip().lower()
    if requested not in _ALLOWED:
        raise ValueError("NEXUS_VIDEO_ENCODER must be auto, libx264, or h264_nvenc")
    if requested == "libx264":
        return "libx264"
    binary = resolve_ffmpeg_binary(ffmpeg_binary)
    available = _available_encoders(ffmpeg_binary=binary, runner=runner)
    if requested == "h264_nvenc":
        if "h264_nvenc" not in available:
            raise RuntimeError("NVIDIA NVENC was requested but FFmpeg does not expose h264_nvenc")
        return "h264_nvenc"
    if "h264_nvenc" in available and _nvenc_runtime_available(binary, runner):
        return "h264_nvenc"
    return "libx264"


def write_video_with_fallback(video, output_path, fps=24, logger=None, mode=None):
    requested = (mode or os.getenv("NEXUS_VIDEO_ENCODER", "auto")).strip().lower()
    encoder = select_video_encoder(requested)
    options = {
        "fps": fps,
        "codec": encoder,
        "audio_codec": "aac",
        "ffmpeg_params": ["-pix_fmt", "yuv420p"],
        "logger": logger,
    }
    try:
        video.write_videofile(output_path, **options)
        return encoder
    except Exception as exc:
        if requested != "auto" or encoder != "h264_nvenc":
            raise
        logging.getLogger("nexus.video").warning(
            "NVENC render failed; retrying with libx264 (%s)", type(exc).__name__
        )
        try:
            if os.path.exists(output_path):
                os.remove(output_path)
        except OSError:
            pass
        options["codec"] = "libx264"
        video.write_videofile(output_path, **options)
        return "libx264"