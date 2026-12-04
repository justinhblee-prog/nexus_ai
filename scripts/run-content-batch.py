"""End-to-end local batch runner for 13 original Shorts + 17 platform adaptations.

No upload or publishing is performed. Ollama must be local. TTS uses the
existing Edge TTS / gTTS implementation, so execution requires explicit
operator acknowledgement via --allow-cloud-tts.
"""

import argparse
from contextlib import contextmanager
import hashlib
import hmac
import json
import os
import re
import shutil
import time
from urllib.parse import urlsplit
from urllib.request import urlopen
from pathlib import Path

# Executing this file by path places scripts/ (not the repository root) on sys.path.
# The engine modules live at the repository root, so add that root explicitly.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in __import__("sys").path:
    __import__("sys").path.insert(0, str(REPO_ROOT))

from script_generation import generate_local_script
from script_templates import fallback_script
from video_qa import validate_video
from platform_metadata import build_platform_metadata
from script_quality import analyze_script_editorial, compare_script_similarity
from factuality_evidence import build_claim_evidence_ledger

CHANNEL = "Future Leak"
PERSONA = "근거 중심의 한국어 테크·생활 분석가"
PLATFORMS = (
    "YouTube Shorts",
    "TikTok",
    "Instagram Reels",
    "Facebook Reels",
    "LinkedIn",
)
TOPIC_SEEDS = (
    "일상에서 놓치기 쉬운 인공지능 기술의 작동 원리",
    "스마트폰 배터리 수명을 좌우하는 과학적 원리",
    "개인정보를 지키는 실용적인 디지털 보안 습관",
    "우주 탐사에서 최근 주목받는 기초 과학 원리",
    "착각하기 쉬운 경제·금융 상식 바로잡기",
    "기억과 집중력에 관한 검증된 뇌과학 원리",
    "일상 속 에너지 절약과 효율의 과학",
    "인터넷 검색과 추천 알고리즘의 작동 방식",
    "역사 속 발명품이 현대 생활에 남긴 영향",
    "소비자 제품의 광고 문구를 비판적으로 읽는 법",
    "기후와 날씨를 구분해서 이해하는 핵심 원리",
    "사진과 영상에서 자주 발생하는 시각적 착시",
    "업무 자동화에서 반복 작업을 줄이는 방법",
)


def fingerprint(sentences):
    normalized = "".join(ch.casefold() for ch in " ".join(sentences) if ch.isalnum())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _strict_generate(topic, seen, attempts=3):
    """Generate a validated, unique script; retry transient malformed/duplicate model output."""
    last_error = None
    for attempt in range(1, attempts + 1):
        retry_topic = (
            topic
            if attempt == 1
            else (
                f"{topic}\n\n재작성 지시({attempt}/{attempts}): 앞선 결과와 문장 및 표현을 "
                "겹치지 않게 새로 작성하세요. 문장마다 마침표를 붙이고 정확히 4~8문장으로 작성하세요."
            )
        )
        try:
            title, sentences, image_prompt = generate_local_script(CHANNEL, PERSONA, retry_topic, strict=True)
            key = fingerprint(sentences)
            if key in seen:
                raise RuntimeError("duplicate_script_detected")
            seen.add(key)
            return title, sentences, image_prompt
        except Exception as exc:
            last_error = exc
            if attempt < attempts:
                time.sleep(1.5 * attempt)
    raise RuntimeError(f"ollama_generation_failed_after_{attempts}_attempts: {last_error}")


def preflight_local_runtime():
    """Fail fast before a long batch if Ollama, model, or media QA tools are missing."""
    base_url = os.getenv("NEXUS_OLLAMA_BASE_URL", "http://127.0.0.1:11434").strip().rstrip("/")
    model = os.getenv("NEXUS_OLLAMA_MODEL", "qwen2.5:7b").strip()
    parsed = urlsplit(base_url)
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("NEXUS_OLLAMA_BASE_URL must point to local Ollama")
    try:
        with urlopen(base_url + "/api/tags", timeout=5) as response:
            tags = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise RuntimeError(
            "Local Ollama is unavailable at " + base_url + "; start Ollama before running the batch"
        ) from exc
    installed = {item.get("name") for item in tags.get("models", []) if isinstance(item, dict)}
    if model not in installed:
        raise RuntimeError(f"Ollama model '{model}' is not installed. Install it with: ollama pull {model}")
    if not shutil.which("ffprobe"):
        raise RuntimeError("ffprobe is not on PATH; install the full FFmpeg distribution before running")
    return {"ollama_url": base_url, "ollama_model": model, "ffprobe": shutil.which("ffprobe")}


@contextmanager
def _batch_execution_lock(destination):
    """Prevent concurrent writers from corrupting one output directory's checkpoint/report."""
    lock_path = destination / ".content-batch.lock"
    handle = open(lock_path, "a+b")
    try:
        if os.name == "nt":
            import msvcrt

            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(b"\\0")
                handle.flush()
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise RuntimeError("content_batch_already_running_for_output_directory") from exc
        else:
            import fcntl

            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise RuntimeError("content_batch_already_running_for_output_directory") from exc
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    finally:
        handle.close()


def _validate_checkpoint_payload(checkpoint, destination, original_count, variant_count):
    """Validate checkpoint identity, unique work-item IDs, and artifact evidence before reuse."""
    if not isinstance(checkpoint, dict):
        return False
    if (
        checkpoint.get("schema_version") != 1
        or checkpoint.get("output_dir") != str(destination)
        or checkpoint.get("target") != {"originals": original_count, "platform_variants": variant_count}
    ):
        return False

    records = checkpoint.get("records")
    masters = checkpoint.get("masters")
    seen = checkpoint.get("seen_fingerprints")
    if not isinstance(records, list) or not isinstance(masters, list) or not isinstance(seen, list):
        return False
    if len(records) > original_count + variant_count or len(masters) > original_count:
        return False

    master_ids = set()
    for master in masters:
        if not isinstance(master, dict):
            return False
        master_id = master.get("id")
        title = master.get("title")
        sentences = master.get("sentences")
        if (
            not isinstance(master_id, str)
            or not re.fullmatch(r"original-(0[1-9]|1[0-3])", master_id)
            or master_id in master_ids
            or not isinstance(title, str)
            or not title.strip()
            or not isinstance(sentences, list)
            or not 4 <= len(sentences) <= 8
            or not all(isinstance(sentence, str) and sentence.strip() for sentence in sentences)
        ):
            return False
        master_ids.add(master_id)

    if not all(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) for value in seen) or len(seen) != len(
        set(seen)
    ):
        return False

    record_ids = set()
    for item in records:
        if not isinstance(item, dict):
            return False
        item_id = item.get("id")
        kind = item.get("kind")
        ok = item.get("ok")
        if not isinstance(item_id, str) or item_id in record_ids or not isinstance(ok, bool):
            return False
        if kind == "original":
            if not re.fullmatch(r"original-(0[1-9]|1[0-3])", item_id):
                return False
            if item.get("platform") is not None or item.get("parent_id") is not None:
                return False
            if (ok or item.get("script_sha256") is not None) and item_id not in master_ids:
                return False
        elif kind == "platform_variant":
            if not re.fullmatch(r"variant-(0[1-9]|1[0-7])", item_id):
                return False
            if item.get("platform") not in PLATFORMS:
                return False
            parent_id = item.get("parent_id")
            if parent_id is not None and parent_id not in master_ids:
                return False
            if parent_id is None and (ok or item.get("failed_stage") != "parent_generation"):
                return False
        else:
            return False

        if item.get("video_path") is not None and not isinstance(item.get("video_path"), str):
            return False
        if ok:
            video_path = item.get("video_path")
            qa = item.get("qa")
            metadata = qa.get("metadata") if isinstance(qa, dict) else None
            artifact_digest = metadata.get("sha256") if isinstance(metadata, dict) else None
            script_digest = item.get("script_sha256")
            if (
                not isinstance(video_path, str)
                or not video_path.strip()
                or not isinstance(artifact_digest, str)
                or not re.fullmatch(r"[0-9a-f]{64}", artifact_digest)
                or not isinstance(script_digest, str)
                or not re.fullmatch(r"[0-9a-f]{64}", script_digest)
                or script_digest not in seen
            ):
                return False
        record_ids.add(item_id)
    return True


def _reuse_checkpoint_record(item, reused_video_paths):
    """Reuse only a successful, fingerprint-matching artifact not already claimed by another record."""
    if not isinstance(item, dict) or not item.get("ok") or not item.get("video_path"):
        return None
    try:
        resolved_path = os.path.realpath(item["video_path"])
        if resolved_path in reused_video_paths or not os.path.isfile(resolved_path):
            return None
        previous_fingerprint = ((item.get("qa") or {}).get("metadata") or {}).get("sha256")
        if not isinstance(previous_fingerprint, str) or not re.fullmatch(r"[0-9a-f]{64}", previous_fingerprint):
            return None
        qa = validate_video(resolved_path)
        current_fingerprint = (qa.get("metadata") or {}).get("sha256") if qa.get("ok") else None
        if (
            not qa.get("ok")
            or not isinstance(current_fingerprint, str)
            or not hmac.compare_digest(previous_fingerprint, current_fingerprint)
        ):
            return None
        reused_video_paths.add(resolved_path)
        item["video_path"] = resolved_path
        item["qa"] = qa
        if not isinstance(item.get("factuality_review"), dict):
            previous_script = item.get("script_text")
            prior_sentences = [previous_script] if isinstance(previous_script, str) and previous_script.strip() else []
            item["factuality_review"] = build_claim_evidence_ledger(prior_sentences)
        return item
    except (OSError, TypeError, ValueError):
        return None


def run_batch(original_count=13, variant_count=17, output_dir="output/content-batch-30", resume=False):
    destination = Path(output_dir).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    with _batch_execution_lock(destination):
        return _run_batch_unlocked(
            original_count=original_count,
            variant_count=variant_count,
            output_dir=str(destination),
            resume=resume,
        )


def _run_batch_unlocked(original_count=13, variant_count=17, output_dir="output/content-batch-30", resume=False):
    if original_count != 13 or variant_count != 17:
        raise ValueError("The production acceptance workload is fixed at 13 originals + 17 variants")
    destination = Path(output_dir).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    report_path = destination / "content-batch-report.json"
    checkpoint_path = destination / "content-batch-checkpoint.json"
    if checkpoint_path.exists() and not resume:
        raise RuntimeError("checkpoint_exists_use_resume_or_choose_a_new_output_dir")
    records = []
    seen = set()
    masters = []
    if resume:
        if not checkpoint_path.is_file():
            raise RuntimeError("resume_checkpoint_not_found")
        try:
            checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError("resume_checkpoint_unreadable") from exc
        if not _validate_checkpoint_payload(checkpoint, destination, original_count, variant_count):
            raise RuntimeError("resume_checkpoint_identity_or_schema_mismatch")
        masters = list(checkpoint.get("masters") or [])
        seen = set(checkpoint.get("seen_fingerprints") or [])
        reused_video_paths = set()
        for item in checkpoint.get("records") or []:
            reusable = _reuse_checkpoint_record(item, reused_video_paths)
            if reusable is not None:
                records.append(reusable)
            # Failed, missing, duplicate-path, or no-longer-valid outputs are regenerated on resume.
        seen.update(item.get("script_sha256") for item in records if item.get("script_sha256"))
    started_all = time.perf_counter()

    def persist_checkpoint():
        payload = {
            "schema_version": 1,
            "output_dir": str(destination),
            "target": {"originals": original_count, "platform_variants": variant_count},
            "records": records,
            "masters": masters,
            "seen_fingerprints": sorted(seen),
        }
        temporary_path = checkpoint_path.with_suffix(".tmp")
        temporary_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporary_path, checkpoint_path)

    def record_failure(item_id, kind, parent_id, platform, stage, started, exc):
        records.append(
            {
                "id": item_id,
                "kind": kind,
                "parent_id": parent_id,
                "platform": platform,
                "ok": False,
                "failed_stage": stage,
                "stage_seconds": {stage: round(time.perf_counter() - started, 3)},
                "error": f"{type(exc).__name__}: {exc}"[:1200],
            }
        )
        persist_checkpoint()

    def render_item(item_id, kind, parent_id, platform, title, sentences, image_prompt):
        from video_maker import render_pro_short

        metadata = build_platform_metadata(platform, title, " ".join(sentences)) if platform else None
        editorial_review = analyze_script_editorial(title, sentences)
        factuality_review = build_claim_evidence_ledger(sentences)
        max_attempts = 2
        attempt_errors = []
        accumulated_stage_seconds = {}
        attempt_stage_seconds = []
        for attempt in range(1, max_attempts + 1):
            stage_times = {}
            render_started = time.perf_counter()
            video_path = None
            try:
                video_path, rendered_title, full_script = render_pro_short(
                    CHANNEL,
                    PERSONA,
                    f"{platform or 'master'} {title}",
                    "",
                    script_override=" ".join(sentences),
                    title_override=title,
                )
                stage_times["render_and_tts"] = round(time.perf_counter() - render_started, 3)
                qa_started = time.perf_counter()
                qa = validate_video(video_path)
                stage_times["media_qa"] = round(time.perf_counter() - qa_started, 3)
                for stage, seconds in stage_times.items():
                    accumulated_stage_seconds[stage] = round(accumulated_stage_seconds.get(stage, 0.0) + seconds, 3)
                attempt_stage_seconds.append({"attempt": attempt, **stage_times})
                if qa.get("ok"):
                    records.append(
                        {
                            "id": item_id,
                            "kind": kind,
                            "parent_id": parent_id,
                            "platform": platform,
                            "ok": True,
                            "title": rendered_title,
                            "platform_metadata": metadata,
                            "editorial_review": editorial_review,
                            "factuality_review": factuality_review,
                            "video_path": str(Path(video_path).resolve()),
                            "script_sha256": fingerprint(sentences),
                            "script_text": " ".join(sentences),
                            "script_characters": len(full_script),
                            "stage_seconds": accumulated_stage_seconds,
                            "attempt_stage_seconds": attempt_stage_seconds,
                            "qa": qa,
                            "render_attempts": attempt,
                            "retry_errors": attempt_errors,
                        }
                    )
                    persist_checkpoint()
                    return
                attempt_errors.append(
                    {
                        "attempt": attempt,
                        "stage": "media_qa",
                        "errors": list(qa.get("errors") or []),
                    }
                )
                if attempt == max_attempts:
                    records.append(
                        {
                            "id": item_id,
                            "kind": kind,
                            "parent_id": parent_id,
                            "platform": platform,
                            "ok": False,
                            "title": rendered_title,
                            "platform_metadata": metadata,
                            "editorial_review": editorial_review,
                            "factuality_review": factuality_review,
                            "video_path": str(Path(video_path).resolve()),
                            "script_sha256": fingerprint(sentences),
                            "script_characters": len(full_script),
                            "stage_seconds": accumulated_stage_seconds,
                            "attempt_stage_seconds": attempt_stage_seconds,
                            "qa": qa,
                            "render_attempts": attempt,
                            "retry_errors": attempt_errors,
                            "failed_stage": "media_qa",
                        }
                    )
                    persist_checkpoint()
                else:
                    try:
                        Path(video_path).unlink(missing_ok=True)
                    except OSError as cleanup_exc:
                        attempt_errors.append(
                            {
                                "attempt": attempt,
                                "stage": "artifact_cleanup",
                                "error": f"{type(cleanup_exc).__name__}: {cleanup_exc}"[:1200],
                            }
                        )
            except Exception as exc:
                stage_times["render_and_tts"] = round(time.perf_counter() - render_started, 3)
                accumulated_stage_seconds["render_and_tts"] = round(
                    accumulated_stage_seconds.get("render_and_tts", 0.0) + stage_times["render_and_tts"], 3
                )
                attempt_stage_seconds.append({"attempt": attempt, **stage_times})
                attempt_errors.append(
                    {
                        "attempt": attempt,
                        "stage": "render_and_tts",
                        "error": f"{type(exc).__name__}: {exc}"[:1200],
                    }
                )
                if video_path and attempt < max_attempts:
                    try:
                        Path(video_path).unlink(missing_ok=True)
                    except OSError as cleanup_exc:
                        attempt_errors.append(
                            {
                                "attempt": attempt,
                                "stage": "artifact_cleanup",
                                "error": f"{type(cleanup_exc).__name__}: {cleanup_exc}"[:1200],
                            }
                        )
                if attempt == max_attempts:
                    records.append(
                        {
                            "id": item_id,
                            "kind": kind,
                            "parent_id": parent_id,
                            "platform": platform,
                            "ok": False,
                            "stage_seconds": accumulated_stage_seconds,
                            "attempt_stage_seconds": attempt_stage_seconds,
                            "render_attempts": attempt,
                            "retry_errors": attempt_errors,
                            "failed_stage": "render_and_tts",
                            "error": attempt_errors[-1]["error"],
                        }
                    )
                    persist_checkpoint()
            if attempt < max_attempts:
                time.sleep(1.0 * attempt)

    # Generate and render 13 independent original masters.
    for index, seed in enumerate(TOPIC_SEEDS[:original_count], start=1):
        item_id = f"original-{index:02d}"
        if any(item.get("id") == item_id and item.get("ok") for item in records):
            continue
        generation_started = time.perf_counter()
        try:
            master = next((item for item in masters if item.get("id") == item_id), None)
            if master is None:
                title, sentences, image_prompt = _strict_generate(seed, seen)
                generation_seconds = round(time.perf_counter() - generation_started, 3)
                master = {
                    "id": item_id,
                    "topic": seed,
                    "title": title,
                    "sentences": sentences,
                    "image_prompt": image_prompt,
                }
                masters.append(master)
                persist_checkpoint()
            else:
                title, sentences, image_prompt = master["title"], master["sentences"], master.get("image_prompt", "")
                generation_seconds = 0.0
            before = len(records)
            render_item(item_id, "original", None, None, title, sentences, image_prompt)
            if len(records) > before:
                records[-1].setdefault("stage_seconds", {})["local_ollama_generation"] = generation_seconds
                persist_checkpoint()
        except Exception as exc:
            record_failure(item_id, "original", None, None, "local_ollama_generation", generation_started, exc)

    # Generate 17 genuinely rewritten variants, distributed across five destinations.
    for index in range(variant_count):
        item_id = f"variant-{index + 1:02d}"
        if any(item.get("id") == item_id and item.get("ok") for item in records):
            continue
        parent = masters[index % len(masters)] if masters else None
        platform = PLATFORMS[index % len(PLATFORMS)]
        generation_started = time.perf_counter()
        if parent is None:
            record_failure(
                item_id,
                "variant",
                None,
                platform,
                "parent_generation",
                generation_started,
                RuntimeError("no_successful_master_available"),
            )
            continue
        adaptation_prompt = (
            f"플랫폼별 재편집 작업입니다. 대상 플랫폼: {platform}. "
            "아래 원본의 핵심 사실과 의미를 보존하되 문장 구조, 첫 2초 훅, 전개 리듬, "
            "마무리 질문을 새롭게 구성하세요. 원문을 그대로 복사하지 마세요. "
            "사실을 추가로 지어내지 말고 불확실한 주장은 단정하지 마세요. "
            f"원본 제목: {parent['title']} 원본 대본: {' '.join(parent['sentences'])}"
        )
        try:
            title, sentences, image_prompt = _strict_generate(adaptation_prompt, seen)
            generation_seconds = round(time.perf_counter() - generation_started, 3)
            before = len(records)
            render_item(item_id, "platform_variant", parent["id"], platform, title, sentences, image_prompt)
            if len(records) > before:
                records[-1].setdefault("stage_seconds", {})["local_ollama_adaptation"] = generation_seconds
                persist_checkpoint()
        except Exception as exc:
            record_failure(
                item_id, "platform_variant", parent["id"], platform, "local_ollama_adaptation", generation_started, exc
            )

    successful = sum(1 for item in records if item.get("ok"))
    failed = len(records) - successful
    total_seconds = round(time.perf_counter() - started_all, 3)
    successful_records = [item for item in records if item.get("ok")]
    kind_summary = {}
    for kind in ("original", "platform_variant"):
        subset = [item for item in records if item.get("kind") == kind]
        kind_summary[kind] = {
            "total": len(subset),
            "successful": sum(1 for item in subset if item.get("ok")),
            "failed": sum(1 for item in subset if not item.get("ok")),
        }
    platform_summary = {}
    for platform in PLATFORMS:
        subset = [item for item in records if item.get("platform") == platform]
        platform_summary[platform] = {
            "total": len(subset),
            "successful": sum(1 for item in subset if item.get("ok")),
            "failed": sum(1 for item in subset if not item.get("ok")),
        }
    qa_check_counts = {}
    qa_error_counts = {}
    qa_warning_counts = {}
    signal_analysis_available = 0
    stage_samples = {}
    for item in records:
        for stage, seconds in (item.get("stage_seconds") or {}).items():
            stage_samples.setdefault(stage, []).append(float(seconds))
        qa = item.get("qa") or {}
        for check, passed in (qa.get("checks") or {}).items():
            counts = qa_check_counts.setdefault(check, {"passed": 0, "failed": 0})
            counts["passed" if passed else "failed"] += 1
        for error in qa.get("errors") or []:
            qa_error_counts[error] = qa_error_counts.get(error, 0) + 1
        for warning in qa.get("warnings") or []:
            qa_warning_counts[warning] = qa_warning_counts.get(warning, 0) + 1
        if (qa.get("signal_analysis") or {}).get("available"):
            signal_analysis_available += 1
    stage_timing_summary = {
        stage: {
            "samples": len(values),
            "total_seconds": round(sum(values), 3),
            "mean_seconds": round(sum(values) / len(values), 3),
            "max_seconds": round(max(values), 3),
        }
        for stage, values in stage_samples.items()
        if values
    }
    output_paths = [item.get("video_path") for item in successful_records if item.get("video_path")]
    metadata_records = [item.get("platform_metadata") for item in successful_records if item.get("platform_metadata")]
    editorial_records = [item.get("editorial_review") for item in successful_records if item.get("editorial_review")]
    editorial_flag_counts = {}
    for review in editorial_records:
        for flag in review.get("review_flags", []):
            editorial_flag_counts[flag] = editorial_flag_counts.get(flag, 0) + 1
    cross_script_similarity = compare_script_similarity(successful_records)
    factuality_records = [item.get("factuality_review") for item in successful_records if item.get("factuality_review")]
    factuality_claims = [claim for review in factuality_records for claim in review.get("claims", [])]
    quality_summary = {
        "factuality_review": {
            "records": len(factuality_records),
            "claim_count": len(factuality_claims),
            "verified_claim_count": sum(1 for claim in factuality_claims if claim.get("status") == "verified"),
            "unverified_claim_count": sum(1 for claim in factuality_claims if claim.get("status") == "unverified"),
            "unsupported_claim_count": sum(1 for claim in factuality_claims if claim.get("status") == "unsupported"),
            "factuality_verified": bool(factuality_claims)
            and all(claim.get("status") == "verified" for claim in factuality_claims),
            "human_review_required": any(claim.get("status") == "unverified" for claim in factuality_claims),
            "source_linkage_available": any(claim.get("evidence_sources") for claim in factuality_claims),
        },
        "cross_script_similarity": cross_script_similarity,
        "editorial_review": {
            "records": len(editorial_records),
            "hook_detected": sum(1 for item in editorial_records if item.get("hook_types_detected")),
            "closing_action_detected": sum(1 for item in editorial_records if item.get("closing_action_detected")),
            "review_flag_counts": editorial_flag_counts,
            "factuality_verified": False,
            "semantic_originality_verified": False,
            "human_review_required": True,
        },
        "by_kind": kind_summary,
        "by_platform": platform_summary,
        "platform_metadata_drafts": len(metadata_records),
        "metadata_review_required": sum(1 for item in metadata_records if item.get("review_required")),
        "metadata_upload_authorized": sum(1 for item in metadata_records if item.get("upload_authorized")),
        "metadata_publish_authorized": sum(1 for item in metadata_records if item.get("publish_authorized")),
        "qa_check_counts": qa_check_counts,
        "qa_error_counts": qa_error_counts,
        "qa_warning_counts": qa_warning_counts,
        "signal_analysis_available": signal_analysis_available,
        "stage_timings": stage_timing_summary,
        "successful_records_with_video_path": len(output_paths),
        "unique_video_paths": len(set(output_paths)),
        "duplicate_video_paths": len(output_paths) - len(set(output_paths)),
    }
    report = {
        "mode": "executed",
        "resumed_from_checkpoint": bool(resume),
        "checkpoint_path": str(checkpoint_path),
        "quality_summary": quality_summary,
        "target": {"originals": original_count, "platform_variants": variant_count, "total": 30},
        "completed_records": len(records),
        "successful_outputs": successful,
        "failed_outputs": failed,
        "platforms": list(PLATFORMS),
        "platform_variant_counts": {
            platform: sum(1 for item in records if item.get("platform") == platform) for platform in PLATFORMS
        },
        "total_wall_seconds": total_seconds,
        "outputs_per_hour_at_observed_rate": round(successful * 3600 / total_seconds, 2) if total_seconds else None,
        "records": records,
        "safety": {
            "local_ollama_required": True,
            "paid_openai_apis_used": False,
            "cloud_tts_acknowledged_by_operator": True,
            "platform_metadata_generated_as_drafts": True,
            "human_review_required": True,
            "upload_authorized": False,
            "publish_authorized": False,
            "uploads_performed": False,
            "public_posts_performed": False,
        },
        "note": "Actual local script/adaptation, TTS, render and ffprobe QA. Human review and provider upload are excluded.",
    }
    report["report_path"] = str(report_path)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0 if successful == 30 and failed == 0 else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="run local Ollama generation, TTS, rendering and QA")
    parser.add_argument(
        "--allow-cloud-tts",
        action="store_true",
        help="acknowledge that Edge TTS/gTTS sends script text to their service",
    )
    parser.add_argument("--originals", type=int, default=13)
    parser.add_argument("--variants", type=int, default=17)
    parser.add_argument(
        "--output-dir", default="output/content-batch-30", help="directory for video outputs, checkpoint, and report"
    )
    parser.add_argument(
        "--resume", action="store_true", help="resume an interrupted batch from its validated checkpoint"
    )
    args = parser.parse_args()
    if not args.execute:
        print(
            json.dumps(
                {
                    "mode": "dry-run",
                    "originals": args.originals,
                    "platform_variants": args.variants,
                    "total": args.originals + args.variants,
                    "execute_required": True,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if not args.allow_cloud_tts:
        parser.error(
            "execution requires --allow-cloud-tts because the current TTS adapters use external Edge TTS/gTTS services"
        )
    if os.getenv("NEXUS_ALLOW_PAID_OPENAI", "0") == "1" or os.getenv("NEXUS_ALLOW_PAID_IMAGE_API", "0") == "1":
        parser.error("disable paid OpenAI/image API flags before running the free local batch")
    try:
        preflight = preflight_local_runtime()
    except RuntimeError as exc:
        parser.error(str(exc))
    print(json.dumps({"preflight": "passed", **preflight}, ensure_ascii=False))
    try:
        return run_batch(args.originals, args.variants, output_dir=args.output_dir, resume=args.resume)
    except RuntimeError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
