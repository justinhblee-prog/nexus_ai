"""Explicit local acceptance benchmark for the optional Qwen3-TTS worker.

This script may download model weights on first use. Pass --allow-model-download
only after reviewing the model size and choosing the local device.
"""
from __future__ import annotations

import argparse
import json
import os
import time
import wave
from pathlib import Path
import sys

# Support direct execution from any working directory without requiring installation.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from studio_tts import DEFAULT_MODEL_ID, DEFAULT_SPEAKERS, _resolve_device, diagnose_tts_runtime, synthesize_qwen3_tts

SAMPLES = {
    "ko": "안녕하세요. 넥서스 스튜디오 로컬 음성 생성 품질을 확인합니다.",
    "en": "Hello. This is a local NEXUS Studio speech generation quality check.",
    "ja": "こんにちは。NEXUS Studioのローカル音声生成を確認しています。",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--diagnose-only", action="store_true",\n                        help="inspect Python/PyTorch/CUDA/Qwen readiness without downloading weights or running inference")\n    parser.add_argument("--allow-model-download", action="store_true")
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    parser.add_argument("--model", default=None)
    parser.add_argument("--output-dir", type=Path, default=Path("output/local-tts-smoke"))
    parser.add_argument("--languages", nargs="+", choices=("ko", "en", "ja"), default=["ko", "en", "ja"])
    args = parser.parse_args()

    if args.diagnose_only:
        print(json.dumps(
            diagnose_tts_runtime(requested_device=args.device),
            ensure_ascii=False,
            indent=2,
        ))
        return 0

    if not args.allow_model_download:
        parser.error("Pass --allow-model-download to explicitly permit first-run model downloads.")

    # Capture the selected device before model loading/generation changes free VRAM.
    # Re-resolving after synthesis can report CPU even when the loaded model ran on CUDA.
    selected_device = "cpu"
    cuda_available = None
    cuda_device_name = None
    try:
        import torch
        cuda_available = bool(torch.cuda.is_available())
        if cuda_available:
            selected_device, _selected_dtype = _resolve_device(torch, args.device)
            cuda_device_name = torch.cuda.get_device_name(0)
    except ImportError:
        torch = None

    args.output_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for language in args.languages:
        started = time.perf_counter()
        synthesize_qwen3_tts(
            SAMPLES[language],
            language=language,
            speaker=DEFAULT_SPEAKERS[language],
            device=args.device,
            model_id=args.model,
        )
        first_elapsed = time.perf_counter() - started
        started = time.perf_counter()
        generated = synthesize_qwen3_tts(
            SAMPLES[language],
            language=language,
            speaker=DEFAULT_SPEAKERS[language],
            device=args.device,
            model_id=args.model,
        )
        repeat_elapsed = time.perf_counter() - started
        output = args.output_dir / f"qwen3-tts-{language}.wav"
        output.write_bytes(generated["audio"])
        with wave.open(str(output), "rb") as wav:
            frames = wav.getnframes()
            sample_rate = wav.getframerate()
            channels = wav.getnchannels()
            sample_width = wav.getsampwidth()
        if channels != 1 or sample_width != 2 or frames <= 0 or sample_rate <= 0:
            raise RuntimeError(f"Invalid WAV output for {language}: {output}")

        results.append({
            "language": language,
            "speaker": generated["speaker"],
            "model": generated["model"],
            "device_requested": args.device,
            "first_generation_seconds": round(first_elapsed, 3),
            "repeat_generation_seconds": round(repeat_elapsed, 3),
            "sample_rate": sample_rate,
            "duration_seconds": round(frames / sample_rate, 3),
            "channels": channels,
            "sample_width_bytes": sample_width,
            "file": str(output),
            "file_bytes": output.stat().st_size,
        })
        print(f"{language}: first {first_elapsed:.2f}s / repeat {repeat_elapsed:.2f}s, {frames / sample_rate:.2f}s audio -> {output}")

    if cuda_available:
        try:
            free_bytes, total_bytes = torch.cuda.mem_get_info(0)
            free_memory_mb = round(free_bytes / 1024**2, 1)
            total_memory_mb = round(total_bytes / 1024**2, 1)
        except Exception:
            free_memory_mb = None
            total_memory_mb = None
        try:
            minimum_free_vram_mb = int(os.getenv("NEXUS_QWEN_TTS_MIN_FREE_VRAM_MB", "4096"))
        except ValueError:
            minimum_free_vram_mb = 4096
        results_meta = {
            "cuda_available": True,
            "cuda_device": cuda_device_name,
            "device_selected": selected_device,
            "free_cuda_memory_mb_after_generation": free_memory_mb,
            "total_cuda_memory_mb": total_memory_mb,
            "minimum_free_vram_mb_for_auto": minimum_free_vram_mb,
            "peak_cuda_memory_allocated_mb": round(torch.cuda.max_memory_allocated(0) / 1024**2, 1),
            "peak_cuda_memory_reserved_mb": round(torch.cuda.max_memory_reserved(0) / 1024**2, 1),
        }
    elif cuda_available is False:
        results_meta = {"cuda_available": False, "device_selected": "cpu"}
    else:
        results_meta = {"cuda_available": None, "device_selected": selected_device}

    report = {
        "engine": "Qwen3-TTS",
        "model": args.model or os.getenv("NEXUS_QWEN_TTS_MODEL", DEFAULT_MODEL_ID),
        "results": results,
        "runtime": results_meta,
        "note": "First generation includes model load time when weights were not cached; repeat generation measures a warm in-process call.",
    }
    report_path = args.output_dir / "benchmark-report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
