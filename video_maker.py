import os, glob, json, re, asyncio, requests, textwrap, logging
from io import BytesIO
from datetime import datetime
from openai import OpenAI
import edge_tts
from script_templates import fallback_script, normalize_script_payload, split_manual_script
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont
from moviepy import ImageClip, AudioFileClip, concatenate_videoclips
from procedural_visuals import create_procedural_background
from video_encoding import write_video_with_fallback
from voice_profiles import resolve_voice_settings
from studio_timeline_renderer import overlay_studio_captions
from subtitle_layout import contrast_ratio, subtitle_box_geometry, validate_text_bounds, wrap_subtitle_lines

VOICE_PROFILES = {
    "Future Leak": ("ko-KR-InJoonNeural", "+12%", "+2Hz"),
    "Money Glitch": ("ko-KR-InJoonNeural", "+12%", "+0Hz"),
    "Secret Vault 24": ("ko-KR-InJoonNeural", "+10%", "-2Hz"),
    "Dark Files Global": ("ko-KR-HyunsuMultilingualNeural", "+8%", "-4Hz"),
    "Unseen Truth": ("ko-KR-HyunsuMultilingualNeural", "+10%", "-2Hz"),
    "Brain Glitch": ("ko-KR-SunHiNeural", "+14%", "+3Hz"),
    "Silent Signals": ("ko-KR-SunHiNeural", "+13%", "+2Hz"),
    "30Sec Shift": ("ko-KR-SunHiNeural", "+14%", "+2Hz"),
    "99% Missed": ("ko-KR-SunHiNeural", "+15%", "+3Hz"),
    "Why Nobody Tells": ("ko-KR-SunHiNeural", "+14%", "+2Hz")
}

async def _synth_edge(text, voice, rate, pitch, out_path):
    communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    await communicate.save(out_path)

class VoiceSynthesisError(RuntimeError):
    """Edge TTS could not produce the voice the user explicitly selected."""


def generate_announcer_audio(text, channel_name, out_path, voice_settings=None):
    voice, rate, pitch, fallback_language = resolve_voice_settings(channel_name, voice_settings)
    explicit_voice = isinstance(voice_settings, dict) and bool(voice_settings.get("voice_profile"))
    last_error = "empty_audio"
    for _attempt in range(2):
        try:
            asyncio.run(_synth_edge(text, voice, rate, pitch, out_path))
            if os.path.exists(out_path) and os.path.getsize(out_path) > 500:
                return
        except Exception as exc:
            last_error = type(exc).__name__
    logging.getLogger(__name__).warning("Edge TTS failed for %s (%s)", voice, last_error)
    if explicit_voice:
        # gTTS has a single female voice per language. Silently swapping to it made every
        # selected voice (including male voices) sound like the same woman, so fail loudly.
        raise VoiceSynthesisError(f"edge_tts_failed:{voice}:{last_error}")
    gTTS(text=text, lang=fallback_language).save(out_path)

_CJK_IDEOGRAPH_OR_KANA = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")


def text_needs_cjk_font(text):
    """True when the text holds kanji/hanzi or kana that Korean-only fonts (Nanum) cannot draw."""
    return bool(text) and bool(_CJK_IDEOGRAPH_OR_KANA.search(str(text)))


def get_caption_font(language, size, sample_text=None):
    language = str(language or "ko").split("-")[0].lower()
    if language == "ko" and text_needs_cjk_font(sample_text):
        # Foreign titles (e.g. a Japanese trend title) inside Korean captions rendered as tofu boxes
        # because NanumGothic has no kanji/kana. Noto CJK covers Hangul, kanji and kana together.
        candidates = glob.glob("/usr/share/fonts/**/NotoSansCJK*.ttc", recursive=True)
        candidates += glob.glob("/usr/share/fonts/**/NotoSansKR*.otf", recursive=True)
        for path in candidates:
            try:
                return ImageFont.truetype(path, size, index=1) if path.lower().endswith(".ttc") else ImageFont.truetype(path, size)
            except Exception:
                continue
    if language == "ja":
        candidates = glob.glob("/usr/share/fonts/**/NotoSansCJK*.ttc", recursive=True)
        candidates += glob.glob("/usr/share/fonts/**/NotoSansJP*.otf", recursive=True)
        for path in candidates:
            try:
                return ImageFont.truetype(path, size, index=0)
            except Exception:
                continue
    if language == "en":
        candidates = glob.glob("/usr/share/fonts/**/DejaVuSans.ttf", recursive=True)
        if candidates:
            try:
                return ImageFont.truetype(candidates[0], size)
            except Exception:
                pass
    return get_korean_font(size)


def get_korean_font(size):
    fonts = glob.glob("/usr/share/fonts/**/NanumGothicExtraBold.ttf", recursive=True)
    if not fonts:
        fonts = glob.glob("/usr/share/fonts/**/NanumGothic*.ttf", recursive=True)
    if fonts:
        try:
            return ImageFont.truetype(next(iter(fonts)), size)
        except Exception:
            pass
    return ImageFont.load_default()

def generate_script(channel_name, persona, topic, openai_key):
    if openai_key and os.getenv("NEXUS_ALLOW_PAID_AI", "").strip().lower() == "true":
        try:
            client = OpenAI(api_key=openai_key)
            sys_p = f"Channel: {channel_name}, Persona: {persona}. Write 30s Korean Shorts script in 6 short sentences. Return JSON with title, image_prompt, sentences."
            res = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "system", "content": sys_p}, {"role": "user", "content": topic}],
                response_format={"type": "json_object"}
            )
            data = json.loads(next(iter(res.choices)).message.content)
            return normalize_script_payload(data, channel_name, topic)
        except Exception:
            pass
    return fallback_script(channel_name, topic)

def create_cinematic_bg(openai_key, image_prompt):
    # Paid image generation is disabled unless explicitly enabled by an operator.
    if openai_key and image_prompt and os.getenv("NEXUS_ALLOW_PAID_AI", "").strip().lower() == "true":
        try:
            client = OpenAI(api_key=openai_key)
            img_res = client.images.generate(model="dall-e-3", prompt=image_prompt, size="1024x1792", n=1)
            img_url = next(iter(img_res.data)).url
            raw_img = Image.open(BytesIO(requests.get(img_url, timeout=25).content)).convert("RGB")
            raw_img = raw_img.resize((1200, 2133), Image.Resampling.LANCZOS)
            overlay = Image.new("RGBA", (1200, 2133), (5, 8, 18, 105))
            return Image.alpha_composite(raw_img.convert("RGBA"), overlay).convert("RGB")
        except Exception:
            pass
    return create_procedural_background(image_prompt)

def render_pro_short(channel_name, persona, topic, openai_key="", script_override=None,
                     title_override=None, voice_settings=None, scene_plan=None, caption_style="nexus",
                     project_document=None, project_assets=None):
    os.makedirs("output", exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:18]
    mp4_path = f"output/studio_{ts}.mp4"
    if script_override is not None:
        sentences = split_manual_script(script_override)
        title = (str(title_override or "").strip() or str(topic or "NEXUS Shorts").strip())[:100]
        img_prompt = ""
        full_script = script_override.strip()
    else:
        title, sentences, img_prompt = generate_script(channel_name, persona, topic, openai_key)
        full_script = " ".join(sentences)
    has_timeline_media = isinstance(project_document, dict) and isinstance(project_assets, dict) and any(
        track.get("kind") in {"video", "image", "audio"} and track.get("clips")
        for track in project_document.get("tracks", [])
    )
    if has_timeline_media:
        from studio_timeline_renderer import render_studio_timeline
        # Keep generated narration alongside untagged music/SFX, but do not
        # mix a default-language narration over an explicitly selected dub.
        selected_audio_locale = str(project_document.get("render_language") or (voice_settings or {}).get("caption_language", "ko-KR")).split("-")[0].lower()
        has_locale_dub = any(
            track.get("kind") == "audio"
            and str(track.get("language") or "").split("-")[0].lower() == selected_audio_locale
            and track.get("clips")
            for track in project_document.get("tracks", [])
        )
        voice_path = f"output/voice_timeline_{ts}.mp3" if full_script and not has_locale_dub else None
        try:
            narration_ms = 0
            if voice_path:
                generate_announcer_audio(full_script, channel_name, voice_path, voice_settings=voice_settings)
                narration = AudioFileClip(voice_path)
                narration_ms = round(narration.duration * 1000)
                narration.close()
            locale = str(project_document.get("render_language") or (voice_settings or {}).get("caption_language", "ko-KR"))
            caption_code = "en" if locale.startswith("en") else "ja" if locale.startswith("ja") else "ko"
            caption_track = next(
                (
                    track for track in project_document.get("tracks", [])
                    if track.get("kind") == "caption" and track.get("language") == caption_code
                ),
                None,
            )
            if caption_track is None and full_script:
                caption_track = {
                    "id": f"auto-caption-track-{caption_code}",
                    "kind": "caption",
                    "order": len(project_document.get("tracks", [])),
                    "language": caption_code,
                    "cues": [],
                }
                project_document.setdefault("tracks", []).append(caption_track)
                project_document["language_variants"] = sorted(
                    set(project_document.get("language_variants", []) + [caption_code])
                )
            if caption_track is not None and not caption_track.get("cues") and full_script and not has_locale_dub:
                caption_track["language"] = caption_code
                sentences_for_captions = split_manual_script(full_script)
                media_end = max(
                    [
                        int(clip.get("timeline_start_ms", 0))
                        + int((int(clip.get("source_out_ms", 0)) - int(clip.get("source_in_ms", 0))) / max(float(clip.get("rate") or 1), 0.01))
                        for track in project_document.get("tracks", [])
                        if track.get("kind") != "audio" or not track.get("language")
                        or str(track.get("language")).split("-")[0].lower() == caption_code
                        for clip in track.get("clips", [])
                    ] or [0]
                )
                total_ms = max(narration_ms, media_end, 1000)
                weights = [max(1, len(sentence)) for sentence in sentences_for_captions]
                total_weight = sum(weights) or 1
                cursor = 0
                cues = []
                for index, (sentence, weight) in enumerate(zip(sentences_for_captions, weights)):
                    end = total_ms if index == len(weights) - 1 else cursor + max(300, round(total_ms * weight / total_weight))
                    end = min(total_ms, end)
                    if end > cursor:
                        cues.append({"id": f"auto-caption-{index + 1}", "start_ms": cursor, "end_ms": end, "text": sentence})
                    cursor = end
                caption_track["cues"] = cues
            render_studio_timeline(project_document, project_assets, mp4_path, voice_audio_path=voice_path, caption_language=project_document.get("render_language") or (voice_settings or {}).get('caption_language', 'ko-KR'))
            return mp4_path, title, full_script
        finally:
            if voice_path and os.path.isfile(voice_path):
                try:
                    os.remove(voice_path)
                except OSError:
                    pass
    paid_images_allowed = bool(openai_key and os.getenv("NEXUS_ALLOW_PAID_AI", "").strip().lower() == "true")
    base_visual_prompt = img_prompt or f"{topic} {title}"
    master_bg = create_cinematic_bg(openai_key, base_visual_prompt) if paid_images_allowed else None
    caption_style = caption_style if caption_style in {"nexus", "minimal", "high_contrast"} else "nexus"
    caption_language = (voice_settings or {}).get("caption_language", "ko-KR") if isinstance(voice_settings, dict) else "ko-KR"
    caption_sample = " ".join([str(title or ""), str(channel_name or "")] + [str(item) for item in sentences])
    font_sub = get_caption_font(caption_language, 54 if caption_style == "minimal" else 62, caption_sample)
    font_badge = get_caption_font(caption_language, 34, caption_sample)
    font_head = get_caption_font(caption_language, 42, caption_sample)
    clips = []
    audio_clips = []
    temp_files = []
    final_vid = None
    completed = False
    try:
        total_s = len(sentences)
        for idx, sent in enumerate(sentences):
            seg_mp3 = f"output/seg_{ts}_{idx}.mp3"
            seg_png = f"output/seg_{ts}_{idx}.png"
            temp_files.extend([seg_mp3, seg_png])
            generate_announcer_audio(sent, channel_name, seg_mp3, voice_settings=voice_settings)
            ac = AudioFileClip(seg_mp3)
            audio_clips.append(ac)
            dur = max(ac.duration, 1.2)
            zoom = 1.0 + (idx * 0.018)
            crop_w, crop_h = int(1080 / zoom), int(1920 / zoom)
            left = (1200 - crop_w) // 2
            top = (2133 - crop_h) // 2
            scene_hint = scene_plan[idx] if isinstance(scene_plan, list) and idx < len(scene_plan) and scene_plan[idx] else sent
            scene_bg = master_bg if paid_images_allowed else create_cinematic_bg("", f"{base_visual_prompt} {scene_hint} {sent} scene {idx}")
            frame = scene_bg.crop((left, top, left + crop_w, top + crop_h)).resize((1080, 1920), Image.Resampling.LANCZOS)
            draw = ImageDraw.Draw(frame, "RGBA")
            draw.rounded_rectangle([(56, 120), (1024, 295)], radius=28, fill=(10, 15, 30, 210), outline=(56, 189, 248, 160), width=3)
            draw.rounded_rectangle([(84, 145), (380, 192)], radius=12, fill=(37, 99, 235, 230))
            draw.text((102, 152), f"* {channel_name[:16]}", fill=(255, 255, 255), font=font_badge)
            clean_title = title.replace("#Shorts", "").strip()
            title_lines, _ = wrap_subtitle_lines(clean_title, font_head, draw, max_width=880, max_lines=1)
            title_text = title_lines[0] if title_lines else ""
            validate_text_bounds(
                draw, title_text, font_head, (88, 212), (88, 200, 968, 295),
                "title_outside_safe_area",
            )
            draw.text((88, 212), title_text, fill=(248, 250, 252), font=font_head)
            lines, _subtitle_truncated = wrap_subtitle_lines(sent, font_sub, draw, max_width=840, max_lines=6)
            geometry = subtitle_box_geometry(len(lines), frame_height=1920)
            block_h = geometry["height"]
            box_top = geometry["top"]
            box_alpha = 225 if caption_style == "high_contrast" else (105 if caption_style == "minimal" else 165)
            draw.rounded_rectangle([(64, box_top), (1016, box_top + block_h)], radius=24, fill=(5, 8, 18, box_alpha))
            for li, line_txt in enumerate(lines):
                y_pos = box_top + 28 + (li * 90)
                x1, y1, x2, y2 = draw.textbbox((0, 0), line_txt, font=font_sub)
                x_pos = max(80, (1080 - (x2 - x1)) // 2)
                t_color = (250, 204, 21) if idx == 0 else ((56, 189, 248) if idx == total_s - 1 and caption_style != "high_contrast" else (255, 255, 255))
                if contrast_ratio(t_color, (0, 0, 0)) < 4.5:
                    raise ValueError("subtitle_contrast_below_wcag_aa")
                validate_text_bounds(
                    draw, line_txt, font_sub, (x_pos, y_pos), (64, 340, 1016, 1540),
                    "subtitle_outside_safe_area", stroke_width=6,
                )
                stroke_width = 8 if caption_style == "high_contrast" else (3 if caption_style == "minimal" else 6)
                draw.text((x_pos, y_pos), line_txt, font=font_sub, fill=t_color, stroke_width=stroke_width, stroke_fill=(0, 0, 0))
            prog_w = int(960 * ((idx + 1) / total_s))
            draw.rounded_rectangle([(60, 1680), (1020, 1698)], radius=9, fill=(30, 41, 59, 200))
            draw.rounded_rectangle([(60, 1680), (60 + prog_w, 1698)], radius=9, fill=(56, 189, 248, 255))
            frame.convert("RGB").save(seg_png, format="PNG")
            clip = ImageClip(seg_png).with_duration(dur).with_audio(ac)
            clips.append(clip)
        final_vid = concatenate_videoclips(clips, method="chain")
        selected_encoder = write_video_with_fallback(final_vid, mp4_path, fps=24, logger=None)
        logging.getLogger("nexus.video").info("render_encoder=%s", selected_encoder)
        if isinstance(project_document, dict):
            has_saved_captions = any(
                track.get("kind") == "caption" and track.get("cues")
                for track in project_document.get("tracks", [])
            )
            if has_saved_captions:
                overlay_studio_captions(
                    mp4_path,
                    project_document,
                    caption_language=project_document.get("render_language") or caption_language,
                )
        completed = True
        return mp4_path, title, full_script
    finally:
        # Close FFmpeg audio pipes explicitly before deleting their backing files.
        for audio in audio_clips:
            reader = getattr(audio, "reader", None)
            process = getattr(reader, "proc", None)
            try:
                audio.close()
            except Exception:
                pass
            if process is not None:
                for stream in (getattr(process, "stdout", None), getattr(process, "stderr", None)):
                    try:
                        if stream is not None and not stream.closed:
                            stream.close()
                    except Exception:
                        pass
                try:
                    process.wait(timeout=5)
                except Exception:
                    try:
                        process.kill()
                    except Exception:
                        pass
        if final_vid is not None:
            try:
                final_vid.close()
            except Exception:
                pass
        for clip in clips:
            try:
                clip.close()
            except Exception:
                pass
        for temp_file in temp_files:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except OSError:
                pass
        if not completed:
            try:
                if os.path.exists(mp4_path):
                    os.remove(mp4_path)
            except OSError:
                pass
