"""NEXUS-owned, dependency-free canonical Studio project contract.

This module deliberately does not depend on a timeline UI package. Third-party
editors must translate their gestures into these normalized documents/commands.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

SCHEMA_VERSION = 1
TRACK_KINDS = frozenset({"video", "image", "audio", "caption"})
SUPPORTED_LANGUAGES = frozenset({"ko", "en", "ja"})
MAX_TRACKS = 12
MAX_MEDIA_CLIPS = 128
MAX_CAPTION_CUES = 3000
MAX_PROJECT_DURATION_MS = 600_000
MAX_CLIP_TRANSITION_MS = 2_000
MAX_CLIP_KEYFRAMES = 16
MAX_FRAME_WIDTH = 7680
MAX_FRAME_HEIGHT = 4320
MAX_FPS = 120


class ProjectValidationError(ValueError):
    """Raised when a project document violates the canonical contract."""


def _integer(value: Any, field: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ProjectValidationError(f"{field}_must_be_integer_gte_{minimum}")
    return value


def _identifier(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 160:
        raise ProjectValidationError(f"{field}_must_be_nonempty_string")
    return value


def _unique_id(value: Any, field: str, seen: set[str]) -> str:
    identifier = _identifier(value, field)
    if identifier in seen:
        raise ProjectValidationError("duplicate_project_element_id")
    seen.add(identifier)
    return identifier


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
    if fps_num / fps_den > MAX_FPS:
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
        if kind not in TRACK_KINDS:
            raise ProjectValidationError("unsupported_track_kind")
        if kind == "audio" and "language" in track and track.get("language") not in SUPPORTED_LANGUAGES:
            raise ProjectValidationError("unsupported_audio_track_language")
        _integer(track.get("order", track_index), f"{prefix}_order")
        if kind == "caption":
            language = track.get("language")
            if language not in SUPPORTED_LANGUAGES:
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
                if duration and end > duration:
                    raise ProjectValidationError("cue_exceeds_project_duration")
                cue_text = cue.get("text")
                if not isinstance(cue_text, str) or len(cue_text) > 2000:
                    raise ProjectValidationError("cue_text_must_be_string_within_limit")
                if not cue_text.strip():
                    raise ProjectValidationError("cue_text_must_not_be_empty")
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
            clip_duration_ms = round((source_out - source_in) / rate)
            timeline_end = timeline_start + clip_duration_ms
            if duration and timeline_end > duration:
                raise ProjectValidationError("clip_exceeds_project_duration")
            transition_in = _integer(clip.get("transition_in_ms", 0), "transition_in_ms")
            transition_out = _integer(clip.get("transition_out_ms", 0), "transition_out_ms")
            if transition_in > MAX_CLIP_TRANSITION_MS or transition_out > MAX_CLIP_TRANSITION_MS:
                raise ProjectValidationError("clip_transition_exceeds_limit")
            if transition_in > clip_duration_ms or transition_out > clip_duration_ms:
                raise ProjectValidationError("clip_transition_exceeds_clip_duration")
            keyframes = clip.get("keyframes", [])
            if not isinstance(keyframes, list) or len(keyframes) > MAX_CLIP_KEYFRAMES:
                raise ProjectValidationError("clip_keyframes_exceed_limit")
            if keyframes and kind not in {"video", "image"}:
                raise ProjectValidationError("keyframes_only_supported_for_visual_clips")
            previous_keyframe_ms = -1
            for keyframe in keyframes:
                if not isinstance(keyframe, dict):
                    raise ProjectValidationError("clip_keyframe_must_be_object")
                keyframe_ms = _integer(keyframe.get("time_ms"), "keyframe_time_ms")
                if keyframe_ms > clip_duration_ms or keyframe_ms <= previous_keyframe_ms:
                    raise ProjectValidationError("clip_keyframe_time_invalid")
                previous_keyframe_ms = keyframe_ms
                scale = keyframe.get("scale", 1.0)
                if (
                    isinstance(scale, bool)
                    or not isinstance(scale, (int, float))
                    or not 0.8 <= scale <= 1.5
                ):
                    raise ProjectValidationError("clip_keyframe_scale_out_of_range")
                for axis in ("x", "y"):
                    coordinate = keyframe.get(axis, 0.5)
                    if (
                        isinstance(coordinate, bool)
                        or not isinstance(coordinate, (int, float))
                        or not 0 <= coordinate <= 1
                    ):
                        raise ProjectValidationError("clip_keyframe_position_out_of_range")

    variants = document.get("language_variants", ["ko"])
    if not isinstance(variants, list) or any(not isinstance(item, str) or item not in SUPPORTED_LANGUAGES for item in variants) or len(set(variants)) != len(variants):
        raise ProjectValidationError("unsupported_project_language_variant")
    render_language = document.get("render_language")
    if render_language is not None and render_language not in SUPPORTED_LANGUAGES:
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
    elif action == "transition":
        clip["transition_in_ms"] = _integer(
            command.get("transition_in_ms", clip.get("transition_in_ms", 0)),
            "transition_in_ms",
        )
        clip["transition_out_ms"] = _integer(
            command.get("transition_out_ms", clip.get("transition_out_ms", 0)),
            "transition_out_ms",
        )
    elif action == "keyframes":
        keyframes = command.get("keyframes")
        if not isinstance(keyframes, list):
            raise ProjectValidationError("clip_keyframes_must_be_array")
        clip["keyframes"] = deepcopy(keyframes)
    elif action == "delete":
        clips.pop(clip_index)
    elif action == "split":
        split_at = _integer(command.get("source_at_ms"), "source_at_ms", minimum=1)
        if not clip["source_in_ms"] < split_at < clip["source_out_ms"]:
            raise ProjectValidationError("split_point_outside_clip")
        right = deepcopy(clip)
        right["id"] = _identifier(command.get("new_clip_id"), "new_clip_id")
        if any(item["id"] == right["id"] for item in clips):
            raise ProjectValidationError("duplicate_project_element_id")
        split_local_ms = round((split_at - clip["source_in_ms"]) / clip.get("rate", 1.0))
        original_keyframes = clip.get("keyframes", [])
        if original_keyframes:
            # Keyframe times are relative to the clip's visible source-in point.
            # Keep the boundary keyframe on both sides so the visual state is
            # continuous at the cut; rebase right-side times to the new clip.
            clip["keyframes"] = [
                deepcopy(item) for item in original_keyframes
                if item["time_ms"] <= split_local_ms
            ]
            right["keyframes"] = [
                {**deepcopy(item), "time_ms": item["time_ms"] - split_local_ms}
                for item in original_keyframes
                if item["time_ms"] >= split_local_ms
            ]

        # Preserve only the two outer fades. A cut must not introduce a fade
        # at the newly-created internal edit point.
        left_transition_in = clip.get("transition_in_ms", 0)
        right_transition_out = clip.get("transition_out_ms", 0)
        clip["transition_out_ms"] = 0
        right["transition_in_ms"] = 0
        clip["source_out_ms"] = split_at
        right["source_in_ms"] = split_at
        right["timeline_start_ms"] = clip["timeline_start_ms"] + split_local_ms
        clips.insert(clip_index + 1, right)
    else:
        raise ProjectValidationError("unsupported_timeline_command")

    return validate_project_document(project)
