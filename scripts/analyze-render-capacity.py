"""Analyze exported NEXUS hosted render events for observed stage latency.

Input is the JSON response body from the workspace job-events API, or a list
of event objects. The report deliberately separates observed samples from a
theoretical concurrency ceiling; it never claims synthetic capacity as real.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path


MAX_DURATION_MS = 2_592_000_000  # Keep offline analysis aligned with API sanitization.
DURATION_FIELDS = (
    "previous_phase_elapsed_ms",
    "persisting_media_elapsed_ms",
    "total_elapsed_ms",
)
RENDER_EVENT_TYPES = {"render.phase", "render.completed", "render.failed"}


def _duration_ms(value):
    """Accept only finite, non-boolean durations in the API's safe range."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    numeric = float(value)
    if not math.isfinite(numeric) or numeric < 0 or numeric > MAX_DURATION_MS:
        return None
    return numeric


def _percentile(values, fraction):
    ordered = sorted(float(value) for value in values)
    if not ordered:
        return None
    # Nearest-rank percentile, stable for small operational samples.
    return round(ordered[max(0, math.ceil(fraction * len(ordered)) - 1)], 1)


def _events_from_payload(payload):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("items"), list):
        return payload["items"]
    raise ValueError("Input must be an event list or an API response containing items")


def analyze_events(payload, concurrency=1, min_samples=20):
    if not 1 <= concurrency <= 8:
        raise ValueError("concurrency must be between 1 and 8")
    if not 1 <= min_samples <= 10000:
        raise ValueError("min_samples must be between 1 and 10000")

    raw_events = _events_from_payload(payload)
    quality = {
        "input_event_count": len(raw_events),
        "accepted_event_count": 0,
        "ignored_non_object_event_count": 0,
        "ignored_missing_job_id_count": 0,
        "duplicate_event_id_count": 0,
        "non_object_details_count": 0,
        "unrecognized_event_type_count": 0,
        "invalid_duration_field_counts": {field: 0 for field in DURATION_FIELDS},
    }
    by_job = defaultdict(list)
    seen_event_ids = set()
    for event in raw_events:
        if not isinstance(event, dict):
            quality["ignored_non_object_event_count"] += 1
            continue
        if not event.get("job_id"):
            quality["ignored_missing_job_id_count"] += 1
            continue
        # Page exports may overlap when operators retry pagination. Ignore the
        # same persisted event twice so duplicated pages cannot inflate samples.
        event_id = event.get("event_id")
        if event_id is not None:
            event_id = str(event_id)
            if event_id in seen_event_ids:
                quality["duplicate_event_id_count"] += 1
                continue
            seen_event_ids.add(event_id)

        quality["accepted_event_count"] += 1
        kind = event.get("event_type")
        if kind not in RENDER_EVENT_TYPES:
            quality["unrecognized_event_type_count"] += 1
        details = event.get("details")
        if details is not None and not isinstance(details, dict):
            quality["non_object_details_count"] += 1
        elif isinstance(details, dict):
            for field in DURATION_FIELDS:
                if field in details and _duration_ms(details[field]) is None:
                    quality["invalid_duration_field_counts"][field] += 1
        by_job[str(event["job_id"])].append(event)

    stage_samples = defaultdict(list)
    completed_total = []
    completed_jobs = 0
    failed_jobs = 0
    for events in by_job.values():
        events.sort(key=lambda item: str(item.get("created_at") or ""))
        completed = False
        completion_persist = None
        completion_total = None
        for event in events:
            kind = event.get("event_type")
            details = event.get("details") if isinstance(event.get("details"), dict) else {}
            elapsed = _duration_ms(details.get("previous_phase_elapsed_ms"))
            if kind == "render.phase" and elapsed is not None:
                phase = details.get("phase")
                if phase == "quality_check":
                    stage_samples["generation"].append(elapsed)
                elif phase == "persisting_media":
                    stage_samples["quality_check"].append(elapsed)
            elif kind == "render.completed":
                # The finish RPC writes a terminal event before the worker
                # appends its measured event. Prefer the first valid duration
                # across completion records instead of letting the bare RPC
                # event mask the later telemetry-bearing record.
                completed = True
                persist = _duration_ms(details.get("persisting_media_elapsed_ms"))
                total = _duration_ms(details.get("total_elapsed_ms"))
                if completion_persist is None and persist is not None:
                    completion_persist = persist
                if completion_total is None and total is not None:
                    completion_total = total
            elif kind == "render.failed":
                failed_jobs += 1
        if completed:
            completed_jobs += 1
            if completion_persist is not None:
                stage_samples["media_persistence"].append(completion_persist)
            if completion_total is not None:
                completed_total.append(completion_total)

    stages = {}
    for name in ("generation", "quality_check", "media_persistence"):
        values = stage_samples[name]
        stages[name] = {
            "sample_count": len(values),
            "p50_ms": _percentile(values, 0.50),
            "p95_ms": _percentile(values, 0.95),
            "sufficient_samples": len(values) >= min_samples,
        }

    total_count = len(completed_total)
    total_p95 = _percentile(completed_total, 0.95)
    enough = total_count >= min_samples
    theoretical = None
    if enough and total_p95 and total_p95 > 0:
        theoretical = round(concurrency * 86400000 / total_p95, 1)

    return {
        "measurement_type": "observed_hosted_job_events",
        "completed_jobs": completed_jobs,
        "failed_attempt_events": failed_jobs,
        "total_duration_sample_count": total_count,
        "total_duration_p50_ms": _percentile(completed_total, 0.50),
        "total_duration_p95_ms": total_p95,
        "minimum_samples_required": min_samples,
        "sufficient_samples_for_capacity_estimate": enough,
        "configured_worker_concurrency": concurrency,
        "theoretical_daily_ceiling_jobs": theoretical,
        "theoretical_daily_ceiling_outputs": None,
        "output_count_available": False,
        "output_count_note": (
            "Output count is not measured by job completion events. A completed "
            "job may create a master and multiple platform variants; do not "
            "treat the job ceiling as a daily output ceiling."
        ),
        "capacity_estimate_note": (
            "Theoretical job upper bound only: concurrency multiplied by 24h / "
            "observed p95 single-job duration. Not a measured daily throughput "
            "guarantee; excludes queue gaps, resource contention, retries, "
            "and provider limits. It is not an output count."
        ),
        "data_quality": quality,
        "stages": stages,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events_json", help="JSON file exported from the workspace job-events API")
    parser.add_argument("--concurrency", type=int, default=1, help="Configured hosted render workers (1-8)")
    parser.add_argument("--min-samples", type=int, default=20, help="Minimum completed samples before capacity math")
    parser.add_argument("--output", help="Optional report JSON path")
    args = parser.parse_args()
    payload = json.loads(Path(args.events_json).read_text(encoding="utf-8"))
    report = analyze_events(payload, concurrency=args.concurrency, min_samples=args.min_samples)
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
