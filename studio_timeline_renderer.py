"""Render a validated NEXUS multi-track project using private workspace assets."""
from __future__ import annotations

import glob
import math
import os
import textwrap

from video_encoding import write_video_with_fallback


def _font(language: str, size: int):
    from PIL import ImageFont
    lang = str(language or "ko").split("-")[0].lower()
    patterns = (
        ["/usr/share/fonts/**/NotoSansCJK*.ttc", "/usr/share/fonts/**/NotoSansJP*.otf"]
        if lang == "ja" else
        ["/usr/share/fonts/**/DejaVuSans.ttf"] if lang == "en" else
        ["/usr/share/fonts/**/NanumGothic*.ttf", "/usr/share/fonts/**/NotoSansCJK*.ttc"]
    )
    for pattern in patterns:
        for path in glob.glob(pattern, recursive=True):
            try:
                return ImageFont.truetype(path, size, index=0)
            except Exception:
                continue
    return ImageFont.load_default()


def _cover(clip, width: int, height: int):
    if clip.w / clip.h > width / height:
        clip = clip.resized(height=height)
    else:
        clip = clip.resized(width=width)
    return clip.cropped(
        x_center=clip.w / 2, y_center=clip.h / 2, width=width, height=height
    )


def _caption_overlay(text: str, language: str, width: int, height: int, duration: float, start: float):
    import numpy as np
    from PIL import Image, ImageDraw
    from moviepy import ImageClip
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image, "RGBA")
    font = _font(language, 58)
    lines = textwrap.wrap(str(text or "").strip(), width=24, break_long_words=True)[:5]
    if not lines:
        return None
    line_height = 76
    block_height = len(lines) * line_height + 48
    top = max(300, min(height - block_height - 300, int(height * 0.70)))
    draw.rounded_rectangle(
        (55, top, width - 55, top + block_height),
        radius=24, fill=(5, 8, 18, 205),
    )
    y = top + 24
    for line in lines:
        bounds = draw.textbbox((0, 0), line, font=font, stroke_width=2)
        text_width = bounds[2] - bounds[0]
        x = max(70, (width - text_width) // 2)
        draw.text(
            (x, y), line, font=font, fill=(255, 255, 255, 255),
            stroke_width=3, stroke_fill=(0, 0, 0, 255),
        )
        y += line_height
    return ImageClip(np.asarray(image)).with_duration(duration).with_start(start)



def overlay_studio_captions(video_path: str, project: dict, caption_language: str | None = None):
    """Overlay saved subtitle cues on an already-rendered generated video."""
    from moviepy import CompositeVideoClip, VideoFileClip

    requested_language = str(caption_language or project.get("render_language") or "ko").split("-")[0].lower()
    caption_tracks = [
        track for track in project.get("tracks") or []
        if track.get("kind") == "caption" and track.get("cues")
    ]
    available_languages = list(dict.fromkeys(
        str(track.get("language") or "ko").split("-")[0].lower()
        for track in caption_tracks
    ))
    language = requested_language if requested_language in available_languages else (
        available_languages[0] if available_languages else requested_language
    )
    tracks = [
        track for track in caption_tracks
        if str(track.get("language") or "ko").split("-")[0].lower() == language
    ]
    cues = [cue for track in tracks for cue in (track.get("cues") or [])]
    if not cues:
        return None

    base = VideoFileClip(video_path)
    overlays = []
    final = None
    temporary_path = video_path + ".captions.mp4"
    try:
        duration = float(base.duration or 0)
        for cue in cues:
            start = max(0.0, int(cue.get("start_ms") or 0) / 1000)
            end = min(duration, int(cue.get("end_ms") or 0) / 1000)
            if end <= start:
                continue
            overlay = _caption_overlay(
                cue.get("text", ""), language, int(base.w), int(base.h), end - start, start
            )
            if overlay is not None:
                overlays.append(overlay)
        if not overlays:
            return None
        base_layer = base.without_audio()
        final = CompositeVideoClip([base_layer, *overlays], size=base.size).with_duration(duration)
        if base.audio is not None:
            final = final.with_audio(base.audio.with_duration(duration))
        write_video_with_fallback(final, temporary_path, fps=float(base.fps or 24), logger=None)
        os.replace(temporary_path, video_path)
        return video_path
    finally:
        if final is not None:
            try:
                final.close()
            except Exception:
                pass
        for overlay in overlays:
            try:
                overlay.close()
            except Exception:
                pass
        try:
            base.close()
        except Exception:
            pass
        if os.path.exists(temporary_path):
            try:
                os.remove(temporary_path)
            except OSError:
                pass


def render_studio_timeline(project: dict, asset_paths: dict[str, str], output_path: str, voice_audio_path: str | None = None, caption_language: str | None = None):
    """Render media clips and timed caption cues from the canonical project document."""
    from moviepy import AudioFileClip, ColorClip, CompositeAudioClip, CompositeVideoClip, ImageClip, VideoFileClip
    profile = project.get("profile") or {}
    width = int(profile.get("width") or 1080)
    height = int(profile.get("height") or 1920)
    fps = float(profile.get("fps_num") or 30) / float(profile.get("fps_den") or 1)
    tracks = sorted(project.get("tracks") or [], key=lambda item: int(item.get("order", 0)))
    target_audio_language = str(caption_language or "").split("-")[0].lower()
    media_tracks = [
        track for track in tracks
        if track.get("kind") in {"video", "image", "audio"}
        and track.get("clips")
        and not (
            track.get("kind") == "audio"
            and track.get("language")
            and target_audio_language
            and str(track.get("language")).split("-")[0].lower() != target_audio_language
        )
    ]
    if not media_tracks:
        raise ValueError("studio_timeline_has_no_media_clips")

    video_layers = []
    audio_layers = []
    caption_layers = []
    opened = []
    end_ms = 0
    background = None
    final = None
    try:
        for track in media_tracks:
            kind = track["kind"]
            for clip_doc in track.get("clips") or []:
                asset_id = str(clip_doc.get("asset_id") or "")
                source_path = asset_paths.get(asset_id)
                if not source_path or not os.path.isfile(source_path):
                    raise ValueError("studio_timeline_asset_missing")
                source_in = int(clip_doc.get("source_in_ms") or 0) / 1000
                source_out = int(clip_doc.get("source_out_ms") or 0) / 1000
                start = int(clip_doc.get("timeline_start_ms") or 0) / 1000
                rate = float(clip_doc.get("rate") or 1.0)
                if source_out <= source_in or rate <= 0:
                    raise ValueError("studio_timeline_clip_interval_invalid")
                duration = (source_out - source_in) / rate
                end_ms = max(end_ms, round((start + duration) * 1000))
                if kind == "audio":
                    source = AudioFileClip(source_path)
                    opened.append(source)
                    if source_in >= source.duration or source_out > source.duration + 0.001:
                        raise ValueError("studio_timeline_source_interval_exceeds_asset")
                    clip = source.subclipped(source_in, source_out)
                    if abs(rate - 1.0) > 0.0001:
                        clip = clip.with_speed_scaled(rate)
                    audio_layers.append(clip.with_start(start))
                    continue
                if kind == "image":
                    source = ImageClip(source_path)
                    clip = source.with_duration(duration)
                else:
                    source = VideoFileClip(source_path)
                    opened.append(source)
                    if source_in >= source.duration or source_out > source.duration + 0.001:
                        raise ValueError("studio_timeline_source_interval_exceeds_asset")
                    clip = source.subclipped(source_in, source_out)
                    if abs(rate - 1.0) > 0.0001:
                        clip = clip.with_speed_scaled(rate)
                    if clip.audio is not None:
                        audio_layers.append(clip.audio.with_start(start))
                    clip = clip.without_audio()
                clip = _cover(clip, width, height).with_start(start)
                video_layers.append(clip)

        # Narration is a separate mix layer: an explicit music/SFX track must
        # never silently suppress the generated voice track.
        if voice_audio_path and os.path.isfile(voice_audio_path):
            voice = AudioFileClip(voice_audio_path)
            opened.append(voice)
            end_ms = max(end_ms, round(voice.duration * 1000))
            audio_layers.append(voice.with_start(0))
        if end_ms <= 0:
            end_ms = int(project.get("duration_ms") or 1000)
        duration = max(end_ms / 1000, 1.0)
        background = ColorClip(size=(width, height), color=(5, 8, 18), duration=duration)
        layers = [background, *video_layers]
        target_caption_language = target_audio_language
        for track in tracks:
            if track.get("kind") != "caption":
                continue
            language = track.get("language") or "ko"
            if target_caption_language and language != target_caption_language:
                continue
            for cue in track.get("cues") or []:
                start = int(cue.get("start_ms") or 0) / 1000
                end = int(cue.get("end_ms") or 0) / 1000
                if end <= start:
                    continue
                end_ms = max(end_ms, round(end * 1000))
                overlay = _caption_overlay(
                    cue.get("text", ""), language, width, height, end - start, start
                )
                if overlay is not None:
                    caption_layers.append(overlay)
        duration = max(end_ms / 1000, duration)
        # Caption cues can extend beyond the last media clip. Rebuild the
        # background at the final duration so the tail is not transparent/black.
        background.close()
        background = ColorClip(size=(width, height), color=(5, 8, 18), duration=duration)
        final = CompositeVideoClip(
            [background, *video_layers, *caption_layers], size=(width, height)
        ).with_duration(duration)
        if audio_layers:
            final = final.with_audio(CompositeAudioClip(audio_layers).with_duration(duration))
        return write_video_with_fallback(final, output_path, fps=fps, logger=None)
    finally:
        for clip in [final, background]:
            if clip is not None:
                try:
                    clip.close()
                except Exception:
                    pass
        for clip in [*video_layers, *audio_layers, *caption_layers]:
            try:
                clip.close()
            except Exception:
                pass
        for clip in opened:
            try:
                clip.close()
            except Exception:
                pass
