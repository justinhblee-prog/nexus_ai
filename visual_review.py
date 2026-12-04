"""Create a deterministic contact sheet for human review of generated Shorts."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def _resolve_ffmpeg(binary=None):
    if binary:
        return binary
    try:
        import imageio_ffmpeg

        candidate = imageio_ffmpeg.get_ffmpeg_exe()
        if candidate and os.path.isfile(candidate):
            return candidate
    except (ImportError, OSError, RuntimeError):
        pass
    return shutil.which("ffmpeg")


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _probe_duration(path, ffprobe_bin="ffprobe", timeout=30):
    command = [
        ffprobe_bin,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(path),
    ]
    try:
        probe = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
    except FileNotFoundError as exc:
        raise RuntimeError("ffprobe_not_installed") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("ffprobe_timeout") from exc
    if probe.returncode != 0:
        raise RuntimeError("ffprobe_failed")
    try:
        duration = float((json.loads(probe.stdout or "{}").get("format") or {}).get("duration", 0))
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise RuntimeError("ffprobe_invalid_duration") from exc
    if not 1.0 <= duration <= 180.0:
        raise RuntimeError("video_duration_out_of_range")
    return duration


def _analyze_frame_continuity(frame_paths, image_module=None):
    """Return advisory adjacent-sample visual deltas; never auto-reject a video."""
    if image_module is None:
        from PIL import Image as image_module
    from PIL import ImageStat

    samples = []
    for index, frame_path in enumerate(frame_paths):
        with image_module.open(frame_path) as source:
            frame = source.convert("RGB")
            gray = frame.convert("L")
            resized = gray.resize((9, 8))
            pixels = list(resized.getdata())
            bits = 0
            for row in range(8):
                for column in range(8):
                    offset = row * 9 + column
                    bits = (bits << 1) | int(pixels[offset] > pixels[offset + 1])
            samples.append(
                {
                    "sample_index": index,
                    "dhash": f"{bits:016x}",
                    "mean_luminance": round(ImageStat.Stat(gray).mean[0], 2),
                    "size": list(frame.size),
                }
            )

    transitions = []
    warnings = []
    for previous, current in zip(samples, samples[1:]):
        distance = (int(previous["dhash"], 16) ^ int(current["dhash"], 16)).bit_count()
        luminance_delta = round(abs(current["mean_luminance"] - previous["mean_luminance"]), 2)
        transition = {
            "from_sample": previous["sample_index"],
            "to_sample": current["sample_index"],
            "dhash_distance": distance,
            "mean_luminance_delta": luminance_delta,
        }
        transitions.append(transition)
        if distance <= 1 and luminance_delta <= 5.0:
            warnings.append("adjacent_samples_visually_near_identical_review_freeze")
        elif distance >= 40 or luminance_delta >= 40.0:
            warnings.append("large_adjacent_visual_change_review_transition")

    return {
        "method": "64-bit_difference_hash_and_mean_grayscale_luminance",
        "sample_count": len(samples),
        "samples": samples,
        "transitions": transitions,
        "warnings": sorted(set(warnings)),
        "scope": "Advisory sampled-frame comparison; not semantic continuity or freeze approval.",
    }


def generate_contact_sheet(
    video_path,
    output_path,
    sample_count=9,
    columns=3,
    frame_width=360,
    frame_height=640,
    ffmpeg_bin=None,
    ffprobe_bin="ffprobe",
    timeout=30,
):
    """Extract evenly spaced frames and write a PNG sheet plus provenance JSON."""
    source = Path(video_path)
    destination = Path(output_path)
    if not source.is_file() or source.stat().st_size <= 1024:
        raise ValueError("video_file_missing_or_too_small")
    if not 1 <= int(sample_count) <= 25:
        raise ValueError("sample_count_must_be_1_to_25")
    if not 1 <= int(columns) <= 5:
        raise ValueError("columns_must_be_1_to_5")
    if not 120 <= int(frame_width) <= 720 or not 120 <= int(frame_height) <= 1280:
        raise ValueError("frame_dimensions_out_of_range")
    binary = _resolve_ffmpeg(ffmpeg_bin)
    if not binary:
        raise RuntimeError("ffmpeg_not_installed")

    before = source.stat()
    source_digest = _sha256(source)
    duration = _probe_duration(source, ffprobe_bin=ffprobe_bin, timeout=timeout)
    timestamps = [round(duration * (index + 1) / (sample_count + 1), 3) for index in range(sample_count)]

    from PIL import Image

    padding = 8
    rows = (sample_count + columns - 1) // columns
    sheet_width = columns * frame_width + (columns + 1) * padding
    sheet_height = rows * frame_height + (rows + 1) * padding
    sheet = Image.new("RGB", (sheet_width, sheet_height), (12, 16, 24))
    destination.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="nexus-visual-review-") as temp_dir:
        frame_paths = []
        for index, timestamp in enumerate(timestamps):
            frame_path = Path(temp_dir) / f"frame-{index:02d}.png"
            command = [
                binary,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-ss",
                str(timestamp),
                "-i",
                str(source),
                "-frames:v",
                "1",
                "-vf",
                f"scale={frame_width}:{frame_height}:force_original_aspect_ratio=decrease,"
                f"pad={frame_width}:{frame_height}:(ow-iw)/2:(oh-ih)/2",
                str(frame_path),
            ]
            try:
                result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError(f"frame_extraction_timeout_{index + 1}") from exc
            if result.returncode != 0 or not frame_path.is_file():
                raise RuntimeError(f"frame_extraction_failed_{index + 1}")
            frame_paths.append(frame_path)

        for index, frame_path in enumerate(frame_paths):
            with Image.open(frame_path) as frame:
                frame = frame.convert("RGB")
                if frame.size != (frame_width, frame_height):
                    raise RuntimeError(f"frame_dimensions_invalid_{index + 1}")
                x = padding + (index % columns) * (frame_width + padding)
                y = padding + (index // columns) * (frame_height + padding)
                sheet.paste(frame, (x, y))
        continuity = _analyze_frame_continuity(frame_paths, Image)

    after = source.stat()
    if before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns or before.st_ino != after.st_ino:
        raise RuntimeError("video_file_changed_during_visual_review")

    final_digest = _sha256(source)
    if final_digest != source_digest:
        raise RuntimeError("video_file_changed_during_visual_review")

    manifest = {
        "source_file": source.name,
        "source_sha256": final_digest,
        "source_duration_seconds": round(duration, 3),
        "sample_count": sample_count,
        "sample_timestamps_seconds": timestamps,
        "frame_size": [frame_width, frame_height],
        "columns": columns,
        "rows": rows,
        "contact_sheet_size": [sheet_width, sheet_height],
        "visual_continuity_diagnostics": continuity,
        "review_scope": "Human visual review aid only; not an automated quality approval.",
    }
    temporary_png = destination.with_name(destination.stem + ".tmp" + destination.suffix)
    temporary_json = destination.with_suffix(".json")
    temporary_manifest = temporary_json.with_name(temporary_json.stem + ".tmp.json")
    try:
        sheet.save(temporary_png, format="PNG")
        temporary_manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporary_png, destination)
        os.replace(temporary_manifest, temporary_json)
    finally:
        for temporary in (temporary_png, temporary_manifest):
            if temporary.exists():
                temporary.unlink()
    return {
        "ok": True,
        "contact_sheet": str(destination),
        "manifest": str(temporary_json),
        **manifest,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", help="Input MP4 to sample")
    parser.add_argument("--output", help="Output PNG path")
    parser.add_argument("--samples", type=int, default=9)
    parser.add_argument("--columns", type=int, default=3)
    parser.add_argument("--ffmpeg", default=None)
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args()
    output = args.output or str(Path("output/visual-review") / f"{Path(args.video).stem}-contact-sheet.png")
    try:
        result = generate_contact_sheet(
            args.video,
            output,
            sample_count=args.samples,
            columns=args.columns,
            ffmpeg_bin=args.ffmpeg,
            ffprobe_bin=args.ffprobe,
            timeout=args.timeout,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
