import os, glob, json, asyncio, requests, textwrap, hashlib, random
from io import BytesIO
from datetime import datetime
from openai import OpenAI
import edge_tts
from script_templates import fallback_script, normalize_script_payload, split_manual_script
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from moviepy import ImageClip, AudioFileClip, concatenate_videoclips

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

def generate_announcer_audio(text, channel_name, out_path):
    voice, rate, pitch = VOICE_PROFILES.get(channel_name, ("ko-KR-SunHiNeural", "+13%", "+2Hz"))
    try:
        asyncio.run(_synth_edge(text, voice, rate, pitch, out_path))
        if os.path.exists(out_path) and os.path.getsize(out_path) > 500:
            return
    except Exception:
        pass
    gTTS(text=text, lang="ko").save(out_path)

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
    # Paid image generation is disabled unless the operator explicitly enables it.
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

    # Free, deterministic, topic-specific procedural artwork keeps local-only
    # rendering visually varied when no licensed image provider is configured.
    prompt = " ".join(str(image_prompt or "NEXUS cinematic visual").casefold().split())
    seed = int.from_bytes(hashlib.sha256(prompt.encode("utf-8")).digest()[:8], "big")
    rng = random.Random(seed)
    if any(word in prompt for word in ("money", "finance", "market", "business", "경제", "투자", "금융")):
        palette = ((5, 18, 24), (12, 72, 63), (214, 160, 75), (37, 114, 102))
    elif any(word in prompt for word in ("ai", "data", "robot", "technology", "tech", "인공지능", "데이터", "기술")):
        palette = ((5, 12, 30), (21, 53, 112), (37, 190, 213), (109, 74, 211))
    elif any(word in prompt for word in ("space", "science", "quantum", "physics", "우주", "과학", "양자")):
        palette = ((12, 8, 36), (64, 32, 128), (49, 176, 208), (189, 82, 177))
    elif any(word in prompt for word in ("health", "bio", "nature", "medical", "건강", "생명", "자연")):
        palette = ((5, 25, 30), (20, 94, 91), (105, 190, 137), (37, 135, 169))
    else:
        palette = ((8, 12, 27), (34, 54, 105), (125, 55, 150), (42, 167, 190))

    base = Image.new("RGB", (1200, 2133))
    draw = ImageDraw.Draw(base)
    top, mid, glow, accent = palette
    for y in range(2133):
        t = y / 2133
        blend = min(1.0, t * 1.7)
        color = tuple(int(top[i] * (1 - blend) + mid[i] * blend) for i in range(3))
        draw.line([(0, y), (1200, y)], fill=color)

    light = Image.new("RGBA", (1200, 2133), (0, 0, 0, 0))
    ld = ImageDraw.Draw(light)
    for index in range(7):
        cx = rng.randint(-160, 1360)
        cy = rng.randint(120, 2050)
        radius = rng.randint(180, 620)
        color = glow if index % 2 == 0 else accent
        alpha = rng.randint(24, 58)
        ld.ellipse((cx-radius, cy-radius, cx+radius, cy+radius), fill=(*color, alpha))
    light = light.filter(ImageFilter.GaussianBlur(radius=105))
    base = Image.alpha_composite(base.convert("RGBA"), light)
    draw = ImageDraw.Draw(base, "RGBA")
    for index in range(14):
        x1, y1 = rng.randint(-100, 1300), rng.randint(0, 2133)
        x2, y2 = x1 + rng.randint(-420, 420), y1 + rng.randint(-500, 500)
        draw.line((x1, y1, x2, y2), fill=(*accent, rng.randint(20, 55)), width=rng.randint(2, 6))
    for index in range(4):
        cx, cy = rng.randint(80, 1120), rng.randint(180, 1950)
        radius = rng.randint(90, 420)
        draw.ellipse((cx-radius, cy-radius, cx+radius, cy+radius), outline=(*glow, 75), width=rng.randint(3, 9))
    return base.convert("RGB")

def render_pro_short(channel_name, persona, topic, openai_key="", script_override=None,
                     title_override=None):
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
    paid_images_allowed = bool(openai_key and os.getenv("NEXUS_ALLOW_PAID_AI", "").strip().lower() == "true")
    base_visual_prompt = img_prompt or f"{topic} {title}"
    master_bg = create_cinematic_bg(openai_key if paid_images_allowed else "", base_visual_prompt)
    font_sub = get_korean_font(62)
    font_badge = get_korean_font(34)
    font_head = get_korean_font(42)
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
            generate_announcer_audio(sent, channel_name, seg_mp3)
            ac = AudioFileClip(seg_mp3)
            audio_clips.append(ac)
            dur = max(ac.duration, 1.2)
            zoom = 1.0 + (idx * 0.018)
            crop_w, crop_h = int(1080 / zoom), int(1920 / zoom)
            left = (1200 - crop_w) // 2
            top = (2133 - crop_h) // 2
            scene_bg = master_bg if paid_images_allowed else create_cinematic_bg("", f"{base_visual_prompt} {sent} scene {idx}")
            frame = scene_bg.crop((left, top, left + crop_w, top + crop_h)).resize((1080, 1920), Image.Resampling.LANCZOS)
            draw = ImageDraw.Draw(frame, "RGBA")
            draw.rounded_rectangle([(56, 120), (1024, 295)], radius=28, fill=(10, 15, 30, 210), outline=(56, 189, 248, 160), width=3)
            draw.rounded_rectangle([(84, 145), (380, 192)], radius=12, fill=(37, 99, 235, 230))
            draw.text((102, 152), f"* {channel_name[:16]}", fill=(255, 255, 255), font=font_badge)
            clean_title = title.replace("#Shorts", "").strip()
            draw.text((88, 212), clean_title[:24], fill=(248, 250, 252), font=font_head)
            wrapped = textwrap.fill(sent, width=16)
            lines = wrapped.split("\\n")
            block_h = len(lines) * 90 + 50
            box_top = 940 - (block_h // 2)
            draw.rounded_rectangle([(64, box_top), (1016, box_top + block_h)], radius=24, fill=(5, 8, 18, 165))
            for li, line_txt in enumerate(lines):
                y_pos = box_top + 28 + (li * 90)
                x1, y1, x2, y2 = draw.textbbox((0, 0), line_txt, font=font_sub)
                x_pos = max(80, (1080 - (x2 - x1)) // 2)
                t_color = (250, 204, 21) if idx == 0 else ((56, 189, 248) if idx == total_s - 1 else (255, 255, 255))
                draw.text((x_pos, y_pos), line_txt, font=font_sub, fill=t_color, stroke_width=6, stroke_fill=(0, 0, 0))
            prog_w = int(960 * ((idx + 1) / total_s))
            draw.rounded_rectangle([(60, 1680), (1020, 1698)], radius=9, fill=(30, 41, 59, 200))
            draw.rounded_rectangle([(60, 1680), (60 + prog_w, 1698)], radius=9, fill=(56, 189, 248, 255))
            frame.convert("RGB").save(seg_png, format="PNG")
            clip = ImageClip(seg_png).with_duration(dur).with_audio(ac)
            clips.append(clip)
        final_vid = concatenate_videoclips(clips, method="chain")
        final_vid.write_videofile(
            mp4_path, fps=24, codec="libx264", audio_codec="aac",
            ffmpeg_params=["-pix_fmt", "yuv420p"], logger=None,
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
