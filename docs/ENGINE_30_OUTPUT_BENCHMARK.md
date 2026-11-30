# NEXUS local 30-output render benchmark

The benchmark is an opt-in, synthetic FFmpeg render test. It creates local test-pattern MP4s only; it never uploads, publishes, or contacts a social platform.

## Safe preview

From the repository root:

```powershell
python scripts/benchmark-render-throughput.py
```

This is a dry-run and does not create media.

## Execute on the target Windows machine

Install the project Python requirements and a full FFmpeg distribution that exposes both `ffmpeg` and `ffprobe` on PATH. For NVIDIA testing, install a supported NVIDIA driver and use an FFmpeg build with `h264_nvenc`.

```powershell
python scripts/benchmark-render-throughput.py --execute --count 30 --encoder auto
```

Use `--encoder h264_nvenc` to require NVENC (the run fails closed if unavailable), or `--encoder libx264` to measure CPU encoding. The default `auto` selects NVENC when the exact MoviePy/imageio FFmpeg binary exposes it.

The script generates 30 synthetic 1080x1920 H.264/AAC clips, validates each with ffprobe, and writes `output/engine-benchmark/benchmark-report.json`. It reports successful/failed outputs, per-output mean/p50/p95/max render latency, total elapsed time, and observed outputs/hour. Count is bounded to 1–100, duration to 1–30 seconds, and per-output timeout to 10–1800 seconds.

## Interpreting results

This isolates FFmpeg encoding and basic artifact integrity. It is not the complete content-production benchmark: it excludes local Ollama generation, TTS, image creation, subtitles, platform-specific re-editing, approval, and uploads. Do not extrapolate synthetic throughput into a guaranteed 30-post daily capacity. Run the full end-to-end workload separately on the actual machine, with the intended concurrency and thermal/power conditions, before accepting the 30-output target.

No real account, API, or publishing credential is needed for this benchmark.
