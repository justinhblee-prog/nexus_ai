"""Local-only 30-output daily production acceptance benchmark.

Dry-run is the default. Pass --execute to call the configured local Ollama model,
render MP4 files, transcode platform profiles, and run ffprobe QA. This script
never creates queue rows, contacts social publishing APIs, or publishes content.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import statistics
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
import sys

# Executing this file directly sets sys.path[0] to scripts/, not the repository root.
_REPO_ROOT = str(Path(__file__).resolve().parents[1])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from production_plan import allocate_platform_targets, build_daily_production_plan

DEFAULT_PLATFORMS = ("youtube", "tiktok", "instagram", "facebook", "linkedin")


def build_benchmark_plan(platform_ids=DEFAULT_PLATFORMS, total_target=30, minimum_per_platform=5):
    plan = build_daily_production_plan(
        platform_ids, total_target=total_target, minimum_per_site=minimum_per_platform
    )
    allocations = allocate_platform_targets(plan["site_targets"], plan["original_content_count"])
    outputs = []
    for index, targets in enumerate(allocations):
        for target_index, platform_id in enumerate(targets):
            outputs.append({
                "master_index": index,
                "platform_id": platform_id,
                "output_role": "original" if target_index == 0 else "adaptation",
            })
    if len(outputs) != plan["daily_target"]:
        raise RuntimeError("daily_plan_output_count_mismatch")
    return {
        "plan": plan,
        "outputs": outputs,
        "output_count": len(outputs),
        "per_platform": {
            platform: sum(item["platform_id"] == platform for item in outputs)
            for platform in platform_ids
        },
    }


def _percentile(values, percentile):
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * percentile)))
    return round(ordered[index], 3)


def _create_artifact_directory(path):
    """Create a new output directory without reusing or overwriting prior runs."""
    output_root = Path(path).resolve()
    output_root.mkdir(parents=True, exist_ok=False)
    return output_root


def _reserve_report_file(path):
    """Reserve a report path exclusively before expensive model/render work starts."""
    if not path:
        return None
    report_path = Path(path)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    handle = report_path.open("x", encoding="utf-8")
    handle.write(json.dumps({"status": "in_progress"}, ensure_ascii=False))
    handle.flush()
    return handle


def _write_reserved_report(handle, result):
    if handle is None:
        return
    handle.seek(0)
    handle.truncate()
    handle.write(json.dumps(result, ensure_ascii=False, indent=2))
    handle.flush()
    handle.close()


def _mark_reserved_report_failed(handle, exc):
    """Finalize a reserved report when setup/model generation aborts the run."""
    if handle is None or handle.closed:
        return
    _write_reserved_report(handle, {
        "status": "failed",
        "error": type(exc).__name__,
        "detail": str(exc)[:240],
        "publishing_performed": False,
        "queue_mutations_performed": False,
    })


def _completion_status(completed, planned):
    if completed == planned:
        return "success"
    if completed:
        return "partial"
    return "failed"


def run_benchmark(plan_bundle, *, channel_name="NEXUS", persona="전문가 톤",
                  keep_artifacts=False, artifact_dir=None, report_path=None,
                  cloud_tts_acknowledged=False):
    if not cloud_tts_acknowledged:
        raise ValueError("cloud_tts_acknowledgement_required: render_pro_short uses external Edge TTS/gTTS services")
    os.environ["NEXUS_EXTERNAL_TTS_ENABLED"] = "true"
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    from local_ollama import adapt_short_content_for_platform, generate_short_content_batch
    from platform_adaptation import render_platform_variant, validate_platform_variant
    from video_maker import render_pro_short
    from video_qa import validate_video

    plan = plan_bundle["plan"]
    # Claim the report path before calling Ollama or rendering so a repeated run
    # cannot silently replace evidence from an earlier benchmark.
    report_handle = _reserve_report_file(report_path)
    seeds = [
        {"topic": "기술 변화와 일상", "region": "KR", "ai_reason": "일상에서 체감하는 기술 변화"},
        {"topic": "창작과 생산성", "region": "KR", "ai_reason": "창작자의 새로운 작업 방식"},
        {"topic": "과학과 미래", "region": "GLOBAL", "ai_reason": "검증 가능한 과학 원리와 미래 전망"},
    ]
    started = time.perf_counter()
    temp = None
    try:
        originals = generate_short_content_batch(
            trend_seeds=seeds,
            count=plan["original_content_count"],
            language="ko-KR",
        )
        if len(originals) != plan["original_content_count"]:
            raise RuntimeError("ollama_original_count_mismatch")

        if artifact_dir:
            # The caller must supply a new directory. Reusing an existing path could
            # overwrite MP4s from a previous acceptance run.
            output_root = _create_artifact_directory(artifact_dir)
        elif keep_artifacts:
            run_id = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
            output_root = _create_artifact_directory(Path("output/nexus-daily-benchmark") / run_id)
        else:
            temp = tempfile.TemporaryDirectory(prefix="nexus-daily-benchmark-")
            output_root = Path(temp.name)
    except Exception as exc:
        _mark_reserved_report_failed(report_handle, exc)
        if temp:
            temp.cleanup()
        raise

    rows = []
    failures = []
    for master_index, targets in enumerate(allocate_platform_targets(
        plan["site_targets"], plan["original_content_count"]
    )):
        master = originals[master_index]
        for target_index, platform_id in enumerate(targets):
            item_started = time.perf_counter()
            source_path = None
            final_path = output_root / f"master-{master_index + 1:02d}-{platform_id}.mp4"
            try:
                if target_index == 0:
                    title, script = master["title"], master["script"]
                    role = "original"
                else:
                    adapted = adapt_short_content_for_platform(
                        title=master["title"],
                        script=master["script"],
                        platform_id=platform_id,
                    )
                    title, script = adapted["title"], adapted["script"]
                    role = "adaptation"
                source_path, _, _ = render_pro_short(
                    channel_name, persona, master["topic"], openai_key="",
                    script_override=script, title_override=title,
                )
                render_platform_variant(source_path, str(final_path), platform_id)
                qa = validate_platform_variant(str(final_path), platform_id, validate_video)
                if not qa.get("ok"):
                    raise RuntimeError("video_qa_failed:" + ",".join(qa.get("errors") or []))
                rows.append({
                    "master_index": master_index,
                    "platform_id": platform_id,
                    "output_role": role,
                    "duration_seconds": round(time.perf_counter() - item_started, 3),
                    "size_bytes": final_path.stat().st_size,
                    "qa": qa["metadata"],
                })
            except Exception as exc:
                failures.append({
                    "master_index": master_index,
                    "platform_id": platform_id,
                    "error": type(exc).__name__,
                    "detail": str(exc)[:240],
                })
            finally:
                if source_path and os.path.isfile(source_path):
                    try:
                        os.remove(source_path)
                    except OSError:
                        pass

    elapsed = time.perf_counter() - started
    durations = [row["duration_seconds"] for row in rows]
    result = {
        "status": _completion_status(len(rows), plan_bundle["output_count"]),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "execution_mode": "local_ollama_external_tts_ffmpeg_no_publish",
        "tts_provider": "external_edge_tts_with_gtts_fallback",
        "cloud_tts_acknowledged_by_operator": True,
        "plan": plan,
        "planned_outputs": plan_bundle["output_count"],
        "completed_outputs": len(rows),
        "failed_outputs": len(failures),
        "per_platform_completed": {
            platform: sum(row["platform_id"] == platform for row in rows)
            for platform in plan["site_targets"]
        },
        "elapsed_seconds": round(elapsed, 3),
        "outputs_per_hour_observed": round(len(rows) / elapsed * 3600, 2) if elapsed else 0,
        "render_seconds_median": round(statistics.median(durations), 3) if durations else None,
        "render_seconds_p95": _percentile(durations, 0.95),
        "failures": failures,
        "outputs": rows,
        "publishing_performed": False,
        "queue_mutations_performed": False,
    }
    _write_reserved_report(report_handle, result)
    if temp:
        temp.cleanup()
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platforms", default=",".join(DEFAULT_PLATFORMS))
    parser.add_argument("--count", type=int, default=30)
    parser.add_argument("--minimum-per-platform", type=int, default=5)
    parser.add_argument("--execute", action="store_true", help="run local Ollama generation, external TTS, FFmpeg rendering and QA")
    parser.add_argument("--allow-cloud-tts", action="store_true",
                        help="acknowledge that narration text is sent to external Edge TTS/gTTS services")
    parser.add_argument("--keep-artifacts", action="store_true")
    parser.add_argument("--artifact-dir")
    parser.add_argument("--report", default="nexus-daily-benchmark-report.json")
    args = parser.parse_args(argv)
    platforms = tuple(item.strip() for item in args.platforms.split(",") if item.strip())
    bundle = build_benchmark_plan(platforms, args.count, args.minimum_per_platform)
    if not args.execute:
        print(json.dumps({
            "execution_mode": "dry_run",
            "planned_outputs": bundle["output_count"],
            "per_platform": bundle["per_platform"],
            "original_content_count": bundle["plan"]["original_content_count"],
            "adapted_variant_count": bundle["plan"]["adapted_variant_count"],
            "execute_required": True,
            "publishing_performed": False,
        }, ensure_ascii=False, indent=2))
        return 0
    if not args.allow_cloud_tts:
        parser.error("execution requires --allow-cloud-tts: narration text is sent to external Edge TTS/gTTS services")
    if args.keep_artifacts and args.artifact_dir:
        parser.error("use either --keep-artifacts or --artifact-dir, not both")
    result = run_benchmark(
        bundle,
        keep_artifacts=args.keep_artifacts,
        artifact_dir=args.artifact_dir,
        report_path=args.report,
        cloud_tts_acknowledged=True,
    )
    print(json.dumps({
        key: result[key] for key in (
            "planned_outputs", "completed_outputs", "failed_outputs",
            "per_platform_completed", "elapsed_seconds", "outputs_per_hour_observed",
            "render_seconds_median", "render_seconds_p95", "publishing_performed",
        )
    }, ensure_ascii=False, indent=2))
    return 0 if result["completed_outputs"] == result["planned_outputs"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
