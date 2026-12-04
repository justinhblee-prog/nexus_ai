"""Local-only CLI for optional WhisperX subtitle transcription."""

from __future__ import annotations

import argparse
from pathlib import Path

from studio_asr import StudioASRError, transcribe_with_whisperx
from subtitle_formats import export_subtitles


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Create timed NEXUS SRT/WebVTT subtitles with local WhisperX.")
    parser.add_argument("--input", required=True, help="Local audio/video file path")
    parser.add_argument("--language", choices=("ko", "en", "ja"), default="ko")
    parser.add_argument("--model", choices=("tiny", "base", "small", "medium", "large-v3"), default="base")
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    parser.add_argument("--compute-type", default=None)
    parser.add_argument("--format", choices=("srt", "vtt"), default="vtt")
    parser.add_argument("--output", default=None)
    args = parser.parse_args(argv)

    source = Path(args.input)
    destination = Path(args.output) if args.output else source.with_suffix("." + args.format)
    try:
        result = transcribe_with_whisperx(
            str(source),
            language=args.language,
            model_size=args.model,
            device=args.device,
            compute_type=args.compute_type,
        )
        destination.write_text(
            export_subtitles(result["cues"], format=args.format),
            encoding="utf-8",
        )
    except (StudioASRError, OSError) as exc:
        parser.exit(2, f"NEXUS ASR: {exc}\n")

    print(
        f"Created {destination} with {len(result['cues'])} timed cues "
        f"({result['language']}, {result['model']}, {result['device']}, "
        f"alignment={'yes' if result['alignment_used'] else 'segment-times'})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
