"""Pixel-aware subtitle wrapping and vertical safe-area geometry for 9:16 Shorts."""


def wrap_subtitle_lines(text, font, draw, max_width=840, max_lines=4):
    """Wrap text using rendered glyph widths; return lines and truncation status."""
    words = str(text or "").split()
    if not words:
        return [], False
    lines = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        width = draw.textbbox((0, 0), candidate, font=font)[2]
        if width <= max_width:
            current = candidate
            continue
        if current:
            lines.append(current)
            current = word
        else:
            # Split long unbroken Korean/Unicode tokens by rendered pixel width.
            chunk = ""
            for char in word:
                candidate = chunk + char
                if chunk and draw.textbbox((0, 0), candidate, font=font)[2] > max_width:
                    lines.append(chunk)
                    chunk = char
                else:
                    chunk = candidate
            current = chunk
        if len(lines) >= max_lines:
            break
    if current and len(lines) < max_lines:
        lines.append(current)
    truncated = len(lines) >= max_lines and (
        len(words) > 0 and " ".join(lines) != " ".join(words)
    )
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
