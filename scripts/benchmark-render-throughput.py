"""Opt-in local synthetic render benchmark for the NEXUS 30-output target.

This does not publish or upload media. Run on the target Windows/NVIDIA machine:
python scripts/benchmark-render-throughput.py --execute --count 30
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import shutil
import statistics
import subprocess
import tempfile
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from video_encoding import select_video_encoder
from video_qa import validate_video


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int(round((len(ordered) - 1) * fraction))))
    return round(ordered[index], 3)


def run_benchmark(count=30, duration=3, output_dir="output/engine-benchmark", encoder="auto", timeout=180, execute=False, workers=1):
    if not 1 <= count <= 100:
        raise ValueError("count must be between 1 and 100")
    if not 1 <= duration <= 30:
        raise ValueError("duration must be between 1 and 30 seconds")
    if not 10 <= timeout <= 1800:
        raise ValueError("timeout must be between 10 and 1800 seconds")
    if not 1 <= workers <= 8:
        raise ValueError("workers must be between 1 and 8")
    if not execute:
        return {"mode": "dry-run", "target_outputs": count, "clip_duration_seconds": duration, "encoder_requested": encoder, "workers": workers, "execution_required": True, "command": f"python scripts/benchmark-render-throughput.py --execute --count {count} --workers {workers}"}

    ffmpeg = None
    try:
        import imageio_ffmpeg

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, OSError, RuntimeError):
        ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is unavailable; install project dependencies first")
    selected = select_video_encoder(encoder, ffmpeg_binary=ffmpeg)
    destination = Path(output_dir).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    # Each invocation gets an isolated directory. Never overwrite or delete
    # media/reports from an earlier benchmark run.
    run_destination = Path(tempfile.mkdtemp(prefix="run-", dir=destination))
    def render_one(index):
        output = run_destination / f"synthetic_{index + 1:03d}.mp4"
        if output.exists():
            output.unlink()
        command = [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", f"testsrc2=size=1080x1920:rate=24:duration={duration}",
            "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-t", str(duration), "-c:v", selected, "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest", str(output),
        ]
        started = time.perf_counter()
        error = ""
        try:
            proc = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
            if proc.returncode != 0:
                error = (proc.stderr or "ffmpeg_failed")[-1200:]
        except subprocess.TimeoutExpired:
            error = f"ffmpeg_timeout_after_{timeout}s"
        except OSError as exc:
            error = f"ffmpeg_launch_failed:{type(exc).__name__}:{exc}"
        elapsed = time.perf_counter() - started
        qa = {"ok": False, "errors": [error], "metadata": {}}
        if not error:
            try:
                qa = validate_video(str(output))
            except Exception as exc:
                error = f"video_qa_failed:{type(exc).__name__}:{exc}"
                qa = {"ok": False, "errors": [error], "metadata": {}}
        ok = not error and qa.get("ok", False)
        if not ok:
            error = error or ",".join(qa.get("errors", []))
            # Do not leave incomplete synthetic media looking like a usable result.
            if output.exists():
                output.unlink()
        return {
            "index": index + 1,
            "ok": ok,
            "elapsed_seconds": round(elapsed, 3),
            "size_bytes": output.stat().st_size if ok and output.exists() else 0,
            "qa_errors": qa.get("errors", []),
            "metadata": qa.get("metadata", {}),
            **({"error": error} if not ok else {}),
        }

    wall_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="nexus-render-bench") as pool:
        records = list(pool.map(render_one, range(count)))
    timings = [record["elapsed_seconds"] for record in records if record["ok"]]
    wall = time.perf_counter() - wall_start
    successful = len(timings)
    report = {
        "mode": "executed",
        "target_outputs": count,
        "successful_outputs": successful,
        "failed_outputs": count - successful,
        "requested_encoder": encoder,
        "selected_encoder": selected,
        "workers": workers,
        "clip_duration_seconds": duration,
        "total_wall_seconds": round(wall, 3),
        "outputs_per_hour_at_observed_rate": round(successful * 3600 / wall, 2) if wall else None,
        "latency_seconds": {"mean": round(statistics.mean(timings), 3) if timings else None, "p50": percentile(timings, 0.50), "p95": percentile(timings, 0.95), "max": round(max(timings), 3) if timings else None},
        "records": records,
        "note": "Synthetic render benchmark only; excludes Ollama, TTS, asset generation, platform adaptation, and upload.",
    }
    report_path = run_destination / "benchmark-report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    report["report_path"] = str(report_path)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="actually render synthetic videos")
    parser.add_argument("--count", type=int, default=30)
    parser.add_argument("--duration", type=int, default=3)
    parser.add_argument("--encoder", choices=("auto", "libx264", "h264_nvenc"), default="auto")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--workers", type=int, default=1, help="parallel synthetic render workers (1-8)")
    parser.add_argument("--output-dir", default="output/engine-benchmark")
    args = parser.parse_args()
    try:
        result = run_benchmark(args.count, args.duration, args.output_dir, args.encoder, args.timeout, args.execute, args.workers)
    except (ValueError, RuntimeError, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("mode") == "dry-run" or result.get("failed_outputs", 0) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
