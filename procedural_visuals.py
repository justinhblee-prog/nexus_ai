"""Free, deterministic procedural scene artwork for local-only NEXUS rendering."""

from __future__ import annotations

import hashlib
import random

from PIL import Image, ImageDraw, ImageFilter


def create_procedural_background(image_prompt: str) -> Image.Image:
    """Create a distinct vertical background from topic semantics without paid APIs."""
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
        blend = min(1.0, (y / 2133) * 1.7)
        color = tuple(int(top[i] * (1 - blend) + mid[i] * blend) for i in range(3))
        draw.line([(0, y), (1200, y)], fill=color)

    light = Image.new("RGBA", (1200, 2133), (0, 0, 0, 0))
    light_draw = ImageDraw.Draw(light)
    for index in range(7):
        cx, cy = rng.randint(-160, 1360), rng.randint(120, 2050)
        radius = rng.randint(180, 620)
        color = glow if index % 2 == 0 else accent
        light_draw.ellipse(
            (cx - radius, cy - radius, cx + radius, cy + radius),
            fill=(*color, rng.randint(24, 58)),
        )
    light = light.filter(ImageFilter.GaussianBlur(radius=105))
    base = Image.alpha_composite(base.convert("RGBA"), light)
    draw = ImageDraw.Draw(base, "RGBA")
    for _ in range(14):
        x1, y1 = rng.randint(-100, 1300), rng.randint(0, 2133)
        x2, y2 = x1 + rng.randint(-420, 420), y1 + rng.randint(-500, 500)
        draw.line((x1, y1, x2, y2), fill=(*accent, rng.randint(20, 55)), width=rng.randint(2, 6))
    for _ in range(4):
        cx, cy = rng.randint(80, 1120), rng.randint(180, 1950)
        radius = rng.randint(90, 420)
        draw.ellipse(
            (cx - radius, cy - radius, cx + radius, cy + radius),
            outline=(*glow, 75),
            width=rng.randint(3, 9),
        )
    return base.convert("RGB")
