# NEXUS Engine Development Track

This track is independent of UI/onboarding work. It builds on the isolated GPU/render foundation in PR #14 and must remain independently reviewable.

## 2026-12-01 delivery-plan restart reconciliation

- Added a stable SQLite listing API for delivery sessions, with optional state filtering.
- API startup now scans sessions still in `planned` state and verifies that the referenced job still exists, its media path remains inside the local `output` directory, and the current file SHA-256 still matches the immutable session fingerprint.
- Missing jobs, missing/out-of-root media, or changed media move the plan to terminal `failed` through the existing compare-and-swap transition and record a sanitized audit event. Valid plans remain `planned`; no provider call, upload, publish, or automatic retry occurs.
- Added regression coverage for state-filtered session listing and restart reconciliation of both unchanged and modified media. Exact code head `3cb2f431558c351b98f9ad294867e8ebdea9c508` passed Windows CI [Run 46568015489](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46568015489), with all 30 job steps successful.
- Scope boundary: this is local plan-integrity recovery only. Provider outcome reconciliation, provider adapters, and an external-delivery worker remain unimplemented and cannot be inferred from this check.

## 2026-12-01 latest delivery-session API slice

- PR #20 remains Draft/Open/Unmerged. The exact code head `3fc1843730a67ffc7aa50470bdd7d51a399ca132` passed Windows CI [Run 46566438810](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46566438810): all 26 validation steps completed successfully, including the API schema initialization test that previously failed due to missing import dependencies.
- Follow-on code now exposes authenticated-by-existing-`/api/*`-middleware delivery-session plan creation and read endpoints. Creation is limited to an existing job in `최종컨펌 대기`, an allowlisted platform, an output-directory media file, and a freshly computed SHA-256. SQLite idempotency and immutable media/job/destination identity checks are reused.
- The new API returns explicit `network_request_performed=false`, `upload_authorized=false`, and `publish_authorized=false`. No provider calls, token reads, uploads, state advancement, or publication are exposed. Provider-confirmed state transitions remain intentionally unavailable until a real adapter can verify provider responses; this prevents client-supplied evidence from falsely marking a delivery uploaded or published.
- Added API tests for idempotent plan creation/readback, immutable media fingerprint persistence, no-provider-authority flags, and rejection of jobs outside final-review-pending. Code commits `d66377be3eac227e48ac06ec576c3e90fa8ad401` and `47fccce660f45528cf965502ad54686bdb7878e4` plus documentation head `4e83b9219f0931a2192118a5dc13614bb6cfbe27` passed Windows CI [Run 46567100942](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46567100942): the complete workflow finished SUCCESS with all 30 job steps successful and no failed steps.

## 2026-12-01 verified implementation update

- Current engine PR: [#20](https://github.com/justinhblee-prog/nexus_ai/pull/20), Draft/Open/Unmerged. Latest verified code head before the current API slice: `af00405c4fd652fc61ab997f3b4b87bc6756196e`; Windows CI [Run 46564766733](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46564766733) completed SUCCESS on that exact SHA. All workflow validation steps passed, including SQLite delivery-session persistence/restart recovery, stale-writer compare-and-swap protection, idempotent session creation, delivery readiness evidence checks, resumable platform state transitions, visual QA, rendered text safe bounds, queue lease/retry coverage, throughput contracts, and 13+17 batch orchestration tests. PR #20 remains Draft/Open/Unmerged.
- The target Windows machine previously completed a real 13-master + 17-platform-adaptation batch: 30 successful, 0 failed, 397.609 seconds wall time (~271.6 outputs/hour). The run used `--allow-cloud-tts`; Edge TTS/gTTS transmit script text to external TTS services. It did not perform provider uploads or public posts.
- Subtitle rendering now wraps by actual font pixel width, splits long unbroken Unicode/Korean tokens, caps subtitle blocks at six lines within a vertical safe area, bounds the title to one pixel-width-limited line, and enforces WCAG AA 4.5:1 contrast against the black text stroke at render time.
- Render-time glyph-bound enforcement now measures Pillow's actual text bounding boxes (including subtitle stroke width) and rejects title or subtitle glyphs that cross their horizontal/vertical safe rectangles. These checks validate overlay geometry; they do not yet assess visual semantics, background contrast away from the stroke, or human readability.
- Media QA validates a private immutable MP4 snapshot, verifies the source remains stable, and records SHA-256 only for a stable successful validation. Structural ffprobe gates remain mandatory. Black/freeze analysis examines the decoded stream; luminance and scene-change diagnostics sample at 1 fps to bound metadata volume. Luminance p10/p50/p90 and dark/bright sample ratios now expose distribution-level exposure issues; a warning is emitted when at least 25% of sampled frames are dark or bright. Exposure/audio/scene-change metrics remain advisory, never an automatic rejection.
- Editorial diagnostics include repeated-sentence checks and cross-script lexical overlap warnings excluding direct parent/variant pairs. These are not semantic originality, factuality, or plagiarism verification.
- Delivery boundaries remain: YouTube Private only after explicit human approval; TikTok owner-initiated Creator Inbox with per-send consent; Instagram/Facebook/LinkedIn manual review only because publishing adapters are not implemented.
- Instagram/Facebook/LinkedIn now have credential-free delivery preflight plans only. HTTPS URL validation rejects localhost/private/non-public destinations and embedded credentials; no provider token is read, no network request is made, and upload/publish authorization remains false. This is not an adapter or account-level delivery test.
- `platform_delivery_state.py` defines stable idempotency keys, ordered provider-evidence transitions, provider session/asset identifiers, and terminal `unknown`/`failed` states that block automatic retries after ambiguous outcomes. `platform_delivery_store.py` persists these sessions in SQLite with a unique idempotency key, identity collision checks, duplicate-create idempotency, and compare-and-swap state updates to prevent stale workers overwriting newer state. Tests reopen a file-backed database to verify process-restart recovery. The store is currently a tested persistence module, not yet wired into API endpoints or the production worker lifecycle. No network I/O or upload/publication authorization is performed.
- Hosted CI verifies code contracts and synthetic/integration paths; it does not replace local Windows/GPU/Ollama soak testing or human review of actual outputs.


## Human visual review contact sheets

- `visual_review.py` creates a 3×3 (default) representative-frame contact sheet from an MP4 and a sibling JSON provenance manifest.
- The provenance manifest now includes adjacent-sample 64-bit difference-hash distances and mean grayscale-luminance deltas. Near-identical samples and large visual changes produce advisory review warnings only; these sparse samples cannot establish semantic continuity, detect every freeze, or approve content.
- The manifest binds the sheet to the source file SHA-256 and records source duration, sample timestamps, dimensions, and grid layout. Source mutation during extraction is rejected.
- This is a reviewer aid only: it does not automatically score composition, continuity, factual accuracy, or caption readability, and it does not approve upload.

Example:
```powershell
python .\\visual_review.py .\\output\\content-batch-30\\youtube\\sample.mp4 --output .\\output\\visual-review\\sample.png
```

The command writes the PNG contact sheet and a same-basename JSON manifest. Inspect the sheet manually alongside the full video before approving delivery.

## End-to-end engineering gates and current disposition

| Gate | Status | Evidence / exit criteria |
|---|---|---|
| Code, unit, contract, security and CI regression | PASS | Exact-head Actions run above; SQLite session store tests included |
| Existing local 30-output generation/render/ffprobe batch | PASS (previous run) | 30/30, 397.609 sec; latest code has not been rerun locally |
| Subtitle geometry, WCAG AA subtitle contrast, exposure and scene-change diagnostics | PASS (CI) | Subtitle and media QA test steps in exact-head run |
| Rendered title/subtitle glyph safe-bound enforcement | PASS (CI) | Pillow textbbox checks include caption stroke width; overflow regression fixtures pass |
| Source-grounded factuality and claim traceability | CODE + CI PASS / operational review OPEN | RSS source context persists through queue and render; review UI supports per-claim source selection, reviewer-entered name, decisions, notes and timestamps; decisions also record an HMAC-derived fingerprint of a valid signed browser session. This binds the audit entry to a session, not a verified individual identity: shared-password login remains shared and per-user accounts/OAuth binding is still open. Private upload is blocked while any claim is unverified/unsupported/needs-review. Real content still needs human review records |
| Shot composition, visual continuity and caption legibility | PARTIAL | Exposure distribution, scene-change diagnostics, SHA-256-bound contact sheets, adjacent-sample dHash/luminance deltas and advisory freeze/large-transition flags are available; semantic continuity, composition and caption legibility still require representative human review |
| Instagram/Facebook/LinkedIn provider adapters | NOT IMPLEMENTED | Requires official permissions and provider E2E verification |
| YouTube/TikTok account-level delivery E2E | NOT RUN | Requires account access and explicit operator approval |
| Repeat-batch/restart/recovery soak on Windows | OPEN | Multiple real batches, interruption/resume, integrity and retention evidence |

## Required development sequence

1. [x] Complete source-linked factuality review path: RSS source identity/URL/publication time/retrieval time/excerpt -> durable queue -> local Ollama prompt -> sentence-level claim ledger -> reviewer-selected supporting source -> verified/unsupported/needs-review decision with reviewer-entered name/time/note (reviewer identity is not individually authenticated; the signed-session fingerprint is not proof of a unique human identity). Review API validates source IDs and review state; browser UI exposes per-claim controls. Private upload is blocked until every claim is explicitly verified with source evidence. This is human review workflow support, not automated truth verification.
2. [~] Add frame sampling and explainable visual diagnostics: 1fps scene-change count, luminance distribution (p10/p50/p90), and dark/bright sample ratios are implemented; title/subtitle safe-area occupancy, caption contrast in actual rendered frames, and representative human review remain open. Treat all metrics as review prompts, not a substitute for human visual approval.
3. [~] Wire SQLite delivery-session persistence into the authenticated API: safe plan creation/readback is implemented; worker lifecycle, provider-confirmed state transitions, crash-safe reconciliation, and platform adapters remain open.
4. Expand automated regression fixtures and run exact-head CI after each code slice.
5. Run Windows local repeat-batch and interruption/recovery acceptance only when the updated code is available on the target machine; do not label hosted CI as local hardware validation.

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

## 2026-12-01 platform delivery preflight contract

- Added `platform_delivery_preflight.py` for credential-free, non-executable delivery planning for Instagram Reels, Facebook Page Reels, and LinkedIn video posts.
- Instagram plan describes container creation, status polling, and media publish; it requires a public HTTPS media URL. Facebook plan describes START, byte transfer, and FINISH phases for Page Reels. LinkedIn plan describes Videos API initialize/transfer/finalize followed by the current Posts API route, and validates member/organization author URNs.
- This is **not a publishing adapter**: no token is read, no network request is made, and `upload_authorized` / `publish_authorized` remain false even if a caller passes the human-approval flag. Provider app review, OAuth grants, token storage, upload transport, and account-level E2E remain open.
- Added unit tests and wired them into the Windows engine-validation workflow.
- Official API references reviewed: [Instagram Reels Publishing](https://www.postman.com/meta/instagram/documentation/6yqw8pt/instagram-api), [Facebook Page Video Reels](https://developers.facebook.com/docs/graph-api/reference/page/video_reels/), [LinkedIn Videos API](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/videos-api?view=li-lms-2026-09), and [LinkedIn Posts API](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api?view=li-lms-2026-09).


## 2026-12-01 bounded delivery queue visibility

- Added a read-only `GET /api/delivery-sessions` operations endpoint with optional state filtering and a hard maximum of 100 returned records.
- The store applies the limit in SQL, validates allowed states, and rejects invalid bounds. The API maps invalid filters to HTTP 400 and returns only persisted session records; no provider call, state transition, upload, or publication occurs.
- The endpoint is protected by the existing global signed browser-session middleware. The exact code HEAD `d392d9ba2464073d3485e22efab5cfcc50c089e9` passed Windows CI [Run 46569367352](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46569367352): all 30 job steps succeeded.
- Provider worker, OAuth permission verification, owner-bound delivery approval, and account-level E2E remain open. A queue read endpoint is operational visibility, not delivery authorization.
