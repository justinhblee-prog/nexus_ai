"""Render a validated NEXUS multi-track project using private workspace assets."""
from __future__ import annotations

import glob
import math
import os
from itertools import pairwise

from subtitle_layout import subtitle_box_geometry, validate_text_bounds, wrap_subtitle_lines
from video_encoding import write_video_with_fallback


def _apply_clip_transitions(clip, clip_doc: dict, *, audio: bool = False):
    """Apply bounded per-clip fade transitions without changing timeline timing."""
    fade_in = int(clip_doc.get("transition_in_ms") or 0) / 1000
    fade_out = int(clip_doc.get("transition_out_ms") or 0) / 1000
    if not fade_in and not fade_out:
        return clip
    from moviepy import afx, vfx
    effects = []
    if audio:
        if fade_in:
            effects.append(afx.AudioFadeIn(fade_in))
        if fade_out:
            effects.append(afx.AudioFadeOut(fade_out))
    else:
        if fade_in:
            effects.append(vfx.FadeIn(fade_in))
        if fade_out:
            effects.append(vfx.FadeOut(fade_out))
    return clip.with_effects(effects)


def _apply_clip_keyframes(clip, keyframes: list[dict]):
    """Apply a bounded linear scale/position animation to a visual clip."""
    if not keyframes:
        return clip
    base_width, base_height = clip.w, clip.h

    def value_at(seconds: float, field: str, default: float):
        point_ms = max(0.0, seconds * 1000)
        first = keyframes[0]
        if point_ms <= first["time_ms"]:
            return float(first.get(field, default))
        for left, right in pairwise(keyframes):
            if point_ms <= right["time_ms"]:
                span = right["time_ms"] - left["time_ms"]
                ratio = (point_ms - left["time_ms"]) / span
                start = float(left.get(field, default))
                end = float(right.get(field, default))
                return start + (end - start) * ratio
        return float(keyframes[-1].get(field, default))

    resized = clip.resized(lambda seconds: value_at(seconds, "scale", 1.0))
    return resized.with_position(
        lambda seconds: (
            int((base_width - base_width * value_at(seconds, "scale", 1.0)) * value_at(seconds, "x", 0.5)),
            int((base_height - base_height * value_at(seconds, "scale", 1.0)) * value_at(seconds, "y", 0.5)),
        )
    )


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
    """Build pixel-wrapped captions inside a frame-scaled Shorts safe area."""
    import numpy as np
    from PIL import Image, ImageDraw
    from moviepy import ImageClip

    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image, "RGBA")
    font_size = max(16, min(58, round(height * 0.05)))
    font = _font(language, font_size)
    safe_top = max(0, round(height * 0.18))
    safe_bottom = min(height, round(height * 0.82))
    margin_x = max(12, round(width * 0.06))
    padding_top = max(8, round(font_size * 0.42))
    padding_bottom = max(8, round(font_size * 0.36))
    line_height = max(font_size + 4, round(font_size * 1.3))
    safe_height = max(1, safe_bottom - safe_top - padding_top - padding_bottom)
    max_lines = max(1, min(5, safe_height // line_height))
    lines, _truncated = wrap_subtitle_lines(
        str(text or "").strip(), font, draw,
        max_width=max(1, width - margin_x * 2), max_lines=max_lines,
    )
    if not lines:
        return None
    geometry = subtitle_box_geometry(
        len(lines), frame_height=height, line_height=line_height,
        padding_top=padding_top, padding_bottom=padding_bottom,
        safe_top=safe_top, safe_bottom=safe_bottom,
    )
    box_left, box_right = margin_x, width - margin_x
    draw.rounded_rectangle(
        (box_left, geometry["top"], box_right, geometry["bottom"]),
        radius=max(8, round(font_size * 0.42)), fill=(5, 8, 18, 205),
    )
    y = geometry["top"] + padding_top
    for line in lines:
        bounds = draw.textbbox((0, 0), line, font=font, stroke_width=2)
        text_width = bounds[2] - bounds[0]
        x = max(margin_x + 4, (width - text_width) // 2)
        validate_text_bounds(
            draw, line, font, (x, y),
            (margin_x, safe_top, width - margin_x, safe_bottom),
            "subtitle_outside_safe_area", stroke_width=2,
        )
        draw.text(
            (x, y), line, font=font, fill=(255, 255, 255, 255),
            stroke_width=2, stroke_fill=(0, 0, 0, 255),
        )
        y += line_height
    return ImageClip(np.asarray(image)).with_duration(duration).with_start(start)


def render_studio_timeline(project: dict, asset_paths: dict[str, str], output_path: str, voice_audio_path: str | None = None, caption_language: str | None = None):
    """Render media clips and timed caption cues from the canonical project document."""
    from moviepy import AudioFileClip, ColorClip, CompositeAudioClip, CompositeVideoClip, ImageClip, VideoFileClip
    profile = project.get("profile") or {}
    width = int(profile.get("width") or 1080)
    height = int(profile.get("height") or 1920)
    fps = float(profile.get("fps_num") or 30) / float(profile.get("fps_den") or 1)
    tracks = sorted(project.get("tracks") or [], key=lambda item: int(item.get("order", 0)))
    # One render locale governs both dubbed audio and captions. Prefer the
    # explicit call argument, then the project's saved render language.
    target_audio_language = str(
        caption_language or project.get("render_language") or ""
    ).split("-")[0].lower()
    localized_audio_languages = {
        str(track.get("language")).split("-")[0].lower()
        for track in tracks
        if track.get("kind") == "audio" and track.get("language") and track.get("clips")
    }
    if not target_audio_language and len(localized_audio_languages) > 1:
        raise ValueError("studio_timeline_render_language_required")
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
                    clip = source.subclipped(source_in, min(source_out, source.duration))
                    if abs(rate - 1.0) > 0.0001:
                        clip = clip.with_speed_scaled(rate)
                    clip = _apply_clip_transitions(clip, clip_doc, audio=True)
                    audio_layers.append(clip.with_start(start))
                    continue
                if kind == "image":
                    source = ImageClip(source_path)
                    clip = source.with_duration(duration)
                else:
                    source = VideoFileClip(source_path)
                    opened.append(source)
                    clip = source.subclipped(source_in, min(source_out, source.duration))
                    if abs(rate - 1.0) > 0.0001:
                        clip = clip.with_speed_scaled(rate)
                    if clip.audio is not None:
                        audio = _apply_clip_transitions(clip.audio, clip_doc, audio=True)
                        audio_layers.append(audio.with_start(start))
                    clip = clip.without_audio()
                clip = _apply_clip_transitions(clip, clip_doc)
                clip = _cover(clip, width, height)
                clip = _apply_clip_keyframes(clip, clip_doc.get("keyframes") or [])
                clip = clip.with_start(start)
                video_layers.append(clip)

        # Narration is a separate mix layer: an explicitly declared music/SFX
        # track must never silently suppress the generated voice track.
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
            if target_caption_language and str(language).split("-")[0].lower() != target_caption_language:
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
