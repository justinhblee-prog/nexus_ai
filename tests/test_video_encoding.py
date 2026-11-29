import os
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from video_encoding import select_video_encoder, write_video_with_fallback


def _runner_for(output, returncode=0):
    return lambda *args, **kwargs: SimpleNamespace(stdout=output, returncode=returncode)


def test_auto_selects_nvenc_when_ffmpeg_exposes_encoder():
    output = " V..... h264_nvenc NVIDIA NVENC H.264 encoder\n V..... libx264 libx264 H.264 encoder"
    assert select_video_encoder("auto", ffmpeg_binary="ffmpeg", runner=_runner_for(output)) == "h264_nvenc"


def test_auto_falls_back_to_cpu_when_nvenc_is_not_exposed():
    output = " V..... libx264 libx264 H.264 encoder"
    assert select_video_encoder("auto", ffmpeg_binary="ffmpeg", runner=_runner_for(output)) == "libx264"


def test_explicit_nvenc_fails_closed_when_encoder_is_missing():
    with pytest.raises(RuntimeError, match="does not expose h264_nvenc"):
        select_video_encoder("h264_nvenc", ffmpeg_binary="ffmpeg", runner=_runner_for(""))


def test_invalid_encoder_setting_is_rejected():
    with pytest.raises(ValueError, match="NEXUS_VIDEO_ENCODER"):
        select_video_encoder("magic")


def test_auto_retries_cpu_if_nvenc_runtime_fails(tmp_path, monkeypatch):
    monkeypatch.setattr("video_encoding.select_video_encoder", lambda mode: "h264_nvenc")
    output_path = str(tmp_path / "out.mp4")
    video = Mock()
    video.write_videofile.side_effect = [RuntimeError("NVENC device unavailable"), None]
    assert write_video_with_fallback(video, output_path, mode="auto") == "libx264"
    assert [call.kwargs["codec"] for call in video.write_videofile.call_args_list] == [
        "h264_nvenc", "libx264"
    ]


def test_explicit_nvenc_does_not_silently_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr("video_encoding.select_video_encoder", lambda mode: "h264_nvenc")
    video = Mock()
    video.write_videofile.side_effect = RuntimeError("NVENC device unavailable")
    with pytest.raises(RuntimeError, match="NVENC device unavailable"):
        write_video_with_fallback(video, str(tmp_path / "out.mp4"), mode="h264_nvenc")
    assert video.write_videofile.call_count == 1


def test_ffmpeg_probe_handles_missing_binary():
    def missing(*args, **kwargs):
        raise FileNotFoundError("ffmpeg missing")
    assert select_video_encoder("auto", ffmpeg_binary="missing-ffmpeg", runner=missing) == "libx264"
