# NEXUS Engine Development Track

This track is independent of UI/onboarding work. It builds on the isolated GPU/render foundation in PR #14 and must remain independently reviewable.

## Production target

Plan for at least 30 finished platform outputs per day: original master content plus platform-specific creative adaptations. A planning dry-run is not evidence of production throughput. The target is accepted only after the local Windows environment completes the workload with measurable timings and valid media artifacts.

## Workstreams

### E1 — Generation and originality
- Generate master scripts through the local Ollama HTTP API first (`NEXUS_OLLAMA_BASE_URL`, `NEXUS_OLLAMA_MODEL`, and `NEXUS_OLLAMA_TIMEOUT_SECONDS`). The default is localhost port 11434 with `qwen2.5:7b`.
- Keep paid OpenAI text and image generation disabled unless the operator explicitly sets `NEXUS_ALLOW_PAID_OPENAI=1` or `NEXUS_ALLOW_PAID_IMAGE_API=1`.
- Validate required fields, language, duration budget, factual-risk flags, and duplicate/similarity thresholds.
- Keep master content separate from platform adaptations.
- Record prompt/model/version metadata without storing credentials.

Acceptance: deterministic contract tests; duplicate-content regression fixtures; a local batch report showing master and adaptation counts.

### E2 — Render and hardware scheduling
- Detect the exact FFmpeg binary used by MoviePy.
- Probe NVENC capability; in auto mode fall back to libx264 on missing capability or runtime failure.
- Keep explicit NVENC mode fail-closed.
- Add bounded render concurrency, GPU-memory-aware scheduling, timeout, retry, and cleanup behavior.
- Verify audio/video streams and vertical output dimensions with ffprobe.

Acceptance: unit tests for capability/fallback paths; real MP4 integration test; no partial artifact left after failed render.

### E3 — Platform adaptation and quality
- Adapt hook, pacing, caption density, title, description, and safe-area profile by destination.
- Preserve source meaning while avoiding near-duplicate outputs.
- Validate duration, aspect ratio, resolution, audio, subtitles, and platform metadata per destination.

Acceptance: five-destination fixtures and automated media QA; human review checklist for representative outputs.

### E4 — Batch orchestration and throughput
- Execute a 30-output batch with bounded parallelism and resumable per-item state.
- Track generation, TTS, image, render, adaptation, and QA durations separately.
- Report throughput, p50/p95 latency, resource peaks, retries, and failures by destination.
- Never treat a dry-run as an executed batch.

Acceptance: successful 30-output local run on the target Windows machine, all artifacts pass QA, no queue corruption, and report is reproducible.

### E5 — Delivery safety
- Require owner approval before external upload.
- Keep YouTube private/test-only until separately authorized.
- TikTok Creator Inbox remains owner/admin-triggered and consent-gated; do not enable Direct Post.
- Do not enable other platform adapters until their app permissions and provider E2E are verified.

Acceptance: provider-specific authorization and private/test upload checks, with no public publishing in this track.

## Current baseline and immediate defects

- PR #14 introduces optional NVENC selection and CPU fallback.
- The renderer must probe MoviePy's bundled imageio-ffmpeg executable, not only PATH FFmpeg.
- The renderer must import the encoder helper it calls. Both issues are addressed in the first engine-track slice.
- The local 30-output benchmark exists in a parallel PR, but must be reconciled into this track only after reviewing branch ancestry and exact-head CI.

## Verification levels

1. Unit/contract tests: code paths and failure handling.
2. CI integration: synthetic MP4 generation and media metadata checks.
3. Local hardware acceptance: actual Windows, Docker Desktop, Ollama model, NVIDIA driver, FFmpeg binary, and storage.
4. Operational soak: repeated batches, restarts, recovery, and artifact retention.

Only levels 1–2 can be completed by hosted CI. Levels 3–4 require the user's local hardware and must remain explicitly unverified until measured.

## Guardrails

- No paid APIs or infrastructure without prior approval.
- No live database mutation, hosted worker activation, account upload, or public post as part of CI.
- Keep all PRs Draft/Open/Unmerged until reviewed; no main write, Production deployment, force-push, or history rewrite.

## Local 13+17 content-batch runner

scripts/run-content-batch.py adds an opt-in end-to-end local acceptance runner:
- 13 independently generated original masters from distinct topic seeds.
- 17 Ollama-generated platform adaptations, round-robin across YouTube Shorts, TikTok, Instagram Reels, Facebook Reels, and LinkedIn.
- Sequential generation/rendering to avoid uncontrolled VRAM and memory contention.
- Per-item local Ollama/adaptation, render+TTS, and ffprobe QA timings; per-item errors and a diagnostic report are recorded.
- The runner requires Ollama on localhost and rejects paid OpenAI/image API flags.
- Existing Edge TTS/gTTS adapters send script text to external services. Execution therefore requires the explicit --allow-cloud-tts acknowledgement. This is not local-only TTS.
- No upload, public publishing, or provider API action is performed.

Dry-run:
```powershell
python .\scripts\run-content-batch.py
```

Execute the real local 30-output batch after confirming the TTS disclosure:
```powershell
python .\scripts\run-content-batch.py --execute --allow-cloud-tts
```

The report is written to output/content-batch-30/content-batch-report.json. A successful batch requires all 30 outputs to render and pass video_qa.validate_video. This runner measures real content generation, platform adaptation, TTS/rendering, and media QA, but does not certify editorial accuracy or provider-specific upload readiness. Human review remains required.
