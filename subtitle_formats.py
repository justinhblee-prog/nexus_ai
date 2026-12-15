"""Dependency-free SRT/WebVTT import and export for NEXUS caption cues."""
from __future__ import annotations

import re
from typing import Any


_TIMESTAMP = re.compile(
    r"^(?P<h>\d{2,}):(?P<m>[0-5]\d):(?P<s>[0-5]\d)[,.](?P<ms>\d{3})$"
)


_VTT_SHORT_TIMESTAMP = re.compile(r"^(?P<m>[0-5]\\d):(?P<s>[0-5]\\d)\\.(?P<ms>\\d{3})$")


class SubtitleFormatError(ValueError):
    pass


def _to_ms(value: str, *, allow_vtt_short: bool = False) -> int:
    normalized = value.strip()
    match = _TIMESTAMP.match(normalized)
    if match is None and allow_vtt_short:
        match = _VTT_SHORT_TIMESTAMP.match(normalized)
        if match is not None:
            parts = {key: int(match.group(key)) for key in ("m", "s", "ms")}
            return (parts["m"] * 60 + parts["s"]) * 1000 + parts["ms"]
    if not match:
        raise SubtitleFormatError("invalid_subtitle_timestamp")
    parts = {key: int(match.group(key)) for key in ("h", "m", "s", "ms")}
    return ((parts["h"] * 60 + parts["m"]) * 60 + parts["s"]) * 1000 + parts["ms"]


def _from_ms(value: Any, separator: str) -> str:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise SubtitleFormatError("subtitle_time_must_be_nonnegative_integer")
    hours, remainder = divmod(value, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    seconds, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}{separator}{millis:03d}"


def import_subtitles(source: str, *, language: str = "ko", format: str = "auto") -> list[dict[str, Any]]:
    """Parse SRT or WebVTT into normalized NEXUS cue records."""
    if not isinstance(source, str):
        raise SubtitleFormatError("subtitle_source_must_be_text")
    selected = format.lower()
    if selected not in {"auto", "srt", "vtt"}:
        raise SubtitleFormatError("unsupported_subtitle_format")
    text = source.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    is_vtt = text.startswith("WEBVTT")
    if selected == "vtt" and not is_vtt:
        raise SubtitleFormatError("webvtt_header_required")
    if selected == "srt" and is_vtt:
        raise SubtitleFormatError("expected_srt_content")
    if selected == "auto":
        selected = "vtt" if is_vtt else "srt"
    if selected == "vtt":
        text = text.split("\n", 1)[1] if "\n" in text else ""
    cues: list[dict[str, Any]] = []
    blocks = re.split(r"\n\s*\n", text.strip()) if text.strip() else []
    for block in blocks:
        lines = [line.rstrip() for line in block.split("\n")]
        lines = [line for line in lines if line.strip()]
        if not lines or lines[0].startswith(("NOTE", "STYLE", "REGION")):
            continue
        timing_index = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if timing_index is None:
            continue
        timing = lines[timing_index].split()
        if len(timing) < 3 or timing[1] != "-->":
            raise SubtitleFormatError("invalid_subtitle_timing_line")
        start = _to_ms(timing[0], allow_vtt_short=selected == "vtt")
        end = _to_ms(timing[2], allow_vtt_short=selected == "vtt")
        if end <= start:
            raise SubtitleFormatError("subtitle_end_must_follow_start")
        cue_text = "\n".join(lines[timing_index + 1:]).strip()
        if not cue_text:
            raise SubtitleFormatError("subtitle_cue_text_required")
        cue_index = len(cues) + 1
        cues.append({
            "id": f"import-{cue_index:06d}",
            "language": language,
            "start_ms": start,
            "end_ms": end,
            "text": cue_text,
        })
    return cues


def export_subtitles(cues: list[dict[str, Any]], *, format: str = "srt") -> str:
    """Serialize normalized cues to SRT or WebVTT, preserving cue order."""
    selected = format.lower()
    if selected not in {"srt", "vtt"}:
        raise SubtitleFormatError("unsupported_subtitle_format")
    separator = "," if selected == "srt" else "."
    ordered = sorted(cues, key=lambda cue: (cue["start_ms"], cue["end_ms"], cue["id"]))
    blocks = []
    for index, cue in enumerate(ordered, 1):
        start, end = cue.get("start_ms"), cue.get("end_ms")
        if isinstance(start, bool) or not isinstance(start, int) or start < 0:
            raise SubtitleFormatError("subtitle_time_must_be_nonnegative_integer")
        if isinstance(end, bool) or not isinstance(end, int) or end <= start:
            raise SubtitleFormatError("subtitle_end_must_follow_start")
        content = cue.get("text")
        if not isinstance(content, str) or not content.strip():
            raise SubtitleFormatError("subtitle_cue_text_required")
        blocks.append(
            f"{index if selected == 'srt' else ''}".strip()
            + ("\n" if selected == "srt" else "")
            + f"{_from_ms(start, separator)} --> {_from_ms(end, separator)}\n{content.strip()}"
        )
    body = "\n\n".join(blocks)
    return ("WEBVTT\n\n" + body + "\n") if selected == "vtt" else (body + ("\n" if body else ""))
