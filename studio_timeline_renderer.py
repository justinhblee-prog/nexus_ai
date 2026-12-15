"""Render a validated NEXUS multi-track project using private workspace assets."""
from __future__ import annotations

import glob
import math
import os

from video_encoding import write_video_with_fallback


def _font(language: str, size: int):
    from PIL import ImageFont
    lang = str(language or "ko").replace("_", "-").split("-")[0].lower()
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


def _wrap_caption_lines(text: str, draw, font, max_width: int, max_lines: int = 5) -> list[str]:
    """Wrap captions by rendered pixel width without splitting ordinary words."""
    value = " ".join(str(text or "").split())
    if not value:
        return []

    def fits(candidate: str) -> bool:
        bounds = draw.textbbox((0, 0), candidate, font=font, stroke_width=2)
        return bounds[2] - bounds[0] <= max_width

    lines: list[str] = []
    current = ""
    overflow = False
    for word in value.split(" "):
        candidate = f"{current} {word}".strip()
        if fits(candidate):
            current = candidate
            continue

        if current:
            lines.append(current)
            if len(lines) >= max_lines:
                overflow = True
                break
            current = ""

        if fits(word):
            current = word
            continue

        # A single long token (common in CJK text without spaces) must be
        # split by glyph width; normal space-delimited words stay intact.
        chunk = ""
        for character in word:
            candidate = chunk + character
            if chunk and not fits(candidate):
                lines.append(chunk)
                if len(lines) >= max_lines:
                    overflow = True
                    break
                chunk = character
            else:
                chunk = candidate
        if overflow:
            break
        current = chunk

    if not overflow and current and len(lines) < max_lines:
        lines.append(current)
    if overflow and lines:
        last = lines[-1]
        ellipsis = "…"
        while last and not fits(last + ellipsis):
            last = last[:-1]
        lines[-1] = last.rstrip() + ellipsis
    return [line for line in lines if line]


def _caption_overlay(text: str, language: str, width: int, height: int, duration: float, start: float):
    import numpy as np
    from PIL import Image, ImageDraw
    from moviepy import ImageClip
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image, "RGBA")
    # Keep captions legible and fully inside both portrait and landscape
    # canvases. A fixed 58px font/300px safe area clipped subtitles on smaller
    # render profiles (for example 360x640 preview exports).
    font_size = max(20, min(58, round(height * 0.04)))
    font = _font(language, font_size)
    horizontal_margin = max(16, min(55, round(width * 0.05)))
    max_text_width = max(1, width - (horizontal_margin * 2) - (font_size * 2))
    lines = _wrap_caption_lines(text, draw, font, max_text_width, max_lines=5)
    if not lines:
        return None
    line_height = max(font_size + 4, round(font_size * 1.32))
    vertical_padding = max(10, round(font_size * 0.45))
    block_height = len(lines) * line_height + vertical_padding * 2
    safe_margin = max(12, round(height * 0.035))
    top = max(
        safe_margin,
        min(height - block_height - safe_margin, int(height * 0.70)),
    )
    draw.rounded_rectangle(
        (horizontal_margin, top, width - horizontal_margin, top + block_height),
        radius=max(8, round(font_size * 0.42)), fill=(5, 8, 18, 205),
    )
    y = top + vertical_padding
    for line in lines:
        bounds = draw.textbbox((0, 0), line, font=font, stroke_width=2)
        text_width = bounds[2] - bounds[0]
        x = max(horizontal_margin + 4, (width - text_width) // 2)
        stroke_width = max(1, round(font_size * 0.05))
        draw.text(
            (x, y), line, font=font, fill=(255, 255, 255, 255),
            stroke_width=stroke_width, stroke_fill=(0, 0, 0, 255),
        )
        y += line_height
    return ImageClip(np.asarray(image)).with_duration(duration).with_start(start)



def overlay_studio_captions(video_path: str, project: dict, caption_language: str | None = None):
    """Overlay saved subtitle cues on an already-rendered generated video."""
    from moviepy import CompositeVideoClip, VideoFileClip

    requested_language = str(caption_language or project.get("render_language") or "ko").replace("_", "-").split("-")[0].lower()
    caption_tracks = [
        track for track in project.get("tracks") or []
        if track.get("kind") == "caption" and track.get("cues")
    ]
    available_languages = list(dict.fromkeys(
        str(track.get("language") or "ko").replace("_", "-").split("-")[0].lower()
        for track in caption_tracks
    ))
    language = requested_language if requested_language in available_languages else (
        available_languages[0] if available_languages else requested_language
    )
    tracks = [
        track for track in caption_tracks
        if str(track.get("language") or "ko").replace("_", "-").split("-")[0].lower() == language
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


def _keyframe_value(keyframes: list[dict], prop: str, time_ms: float, default: float) -> float:
    frames = sorted(
        (frame for frame in keyframes if frame.get("property") == prop),
        key=lambda frame: int(frame.get("at_ms") or 0),
    )
    if not frames or time_ms < int(frames[0].get("at_ms") or 0):
        return default
    for left, right in zip(frames, frames[1:]):
        left_time = int(left.get("at_ms") or 0)
        right_time = int(right.get("at_ms") or 0)
        if left_time <= time_ms <= right_time:
            span = right_time - left_time
            if span <= 0:
                return float(right.get("value", default))
            ratio = (time_ms - left_time) / span
            return float(left.get("value", default)) + (
                float(right.get("value", default)) - float(left.get("value", default))
            ) * ratio
    return float(frames[-1].get("value", default))


def _composite_frame_on_canvas(canvas, frame, x: int, y: int):
    """Composite a transformed frame while safely clipping off-canvas motion."""
    width, height = canvas.size
    left, top = max(0, x), max(0, y)
    right, bottom = min(width, x + frame.width), min(height, y + frame.height)
    if right <= left or bottom <= top:
        return
    visible = frame.crop((left - x, top - y, right - x, bottom - y))
    try:
        canvas.alpha_composite(visible, (left, top))
    finally:
        visible.close()


def _apply_visual_keyframes(clip, clip_doc: dict, width: int, height: int, duration: float):
    """Apply clip-local interpolated transform/opacity keyframes during rendering."""
    keyframes = clip_doc.get("keyframes") or []
    if not keyframes:
        return clip

    from bisect import bisect_right
    import numpy as np
    from PIL import Image
    from moviepy import VideoClip

    # Prepare each property curve once. Render callbacks run for every video
    # frame (and again for masks); sorting the full keyframe list per callback
    # made long edits with many keyframes needlessly expensive.
    curves = {}
    for prop in ("scale_x", "scale_y", "opacity", "position_x", "position_y", "rotation"):
        frames = sorted(
            (frame for frame in keyframes if frame.get("property") == prop),
            key=lambda frame: int(frame.get("at_ms") or 0),
        )
        curves[prop] = (
            [int(frame.get("at_ms") or 0) for frame in frames],
            [float(frame.get("value", 0.0)) for frame in frames],
        )

    def value_at(prop: str, time_ms: float, default: float) -> float:
        times, values = curves[prop]
        if not times:
            return default
        right = bisect_right(times, time_ms)
        left = right - 1
        if left < 0:
            return default
        if right >= len(times):
            return values[left]
        span = times[right] - times[left]
        if span <= 0:
            return values[right]
        ratio = (time_ms - times[left]) / span
        return values[left] + (values[right] - values[left]) * ratio

    def compose_frame(t: float, want_mask: bool = False):
        local_ms = max(0.0, min(float(t), max(0.0, duration - 0.000001))) * 1000
        scale_x = max(0.01, min(20.0, value_at("scale_x", local_ms, 1.0)))
        scale_y = max(0.01, min(20.0, value_at("scale_y", local_ms, 1.0)))
        opacity = max(0.0, min(1.0, value_at("opacity", local_ms, 1.0)))
        offset_x = value_at("position_x", local_ms, 0.0)
        offset_y = value_at("position_y", local_ms, 0.0)
        rotation = value_at("rotation", local_ms, 0.0)
        frame_time = min(max(0.0, float(t)), max(0.0, duration - 0.000001))
        frame = Image.fromarray(np.asarray(clip.get_frame(frame_time)).astype("uint8")).convert("RGBA")
        canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        try:
            target_size = (
                max(1, min(width * 20, round(frame.width * scale_x))),
                max(1, min(height * 20, round(frame.height * scale_y))),
            )
            if frame.size != target_size:
                resized = frame.resize(target_size, Image.Resampling.LANCZOS)
                frame.close()
                frame = resized
            if abs(rotation) > 0.0001:
                rotated = frame.rotate(-rotation, resample=Image.Resampling.BICUBIC, expand=True)
                frame.close()
                frame = rotated
            alpha = frame.getchannel("A").point(lambda value: round(value * opacity))
            try:
                frame.putalpha(alpha)
            finally:
                alpha.close()
            x = round((width - frame.width) / 2 + offset_x)
            y = round((height - frame.height) / 2 + offset_y)
            _composite_frame_on_canvas(canvas, frame, x, y)
            # Copy pixels before closing PIL buffers; render callbacks run once
            # per frame and must not retain native image allocations.
            pixels = np.array(canvas, copy=True)
            if want_mask:
                return pixels[:, :, 3].astype("float32") / 255.0
            return pixels[:, :, :3]
        finally:
            frame.close()
            canvas.close()

    video = VideoClip(frame_function=lambda t: compose_frame(t), duration=duration)
    mask = VideoClip(frame_function=lambda t: compose_frame(t, True), is_mask=True, duration=duration)
    return video.with_mask(mask)


def render_studio_timeline(project: dict, asset_paths: dict[str, str], output_path: str, voice_audio_path: str | None = None, caption_language: str | None = None):
    """Render media clips and timed caption cues from the canonical project document."""
    from moviepy import AudioFileClip, ColorClip, CompositeAudioClip, CompositeVideoClip, ImageClip, VideoFileClip
    profile = project.get("profile") or {}
    width = int(profile.get("width") or 1080)
    height = int(profile.get("height") or 1920)
    fps = float(profile.get("fps_num") or 30) / float(profile.get("fps_den") or 1)
    tracks = sorted(project.get("tracks") or [], key=lambda item: int(item.get("order", 0)))
    target_audio_language = str(caption_language or project.get("render_language") or "ko").replace("_", "-").split("-")[0].lower()
    audio_tracks = [
        track for track in tracks
        if track.get("kind") == "audio" and track.get("clips") and track.get("language")
    ]
    available_audio_languages = list(dict.fromkeys(
        str(track.get("language")).replace("_", "-").split("-")[0].lower()
        for track in audio_tracks
    ))
    if target_audio_language not in available_audio_languages and available_audio_languages:
        # Keep a usable dub when the requested locale has no saved audio variant.
        target_audio_language = available_audio_languages[0]
    media_tracks = [
        track for track in tracks
        if track.get("kind") in {"video", "image", "audio"}
        and track.get("clips")
        and not (
            track.get("kind") == "audio"
            and track.get("language")
            and target_audio_language
            and str(track.get("language")).replace("_", "-").split("-")[0].lower() != target_audio_language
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
                    opened.append(source)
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
                clip = _cover(clip, width, height)
                clip = _apply_visual_keyframes(clip, clip_doc, width, height, duration)
                clip = clip.with_start(start)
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
        caption_tracks = [track for track in tracks if track.get("kind") == "caption" and track.get("cues")]
        available_caption_languages = list(dict.fromkeys(
            str(track.get("language") or "ko").replace("_", "-").split("-")[0].lower()
            for track in caption_tracks
        ))
        if target_caption_language and target_caption_language not in available_caption_languages and available_caption_languages:
            # Match overlay_studio_captions: if the requested locale has no
            # saved cues, use the first available language instead of silently
            # rendering a video with no subtitles.
            target_caption_language = available_caption_languages[0]
        for track in caption_tracks:
            language = track.get("language") or "ko"
            if target_caption_language and str(language).replace("_", "-").split("-")[0].lower() != target_caption_language:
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
