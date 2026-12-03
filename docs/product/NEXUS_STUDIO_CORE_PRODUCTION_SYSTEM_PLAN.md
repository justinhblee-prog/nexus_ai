# NEXUS Studio Core Production System — Design & Delivery Plan

Status: design baseline; implementation and runtime integration are NOT yet complete.
Base: `ef0828a0184a6afdc5cb1493dab73670e034a0ca`
Branch: `feat/nexus-editor-subtitles-dubbing-i18n-20261203`

## Product outcome

NEXUS must provide an end-to-end creator workflow, not only a trend dashboard:
Global discovery → trend selection → script/storyboard → media assembly → voice/dubbing → subtitles → timeline editing → render/export → policy checks → human review → account-specific publishing → analytics.

A screen, mock, fixture, passing unit test, or API stub alone is never considered a completed user-facing feature.

## Delivery rules

- Reuse and extend existing APIs, job models, media pipeline, auth, storage and account connections. Audit before adding endpoints or tables.
- Free/open-source components and existing infrastructure only until the user explicitly approves a paid dependency or service.
- Preview-only deployments. No Production changes, public auto-publishing, paid upgrades, collector activation, live database migrations/writes, or background worker activation without explicit approval.
- Human approval remains mandatory. YouTube upload defaults to private.
- Keep DEMO fixtures isolated and visibly labelled; DEMO cannot create real jobs, approvals, uploads or analytics.
- Support desktop, tablet, mobile and foldable layouts. Primary desktop editor is dense and keyboard-friendly; smaller screens use responsive panels and touch-safe controls.
- Product UI languages: Korean (default), English and Japanese. Localize all navigation, controls, map country names, statuses, validation, empty/error states, dates and accessible labels. Persist language preference per user where existing preference storage supports it; otherwise use a safe local preference until auth is ready.
- No false completion reports. Every feature has separate design, implementation, integration and evidence-backed verification status.

## Workstream A — Editor UX and frontend

1. Create a project editor workspace with preview canvas, media bin, multi-track timeline, inspector and transport controls.
2. Timeline operations: import/add assets, reorder, trim, split, delete, undo/redo, zoom, snapping, track mute/lock, clip selection and keyboard shortcuts.
3. Scene/storyboard panel: scene order, duration, narration segment, visual asset and transition.
4. Subtitle lane: editable segments, start/end time, line breaks, style presets, position, safe-area preview, language tracks and per-segment correction.
5. Audio lanes: narration/dubbing, original audio, music and sound effects; volume, mute, fade and synchronization controls.
6. Responsive behavior: desktop full timeline; tablet collapsible inspector/track controls; phone/foldable touch-friendly scene list and focused clip editor without losing project state.
7. No fake controls. Every visible action must work or be clearly disabled with a reason.

## Workstream B — Backend media and project pipeline

1. Audit current project/job schemas, create/render APIs, asset storage, render integration and existing workers before implementation.
2. Define a versioned project document: project metadata, aspect ratio, tracks, clips, source asset references, time ranges, transforms, subtitle segments, audio mix and render settings.
3. Extend existing APIs for project create/read/update, asset ingest, timeline save, render request/status/cancel and export retrieval only where equivalent APIs do not exist.
4. Persist project revisions and render jobs using existing persistence patterns; enforce owner/tenant authorization and idempotency.
5. Build a render adapter around the repository's existing FFmpeg/render integration. Validate codecs, duration, aspect ratios, audio mix, subtitle burn-in/sidecar export and failure cleanup.
6. Queue long renders through existing job infrastructure; do not activate new workers or production queues without explicit approval.
7. Return real job progress and errors; never report a render complete until the output is inspected and retrievable.

## Workstream C — Speech, transcription, subtitles and dubbing

1. Audit installed/free speech engines and existing voice code; prefer local/offline or free-tier-compatible components. No paid API assumptions.
2. Speech-to-text: source audio extraction, transcription, timestamps, segment confidence and editable transcript.
3. Subtitle generation: segment timing, punctuation/line wrapping, SRT and VTT export, in-video preview and optional burn-in.
4. Text-to-speech: voice/language selection, script preview, per-segment generation, regeneration and audio asset persistence.
5. Dubbing workflow: translate/adapt script, generate target-language speech, align segments to scene timing, preserve pauses and allow manual sync correction.
6. Keep original audio, dubbed tracks and music separately editable. Provide explicit consent/rights safeguards for voice cloning; do not clone a real person's voice without authorization.
7. Handle unsupported languages/voices and engine failures visibly; do not silently substitute.

## Workstream D — Localization and world map

1. Introduce a single locale dictionary/resource system for ko/en/ja with fallback and missing-key tests.
2. Translate map labels using country codes and maintained locale names; preserve canonical country IDs for API calls.
3. Country selection panel must show real country-specific trend results, category, rank/score when sourced, source name, observed/updated timestamp and loading/empty/error states.
4. Selecting a real trend hands off its stable trend ID/context to the existing creation flow. DEMO trend selections remain read-only.
5. Locale switching must not reset selected country, filters, project state or route.

## Workstream E — Verification and release gates

- Unit: project document validation, timeline math, subtitle timing, locale completeness, auth/tenant access, idempotency.
- API: project CRUD, asset ingest, render lifecycle, transcription/TTS adapters, country trend lookup and trend-to-project handoff.
- Integration: create project → add media → transcript/subtitles → dub → timeline edit → render → inspect/download → review.
- UI: desktop, tablet, phone and foldable breakpoints; keyboard and touch interaction; Korean/English/Japanese coverage.
- Security: tenant isolation, upload type/size limits, safe asset URLs, secrets never exposed, voice consent checks.
- Regression: existing OAuth/session, trend discovery, approval, publishing privacy defaults, analytics, backup/restore and MP4 runtime.
- Evidence: attach test run links, screenshots/video captures, render metadata and sample output inspection to the PR. Do not mark done on CI green alone.

## Required implementation sequence (parallel where dependencies allow)

1. Inventory current code and APIs; publish a reuse/gap matrix before adding backend routes.
2. Frontend editor shell/timeline interaction and backend project document/render contract proceed independently against a shared typed contract.
3. Subtitle/transcription and dubbing adapters proceed as separate backend modules; frontend subtitle/audio panels can be built against the contract.
4. Localization framework and map country-name translations proceed in parallel.
5. Integrate and run the end-to-end workflow; resolve failures before requesting review.
6. Keep PR draft until the end-to-end gates pass. Never merge or deploy Production without explicit approval.

## Definition of done

A creator can select a real trend, create a project, edit a multi-track timeline, generate/edit/synchronize subtitles, create and adjust multilingual dubbing, preview and render a real video, inspect/download the output, pass policy checks, and submit it for human approval. UI localization works in ko/en/ja. Tests and attached evidence cover desktop/tablet/mobile/foldable. No paid service or unsafe automatic publishing is introduced.


## Master workflow — stage-by-stage execution and final integration

This workflow is the controlling sequence for delivery. Work inside a stage may run in parallel only when its inputs/contracts are stable. A later stage cannot be declared complete while its entry gate is unmet.

### Stage 0 — Baseline and inventory (first gate; no feature coding before evidence)
**Lead lane: repository/backend audit. Supporting lane: frontend audit.**
- Record the exact base commit and current branch/PR state.
- Inventory existing routes, request/response models, project/job tables, storage buckets, render/FFmpeg entry points, speech/voice modules, auth/tenant checks, trend handoff, locale resources and UI routes.
- Run existing tests before changes and capture baseline failures separately from newly introduced failures.
- Produce a reuse/gap matrix: existing and reusable / partially implemented / absent / broken / requires user authorization.
- Identify file ownership and shared-contract boundaries to prevent parallel edits colliding.
**Exit gate:** inventory links and baseline test report exist; duplicate endpoints/tables are explicitly ruled out or justified.

### Stage 1 — Product specification and shared contracts
**Parallel lanes:** frontend interaction specification; backend data/API contract; speech engine capability audit; localization inventory.
- Freeze the editor information architecture and interaction states: project list, editor, preview, media bin, timeline, inspector, subtitle workspace, audio/dubbing workspace and export/review.
- Define a versioned project JSON schema and typed API contract, including validation/error shapes and compatibility strategy.
- Define media asset metadata, timebase, clip/track semantics, subtitle segment timing, audio track mix, render profiles and job lifecycle states.
- Define speech adapter interfaces independent of the selected local/free engine.
- Define locale key namespaces and country-code based map labels.
**Exit gate:** contract examples, schema validation fixtures, UI state map and API compatibility review are checked in. Frontend and backend agree on the same version.

### Stage 2 — Foundation implementation
**Parallel lanes:** frontend shell/timeline primitives; backend project persistence/API; locale infrastructure; media/speech adapters.
- Frontend: responsive editor shell, project loading/saving state, timeline ruler/tracks/clip primitives, preview placeholder driven by actual project state, undo/redo command model.
- Backend: extend existing project/job APIs where possible; project revision persistence, ownership checks, optimistic concurrency and idempotent job creation.
- Media: asset validation/ingest and stable asset references using existing storage patterns.
- Locale: ko/en/ja dictionaries, selector, persistence/fallback and missing-key test.
**Exit gate:** a project can be created, loaded, edited and saved; authorization tests pass; UI has no inert controls disguised as complete actions.

### Stage 3 — Editing and media assembly
**Parallel lanes:** timeline interaction; media/render backend; responsive and accessibility tests.
- Implement import, reorder, trim, split, delete, snapping, zoom, track mute/lock, keyboard controls, undo/redo and project autosave/recovery.
- Implement scene/storyboard association and preview composition from real clip data.
- Implement render profile validation and render job lifecycle using existing FFmpeg/runtime integration.
- Verify output dimensions, aspect ratio, frame rate, duration, audio streams, error cleanup and retrievable artifacts.
**Exit gate:** a user can make timeline edits and render a real inspectable MP4; the saved project reopens with edits intact.

### Stage 4 — Speech, subtitles and dubbing
**Parallel lanes:** transcription/subtitle backend; TTS/dubbing backend; subtitle/audio frontend.
- Extract audio and run the selected free/local speech-to-text adapter; persist transcript segments and timestamps.
- Generate editable subtitle segments; support SRT/VTT import/export, timing adjustment, line breaks, styling and safe-area preview.
- Generate TTS per segment with language/voice selection and preview; persist audio assets and provenance.
- Translate/adapt narration and align dubbed segments; allow manual timing correction and preserve original audio/music on separate tracks.
- Add clear unsupported-language, no-model, low-confidence and processing-failure states.
**Exit gate:** a real source video can be transcribed, edited, exported as subtitle files, dubbed in a supported target language and rendered with synchronized audio/subtitles. Do not substitute static demo audio.

### Stage 5 — Global discovery and localized workflow
**Parallel lanes:** map/localization frontend; trend API integration and security.
- Localize all map country labels from stable country codes for ko/en/ja; do not translate identifiers sent to APIs.
- On country selection, display actual returned trends with source, category, score/rank only when sourced, observation time, loading/empty/error states.
- Selecting a real trend creates a project using its stable trend ID and context; DEMO remains read-only and cannot create real jobs.
- Switching locale preserves country, filters, project and current editor state.
**Exit gate:** real trend → project handoff is verified with API evidence in all three locales; DEMO isolation tests pass.

### Stage 6 — Policy, review, publishing and analytics integration
**Parallel lanes:** policy/review workflow; account publishing regression; analytics linkage.
- Connect rendered project output to existing policy checks and human review.
- Preserve explicit user approval before publish; YouTube visibility defaults to private.
- Reuse existing connected account/OAuth state; verify account selection, permissions, upload state and failure recovery without requesting OAuth setup again unless an actual token error proves it necessary.
- Link published asset/job IDs to real analytics records; never present estimates as YouTube Analytics data.
**Exit gate:** policy result and human approval are auditable; publish remains blocked until approval; private-by-default behavior is regression-tested.

### Stage 7 — Final integration and release candidate
**Integration lane owns this stage; feature lanes fix defects in parallel.**
- Integrate frontend, project API, media, speech, localization and discovery against the same contract version.
- Run the complete journey: real trend → project → media ingest → script/storyboard → timeline edit → transcription/subtitles → dubbing → render → inspect/download → policy checks → human review.
- Run desktop, tablet, mobile and foldable viewport suites; verify keyboard and touch interaction.
- Run security checks for tenant isolation, upload validation, signed asset access, secrets, voice consent and DEMO isolation.
- Run all existing regression suites: OAuth/session, trends, approvals, publishing privacy, analytics, backup/restore and real MP4 integration.
- Attach screenshots, test logs, render metadata, sample output inspection and known limitations to the PR.
**Exit gate:** all required checks pass on the exact final commit; no unresolved P0/P1 defects; each acceptance item has evidence.

### Stage 8 — Preview acceptance and handoff
- Deploy only to Preview after deployment quota permits; do not bypass limits, upgrade, or touch Production.
- Verify the exact deployed SHA, then manually test sign-in → country selection → project creation → editing → subtitles/dubbing → render → review.
- Record deployment URL/SHA and any Preview-only environment dependencies.
- Keep PR draft until evidence is complete; request review only after all gates pass.
- Merge and Production release require the user's explicit authorization.
**Exit gate:** exact-SHA Preview acceptance record and user-facing completion matrix are available.

## Parallel execution coordination rules

- Maintain one work item per independently testable deliverable, with a named lane, owned paths, dependencies, contract version, acceptance test and evidence link.
- Frontend, backend, speech and localization may progress concurrently after Stage 1 contracts are frozen.
- Only one lane owns a shared file at a time. Cross-lane changes go through contract proposals or integration PRs, not simultaneous edits.
- Integrate small, reviewable commits at each stage boundary; do not defer all integration to the end.
- CI failures are triaged by lane; unrelated lanes continue. A blocker is escalated only when it blocks a contract or release gate.
- No background/parallel agent is considered active unless a real run/task identifier and output are observable. If execution tooling cannot run agents, report that limitation instead of simulating progress.
- Report only concise stage changes: `Frontend | Backend | Speech | Localization | Integration/QA | Blocker`. No repetitive progress narration.

## Stage status ledger

| Stage | State | Required evidence |
|---|---|---|
| 0 Baseline inventory | Partial — source, schema, hosted API, render worker, and license inventory recorded; full runtime/locale baseline still pending | [Reuse/gap matrix](./NEXUS_STUDIO_REUSE_GAP_MATRIX.md), baseline and locale inventory |
| 1 Shared contracts | Implemented — canonical project schema, revision/API contract, bounded timeline commands, locale-tagged audio and render selection | [Project contract](../../studio_project.py), hosted project API and SQL/RLS migration tests |
| 2 Foundation | Partial — workspace/job-scoped project persistence and hosted GET/PUT/command APIs; editor embedded in existing workspace shell | [Studio project migration](../../supabase/migrations/20261203195000_nexus_versioned_studio_projects.sql), [API tests](../../tests/test_hosted_studio_project_api.py) |
| 3 Editing/render | Partial — visual multi-track editing, private media assets, subtitle cues, selected-locale audio rendering, real MP4 integration; waveform/keyframes remain | [Timeline renderer](../../studio_timeline_renderer.py), exact-head runtime render CI required |
| 4 Speech/subtitles/dubbing | Partial — SRT/VTT, optional local WhisperX timed transcription, KO/EN/JA Edge TTS segment dubbing with aligned cues, and optional loopback Qwen3-TTS 0.6B CustomVoice adapter; local GPU quality/latency acceptance and automatic translation remain | [Local ASR guide](./NEXUS_LOCAL_ASR_WORKER.md), [Studio user guide](./NEXUS_STUDIO_TIMELINE_USER_GUIDE.md), exact-head MP4 and speech tests |
| 5 Discovery/localization | Partial baseline exists; workspace-wide KO/EN/JA UI localization and acceptance pending | Real country trend handoff in ko/en/ja; localized loading/empty/error states |
| 6 Policy/review/publishing | Existing components retained; end-to-end regression pending | Approval audit and private-by-default proof |
| 7 Final integration | In progress — timeline, project API, speech and renderer being integrated; exact-head CI is running | Exact-SHA browser, migration, backup/restore and MP4 evidence |
| 8 Preview acceptance | Blocked by Vercel free deployment quota at last check | Exact-SHA Preview manual acceptance |

Status changes require links to commits, tests or runtime evidence. Do not update a stage to complete based only on planning documents or green unit tests.


## Open-source component selection

The free-first component and license assessment is maintained separately at [NEXUS_OPEN_SOURCE_COMPONENT_ASSESSMENT.md](./NEXUS_OPEN_SOURCE_COMPONENT_ASSESSMENT.md). It is a shortlist, not an approval to add dependencies. Every code, model-weight, voice/dataset, transitive-dependency and codec license must pass review and compatibility tests before integration. Preserve existing NEXUS job/render/asset/review APIs and do not introduce paid services or duplicate pipelines.
