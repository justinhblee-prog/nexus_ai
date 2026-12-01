"""Pixel-aware subtitle wrapping and vertical safe-area geometry for 9:16 Shorts."""


def wrap_subtitle_lines(text, font, draw, max_width=840, max_lines=6):
    """Wrap rendered glyphs to a pixel width and report visible-text truncation."""
    words = str(text or "").split()
    if not words:
        return [], False
    lines = []
    current = ""
    remaining = list(words)
    while remaining and len(lines) < max_lines:
        word = remaining.pop(0)
        candidate = f"{current} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
            current = candidate
            continue
        if current:
            lines.append(current)
            current = ""
        # Split long unbroken tokens without exceeding the pixel width.
        while word and len(lines) < max_lines:
            prefix = ""
            consumed = 0
            for char in word:
                candidate = prefix + char
                if prefix and draw.textbbox((0, 0), candidate, font=font)[2] > max_width:
                    break
                if not prefix and draw.textbbox((0, 0), candidate, font=font)[2] > max_width:
                    consumed = 1
                    break
                prefix = candidate
                consumed += 1
            if not prefix and consumed:
                prefix, word = word[:1], word[1:]
            else:
                word = word[consumed:]
            if word:
                lines.append(prefix)
            else:
                current = prefix
        if word:
            remaining.insert(0, word)
            break
    if current and len(lines) < max_lines:
        lines.append(current)
    truncated = bool(remaining)
    if truncated and lines:
        last = lines[-1]
        while last and draw.textbbox((0, 0), last + "…", font=font)[2] > max_width:
            last = last[:-1]
        lines[-1] = last + "…"
    return lines, truncated


def subtitle_box_geometry(line_count, frame_height=1920, line_height=90,
                          padding_top=28, padding_bottom=22,
                          safe_top=340, safe_bottom=1540):
    """Center subtitle box while keeping it clear of top/bottom UI overlays."""
    count = max(1, int(line_count))
    box_height = count * line_height + padding_top + padding_bottom
    center = (safe_top + safe_bottom) // 2
    top = center - box_height // 2
    bottom = top + box_height
    if top < safe_top or bottom > min(safe_bottom, frame_height):
        raise ValueError("subtitle_exceeds_vertical_safe_area")
    return {
        "top": top,
        "bottom": bottom,
        "height": box_height,
        "safe_top": safe_top,
        "safe_bottom": min(safe_bottom, frame_height),
    }


def contrast_ratio(foreground, background):
    """Return WCAG relative-luminance contrast ratio for two sRGB RGB triples."""
    def luminance(rgb):
        if (not isinstance(rgb, (tuple, list)) or len(rgb) != 3
                or any(not isinstance(value, int) or value < 0 or value > 255 for value in rgb)):
            raise ValueError("rgb_color_must_contain_three_8bit_integers")
        channels = []
        for value in rgb:
            channel = value / 255.0
            channels.append(channel / 12.92 if channel <= 0.04045
                            else ((channel + 0.055) / 1.055) ** 2.4)
        return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

    first = luminance(foreground)
    second = luminance(background)
    lighter, darker = max(first, second), min(first, second)
    return (lighter + 0.05) / (darker + 0.05)
