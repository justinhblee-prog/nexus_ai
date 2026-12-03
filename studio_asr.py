"""Optional local WhisperX transcription adapter; never imported by hosted serverless routes."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

SUPPORTED_ASR_LANGUAGES = frozenset({"ko", "en", "ja"})
SUPPORTED_MODEL_SIZES = frozenset({"tiny", "base", "small", "medium", "large-v3"})


class StudioASRError(RuntimeError):
    pass


def _runtime_device(device: str, compute_type: str | None):
    if device != "auto":
        return device, compute_type or ("float16" if device == "cuda" else "int8")
    try:
        import torch
        if torch.cuda.is_available():
            return "cuda", compute_type or "float16"
    except Exception:
        pass
    return "cpu", compute_type or "int8"


def transcribe_with_whisperx(
    audio_path: str,
    *,
    language: str = "ko",
    model_size: str = "base",
    device: str = "auto",
    compute_type: str | None = None,
    whisperx_module: Any = None,
) -> dict[str, Any]:
    """Return aligned timed cues. Alignment gracefully falls back to ASR segment times."""
    if language not in SUPPORTED_ASR_LANGUAGES:
        raise StudioASRError("unsupported_asr_language")
    if model_size not in SUPPORTED_MODEL_SIZES:
        raise StudioASRError("unsupported_asr_model_size")
    path = Path(audio_path)
    if not path.is_file():
        raise StudioASRError("asr_audio_file_not_found")

    if whisperx_module is None:
        try:
            import whisperx as whisperx_module
        except ImportError as exc:
            raise StudioASRError(
                "WhisperX is not installed. Install the optional local ASR requirements."
            ) from exc

    selected_device, selected_compute = _runtime_device(device, compute_type)
    try:
        audio = whisperx_module.load_audio(str(path))
        model = whisperx_module.load_model(
            model_size,
            selected_device,
            compute_type=selected_compute,
            language=language,
        )
        result = model.transcribe(audio, batch_size=8, language=language)
    except Exception as exc:
        raise StudioASRError(f"whisperx_transcription_failed:{type(exc).__name__}") from exc

    detected_language = str(result.get("language") or language)
    segments = result.get("segments") or []
    aligned_segments = segments
    alignment_used = False
    try:
        align_model, metadata = whisperx_module.load_align_model(
            language_code=detected_language,
            device=selected_device,
        )
        aligned = whisperx_module.align(
            segments,
            align_model,
            metadata,
            audio,
            selected_device,
            return_char_alignments=False,
        )
        aligned_segments = aligned.get("segments") or segments
        alignment_used = bool(aligned_segments)
    except Exception:
        # Some language/model pairs do not ship a compatible aligner.
        aligned_segments = segments

    cues = []
    for segment in aligned_segments:
        try:
            start_ms = max(0, round(float(segment.get("start")) * 1000))
            end_ms = round(float(segment.get("end")) * 1000)
        except (TypeError, ValueError):
            continue
        text = str(segment.get("text") or "").strip()
        if end_ms <= start_ms or not text:
            continue
        cues.append({
            "id": f"asr-{len(cues) + 1:06d}",
            "language": detected_language if detected_language in SUPPORTED_ASR_LANGUAGES else language,
            "start_ms": start_ms,
            "end_ms": end_ms,
            "text": text,
        })

    if not cues:
        raise StudioASRError("whisperx_returned_no_timed_transcript")
    return {
        "language": detected_language,
        "model": model_size,
        "device": selected_device,
        "alignment_used": alignment_used,
        "cues": cues,
    }
