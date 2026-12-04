"""Optional local Qwen3-TTS adapter. Kept outside hosted/serverless dependencies."""
from __future__ import annotations

import io
import math
import os
import struct
import wave
from functools import lru_cache
from typing import Any

DEFAULT_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice"
SUPPORTED_LANGUAGES = {"ko": "Korean", "en": "English", "ja": "Japanese"}
DEFAULT_SPEAKERS = {"ko": "Sohee", "en": "Ryan", "ja": "Ono_Anna"}
SUPPORTED_SPEAKERS = {
    "ko": frozenset({"Sohee"}),
    "en": frozenset({"Ryan", "Aiden"}),
    "ja": frozenset({"Ono_Anna"}),
}
MAX_TEXT_CHARS = 450
MAX_AUDIO_SECONDS = 60


class StudioTTSError(RuntimeError):
    pass


def _minimum_free_vram_bytes() -> int:
    """Return the auto-mode CUDA safety threshold (default: 4 GiB)."""
    raw_value = os.getenv("NEXUS_QWEN_TTS_MIN_FREE_VRAM_MB", "4096")
    try:
        megabytes = int(raw_value)
    except (TypeError, ValueError):
        megabytes = 4096
    # Keep configuration bounded and prevent accidental zero/negative thresholds.
    megabytes = min(32768, max(512, megabytes))
    return megabytes * 1024 * 1024


def diagnose_tts_runtime(torch_module: Any = None, requested_device: str = "auto") -> dict[str, Any]:
    """Inspect optional local TTS readiness without loading weights or running inference."""
    import importlib.util

    report: dict[str, Any] = {
        "model_weights_loaded": qwen_model_loaded(),
        "qwen_tts_installed": importlib.util.find_spec("qwen_tts") is not None,
        "torch_installed": False,
        "cuda_available": None,
        "cuda_device_name": None,
        "cuda_free_memory_mb": None,
        "cuda_total_memory_mb": None,
        "requested_device": requested_device,
        "selected_device": None,
        "selection_error": None,
        "minimum_free_vram_mb_for_auto": _minimum_free_vram_bytes() // (1024 * 1024),
        "inference_performed": False,
        "model_download_performed": False,
    }
    if torch_module is None:
        try:
            import torch as torch_module
        except ImportError:
            return report
    report["torch_installed"] = True
    try:
        report["cuda_available"] = bool(torch_module.cuda.is_available())
        if report["cuda_available"]:
            try:
                report["cuda_device_name"] = torch_module.cuda.get_device_name(0)
            except Exception:
                report["cuda_device_name"] = None
            try:
                free_bytes, total_bytes = torch_module.cuda.mem_get_info(0)
                report["cuda_free_memory_mb"] = round(int(free_bytes) / 1024**2, 1)
                report["cuda_total_memory_mb"] = round(int(total_bytes) / 1024**2, 1)
            except Exception:
                pass
        selected, _dtype = _resolve_device(torch_module, requested_device)
        report["selected_device"] = selected
    except StudioTTSError as exc:
        report["selection_error"] = str(exc)
    except Exception as exc:
        report["selection_error"] = f"tts_runtime_diagnostic_failed:{type(exc).__name__}"
    return report


def _resolve_device(torch_module: Any, requested: str) -> tuple[str, Any]:
    if requested not in {"auto", "cuda", "cpu"}:
        raise StudioTTSError("unsupported_tts_device")
    cuda_available = bool(torch_module.cuda.is_available())
    if requested == "cuda" and not cuda_available:
        raise StudioTTSError("tts_cuda_unavailable")
    if requested == "cpu" or not cuda_available:
        return "cpu", torch_module.float32

    if requested == "auto":
        try:
            free_bytes, _total_bytes = torch_module.cuda.mem_get_info(0)
            if int(free_bytes) < _minimum_free_vram_bytes():
                return "cpu", torch_module.float32
        except Exception:
            # An unreliable VRAM query must not cause an automatic CUDA OOM.
            return "cpu", torch_module.float32

    try:
        bf16_supported = bool(torch_module.cuda.is_bf16_supported())
    except Exception:
        bf16_supported = False
    return "cuda:0", torch_module.bfloat16 if bf16_supported else torch_module.float16


@lru_cache(maxsize=1)
def _load_qwen_model(model_id: str, requested_device: str):
    try:
        import torch
        from qwen_tts import Qwen3TTSModel
    except ImportError as exc:
        raise StudioTTSError(
            "Qwen3-TTS is not installed in the optional local TTS environment."
        ) from exc
    device, dtype = _resolve_device(torch, requested_device)
    try:
        return Qwen3TTSModel.from_pretrained(
            model_id,
            device_map=device,
            dtype=dtype,
        )
    except Exception as exc:
        raise StudioTTSError(f"qwen_tts_model_load_failed:{type(exc).__name__}") from exc


def _flatten_samples(value: Any) -> list[float]:
    if hasattr(value, "reshape"):
        value = value.reshape(-1)
    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, (list, tuple)):
        result: list[float] = []
        for item in value:
            if isinstance(item, (list, tuple)) or hasattr(item, "tolist"):
                result.extend(_flatten_samples(item))
            else:
                try:
                    result.append(float(item))
                except (TypeError, ValueError) as exc:
                    raise StudioTTSError("qwen_tts_invalid_audio_samples") from exc
        return result
    try:
        return [float(value)]
    except (TypeError, ValueError) as exc:
        raise StudioTTSError("qwen_tts_invalid_audio_samples") from exc


def _wav_bytes(samples: Any, sample_rate: int) -> bytes:
    if not isinstance(sample_rate, int) or not 8000 <= sample_rate <= 96000:
        raise StudioTTSError("qwen_tts_invalid_sample_rate")
    flattened = _flatten_samples(samples)
    if not flattened:
        raise StudioTTSError("qwen_tts_returned_empty_audio")
    if len(flattened) / sample_rate > MAX_AUDIO_SECONDS:
        raise StudioTTSError("qwen_tts_audio_exceeds_60_seconds")
    pcm = bytearray()
    for sample in flattened:
        if not math.isfinite(sample):
            raise StudioTTSError("qwen_tts_invalid_audio_samples")
        bounded = max(-1.0, min(1.0, sample))
        pcm.extend(struct.pack("<h", int(round(bounded * 32767))))
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(bytes(pcm))
    return output.getvalue()


def synthesize_qwen3_tts(
    text: str,
    *,
    language: str,
    speaker: str | None = None,
    device: str | None = None,
    model_id: str | None = None,
    model: Any = None,
) -> dict[str, Any]:
    """Generate one bounded mono WAV segment using a built-in, non-cloned voice."""
    if language not in SUPPORTED_LANGUAGES:
        raise StudioTTSError("unsupported_tts_language")
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT_CHARS:
        raise StudioTTSError("tts_text_must_be_between_1_and_450_characters")
    selected_speaker = speaker or DEFAULT_SPEAKERS[language]
    if selected_speaker not in SUPPORTED_SPEAKERS[language]:
        raise StudioTTSError("unsupported_tts_speaker")
    selected_model_id = model_id or os.getenv("NEXUS_QWEN_TTS_MODEL", DEFAULT_MODEL_ID)
    selected_device = device or os.getenv("NEXUS_QWEN_TTS_DEVICE", "auto")
    engine = model if model is not None else _load_qwen_model(selected_model_id, selected_device)
    try:
        wavs, sample_rate = engine.generate_custom_voice(
            text=text,
            language=SUPPORTED_LANGUAGES[language],
            speaker=selected_speaker,
        )
        if not isinstance(wavs, (list, tuple)) or not wavs:
            raise StudioTTSError("qwen_tts_returned_no_audio")
        audio = _wav_bytes(wavs[0], int(sample_rate))
    except StudioTTSError:
        raise
    except Exception as exc:
        raise StudioTTSError(f"qwen_tts_generation_failed:{type(exc).__name__}") from exc
    return {
        "audio": audio,
        "content_type": "audio/wav",
        "sample_rate": int(sample_rate),
        "language": language,
        "speaker": selected_speaker,
        "model": selected_model_id,
    }


def qwen_model_loaded() -> bool:
    return _load_qwen_model.cache_info().currsize > 0
