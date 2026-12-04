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

## Full local content batch (13 originals + 17 adaptations)

The end-to-end runner is separate from the synthetic benchmark. It uses local Ollama for script generation/adaptation, the existing Edge TTS/gTTS adapter for speech, the renderer for MP4 creation, and ffprobe for media QA.

```powershell
python scripts/run-content-batch.py --execute --allow-cloud-tts --output-dir output/content-batch-30-2026-11-30
```

The explicit `--allow-cloud-tts` acknowledgement is required because the current speech adapters send script text to external TTS services. Keep paid OpenAI/image API flags disabled for the free local workflow. The runner does not upload or publish any result.

Each of the 17 platform variants receives bounded draft metadata for YouTube Shorts, TikTok, Instagram Reels, Facebook Reels, or LinkedIn. Metadata is review-only: `review_required=true`, `upload_authorized=false`, and `publish_authorized=false`. Delivery boundaries are explicit: YouTube is private-only after human approval; TikTok requires an owner-initiated Creator Inbox action and per-send consent; Instagram Reels, Facebook Reels, and LinkedIn remain manual-review-only because their publishing adapters are not implemented. Metadata generation does not imply account authorization or platform approval.

The runner writes `content-batch-checkpoint.json` after completed work and takes an OS-level single-writer lock (`.content-batch.lock`) for that output directory. A second batch targeting the same directory is rejected while the first is active; the operating system releases the lock if the process exits unexpectedly. If the process is interrupted, resume in the same output directory:

```powershell
python scripts/run-content-batch.py --execute --allow-cloud-tts --output-dir output/content-batch-30-2026-11-30 --resume
```

Resume revalidates previously completed video files with ffprobe and compares the current SHA-256 fingerprint with the fingerprint saved at completion. Missing or malformed fingerprints, replaced media, missing files, failed QA, or a video path already claimed by another checkpoint record cause regeneration rather than reuse. This prevents one physical file from being counted as multiple completed outputs. The checkpoint container, target identity, unique master and work-item IDs, original/variant ID ranges, platform/parent relationships, successful-record artifact and script fingerprints, master-script shapes, and fingerprint-list uniqueness are schema-validated before any stored artifact is reused. A checkpoint is tied to its absolute output directory and fixed 13+17 workload; do not move it or change the workload. Use `--output-dir` to select a distinct directory for each fresh batch; do not delete or overwrite a previous run's artifacts. The final report remains `content-batch-report.json` inside the selected directory.


## Deterministic editorial review signals

Each successfully rendered batch record includes deterministic, explainable editorial diagnostics: opening hook patterns, closing action cues, sentence length outliers, repeated sentences after punctuation/spacing normalization, title and script character counts, and review flags. Repeated-sentence detection is an intra-script redundancy signal. A batch-level lexical overlap screen compares normalized Unicode character trigrams across successful scripts, excluding direct original/variant parent pairs; pairs over the configured Jaccard threshold are flagged for human review. This is a lexical heuristic, not semantic similarity, plagiarism detection, or originality verification. These are non-blocking prompts for a human editor, not an automated quality score or publication gate.

The report explicitly records `factuality_verified=false`, `semantic_originality_verified=false`, and `semantic_similarity_verified=false`. Cross-script lexical overlap results are advisory and never auto-reject or rewrite scripts. These checks do not verify claims against source material, establish semantic uniqueness, or replace visual/editorial review. A script with no detected hook or CTA can still be valid, but should receive human attention.

## Decoded media signal QA and final review

The production validator first copies each source MP4 to a private temporary snapshot while calculating SHA-256, verifies the source did not change during the copy, and runs ffprobe plus the bounded FFmpeg decode pass against that snapshot (30-second timeout by default; skipped when mandatory structural checks already fail). It checks the source again after validation and removes the snapshot. The black-frame, frozen-frame, silence, and volume detectors are advisory signals. FFmpeg signalstats and scene-change detection sample decoded frames at one frame per second (while black/freeze detection still examines the full decoded stream) and report sample count, mean luminance, and detected scene-change count; scene-change metrics are review context, not a quality score; extreme overall darkness or brightness is flagged for exposure review, not rejected automatically. Audio QA reports both cumulative silence and the longest single detected silence interval; a pause of at least three seconds receives a separate pacing-review warning. These are advisory signals, not automatic rejection criteria: intentional black intros, deliberate pauses, and still-frame explainers can be valid editorial choices. Structural requirements (streams, dimensions, codecs, mobile pixel format, audio sample rate/channels, and duration) remain hard QA gates.

Signal warnings and measured values are included in each batch report under `qa_warning_counts` and each item's `qa.signal_analysis`. In the application workflow, the full QA evidence is persisted with each review job and surfaced in the final review panel before human approval. Upload reruns mandatory structural and advisory signal QA, atomically refreshes the saved evidence before claiming the approval, and records advisory warnings in the audit log. No advisory warning grants upload or publish authorization.


## Manual reconciliation for uncertain YouTube uploads

If the provider call times out or its response cannot prove that the upload is private, the job remains in `업로드 상태 확인 필요`. Automatic retries are blocked because YouTube may already have accepted the request.

An operator must open YouTube Studio for the matching channel and inspect the content list and visibility before using the Streamlit reconciliation panel:

- **Not created:** explicitly confirm no video exists. The job returns to `최종컨펌 대기`; a later upload still requires normal final approval.
- **Created / private:** enter the exact YouTube video ID and confirm the private visibility shown in Studio. The job is recorded as `업로드 완료(비공개)`.
- **Created / public, unlisted, or unknown:** record the exact video ID and observed status. The job remains in `업로드 상태 확인 필요`; it is never treated as a verified private upload.

The endpoint `POST /api/upload-reconciliation/{job_id}` only records an operator's explicit confirmation. It does not call YouTube, change privacy settings, upload, or publish. Every reconciliation is audit-logged, and only jobs in the uncertain state can be reconciled.

## Verified upload artifact and uncertain provider responses

After a human approval, the API revalidates the source video using a private immutable QA snapshot, copies the source into a private temporary upload snapshot while calculating SHA-256, and uploads only that snapshot when its fingerprint matches the QA evidence. This prevents a source-file replacement between the final fingerprint check and the provider reading the file. The temporary snapshot is removed after the provider call.

If the provider call raises an exception or returns an unverified result, the job moves to `업로드 상태 확인 필요` and is not returned to the review-pending state. The provider may have accepted the request before a timeout or connection failure; retrying automatically could create a duplicate upload. An operator must reconcile the provider-side result before any further action. A confirmed private upload is the only successful YouTube upload state; unknown or public privacy status is never marked private.


## Verified owner-host acceptance — 2026-11-30 (do not repeat)

The following runs were already executed on the owner's Windows/NVIDIA machine before this runner was ported into the canonical PR #11 branch:

- **Full content batch:** 13 original scripts + 17 platform adaptations; after fixing three initial failures (strict Ollama validation, sentence-ending normalization, bounded regeneration retries, and duplicate-script rechecks), the follow-up completed **30 successful / 0 failed** in **397.609 seconds** (~271.6 outputs/hour). Preserved report: `output\\content-batch-30\\content-batch-report.json`.
- The full batch used local Ollama model `qwen2.5-coder:7b`, TTS, rendering, and ffprobe QA. It was invoked with `--allow-cloud-tts`; Edge TTS/gTTS transmit script text to external TTS services. No provider upload, human approval, or public post was performed.
- **Separate synthetic FFmpeg/NVENC benchmark:** **30/30 synthetic clips passed** in **14.275 seconds** (~7,565.91 outputs/hour), selected encoder `h264_nvenc`. This is encoder-only and must not be represented as the full content-production rate.
- These are completed owner-host acceptance runs. Do not request another run merely to re-confirm them. The code and tests are now included in the canonical PR #11 branch; CI is validating the port separately.
