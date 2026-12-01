"""Safe CPU/NVIDIA video encoding selection for local NEXUS rendering."""
import os
import shutil
import subprocess


_ALLOWED = {"auto", "libx264", "h264_nvenc"}


def _resolve_ffmpeg_binary(ffmpeg_binary=None):
    if ffmpeg_binary:
        return ffmpeg_binary
    # MoviePy 2.x renders with imageio-ffmpeg's binary. Probe that exact
    # executable before PATH so capability detection matches actual rendering.
    try:
        import imageio_ffmpeg
        binary = imageio_ffmpeg.get_ffmpeg_exe()
        if binary:
            return binary
    except (ImportError, OSError, RuntimeError):
        pass
    return shutil.which("ffmpeg")


def _available_encoders(ffmpeg_binary=None, runner=subprocess.run):
    binary = _resolve_ffmpeg_binary(ffmpeg_binary)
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


def select_video_encoder(mode=None, ffmpeg_binary=None, runner=subprocess.run):
    requested = (mode or os.getenv("NEXUS_VIDEO_ENCODER", "auto")).strip().lower()
    if requested not in _ALLOWED:
        raise ValueError("NEXUS_VIDEO_ENCODER must be auto, libx264, or h264_nvenc")
    if requested == "libx264":
        return "libx264"
    available = _available_encoders(ffmpeg_binary=ffmpeg_binary, runner=runner)
    if requested == "h264_nvenc":
        if "h264_nvenc" not in available:
            raise RuntimeError("NVIDIA NVENC was requested but FFmpeg does not expose h264_nvenc")
        return "h264_nvenc"
    return "h264_nvenc" if "h264_nvenc" in available else "libx264"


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
    except Exception:
        if requested != "auto" or encoder != "h264_nvenc":
            raise
        # MoviePy/FFmpeg may leave a partial output on encoder initialization
        # failure. Remove it before retrying with the CPU encoder.
        try:
            if os.path.exists(output_path):
                os.remove(output_path)
        except OSError:
            pass
        options["codec"] = "libx264"
        video.write_videofile(output_path, **options)
        return "libx264"
