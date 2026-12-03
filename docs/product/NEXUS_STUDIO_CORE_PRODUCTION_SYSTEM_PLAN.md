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
