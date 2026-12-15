"""NEXUS-owned, dependency-free canonical Studio project contract.

This module deliberately does not depend on a timeline UI package. Third-party
editors must translate their gestures into these normalized documents/commands.
"""
from __future__ import annotations

from copy import deepcopy
from math import isfinite
from typing import Any


SCHEMA_VERSION = 1
TRACK_KINDS = frozenset({"video", "image", "audio", "caption"})
SUPPORTED_LANGUAGES = frozenset({"ko", "en", "ja"})
MAX_TRACKS = 12
MAX_MEDIA_CLIPS = 128
MAX_CAPTION_CUES = 3000
MAX_PROJECT_DURATION_MS = 600_000
MAX_FRAME_WIDTH = 7680
MAX_FRAME_HEIGHT = 4320
MAX_FPS = 120
MAX_KEYFRAMES_PER_CLIP = 1000
KEYFRAME_PROPERTIES = frozenset({"opacity", "scale_x", "scale_y", "position_x", "position_y", "rotation"})

KEYFRAME_VALUE_RANGES = {
    "opacity": (0.0, 1.0),
    "scale_x": (0.01, 20.0),
    "scale_y": (0.01, 20.0),
    "position_x": (-100000.0, 100000.0),
    "position_y": (-100000.0, 100000.0),
    "rotation": (-36000.0, 36000.0),
}


def _keyframe_value(value: Any, prop: str) -> float | int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ProjectValidationError("keyframe_value_must_be_finite_number")
    minimum, maximum = KEYFRAME_VALUE_RANGES[prop]
    if not minimum <= value <= maximum:
        raise ProjectValidationError("keyframe_value_out_of_range")
    return value


class ProjectValidationError(ValueError):
    """Raised when a project document violates the canonical contract."""


def _integer(value: Any, field: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ProjectValidationError(f"{field}_must_be_integer_gte_{minimum}")
    return value


def _identifier(value: Any, field: str) -> str:
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 160
        or any(char.isspace() or ord(char) < 0x20 or ord(char) == 0x7f for char in value)
    ):
        raise ProjectValidationError(f"{field}_must_be_nonempty_string_without_whitespace")
    return value


def _unique_id(value: Any, field: str, seen: set[str]) -> str:
    identifier = _identifier(value, field)
    if identifier in seen:
        raise ProjectValidationError("duplicate_project_element_id")
    seen.add(identifier)
    return identifier


def _supported_language(value: Any) -> bool:
    # JSON values may be arrays or objects; guard before frozenset membership
    # so malformed client input consistently becomes a validation error.
    return isinstance(value, str) and value in SUPPORTED_LANGUAGES


def validate_project_document(document: Any) -> dict[str, Any]:
    """Validate and return a detached canonical project document.

    Times are integer milliseconds. Clip source and timeline intervals are
    half-open [start, end). Asset IDs are opaque workspace-scoped identifiers.
    """
    if not isinstance(document, dict):
        raise ProjectValidationError("project_must_be_object")
    if document.get("schema_version") != SCHEMA_VERSION:
        raise ProjectValidationError("unsupported_project_schema_version")
    _identifier(document.get("project_id"), "project_id")
    revision = _integer(document.get("revision"), "revision", minimum=1)
    profile = document.get("profile")
    if not isinstance(profile, dict):
        raise ProjectValidationError("profile_must_be_object")
    width = _integer(profile.get("width"), "profile_width", minimum=1)
    height = _integer(profile.get("height"), "profile_height", minimum=1)
    fps_num = _integer(profile.get("fps_num"), "profile_fps_num", minimum=1)
    fps_den = _integer(profile.get("fps_den"), "profile_fps_den", minimum=1)
    if width > MAX_FRAME_WIDTH or height > MAX_FRAME_HEIGHT:
        raise ProjectValidationError("project_frame_dimensions_exceed_limit")
    # Compare as integers: converting attacker-controlled, arbitrarily large
    # JSON integers to float can raise OverflowError before we can return a
    # normal validation error (HTTP 422).
    if fps_num > MAX_FPS * fps_den:
        raise ProjectValidationError("project_frame_rate_exceeds_limit")
    duration = _integer(document.get("duration_ms", 0), "duration_ms")
    tracks = document.get("tracks")
    if not isinstance(tracks, list):
        raise ProjectValidationError("tracks_must_be_array")
    if len(tracks) > MAX_TRACKS:
        raise ProjectValidationError("too_many_project_tracks")
    if duration > MAX_PROJECT_DURATION_MS:
        raise ProjectValidationError("project_duration_exceeds_limit")

    seen: set[str] = set()
    media_clip_count = 0
    caption_cue_count = 0
    for track_index, track in enumerate(tracks):
        prefix = f"tracks_{track_index}"
        if not isinstance(track, dict):
            raise ProjectValidationError("track_must_be_object")
        _unique_id(track.get("id"), f"{prefix}_id", seen)
        kind = track.get("kind")
        if not isinstance(kind, str) or kind not in TRACK_KINDS:
            raise ProjectValidationError("unsupported_track_kind")
        if kind == "audio" and "language" in track and not _supported_language(track.get("language")):
            raise ProjectValidationError("unsupported_audio_track_language")
        _integer(track.get("order", track_index), f"{prefix}_order")
        if kind == "caption":
            language = track.get("language")
            if not _supported_language(language):
                raise ProjectValidationError("unsupported_caption_language")
            cues = track.get("cues", [])
            if not isinstance(cues, list):
                raise ProjectValidationError("caption_cues_must_be_array")
            caption_cue_count += len(cues)
            if caption_cue_count > MAX_CAPTION_CUES:
                raise ProjectValidationError("too_many_caption_cues")
            for cue_index, cue in enumerate(cues):
                if not isinstance(cue, dict):
                    raise ProjectValidationError("caption_cue_must_be_object")
                _unique_id(cue.get("id"), f"{prefix}_cue_{cue_index}_id", seen)
                start = _integer(cue.get("start_ms"), "cue_start_ms")
                end = _integer(cue.get("end_ms"), "cue_end_ms", minimum=1)
                if end <= start:
                    raise ProjectValidationError("cue_end_must_follow_start")
                if end > MAX_PROJECT_DURATION_MS or (duration and end > duration):
                    raise ProjectValidationError("cue_exceeds_project_duration")
                if not isinstance(cue.get("text"), str) or len(cue.get("text", "")) > 2000:
                    raise ProjectValidationError("cue_text_must_be_string_within_limit")
            continue

        clips = track.get("clips", [])
        if not isinstance(clips, list):
            raise ProjectValidationError("track_clips_must_be_array")
        media_clip_count += len(clips)
        if media_clip_count > MAX_MEDIA_CLIPS:
            raise ProjectValidationError("too_many_media_clips")
        for clip_index, clip in enumerate(clips):
            if not isinstance(clip, dict):
                raise ProjectValidationError("clip_must_be_object")
            _unique_id(clip.get("id"), f"{prefix}_clip_{clip_index}_id", seen)
            _identifier(clip.get("asset_id"), "clip_asset_id")
            source_in = _integer(clip.get("source_in_ms"), "source_in_ms")
            source_out = _integer(clip.get("source_out_ms"), "source_out_ms", minimum=1)
            timeline_start = _integer(clip.get("timeline_start_ms"), "timeline_start_ms")
            if source_out <= source_in:
                raise ProjectValidationError("clip_source_out_must_follow_in")
            rate = clip.get("rate", 1.0)
            if isinstance(rate, bool) or not isinstance(rate, (int, float)) or not 0.05 <= rate <= 16:
                raise ProjectValidationError("clip_rate_out_of_range")
            # Bound the timeline operands before division. A hostile JSON integer
            # can be too large to convert to float even though the desired result
            # is simply an out-of-range clip (HTTP 422), not an OverflowError.
            source_span = source_out - source_in
            if timeline_start > MAX_PROJECT_DURATION_MS or source_span > MAX_PROJECT_DURATION_MS * rate:
                raise ProjectValidationError("clip_exceeds_project_duration")
            timeline_end = timeline_start + round(source_span / rate)
            if timeline_end > MAX_PROJECT_DURATION_MS or (duration and timeline_end > duration):
                raise ProjectValidationError("clip_exceeds_project_duration")
            keyframes = clip.get("keyframes", [])
            if not isinstance(keyframes, list) or len(keyframes) > MAX_KEYFRAMES_PER_CLIP:
                raise ProjectValidationError("clip_keyframes_must_be_array_within_limit")
            clip_duration = timeline_end - timeline_start
            keyframe_slots = set()
            for keyframe_index, keyframe in enumerate(keyframes):
                if not isinstance(keyframe, dict):
                    raise ProjectValidationError("clip_keyframe_must_be_object")
                _unique_id(keyframe.get("id"), f"{prefix}_clip_{clip_index}_keyframe_{keyframe_index}_id", seen)
                at_ms = _integer(keyframe.get("at_ms"), "keyframe_at_ms")
                if at_ms > clip_duration:
                    raise ProjectValidationError("keyframe_exceeds_clip_duration")
                prop = keyframe.get("property")
                if not isinstance(prop, str) or prop not in KEYFRAME_PROPERTIES:
                    raise ProjectValidationError("unsupported_keyframe_property")
                slot = (at_ms, prop)
                if slot in keyframe_slots:
                    raise ProjectValidationError("duplicate_keyframe_property_timestamp")
                keyframe_slots.add(slot)
                _keyframe_value(keyframe.get("value"), prop)

    variants = document.get("language_variants", ["ko"])
    if not isinstance(variants, list) or any(not _supported_language(item) for item in variants) or len(set(variants)) != len(variants):
        raise ProjectValidationError("unsupported_project_language_variant")
    render_language = document.get("render_language")
    if render_language is not None and not _supported_language(render_language):
        raise ProjectValidationError("unsupported_project_render_language")

    normalized = deepcopy(document)
    normalized["revision"] = revision
    normalized["profile"] = {
        "width": width, "height": height, "fps_num": fps_num, "fps_den": fps_den
    }
    return normalized


def apply_timeline_command(document: Any, command: Any) -> dict[str, Any]:
    """Apply a small, deterministic set of clip commands to a detached document.

    Persistence, authorization, revision conflict checks and audit events remain
    the responsibility of the existing NEXUS hosted API/control plane.
    """
    project = validate_project_document(document)
    if not isinstance(command, dict):
        raise ProjectValidationError("timeline_command_must_be_object")
    action = command.get("type")
    track_id = _identifier(command.get("track_id"), "track_id")
    clip_id = command.get("clip_id")
    track = next((item for item in project["tracks"] if item["id"] == track_id), None)
    if track is None or track.get("kind") == "caption":
        raise ProjectValidationError("editable_media_track_not_found")
    clips = track.setdefault("clips", [])
    clip_index = next((i for i, item in enumerate(clips) if item["id"] == clip_id), None)
    if clip_index is None:
        raise ProjectValidationError("clip_not_found")
    clip = clips[clip_index]

    if action == "move":
        clip["timeline_start_ms"] = _integer(command.get("timeline_start_ms"), "timeline_start_ms")
    elif action == "trim":
        source_in = _integer(command.get("source_in_ms", clip["source_in_ms"]), "source_in_ms")
        source_out = _integer(command.get("source_out_ms", clip["source_out_ms"]), "source_out_ms", minimum=1)
        if source_out <= source_in:
            raise ProjectValidationError("clip_source_out_must_follow_in")
        clip["source_in_ms"], clip["source_out_ms"] = source_in, source_out
    elif action == "delete":
        clips.pop(clip_index)
    elif action in {"keyframe_upsert", "keyframe_delete"}:
        keyframe_id = _identifier(command.get("keyframe_id"), "keyframe_id")
        keyframes = clip.setdefault("keyframes", [])
        if action == "keyframe_delete":
            index = next((i for i, item in enumerate(keyframes) if item.get("id") == keyframe_id), None)
            if index is None:
                raise ProjectValidationError("keyframe_not_found")
            keyframes.pop(index)
        else:
            at_ms = _integer(command.get("at_ms"), "keyframe_at_ms")
            prop = command.get("property")
            value = command.get("value")
            if not isinstance(prop, str) or prop not in KEYFRAME_PROPERTIES:
                raise ProjectValidationError("unsupported_keyframe_property")
            _keyframe_value(value, prop)
            existing = next((item for item in keyframes if item.get("id") == keyframe_id), None)
            record = {"id": keyframe_id, "at_ms": at_ms, "property": prop, "value": value}
            if existing is None:
                keyframes.append(record)
            else:
                existing.update(record)
            keyframes.sort(key=lambda item: (item["at_ms"], item["property"], item["id"]))
    elif action == "split":
        split_at = _integer(command.get("source_at_ms"), "source_at_ms", minimum=1)
        if not clip["source_in_ms"] < split_at < clip["source_out_ms"]:
            raise ProjectValidationError("split_point_outside_clip")
        right = deepcopy(clip)
        right["id"] = _identifier(command.get("new_clip_id"), "new_clip_id")
        if any(item["id"] == right["id"] for item in clips):
            raise ProjectValidationError("duplicate_project_element_id")
        split_offset_ms = round(
            (split_at - clip["source_in_ms"]) / clip.get("rate", 1.0)
        )
        right["source_in_ms"] = split_at
        right["timeline_start_ms"] = clip["timeline_start_ms"] + split_offset_ms
        # Keyframe times are clip-local. Keep identities unique while moving
        # right-side keyframes to the new clip's local zero point.
        original_keyframes = clip.get("keyframes", [])
        clip["keyframes"] = [item for item in original_keyframes if item["at_ms"] < split_offset_ms]
        right["keyframes"] = [
            {**item, "at_ms": item["at_ms"] - split_offset_ms}
            for item in original_keyframes if item["at_ms"] >= split_offset_ms
        ]
        clip["source_out_ms"] = split_at
        clips.insert(clip_index + 1, right)
    else:
        raise ProjectValidationError("unsupported_timeline_command")

    return validate_project_document(project)
