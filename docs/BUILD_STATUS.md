## Parallel follow-up — 2026-12-02 — application HEAD `888d633e86150ebecac877fb41c197e9d99334d8`

- Frontend: custom accent survives product-layout changes while each layout's default accent remains distinct.
- Backend trend publishing: removed the 500-row inventory cap before stale cleanup; redact credential-bearing scan metadata before persistence; paginate all signal and observation reads in stable 1,000-row pages.
- Regression coverage: 620 signal persistence; recursive scan metadata redaction; 1,001 signal + observation pagination; custom accent preservation.
- Exact application HEAD CI all SUCCESS: UI/runtime [46867550625](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46867550625), Shorts runtime [46867550513](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46867550513) (**917 passed, 2 optional skips**), Graphify [46867550560](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46867550560), isolated Supabase [46867550670](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46867550670).
- No live Supabase mutation, worker activation, external TTS provider call, OAuth/account change, upload/publication, paid upgrade, deployment, merge, main write or history rewrite.

---

## Authoritative update — 2026-12-02 — PR #33 exact application/test head verified

- Canonical repository: `justinhblee-prog/nexus_ai`; PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202` → `integration/nexus-parallel-stack-reconcile-20261202`.
- Exact application/test HEAD: `29299c33652e5f8657c1f735e4ed3dc3b3330a56`. PR remains **Draft / Open / Unmerged**. No main write, merge, force-push or history rewrite.
- All four exact-head CI workflows completed **SUCCESS**:
  - NEXUS UI/runtime [46864627166](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46864627166): **914 tests passed, 2 optional skips**; Docker Compose config, compile and browser JS syntax; safe 30-output dry run; Playwright desktop/mobile workspace interactions; real market-country → Discovery → Studio handoff; source provenance, live storyboard, consent-gated voice-preview API and mobile market layout; 40 desktop/mobile screenshot files uploaded as artifact [nexus-workspace-ui-screenshots](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46864627166/artifacts/15594308650); production runtime image and real MP4 render/inspection; Windows encrypted backup and isolated restore.
  - Shorts runtime [46864627148](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46864627148): **914 tests passed, 2 optional skips**; runtime checks and real MP4 render integration passed.
  - Graphify Windows [46864627164](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46864627164): code-only graph build/validation passed.
  - Isolated Supabase [46864627158](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46864627158): full migration replay from an empty local database; PKCE concurrency, two-user workspace RLS, platform-variant RLS, tenant Studio settings and trend history, scheduled-upload claim/cancel/recovery, privileged ACL checks and schema lint passed. The isolated stack was stopped; no live Supabase project was changed.
- Design requirements are reconciled across `AGENTS.md`, `DESIGN.md` and `docs/NEXUS_SCREEN_BLUEPRINT.md`: Spotify, Pinterest, RunwayML and Apple are materially distinct themes (palette, accents, cards, density, dashboard composition and content emphasis), not menu-position variants. The underlying data, provenance, permissions and review gates remain common.
- External TTS is now fail-closed: `NEXUS_EXTERNAL_TTS_ENABLED=false` in `.env.example` and Compose defaults; the local renderer requires explicit per-invocation `allow_external_tts=True`; local batch execution requires `--allow-cloud-tts`; hosted render workers and local render queue refuse to claim/start work unless the operator enables the server flag. Studio voice preview additionally requires the user checkbox/request field `external_tts_consent=true` and the server flag. The UI discloses that narration text is sent to Microsoft Edge TTS and may fall back to Google TTS. CI uses stubbed/offline audio; **no external TTS provider was called**.
- No real 30-output workload was run. The 30-output CI step is planning-only dry run; Windows/Ollama throughput and local MP4 acceptance remain unverified on the owner's device.
- Live Supabase remains read-only: **27/48 repository migrations applied, 21 pending**. No live migration, data, Auth, ACL or credential changes; workers remain disabled.
- Vercel Preview remains blocked by the Free daily deployment quota ([Vercel status](https://vercel.com/justinhblee-9540?upgradeToPro=build-rate-limit)); no retry, paid upgrade or Production deployment.
- Remaining owner-controlled gates: approved live migration window with backup/rollback; live trend ingestion and authenticated two-user RLS E2E; local Windows/Ollama 30-output batch and MP4 inspection; explicitly authorized private YouTube E2E; TikTok app/creator approval and provider E2E; fresh Preview after quota reset.
- Safety: no live database mutation, worker activation, credential/ACL/Auth change, provider upload/publication, paid upgrade, Production deployment, merge, main write, force-push or history rewrite. Human approval remains mandatory before upload.

---

## Current authoritative status — 2026-12-02 — application/test HEAD `0019b993df1d603967a63ce9adfc132670bef1b7`

- Canonical repository: `justinhblee-prog/nexus_ai`; PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`. PR remains **Draft / Open / Unmerged**.
- Exact application/test HEAD: `0019b993df1d603967a63ce9adfc132670bef1b7`. All four exact-head GitHub Actions workflows completed **SUCCESS**:
  - NEXUS UI/runtime [46858417433](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46858417433): 907 Python regression tests passed, 2 optional skips; desktop/mobile browser interaction and screenshot checks passed; real MP4 render integration passed; Windows encrypted backup and isolated restore passed (8 backup tests).
  - Shorts runtime [46858417529](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46858417529): Python checks passed (907 tests, 2 optional skips); real MP4 render and platform derivative integration passed.
  - Graphify [46858417434](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46858417434): Windows code-only graph validation passed (2,496 nodes / 5,574 edges).
  - Isolated Supabase migration validation [46858417493](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46858417493): full migration replay from an empty local database, PKCE concurrency, two-user workspace RLS, platform variant/RLS, tenant Studio settings, trend history, scheduled upload claim/cancel/recovery, privileged ACL checks and schema/function lint all passed.
- Batch runner hardening in this application/test head: resumed MP4 artifacts are accepted only when their resolved path stays inside the configured output directory; external paths and symlink escapes are rejected. Parent-generation failure records now use the correct platform-variant kind and remain valid resumable checkpoint records. Regression tests for path escape, symlink escape and checkpoint recovery passed in CI.
- Media rendering used the documented NVENC-to-libx264 fallback on CI runners without a working NVENC encoder. This proves render integration on CI, not the user's local NVIDIA/Ollama throughput or completion of a real 30-output batch on their device.
- Frontend remains market/trend-first with four materially distinct themes (Spotify, Pinterest, RunwayML, Apple); trend provenance and human-review gates remain intact. YouTube upload remains private by default.
- Live Supabase remains read-only: 27/48 repository migrations applied, 21 pending. No live migration/data/security/Auth/ACL mutation; hosted trend worker remains disabled. The successful migration run above was isolated CI only.
- Vercel Preview remains blocked by the Free daily deployment quota. No retry or paid upgrade was attempted.
- Remaining owner-controlled acceptance: approved live migration window with backup/rollback; hosted trend ingestion and authenticated two-user RLS E2E; user-device Windows/Ollama 30-output batch and local MP4 inspection; explicitly authorized private YouTube E2E; TikTok app/creator approval and provider E2E; fresh Preview after quota reset.
- Safety: no merge, main-branch write, force-push/history rewrite, Production deployment, live database mutation, worker activation, credential/ACL/Auth change, provider upload/publication or paid upgrade.

**Documentation note:** This exact application/test SHA is CI-verified. This status-only documentation revision does not alter runtime code and may become a later PR HEAD; do not describe a documentation-only SHA as a separately tested application change.

---

## Current authoritative status — 2026-12-02 — exact application/test head verified

- Canonical repository: `justinhblee-prog/nexus_ai`; PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`. PR #33 remains **Draft / Open / Unmerged**. No merge or main-branch write.
- Exact application/test HEAD: `dda2bf5350ac326b7bbfff70a4a602fcf13182a1`. All four exact-head GitHub Actions workflows completed **SUCCESS**:
  - NEXUS UI/runtime [46854969070](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46854969070): 904 regression tests (2 optional skips), browser JavaScript syntax, desktop/mobile browser interaction smoke and screenshot capture, production runtime image and real MP4 render/inspection, Windows encrypted backup and isolated restore.
  - Shorts runtime [46854969033](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46854969033): 904 regression tests (2 optional skips), radar/queue/auth/audit checks, production runtime image and real MP4 render/inspection.
  - Graphify [46854969121](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46854969121): Windows code-only graph validation.
  - Isolated Supabase migration validation [46854969153](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46854969153): replayed all repository migrations from an empty local database; passed PKCE concurrency, two-user workspace RLS, atomic platform-variant/RLS, tenant-scoped Studio settings and append-only trend history, scheduled-upload claim/cancel/recovery, privileged ACL assertions and schema lint.
- Frontend: dashboard remains global-market/trend-first; Discovery selections carry source provenance into Creator Studio. Four product themes remain materially distinct (Spotify, Pinterest, RunwayML, Apple). Fixed appearance preference regression: custom accent survives apply/save/reload; changing layout resets to that layout's named theme accent.
- Trend backend: 46 configured markets; shared trend persistence stores deterministic `matched_channel`; read model returns persisted category and explicit source-local `source_rank`. Source health/freshness and growth remain evidence-based; no fabricated global rank or growth.
- Local engine: aligned batch preflight, all Ollama adapters, and Docker Compose fallback to the same `qwen2.5-coder:7b` model already declared in `.env.example` and `script_generation.py`. Added regression coverage proving preflight accepts the same default model the generation path uses. Paid APIs remain disabled and batch runner remains no-upload/no-publish.
- Live Supabase remains read-only: 27 applied / 48 repository migrations / 21 pending. No live migration/data/security/Auth/ACL mutation. Shared trend worker and on-demand persistence remain disabled by default; actual hosted ingestion is not live-accepted.
- Vercel Preview for this candidate remains unavailable because the Free daily deployment quota was exceeded. No retry, paid upgrade or Production deployment.
- Remaining owner-controlled acceptance: approved live migration/backup/rollback window; real hosted trend ingestion; user-device Windows/Ollama batch and MP4 acceptance; explicitly authorized private YouTube provider E2E; TikTok app/creator approval and provider E2E; fresh Preview after quota reset. Human approval remains mandatory before upload.
- Safety: no live DB mutation, worker activation, credential/ACL/Auth change, provider upload/publication, paid upgrade, Production deployment, merge, main-branch write, force-push or history rewrite.

**Documentation revision note:** the exact application/test SHA above is the tested runtime candidate. This documentation-only update may create a later PR HEAD; that later SHA is not represented as a separately CI-tested application change.

---

## Authoritative status — 2026-12-02: exact PR #33 HEAD revalidated

- Canonical repository: `justinhblee-prog/nexus_ai`; PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`; latest documentation-only PR HEAD before this correction was `1f58db05b161181d46e7658b47def40ac02eb65b`, based on application/test HEAD `216210da61fe0a79238d36e0dcdc02e0bfa8bdab`. The four successful workflows below ran against the exact application/test HEAD; this documentation reconciliation does not alter runtime code. PR #33 is **Draft / Open / Unmerged / mergeable**; source PRs #29–#32 remain Draft/Open/Unmerged.
- Exact-HEAD workflows all **SUCCESS**, all jobs completed: NEXUS UI/runtime [#46819354750](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46819354750) (validate, production render integration, Windows encrypted backup/isolated restore); Shorts runtime [#46819354658](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46819354658) (Python checks and render integration); isolated Supabase [#46819354733](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46819354733) (migration replay/lint); Graphify Windows [#46819354775](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46819354775) (code-only graph integrity/privacy validation).
- Live Supabase remains read-only: **27 applied / 48 repository migrations / 21 pending**. No live migration, data/ACL/Auth change, worker activation, credential change, upload, or publication was performed.
- Vercel Preview remains blocked by the Free daily deployment cap; older Preview URLs are not evidence for this HEAD. No paid upgrade or Production deployment.
- Remaining acceptance gates: owner-approved live migration window with backup/rollback; real configured KR/US/JP/GB trend ingestion; authenticated hosted two-user RLS E2E; user-device Windows/Ollama and local artifact acceptance; explicitly authorized private YouTube E2E and TikTok app/creator approval/provider E2E; fresh Preview after quota reset. Human approval remains mandatory before any upload.
- Safety: no merge, main write, force-push/history rewrite, Production deployment, live DB mutation, worker activation, public upload/publication.

---

## Authoritative status — 2026-12-02: two-track integration verified

- Canonical repository: `justinhblee-prog/nexus_ai`; PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, latest documentation HEAD `4f7b6c48dc4fc926ce91faf21d45fdcf7cc330cc`; application/test head `c5f915200378d7d8d84d83932707b746b0361a34`. PR #33 remains **Draft / Open / Unmerged / mergeable**. PRs #29–#32 remain Draft/Open/Unmerged. No main write, merge, force-push, production deploy, worker activation, or public upload.
- Exact latest-head CI all **SUCCESS**: NEXUS UI/runtime [#46787904665](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46787904665), Shorts runtime [#46787904528](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46787904528), isolated Supabase migration validation [#46787904671](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46787904671).
- NEXUS UI validate: **881 tests, 2 optional skips, 0 failures**; JavaScript syntax, Docker Compose validation, safe 30-output dry-run, Playwright desktop/mobile interaction smoke and screenshots all passed. Production runtime image build and real MP4 render/inspection passed. Windows encrypted backup and isolated restore passed.
- Shorts runtime: **881 tests, 2 optional skips, 0 failures**; local setup script parsing and browser JS syntax passed; production image and real MP4 render/inspection passed.
- Isolated Supabase workflow replayed all repository migrations from an empty PostgreSQL database and passed PKCE consume concurrency, two-user workspace RLS, atomic platform-variant creation/RLS, Studio settings + append-only trend-history integration, scheduled-upload due-time/cancellation/recovery, privileged ACL assertions, and schema lint. This was isolated CI only; it did not mutate the live Supabase project.
- Trend fixes now preserve same-topic signals from different sources in both shared and on-demand paths; freshness requires explicit source success; unknown/failed sources are stale and do not show growth; mixed shared/fallback provenance and fallback scan status are visible in the dashboard. Country selection continues into Creator Studio.
- Live Supabase read-only state: active project `ai_studio` / `lmdhgqfqvfyymfrovaty`, PostgreSQL 17.11. Live migration history has **27 applied**; repository contains **47 SQL migrations**, leaving **20 pending**. `public_trend_signals` and `public_trend_scans` each have **0 rows**. `public_trend_signal_observations`, `shorts_job_studio_settings`, and `save_hosted_shorts_job_studio_settings(text,uuid,jsonb)` are not yet present in the live schema. No live migration, data/ACL/Auth change, or credential change was made. The shared trend worker remains disabled by default; real ingestion/persistence is not live-accepted.
- Vercel Preview for the latest HEAD was not created. Vercel reported the Free deployment daily limit (`api-deployments-free-per-day`, over 100 deployments); do not use an older Preview as current or upgrade the plan.
- Remaining operational gates: owner-approved live migration window; actual KR/US/JP/GB ingestion/persistence; user's local Windows/Ollama generation and local artifact verification; authenticated YouTube/TikTok private-upload E2E; latest-head Vercel Preview. Human approval remains required before any upload. No public publishing.

---

## Authoritative update — 2026-12-02: latest integration CI verified

- Canonical repository: `justinhblee-prog/nexus_ai`; integration candidate PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, exact tested head `c43c6955fe5bd49569d84c0d92858c450a707873`.
- PR #33 rechecked after CI: **Draft / Open / unmerged / mergeable**. Frontend and backend source PRs remain untouched. No main write, merge, force-push, production deployment, live worker activation, or public upload was performed.
- NEXUS UI/runtime workflow [#46782602906](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46782602906): **SUCCESS** — `validate`, `render-integration`, and Windows encrypted backup/isolated restore all passed.
- Validate log: **875 tests run, 2 skipped, 0 failures**. The two skips are optional media checks because imageio-ffmpeg/Pillow were unavailable in the lightweight Python test environment; the dedicated render-integration job passed.
- The Playwright Chromium hosted OAuth/workspace smoke script completed with `"result": "passed"`; its logged checks include secure login/session expiry, workspace navigation, mobile theme selection, workspace preferences persistence, studio job creation, topic persistence, and human-review approve/reject.
- The latest test head also adds a non-empty KR trend fixture and asserts KR market summary visibility plus click-through of the selected trend into Creator Studio topic/title fields. The full validate job, including this script, completed successfully.
- Shorts runtime workflow [#46782602900](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46782602900): Python checks and render integration **SUCCESS**.
- Supabase local migration replay/lint [#46782602893](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46782602893): **SUCCESS**; this is isolated local validation, not a live Supabase project mutation.
- Duplicate NEXUS UI workflow [#46782596447](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46782596447): validate, render integration, and Windows encrypted backup/isolated restore all **SUCCESS**.
- Operational acceptance remains separate from CI: authenticated live hosted workspace, real KR/US/JP/GB ingestion, user's local Ollama batch path, local MP4 artifact render, private provider upload E2E, and current Vercel Preview remain unverified. Hosted workers and publishing remain disabled by default; Human-in-the-Loop approval remains required. Do not represent CI success as live service acceptance.

## Authoritative two-track reconciliation — 2026-12-02 (KST)

This section supersedes earlier snapshots for the current Frontend + Backend reconciliation candidate. Historical PR records below are retained for audit.

### Repository, exact candidate, and governance
- Canonical repository: `justinhblee-prog/nexus_ai`.
- Current candidate PR: [#33 — NEXUS two-track reconciliation](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202` into `integration/nexus-parallel-stack-reconcile-20261202`.
- Exact application/test head validated: `0ce5f58c274e2a90f83941e02a271e33c621611a`. PR #33 was rechecked as **Draft / Open / mergeable**; it remains unmerged.
- Parallel source PRs #29 (frontend), #30 (backend), #31 (integrated candidate), and #32 (worker heartbeat fix) were independently rechecked as **Draft / Open / mergeable**. None was merged or rewritten.
- PR #33 is an integration candidate, not proof of final production acceptance: it uses the backend track as its parent and overlays the frontend-owned workspace/UI and UI test files. The original source PRs remain unchanged for review. Do not describe this as a full Git merge of every source-branch commit.
- Governance remains unchanged: no main write, PR merge, force-push, history rewrite, Production deploy, public upload, or live worker activation.

### Exact-head CI — all required runs succeeded
- [NEXUS UI/runtime #46781726947](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46781726947): validate, render integration, and Windows encrypted backup/isolated restore all **SUCCESS**. The validate log reports **875 tests run, 2 skipped, 0 failures**. The skips are optional media tests because imageio-ffmpeg/Pillow were unavailable in the lightweight Python test environment; the separate render-integration job succeeded.
- [Shorts runtime #46781726873](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46781726873): Python checks and render integration both **SUCCESS**.
- [Supabase migration validation #46781726868](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46781726868): isolated local migration replay/lint **SUCCESS**. This is not a mutation of the live Supabase project.
- Duplicate UI run [#46781717727](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46781717727) also completed **SUCCESS**.
- The prior single governance diagnostic mismatch was fixed in commit `0ce5f58`; its regression test now passes.

### Product integration reviewed
- Frontend: country-first KR/US/JP/GB market panels, per-market signal/source counts, source-local ranking and freshness caveats, country/source/period filters, and a trend selection action that transfers the chosen topic into Creator Studio.
- Backend: workspace-member-scoped trend read endpoint, source-attributed shared trend read model, optional on-demand public-feed snapshot, tenant-scoped ephemeral Edge TTS voice preview, and workspace-scoped job/batch creation.
- Studio settings are allowlisted and persisted through the workspace/job settings RPC; the hosted render worker reads voice, caption, and scene settings. The selected topic and script are submitted with the production job.
- Human-in-the-loop is preserved: batch creation reports `publishing_status: requires_human_approval`; rendering and publishing remain separate operations.
- Country/source rankings are explicitly source-local; the UI does not claim a universal cross-platform or cross-country viral score.

### Operational gates — not yet live-accepted
- Compose hosted workers are behind the `hosted` profile. Render, upload, and trend worker enable flags default to `false`; trend on-demand fallback also defaults to `false`. Therefore passing CI does **not** mean hosted collection, rendering, or publishing workers are running.
- Enabling those services requires the owner's configured Supabase service credentials, encryption/OAuth settings, local Ollama endpoint/model where applicable, and an explicit operational decision. No credentials were inspected or changed and no worker was activated in this reconciliation.
- The local Ollama auto-batch action calls the local API at `127.0.0.1:8503`; a remote hosted UI therefore still depends on the owner's local API/Ollama service for that generation path.
- Still unverified in this session: authenticated browser E2E against the live hosted workspace, actual KR/US/JP/GB ingestion into the configured Supabase project, local Ollama batch generation through the user's machine, real video artifact rendering on that machine, and provider-authorized private YouTube/TikTok E2E.
- No Vercel Preview URL or live deployment was revalidated for this new head. Do not reuse an older Preview URL as evidence for this candidate.
- Keep the product in Draft review until those operational gates are explicitly tested. Do not enable publishing or bypass final human approval.

## Authoritative exact-head reconciliation — 2026-12-01 (KST)

- Canonical PR #11: [NEXUS STUDIO PRO](https://github.com/justinhblee-prog/nexus_ai/pull/11), `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`.
- Latest documentation HEAD verified before this update: `7e59260c4304fb76b456fe3a384de0bdf3b0418f`; PR #11 remains Draft/Open/Unmerged. Latest documentation HEAD `7e59260c4304fb76b456fe3a384de0bdf3b0418f` passed all four required workflows: NEXUS UI/runtime [46647425850](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46647425850), Shorts runtime [46647425888](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46647425888), isolated Supabase [46647425880](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46647425880), and Graphify Windows [46647425815](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46647425815). All four completed SUCCESS. The next update is documentation-only.
  - NEXUS UI/runtime [#46631656231](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656231): `validate` and `render-integration` both succeeded.
  - Shorts runtime [#46631656339](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656339): `python-checks` and `render-integration` both succeeded.
  - Supabase isolated migration validation [#46631656299](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656299): fresh isolated PostgreSQL migration replay, concurrent one-time PKCE consume/clear, two-user workspace RLS isolation, atomic tenant-scoped platform variant RPC/RLS, scheduled-upload due-time/cancellation/recovery, privileged admin ACL, DB lint, and isolated-stack shutdown all succeeded. No live Supabase database was modified.
  - Graphify Windows [#46631656470](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656470): Windows code-only graph build, integrity, and privacy-exclusion checks succeeded.
- PR state independently rechecked after the documentation updates: **Draft / Open / Unmerged**; base remains `integration/nexus-full-stack-20261127`.
- The latest commits after the validated application/test head are documentation-only. The latest code-and-test commit `a185443451ab8ca82ae0e90a2a63b6b5e920273f` passed all four required workflows: NEXUS UI/runtime [46644452433](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452433), Shorts runtime [46644452434](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452434), isolated Supabase [46644452635](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452635), and Graphify Windows [46644452260](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452260). Subsequent commits `1892629`, `54aa2a9`, and `ea204d1` change documentation only and were excluded by the workflow path filters; no newer exact-documentation-head CI is claimed.
- External acceptance gates remain: Windows/OneDrive backup restore and ACL acceptance; signed-in hosted two-user API/RLS E2E; owner-authorized YouTube private test upload; TikTok app/creator approval and provider E2E; owner decision and backup/rollback window for pending live migrations and Auth password-protection settings; deferred Meta/LinkedIn adapters if retained in scope.
- Live Supabase read-only audit (2026-12-01): 27 of 43 repository migrations are applied; 16 remain pending and were not applied. Security advisors report 11 private-schema tables with RLS enabled and no policies; direct table privileges for anon/authenticated are absent on all 11, anon has no private-schema USAGE, and only two internal lease/idempotency tables have service_role table privileges. Two authenticated SECURITY DEFINER RPC warnings were inspected: both set an empty search_path and enforce auth.uid(); the tombstone lookup is caller-bound, and ownership transfer requires the caller to be current owner and the target to be an existing admin. anon EXECUTE is false for both. Leaked-password protection remains disabled under the current Free-plan constraint. No live grants, migrations, Auth settings, or data were changed.
- No live database mutation, worker activation, provider upload/public post, paid upgrade, Production deployment, merge, main-branch write, force-push, or history rewrite. No routine user action is required for CI or documentation reconciliation.

---

## Latest exact-head verification — 2026-12-01 (KST)

- Canonical PR #11: `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`; Draft / Open / Unmerged.
- Exact PR HEAD verified: `1faf009fad318a2f83f898c98dc0dcb2874a4e64`. All four PR workflows on this exact HEAD completed SUCCESS:
  - NEXUS UI/runtime [#46627257289](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46627257289): validate and production render-integration jobs both passed.
  - Shorts runtime [#46627257200](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46627257200): Python checks and production render-integration both passed.
  - Isolated Supabase [#46627257300](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46627257300): PostgreSQL 17 fresh migration replay, concurrent PKCE consume/clear, two-user RLS, atomic variant/batch and scheduled-upload lifecycle/recovery, privileged ACL assertions, schema lint all passed.
  - Graphify Windows [#46627257353](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46627257353): graph build, integrity and privacy-exclusion checks passed.
- Application/test code head remains `95afe1ffa10c2120bc13050f116eb288f109626b`; commits after that code head are documentation-only.
- PKCE verifier remediation is present in `20261129140000_nexus_oauth_pkce_verifier_cleanup.sql`. The PostgreSQL 17 two-session integration test confirms exactly one concurrent consumer receives the verifier and the persisted verifier is cleared. Callback code separately validates provider and exact redirect/return URIs. The related GitHub review thread is resolved on this exact PR head.
- The latest successful Preview was not rebuilt for this docs-only head because of the Vercel Hobby build-rate quota; no paid upgrade or Production deployment.
- Remaining external acceptance gates: real Windows/OneDrive encrypted backup and restore; signed-in hosted two-user API E2E; owner-authorized YouTube private test upload; TikTok app/creator approval and provider E2E; privileged live Supabase ACL operation and owner decision on pending migrations/Auth settings. No user action is required for routine CI.
- No live DB mutation, worker activation, provider upload/public post, paid upgrade, Production deployment, merge, main write, force-push or history rewrite.

---

## Latest authoritative reconciliation — 2026-12-01 (KST, exact PR #11 HEAD)

- Canonical repository: `justinhblee-prog/nexus_ai`; PR [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11), branch `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`.
- Exact PR HEAD: `95afe1ffa10c2120bc13050f116eb288f109626b`. PR remains **Draft / Open / Unmerged**.
- All four required workflows on this exact HEAD completed **SUCCESS**:
  - [NEXUS UI/runtime #46626356668](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46626356668): validate + production render integration passed; **794 Python tests ran, 2 optional tests skipped**, browser interaction checks and desktop/mobile screenshot artifact uploaded, production Docker image and real MP4 render/inspection passed.
  - [Shorts runtime #46626356951](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46626356951): Python checks and production Docker/MP4 render integration passed.
  - [Supabase isolated migration validation #46626356706](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46626356706): full repository migration replay from an empty isolated PostgreSQL 17 database; concurrent one-time PKCE consume/clear, two-user workspace RLS isolation, atomic platform variant/production batch RPCs, scheduled upload due-time/concurrency/cancel/retry/quarantine/recovery, privileged ACL assertions, and schema lint passed. This workflow did not touch live Supabase.
  - [Graphify Windows validation #46626357662](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46626357662): Windows graph build, integrity, and privacy-exclusion validation passed.
- Security refinement on this HEAD: trend-radar source-health errors and scan-summary error fields now pass through the shared credential redactor; regression coverage asserts inline Bearer and access-token values are not returned. The preceding test-fixture correction aligns the test with the actual radar table schema.
- The 2 skipped tests are optional tests in the lightweight Python suite; independent production-container MP4 render integration succeeded.
- Outstanding real-world gates remain: Windows/OneDrive backup restore and ACL acceptance; signed-in hosted two-user API E2E; owner-authorized YouTube private test upload; TikTok app/creator consent and provider E2E; owner decision on 16 live migrations and leaked-password protection; deferred Meta/LinkedIn adapters if retained in scope.
- Current canonical PR #11 Preview is **READY**: deployment `dpl_2bXhYv6YBCDnmk5SawuPepZNSLh1` (`https://neural-network-ck336giun-justinhblee-9540.vercel.app/`), branch alias `https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/`, built from documentation-only commit `5c6591890d20ad3efb17f37d578a1a3c930affe0`. Vercel build logs show `Build Completed` and `Deployment completed`; the application code is unchanged from validated code/test head `a185443451ab8ca82ae0e90a2a63b6b5e920273f`. The current docs-only head does not require a new deployment. Hobby quota did not block this Preview; no plan upgrade or Production deployment occurred.
- No live DB mutation, worker activation, provider upload/public post, paid upgrade, Production deployment, merge, main write, force-push, or history rewrite occurred.

---

## Authoritative status correction — 2026-12-01 (exact PR #11 verification)

This section supersedes older HEAD and CI status statements below; historical records remain for audit.

- Canonical PR: [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11), branch `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`. Exact PR HEAD at this reconciliation: `f1fee5b5a18f6f4b796f9f26159035d7331d3944`. Draft / Open / Unmerged.
- All four workflows on exact HEAD succeeded: [NEXUS UI/runtime #46620354809](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46620354809), [Shorts runtime #46620354836](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46620354836), [isolated Supabase #46620354839](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46620354839), and [Graphify Windows #46620354830](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46620354830).
- UI/runtime suite: 793 tests ran, 2 optional media tests skipped due to unavailable imageio-ffmpeg/Pillow in the lightweight environment; all executed tests passed. Browser interactions, desktop/mobile screenshots, production Docker build and real MP4 render/inspection passed.
- Shorts runtime, Windows script parsing, Supabase 43-migration isolated replay / two-user RLS / PKCE / batch and scheduled-upload tests / ACL / DB lint, and Graphify Windows validation all passed.
- Non-failing warnings: Pydantic class-based Config and Node.js `url.parse()` deprecations. Real MP4 integration passed despite the two optional lightweight-suite skips.
- Read-only live Supabase inventory remains 27 applied / 43 repository migrations (16 pending). Do not apply without owner approval and backup/rollback plan. Leaked-password protection remains a separate owner-approved Auth setting.
- Outstanding: real Windows backup/restore + ACL; authenticated two-user hosted API E2E; private YouTube test upload approval; TikTok app/creator consent and provider E2E; Meta/LinkedIn adapters and approvals.
- No live DB mutation, worker activation, provider upload/public post, paid upgrade, Production deployment, merge, main write, force-push, or history rewrite.

---

## Authoritative reconciliation — 2026-12-01 (KST)

This section supersedes all older status snapshots below. Do not repeat any item marked verified.

### Canonical integration
- Repository: `justinhblee-prog/nexus_ai`.
- Main integration PR: [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11), branch `feat/nexus-user-onboarding-web-oauth-20261127`, base `integration/nexus-full-stack-20261127`.
- PR #11 remains Draft / Open / Unmerged. Current application/test HEAD is `be11102a71380391bb702ff7c05a6037a28d3d19`; subsequent PR commits in this reconciliation update documentation only.
- Exact application/test HEAD `be11102a71380391bb702ff7c05a6037a28d3d19` passed all four workflows: [NEXUS UI/runtime #46607186517](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186517), [Shorts runtime #46607186521](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186521), [isolated Supabase #46607186536](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186536), and [Graphify Windows graph validation #46607186538](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186538).
- The Graphify implementation is integrated into PR #11: local code-only setup script, privacy exclusions, repository guidance, documentation, and Windows CI validation. The Windows runner produced and validated graph.json, GRAPH_REPORT.md, and graph.html, including node/edge integrity and secret/data exclusion checks. Sanitized graph.html + GRAPH_REPORT.md are published as artifact `nexus-graphify-visualization` in [run #46607186538](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186538), retained 7 days. This is a Windows CI graph build; the owner does not need to rerun setup. Subsequent PR commits in this reconciliation update documentation only; the application/test HEAD above remains the exact validated code SHA.

### Local Windows acceptance already supplied by the owner — VERIFIED
- Windows 11, Docker Desktop 29.9.3 / Compose 5.7.0, RTX 3070, NVIDIA driver 621.40 / CUDA 13.5, FFmpeg 9.1 with `h264_nvenc`, Ollama 0.40.17 and `qwen2.5-coder:7b`.
- Real local Ollama inference returned `NEXUS_LOCAL_INFERENCE_OK`.
- Real NVENC encode passed: H.264 1280×720, 30 fps, 3 seconds, 1,052,246 bytes.
- Relevant NEXUS Docker containers were observed running/healthy.
- These environment/inference/NVENC checks are complete. Do not ask the owner to repeat them.
- **REAL 13+17 END-TO-END BATCH — VERIFIED COMPLETE on the owner's Windows machine (Engine PR #20):** the initial run was 27/30 with three failures; strict Ollama output validation, sentence normalization, bounded regeneration retries, and duplicate-script rechecks were added and regression-tested. The follow-up run completed **30 successful / 0 failed** in **397.609 seconds** (~271.6 outputs/hour). Report preserved at `output\\content-batch-30\\content-batch-report.json`. It used local Ollama (`qwen2.5-coder:7b`), TTS, render, and ffprobe QA; `--allow-cloud-tts` was explicitly used, so Edge TTS/gTTS transmitted script text to external TTS services. No provider upload, human approval, or public post occurred. Do not ask the owner to rerun this batch.
- **SYNTHETIC FFMPEG/NVENC BENCHMARK — VERIFIED COMPLETE:** 30/30 synthetic clips passed in 14.275 seconds (~7,565.91 outputs/hour), selected encoder `h264_nvenc`. This measures FFmpeg encoding only and is not the full content batch. Do not ask the owner to rerun it.
- The scoped Engine PR #20 functionality is present in PR #11: local Ollama batch runner and benchmark, strict script generation/quality, platform metadata, factuality evidence, enhanced video QA, pixel-based subtitle layout with safe-area/contrast checks, visual-review contact sheets, and regression tests. The local delivery-session store/API, bounded queue visibility, immutable media fingerprint, and startup reconciliation are also present. Exact PR #11 code-head CI is recorded above. PR #20 remains a divergent Draft/Open branch; do not merge it wholesale. A full 56-file PR delta review found a few branch-only documentation/workflow/test artifacts, including an obsolete Streamlit test that does not match current `app.py`; these are not silently treated as missing product functionality.

### Parallel PR tracks — keep separate until a deliberate integration plan
- Engine PR [#20](https://github.com/justinhblee-prog/nexus_ai/pull/20), HEAD `934d686c67f7ab95e2876a03769707136af69229`, remains Draft/Open/Unmerged on `feat/nexus-nvenc-ci-20261130` and is divergent from PR #11. Its scoped rendering/throughput and local delivery-plan functionality has been independently verified in PR #11's source and CI. A 56-file delta inventory found the engine-specific workflow and several branch-only documents/tests; the workflow references `tests/test_streamlit_upload_reconciliation_ui.py`, which is absent from PR #11 and whose expected UI strings are also absent from current `app.py`. Do not port this workflow/test blindly or merge PR #20 wholesale. Remaining branch-only docs are candidates for selective review, not evidence of a missing runtime feature.
- Graphify PR [#21](https://github.com/justinhblee-prog/nexus_ai/pull/21) remains Draft/Open/Unmerged, but its five-file Graphify implementation has now been ported into PR #11 and passed the exact-HEAD Windows workflow above. Keep #21 open per repository safety rules; treat its implementation as integrated in PR #11 rather than merge it separately.
- Other tracked PRs remain open drafts; do not merge, close, or mark ready as part of this reconciliation.

### Vercel Preview — CURRENT CANONICAL PREVIEW VERIFIED
- Linked Vercel project: `neural-network` (Hobby plan), connected to `justinhblee-prog/nexus_ai`.
- Latest PR #11 Preview: [NEXUS STUDIO PRO Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/), deployment `dpl_2bXhYv6YBCDnmk5SawuPepZNSLh1`, state **READY**, built from commit `5c6591890d20ad3efb17f37d578a1a3c930affe0`. Vercel build logs confirm the production runtime build and deployment completed. This commit changes documentation only relative to the validated application/test head; the current docs-only head does not require another deployment. The previous Hobby quota warning is no longer current; no upgrade or Production deployment.
- Prior live smoke checks on the stable branch alias: `/` returned 200 with NEXUS workspace HTML; `/signup` returned 200; `/api/hosted/auth-config` returned 200 with the active Supabase project URL and browser-safe publishable configuration. The current deployment is READY, but this session did not repeat authenticated-browser visual acceptance.
- Protected hosted endpoints `/api/hosted/session`, `/api/hosted/workspaces`, and a workspace overview request returned 401 without a bearer token, as expected. This verifies the auth gate, not a signed-in user's end-to-end workspace experience.
- A separate stale Engine-track Preview from commit `d4a39c6...` returned 500 because that branch uses the legacy local FastAPI entrypoint. It is not the canonical PR #11 Preview and must not be used as the product preview.
- Production remains on older main commit `af8aa82195c2642623b5461a623c8bd0a8c99336`; no Production deployment or promotion was performed. Do not upgrade the Vercel plan.

### Live Supabase — READ ONLY
- Active project `ai_studio`, ref `lmdhgqfqvfyymfrovaty`, PostgreSQL 17.11.
- Current live migration inventory returned 27 applied versions through `20261129050137`; repository inventory is 43 migrations, leaving 16 unapplied. Isolated CI replay does not apply them to live.
- Read-only live inventory: 2 confirmed Auth users, both signed in within 7 days; 2 workspaces and 2 memberships; 1 connected YouTube connection and 1 active channel; 1 queued/pending/private job with no provider video ID; 1 persisted workspace preference (`intelligence` / `navy`); 4 Analytics snapshots. This confirms real hosted accounts, workspaces, connection, and preference data. Isolated CI verifies RLS; a signed-in two-user API isolation test was not run in this session.
- Real Windows Google OAuth refresh succeeded on 2026-12-01: refresh token present, valid state, required upload/read-only scopes, exit code 0. Do not request reauthentication.
- Current advisor snapshot: leaked-password protection disabled (warning); two authenticated SECURITY DEFINER function warnings; private-schema RLS-without-policy informational findings; unused-index informational findings. These were inspected only.
- No live schema/data/ACL mutation, migration application, auth setting change, or worker activation was performed.

### Remaining acceptance gates (do not relabel as code-complete)
1. Signed-in browser E2E of the hosted Supabase-authenticated workspace and its tenant-scoped APIs.
2. Execute a real Windows/OneDrive encrypted backup and isolated restore acceptance test.
3. Execute a YouTube private test upload using the already-authenticated account; verify provider privacy status and video ID.
4. Complete TikTok app approval, creator `video.upload` consent, verified media URL configuration, and provider E2E.
5. PR #20 scoped delivery-session/API/UI functionality is already present in PR #11. Keep the divergent PR unmerged; selectively review only genuinely unique, current documentation/workflow artifacts and reject stale references.
6. Implement/verify deferred Instagram, Facebook, and LinkedIn adapters and external app approvals if they remain in product scope.
7. Decide separately whether/when to apply the 16 pending live Supabase migrations.

### Safety boundary
No PR merge/close, main-branch write, force-push/history rewrite, live DB mutation, worker activation, provider upload/public post, paid upgrade, or Production deployment is authorized by this status update.

---

---

## Authoritative current state — 2026-11-30

- Canonical repository: `justinhblee-prog/nexus_ai`; branch: `feat/nexus-user-onboarding-web-oauth-20261127`; PR [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11) remains **Draft / Open / Unmerged**; base: `integration/nexus-full-stack-20261127`. Latest validated application/test head: `40ccff1df90e61d26d5cbed4628fb2b138b32ef5`; latest documentation-only PR head `b70fdf413e082dc8508d7ca27a0da97cbb2383e7` also passed all three required GitHub workflows (NEXUS UI/runtime #46387468627, Shorts runtime #46387468687, isolated Supabase #46387468622)..
- All three required workflows completed **SUCCESS on this exact application/test SHA**:
  - NEXUS UI/runtime [#46386556737](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46386556737): **668 Python tests**, governance and Docker Compose checks, Python compilation, browser JavaScript validation, safe 30-output dry-run, Playwright desktop/mobile interactions and screenshots, production Docker image and real MP4/FFmpeg integration.
  - Shorts runtime [#46386556603](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46386556603): **668 Python tests**, Windows PowerShell parser validation, browser syntax, Docker production image and real MP4 render integration.
  - Isolated Supabase [#46386556677](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46386556677): all 43 migrations replayed from an empty local database; PKCE concurrency, tenant RLS, platform variant create/retry, scheduled upload recovery, privileged ACL, DB lint and clean stack shutdown.
- **LOCAL-SEC-001 — VERIFIED:** safe local first-run credentials. .env.example has blank secret fields and enables authentication. PowerShell setup rejects placeholders, securely prompts for a real operator password, generates a random session secret as needed, updates existing settings without duplicate lines and never prints secrets. PowerShell parser and regression tests passed.
- **BACKUP-001 — VERIFIED (code/isolated tests):** added `scripts/nexus_backup.py` for encrypted local backups. It uses SQLite's online backup API, includes local database, output/export files and OAuth tokens, encrypts the archive with AES-256-GCM and PBKDF2-HMAC-SHA256, excludes .env, verifies the authentication tag and SHA-256 manifest, and restores only into a new destination. It refuses overwrites, rejects traversal/non-canonical paths and symlinks, and detects source files changing during capture. Seven isolated tests cover backup/restore, encrypted token contents, tamper/wrong-password failure, path safety, existing archive refusal, and concurrent destination-creation refusal. Final archive creation now uses an exclusive OS-level create (`O_CREAT | O_EXCL`) instead of a check-then-replace sequence, closing the race that could otherwise overwrite a file created after the initial existence check. See `docs/LOCAL_BACKUP_RECOVERY.md`.
- **BACKUP-002 — UNVERIFIED:** no real backup/restore has been executed on the user's Windows/OneDrive machine. CI uses synthetic data; local host data and OAuth token recovery still need a real host acceptance run.
- **VAR-001 — VERIFIED:** owner/admin/editor retry of an individual failed platform variant is wired through the review UI, role-checked API and authenticated atomic database RPC. Only a failed derivative on a parent still awaiting human review can be requeued; successful siblings are preserved and approved/rejected content cannot be reopened.
- Analytics KPI correction remains verified: subscriber count and subscriber net change are distinct, non-duplicated metrics.
- Safe 30-output planning dry-run allocates **30 variants across five editorial profiles (6 each)** using **13 original master scripts + 17 adapted variants**. This is not evidence of 30 real videos rendered daily or five active provider integrations.
- Repository migration inventory: **43** SQL migration files. Read-only live Supabase inventory remains **27 applied**, latest `20261129050137`; **16 remain unapplied live**. Isolated CI replay does not mutate the hosted project. Do not apply pending migrations without explicit approval.
- Vercel check for the validated application/test head `40ccff1df90e61d26d5cbed4628fb2b138b32ef5` completed **SUCCESS**. A later documentation-only PR-head check is blocked by the Free build-rate quota; no Preview for that docs-only head is claimed. No paid upgrade or Production deployment was used.
- TikTok Creator Inbox remains owner/admin-triggered, per-transfer consent-bound `video.upload`; app approval, creator consent, verified media URL configuration and provider E2E remain external gates. Direct Post/`video.publish` remains disabled. YouTube hosted workers remain disabled; real private test upload remains unverified. Instagram/Facebook/LinkedIn provider adapters and app reviews remain incomplete/deferred.
- Windows Docker/FFmpeg/Ollama/NVIDIA execution, actual 30-output benchmark, local API/CORS checks and real host backup/restore remain unverified on the user's host.
- Existing Google OAuth consent/account authentication is complete; do not request it again absent a real reauthorization error.
- No live Supabase migration/data/ACL mutation, hosted worker activation, provider upload/public post, account deletion, paid upgrade, Production deployment, PR merge, main-branch write, force-push or history rewrite occurred.


---

## Historical records — superseded snapshots retained for audit


## Authoritative latest PR-head reconciliation — 2026-11-30

- Repository: `justinhblee-prog/nexus_ai`; branch: `feat/nexus-user-onboarding-web-oauth-20261127`; PR #11 remains **Draft / Open / Unmerged**.
- Current PR head: `daaf3cc1398bc8c9bdadccefec279266d5e6acdc`. This head adds only documentation updates after the validated application/test head `b750e1d13f0d93441645185a9d06ae59384f94c7`.
- The three PR-triggered workflows on the exact application/test head `b750e1d...` are **completed / success**:
  - [NEXUS UI and runtime validation #46361758124](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46361758124)
  - [Shorts runtime checks #46361758096](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46361758096)
  - [Supabase local migration validation #46361758115](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46361758115)
- That application/test head passed 648 Python regression tests, Python compilation and browser JavaScript checks, Playwright desktop/mobile interactions, production Docker runtime image build and real MP4 render/inspection, plus isolated PostgreSQL migration replay, PKCE concurrency, workspace RLS isolation, scheduled-upload lifecycle/recovery, privileged ACL checks and DB lint. No new workflow run has been returned for the later documentation-only head.
- The combined status check on `daaf3cc...` reports Vercel **failure** with the `build-rate-limit` upgrade URL. Do not upgrade or deploy to Production; a current Preview deployment for this head is not confirmed.
- Latest documentation reconciliation confirms the TikTok hosted Creator Inbox path is a synchronous owner/admin-triggered `video.upload` transfer with per-transfer review/consent, provider credential refresh, signed media URL, durable idempotency/uncertain-outcome handling, delivery history and user-triggered status reconciliation. It is **not** a scheduled/worker publisher; app approval, creator scope consent and operator configuration remain external gates. Direct Post is disabled.
- Current provider readiness remains: YouTube private upload foundation; TikTok inbox transfer gated; Instagram/Facebook/LinkedIn adapters and provider approvals incomplete. The five editorial profiles in the 30-output planner are not five live publishing integrations.
- The 30-output plan and mocked/local benchmark harness are not proof of sustained daily throughput. Windows Docker/Ollama/NVIDIA execution and 30-output production benchmark remain unmeasured on the user's host.
- No live Supabase migration, hosted worker activation, provider upload/public post, paid upgrade, Production deployment, PR merge, main-branch write, force-push or history rewrite occurred in this reconciliation.

---

# NEXUS STUDIO PRO — Build Status

## Latest update — 2026-11-30 (local trend-to-script automation)

- Exact validated code/test head: `03ec90cf531b811aeb1c33f5ff3ca381b46f90ab`. PR #11 remains Draft/Open/Unmerged.
- Added `generate_short_content_batch` to `local_ollama.py`: private/local endpoint enforcement, configurable model and timeout, structured JSON output, exact item count, unique topic and length gates, untrusted trend-seed handling, and exclusion of recently used topics. Generation fails closed; no paid model fallback is called.
- Added `allocate_platform_targets` to `production_plan.py` so the planned per-platform counts are distributed across unique master jobs without duplicate platform/job pairs. Impossible allocations are rejected instead of silently under-producing.
- Added authenticated `POST /api/hosted/workspaces/{workspace_id}/production-batches/auto`. It reuses an idempotent existing batch when possible; otherwise it reads shared daily trends, falls back to saved topics or curated evergreen seeds, excludes recent workspace topics, generates the planned master scripts through local Ollama, assigns platform variants, and calls the atomic batch API.
- Added local-agent CORS support for the configured `NEXUS_HOSTED_APP_URL`; the dashboard's auto-batch action calls the user's local NEXUS API at `127.0.0.1:8503` / `localhost:8503` with the signed-in user's access token. The ordinary production-plan calculator remains non-mutating; only the separate auto action queues jobs.
- Exact-head UI/runtime [#46312455694](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46312455694) **SUCCESS**: 533 Python tests, Python compile, JavaScript syntax, Playwright browser interactions, production Docker image build, and real MP4 render/inspection passed.
- Exact-head isolated Supabase [#46312455700](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46312455700) **SUCCESS**: full empty-database migration replay, PKCE concurrency, two-user workspace RLS, atomic job/platform-variant/batch RPC integration, idempotent replay, changed-payload rejection, rollback, scheduled-upload recovery, privileged ACL validation, and DB lint passed.
- Operational boundary: the tests used mocked Ollama output and isolated Supabase only. The user's Windows local API/Ollama connection, CORS origin, actual generated scripts, real worker render, and throughput have not been verified. The live Supabase migration remains unapplied, the worker remains disabled, and no upload/publish or Production deployment occurred. 30 outputs/day remains an unbenchmarked target.
- Current platform gates: hybrid auto-batch requires at least two ready platforms and active target channels; non-source target platforms require exactly one active connected channel. TikTok provider setup/active channel and the other unready platform adapters remain outstanding. PR #11 stays Draft/Open/Unmerged.

## Latest update — 2026-11-30 (atomic hybrid production batch)

- Exact validated code/test head: `cd6454032512a0f76a3b9599b940090ec0ab546d`. PR #11 remains Draft/Open/Unmerged.
- Added authenticated `POST /api/hosted/workspaces/{workspace_id}/production-batches` and the `create_hosted_shorts_job_batch` RPC. The API validates workspace editor access, ready platform adapters, unique topics, active source channels, BCP-47 locale mapping, master-job count, total platform-variant count, and exact per-platform output allocation before one database call.
- Added repository migration `20261130050000_nexus_atomic_production_batch.sql`. The SECURITY DEFINER RPC uses an empty search path, workspace role checks, plan-vs-payload reconciliation, a per-workspace/user idempotency key and request fingerprint, and calls the existing atomic job/variant creation RPC inside one transaction. A failed item rolls back the batch and every earlier item; an identical retry returns the existing batch; a reused key with a different payload is rejected.
- Added API tests for a 15-master/30-variant hybrid batch, role denial, single-platform hybrid rejection, unsupported adapter rejection, duplicate topics, wrong master count, and source-channel/target mismatch. The isolated PostgreSQL integration script checks tenant isolation, exact job/variant counts, idempotent replay, changed-payload rejection, and rollback after a later item fails.
- Exact-head UI/runtime [#46310440796](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46310440796) **SUCCESS**: 519 Python tests, compile and browser syntax checks, Playwright browser interactions, production Docker image build, and three real FFmpeg/media integration tests passed.
- Exact-head isolated Supabase [#46310440838](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46310440838) **SUCCESS**: empty-database migration replay, PKCE concurrency, tenant RLS, platform variant plus batch RPC integration, scheduled-upload lifecycle/recovery, privileged ACL validation, and DB lint passed.
- Scope boundary: the dashboard now exposes a local-Ollama auto-batch action. The `/production-batches/auto` route selects public trend signals, falls back to the saved topic queue or a curated evergreen seed set, excludes recent topics, generates original Korean topic/title/script packages locally, allocates platform variants, and calls the atomic batch RPC. The ordinary plan endpoint remains plan-only; the auto action is separate. This code path has not yet been executed against the user's Windows/Ollama service.
- The batch RPC and auto-generation code were validated only in isolated CI with mocked local Ollama responses. No live Supabase migration, local Ollama invocation on the user's PC, worker activation, real batch render, public upload, publishing, Production deployment, paid service, merge, or main-branch write occurred. Actual Windows/GPU throughput remains unmeasured; 30/day is a target, not a benchmarked guarantee.
- Platform execution remains gated by ready adapters and active target channels. The batch endpoint requires at least two ready platforms and exactly one active target channel for each non-source platform in each job; the explicitly selected source channel can be one of multiple accounts on its own platform. Instagram/Facebook/LinkedIn adapters are not ready; TikTok still requires its provider configuration and an active channel. The UI calls the local API at port 8503; the local API must allow the exact hosted preview origin through `NEXUS_HOSTED_APP_URL` or `NEXUS_CORS_ALLOWED_ORIGINS`, and local Ollama must be configured (e.g. `NEXUS_OLLAMA_BASE_URL=http://host.docker.internal:11434`, `NEXUS_OLLAMA_MODEL=qwen2.5:7b`). PR #11 stays Draft/Open/Unmerged.

## Latest update — 2026-11-30 (migration history alignment verified on exact PR head)

- Current PR head at the time of this verification: `79131170fcf13ff2c299ce8d93dda47b4da6406e`; PR #11 remains Draft/Open/Unmerged.
- Repository-only migration filename correction is complete. The three filenames now match the already-applied live versions `20261128141813`, `20261128141816`, and `20261128141818`; their SQL bodies were previously confirmed identical to the stored remote statements apart from the final newline. The live migration list now aligns for all 27 applied versions. No remote migration repair, live schema change, or database write was performed.
- Exact-head UI/runtime CI [#46296865328](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46296865328) **SUCCESS**: regression suite, browser JavaScript checks, Playwright desktop/mobile browser interactions, Docker production image build, and real MP4 render/inspection passed.
- Exact-head isolated Supabase CI [#46296865337](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46296865337) **SUCCESS**: all 32 repository migrations replayed from an empty PostgreSQL 17 database; two-session PKCE consume/clear concurrency, tenant RLS isolation, scheduled-upload due-time/cancellation/recovery, privileged ACL assertions, and DB lint passed.
- Live Supabase remains 27 applied / 32 repository migrations. The five later migrations (PKCE verifier cleanup, approved-private schedule control plane, due-time scheduled upload worker, recorded-provider-ID recovery, atomic daily upload cap) are isolated-CI verified but remain unapplied to live Supabase. Seven consumed legacy OAuth state rows still retain `code_verifier`; live cleanup remains approval-gated.
- Existing Preview deployment remains older than the validated source. The Free Vercel deployment quota was exhausted; wait for reset and do not upgrade or use Production deployment. Authenticated cached-Analytics visual acceptance remains unverified.
- Workers remain disabled. No live upload, account deletion, worker activation, live migration, Production deployment, paid service, merge, main-branch write, force-push, or OAuth re-consent occurred.


## Latest update — 2026-11-30 (live-state and migration-history reconciliation)

- Reconciled the three filename-only migration-history mismatches in the repository: renamed the migration files to the exact already-applied remote versions `20261128141813`, `20261128141816`, and `20261128141818`. Before the rename, the SQL bodies were confirmed identical to the stored remote migration statements after trimming the final newline. This was a repository-only filename correction; no live migration repair, schema change, or database write was performed. The five later unapplied migrations remain gated. Exact-head isolated Supabase CI is still pending; do not treat this filename correction as fully verified until that workflow passes.
- Read-only live Supabase confirms PostgreSQL 17.11 and 27 applied migration versions. The three filename-only mismatches have been aligned in the repository to the already-applied remote versions; five newer repository migrations remain unapplied. No live history or schema was changed.
- Fresh read-only live inventory: 2 workspaces / 2 memberships; 1 active YouTube channel; 1 queued/pending/private Shorts job with no rendered output or provider video ID; 2 Analytics snapshots; 0 trend signals, scans, or saved topics. Seven consumed legacy OAuth state rows retain PKCE verifiers. Do not retry/delete/upload the queued job or repeat completed Google OAuth consent.
- Latest real Analytics snapshot remains channel-matched and fetched at `2026-11-29 17:13:24.27117+00 UTC`; real metrics are retained, not replaced with fixtures.
- Security advisor: private-schema RLS/no-policy informational findings, two previously reviewed authenticated SECURITY DEFINER warnings, and leaked-password protection disabled on Free plan. No live ACL/Auth change or paid upgrade.
- Validated application/test source head `1010b53381e2e6c68ca02b2b1a3c82dd56cda649`: UI/runtime #46292839934 and isolated Supabase #46292839965 **SUCCESS** on that exact code/test head (467 tests; browser desktop/mobile; runtime image/MP4; PostgreSQL 17.11 migration replay, PKCE concurrency, tenant RLS, schedule/recovery, ACL and DB lint). The later documentation-only PR head `3a91d0b348ed4ae9ff3dca9760a12d466662b572` also had successful runs #46293360583 and #46293360548. Subsequent branch updates are documentation-only; no application, test, or migration files changed.
- PR #11 remains Draft/Open/Unmerged. PR description typo corrected and migration drift documented. Preview refresh remains gated by Vercel Free quota; no paid upgrade or Production deployment.
- Hosted acceptance still pending: authenticated cached-Analytics browser render, cross-device preferences, trend ingestion, render/QA/review, private upload and live worker health/recovery. Workers remain disabled. Windows runtime/recovery requires the user's host; SNS provider registrations remain deferred.

Last reconciled: 2026-11-30 — live-state and migration-history reconciliation

## Latest update — 2026-11-30 (security review closure and TikTok account-deletion safeguard)

- Exact validated application/test head: `1010b53381e2e6c68ca02b2b1a3c82dd56cda649`; the current PR head contains documentation-only reconciliation after this validated application/test head.
- UI/runtime workflow [#46292839934](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46292839934): **SUCCESS** — 467 Python regression tests, browser JavaScript validation, Playwright desktop/mobile checks (four visual themes and independent A/B/C/D layouts), Docker production runtime image, and real MP4 render/inspection.
- Isolated Supabase workflow [#46292839965](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46292839965): **SUCCESS** — full empty-database migration replay; PostgreSQL 17.11 assertion (`server_version_num=170011`); two-session PKCE consumption (exactly one caller receives the verifier and persisted value is cleared); two-user tenant RLS; scheduled-upload due-time/concurrency/cancellation/quarantine/provider-ID recovery; privileged ACL assertions; and DB lint.
- Closed the outstanding PR #11 PKCE verifier-retention review thread after confirming the row-lock/consume/clear transaction and the exact PostgreSQL 17.11 concurrency test. Seven legacy consumed PKCE rows remain in live Supabase because the cleanup migration has not been applied there.
- Fixed a separate account-deletion security defect: TikTok refresh-token `invalid_grant` no longer counts as confirmed grant revocation. The worker retains encrypted credentials, blocks the deletion request, and does not proceed to Storage/workspace/Auth deletion. Helper-level and full-worker regression tests are included in the 467 passing tests.
- Live Supabase remains **27/32** migrations. The PKCE cleanup and four schedule/upload migrations are code/isolated-CI verified but not applied live. Hosted workers remain disabled.
- Vercel Preview remains on an older deployment because the Free API deployment quota is exhausted; the four new visual themes are CI-verified but not yet served by the Preview alias. No upgrade or Production deploy.
- PR #11 remains Draft/Open/Unmerged. No live DB mutation, account deletion, worker activation, provider credential change, YouTube upload, paid service, Production deployment, merge, or OAuth re-consent.

## Latest update — 2026-11-30 (PKCE review closure and PostgreSQL 17 assertion)

- Current PR head at this reconciliation: `4576be83528fa51425a7f76362cdaf654b688ac9`. Application/browser-test baseline `123a593e6a9bf5de810e38d856b2ce65d2289d0a` passed UI/runtime workflow [#46291109023](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46291109023) (465 regression tests, desktop/mobile Playwright including four visual themes, Docker runtime image, real MP4 render) and isolated Supabase workflow [#46291108963](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46291108963) (full migration replay, PKCE concurrency, tenant RLS, schedule recovery, ACL checks, DB lint).
- Resolved the outstanding PR #11 review thread on `consume_youtube_oauth_state`: migration `20261129140000_nexus_oauth_pkce_verifier_cleanup.sql` locks the eligible state row, copies the one-time verifier locally, clears the persisted verifier and marks the state consumed in the same transaction, and returns the verifier once. The isolated two-session integration test confirmed exactly one caller receives the verifier and the stored value is NULL.
- Strengthened `supabase/operations/test_oauth_pkce_concurrent_consume.sh` with a PostgreSQL 17 version assertion because the review specifically cited PG17. This latest test-only change is awaiting its new exact-head CI run; do not call the new guard verified until that run passes.
- Current PR #11 remains Draft/Open/Unmerged. Vercel Preview refresh remains blocked by the Free API deployment quota; the current browser alias still serves an older source than the four-theme changes. No upgrade, Production deploy, live DB migration, worker activation, upload, or OAuth re-consent.
- Live Supabase remains 27/32 migrations. The PKCE cleanup migration is code/isolated-CI verified but is still not applied live; seven legacy consumed rows remain a separately approved live cleanup task.

Repository: `justinhblee-prog/nexus_ai`
Active branch: `feat/nexus-user-onboarding-web-oauth-20261127`
Latest fully validated PR test head: `8e163d560b42b5f3c939cc1bebb42712c48812ee` (test-only follow-up); latest application-source head: `0270608bb0cbd505543b6ef3c4b7e6586447c7c6`
Integration PR: [#11 — Draft / Open / Unmerged](https://github.com/justinhblee-prog/nexus_ai/pull/11)

> The development work ledger is authoritative for task-level acceptance and dependencies. This summary is reconciled against the live PR and exact-head CI on 2026-11-30. The latest validation section below supersedes older historical run/head references.

## Latest exact PR-head validation — 2026-11-30 (Analytics cache read coverage)

- Exact current PR head: `8e163d560b42b5f3c939cc1bebb42712c48812ee`; this follow-up changes only `tests/test_hosted_analytics_api.py`, not application source or migrations.
- UI/runtime workflow [#46289278795](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46289278795): **SUCCESS**. All 460 regression tests passed, including new assertions for workspace/channel/provider-scoped 12-hour Analytics snapshot reads and the initial workspace GET-to-render path. Playwright real browser interactions and desktop/mobile screenshot artifact passed; production runtime image build and MP4 render/inspection passed.
- Isolated Supabase workflow [#46289278824](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46289278824): **SUCCESS**. Empty-database migration replay, two-session PKCE consumption, two-user workspace RLS isolation, scheduled upload due-time/concurrency/cancellation/quarantine/provider-ID recovery and atomic daily-cap race, privileged ACL assertions, and schema lint all passed.
- Preview deployment [`dpl_6QTpx6ZRXSeXGwjfqjcEUNz1ke6n`](https://vercel.com/justinhblee-9540/neural-network/6QTpx6ZRXSeXGwjfqjcEUNz1ke6n) is **READY** on application-source commit `ef413b8a5957bcad3e939f82c1d81d0b54d40df9`, which is unchanged by the later test-only commit. The stable branch alias resolves to this deployment.
- Live Analytics readback remains 2 real snapshots for the same active workspace/channel; latest fetch `2026-11-29 17:13:24 UTC` (2026-11-30 02:13 KST), with provider channel identity matching. The authenticated non-refresh browser render is still not independently observable from the available tools; code and regression coverage now verify that the initial workspace load requests and renders the saved snapshot.
- Live Supabase migration history remains **27/32**. The five later migrations (PKCE verifier cleanup, schedule control plane, scheduled execution worker, recorded-upload recovery, and atomic daily quota) are repository/CI-verified but not applied to the live project.
- PR #11 remains Draft/Open/Unmerged. No live migration, worker activation, YouTube upload, Production deployment, merge, main write, paid service, or repeat OAuth consent occurred.

## Latest exact-head validation — 2026-11-30 (daily quota hardening)

- Validated application/test head: `0270608bb0cbd505543b6ef3c4b7e6586447c7c6`; UI/runtime [#46284596451](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46284596451) and isolated Supabase [#46284596486](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46284596486) both **SUCCESS**.
- Added migration `20261130020000_nexus_atomic_upload_daily_cap.sql`: scheduled and immediate upload claim RPCs share an LA-day advisory transaction lock and reserve capacity for in-flight leases before provider I/O. Same-day ambiguous quarantined outcomes also consume quota; recorded provider IDs remain recoverable without another upload.
- Isolated DB integration verifies the ambiguous-outcome reservation and races the scheduled and immediate queues with one remaining slot; exactly one claim succeeds. Full migration replay, PKCE concurrency, tenant RLS, schedule lifecycle/recovery, privileged ACL, and DB lint passed.
- UI/runtime CI passed governance, compilation, Python regression tests, browser interactions, production runtime image build, and MP4 render/inspection.
- No live DB mutation, worker activation, YouTube upload, Production deployment, merge, main write, paid service, or repeat OAuth consent. PR #11 remains Draft/Open/Unmerged.

## Previous exact-head validation — 2026-11-30

- Validated application/test head: `a4081a8a37e087a20a746ff6d0c99cc6a0621d2a`; UI/runtime [#46281188801](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46281188801) and isolated Supabase [#46281188885](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46281188885) both **SUCCESS**.
- Added migration `20261130010000_nexus_preserve_recorded_upload_recovery.sql` to prevent the immediate-queue expiry sweep from failing an expired scheduled upload whose provider video ID is already persisted. The integration test now calls the immediate-queue fallback before due-queue recovery and verifies the recorded ID and `uploading` state survive, then finalizes the same video ID.
- UI/runtime CI passed Python regression tests, browser interaction checks, production runtime image build, and real MP4 render/inspection. Supabase CI passed empty-database migration replay, PKCE concurrency, two-user tenant RLS, due scheduled claim/retry/cancellation/quarantine/provider-ID recovery, privileged ACL checks, and DB lint.
- No live database mutation, worker activation, YouTube upload, Production deployment, merge, main-branch write, paid service, or repeat OAuth consent occurred. PR #11 remains Draft/Open/Unmerged.
- Preview read-only reconciliation: the branch alias currently resolves to READY deployment `dpl_BEYU2bu1ctgnFuF8QUzioMta3DZz` (`neural-network-b0xn44q5y-justinhblee-9540.vercel.app`) built from commit `7391754926a2e2615a41339ba820128e8050a97a`. No deployment record exists for validated application/test head `a4081a8a37e087a20a746ff6d0c99cc6a0621d2a` or documentation head `f87f7cf389027c5d2c1b1929a8fe5f9f9544c051`. Commits after `7391754` contain the new SQL migration, its test-fixture corrections, and documentation only; the Preview is therefore not exact-head and does not include the latest migration. Do not treat it as hosted scheduled-upload acceptance. No manual deployment or paid quota action was attempted.

## Verified source and CI

- Product/repository identity is NEXUS STUDIO PRO in `justinhblee-prog/nexus_ai`. The separate `justinhblee-prog/shorts` repository is unrelated and must never be used for this project.
- Latest fully validated application/test head: `f476016ab9f762102c45654052219f8d872756ac`; UI/runtime workflow [#46277734309](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46277734309) and isolated Supabase workflow [#46277734265](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46277734265) both succeeded on this exact head. PR #11 targets `integration/nexus-full-stack-20261127` and remains Draft/Open/Unmerged.
- Latest application/test head UI/runtime workflow [#46270561754](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46270561754): SUCCESS; `validate` and `render-integration` jobs passed, including regression tests, schedule UI contract tests, browser interactions/screenshots, production runtime image, and real MP4 render/inspection.
- New schedule migration replay on source head `9b6dc14c9217705102e301d86b850cf512b1c510` [#46269936456](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46269936456): SUCCESS; isolated local Supabase migration replay and lint passed. The later `21124227` commit only corrects a Python API-test fixture; no migration changed. Exact-head Supabase workflow [#46270561730](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46270561730) completed SUCCESS on `aa5bd9302c0eb67db281df28fde9a6c77e92ad31`; the isolated migration replay and lint job passed.
- The latest UI/runtime run validates exact application/test head `211242271bd449de1d84e5bf18e2f2168204e8c0`. The schedule migration replay passed on `9b6dc14c9217705102e301d86b850cf512b1c510`; the only subsequent source/test change was a Python test-fixture correction, with no SQL migration changes. The exact-head Supabase workflow [#46269988336](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46269988336) subsequently completed SUCCESS on `211242271bd449de1d84e5bf18e2f2168204e8c0`. Documentation-only commits after `21124227` have not been independently CI-verified. No live Supabase mutation or Production deployment was made.

## Current product status

- Eight workspace views and four selectable themes are implemented. Fixture-driven desktop/mobile browser and screenshot checks pass; current hosted Preview/user-browser visual acceptance remains separate.
- Google OAuth consent and account authentication were completed by the account owner. Existing provider evidence confirms the YouTube connection and encrypted refresh credential. Do not ask for repeat consent/authentication unless Google explicitly requires reauthorization.
- PKCE verifier minimization and tenant RLS isolation are VERIFIED in isolated CI. Seven legacy consumed PKCE rows still need a separately approved live cleanup; do not apply it without approval.
- Analytics provider refresh and live snapshot persistence are VERIFIED on 2026-11-30 after the account owner triggered the Preview refresh: 2 `shorts_analytics_snapshots` rows were read back for the same active workspace/channel; latest `fetched_at` was `2026-11-29 17:13:24.27117+00` UTC. The stored provider channel ID matches the active linked channel. The returned real metrics were 0 for views/likes/comments/shares/watch time and 3 subscribers; do not replace these with sample values. The GET cache path (12-hour saved-snapshot read) is implemented, but authenticated browser rendering of the cached response remains IMPLEMENTED_UNVERIFIED.
- Workspace preferences, discovery/topic queue, create-render-QA, human review, private upload, and worker retry/recovery have implementation/test foundations but lack required live hosted acceptance. Hosted workers remain disabled.
- Scheduled publishing control plane and execution integration are IMPLEMENTED_UNVERIFIED: durable owner/admin schedule management; due-time-only claim RPC; schedule-specific lease/claim; immediate-queue exclusion for all scheduled/cancelled jobs; provider-ID reuse to finalize without duplicate upload; and uncertain-outcome quarantine are implemented. The worker prioritizes due schedules and actual execution remains disabled by default. The isolated PostgreSQL test passed on exact head: not-before timing, overlapping concurrent claim, cancellation exclusion from due and immediate queues, ambiguous expired-lease quarantine, and recovery using a persisted provider video ID. Live hosted acceptance remains pending.
- Live render/upload/trend workers remain disabled. The existing live job must not be automatically retried or deleted.

## Remaining acceptance and blockers

| Area | Status | Required next acceptance / blocker |
|---|---|---|
| OAuth provider refresh + snapshot persistence | VERIFIED | User-triggered authenticated Preview refresh returned provider metrics and wrote 2 workspace/channel-matched snapshots; latest fetch `2026-11-29 17:13:24 UTC` |
| Analytics saved-snapshot cache/UI read | IMPLEMENTED_UNVERIFIED | Confirm the existing authenticated browser renders the saved 12-hour snapshot on a non-refresh page load |
| Workspace preferences | IMPLEMENTED_UNVERIFIED | Hosted cross-device persistence acceptance |
| Discovery and saved-topic queue | IMPLEMENTED_UNVERIFIED | Real trend ingestion and topic persistence; worker is disabled |
| Create → render → QA | IMPLEMENTED_UNVERIFIED | Authorized hosted render and asset verification; worker is disabled |
| Human review lifecycle | IMPLEMENTED_UNVERIFIED | Live rendered review item, approve/reject, and audit event |
| Private YouTube upload | IMPLEMENTED_UNVERIFIED | Explicit human approval and approved private test-channel upload; no public visibility |
| Scheduled publishing control plane | IMPLEMENTED_UNVERIFIED | API/schema and schedule lifecycle tests implemented; latest UI/runtime CI passed. Isolated migration replay passed on the migration-bearing commit. UI integration is implemented and CI-tested; live hosted acceptance remains pending. |
| Scheduled execution worker | IMPLEMENTED_UNVERIFIED | Due-time claim/lease, cancellation exclusion, ambiguous-outcome quarantine and persisted provider-ID recovery are implemented. Exact-head isolated PostgreSQL integration test passed. Live hosted provider execution remains disabled and requires separate operational approval |\n| Worker health/retry/recovery | IMPLEMENTED_UNVERIFIED | Mocked worker lifecycle and exact-head SQL claim/quarantine/recovery tests pass. Live heartbeat/hosted recovery remains unverified |
| Live PKCE legacy cleanup | BLOCKED | Seven legacy rows; separate explicit live-migration approval required |
| Live anonymous/default ACL hardening | BLOCKED | Secure DBA session and explicit approval required |
| Leaked-password protection | BLOCKED | Supabase Free-plan limitation; no paid upgrade authorized |
| Current-source Preview deployment | BLOCKED | Branch alias is READY on older commit `7391754`; no deployment exists for exact validated source/test head `a4081a8` or current docs head `f87f7cf`. Latest SQL migration is not live. Wait for free quota/Git integration; do not manually bypass or upgrade. |
| Windows local runtime / backup / restore | BLOCKED | Requires execution on the user's Windows host |
| External SNS provider registrations | DEFERRED_BY_USER | Batch registration later, as requested |

## Safety and operating constraints

- Keep PRs Draft/Open/Unmerged. Never push to `main`, merge, force-push, rewrite history, or deploy to Production.
- Treat live Supabase as read-only absent explicit approval. Do not apply live migrations, alter ACL/Auth settings, mutate user data, activate workers, or revoke credentials.
- Do not enable paid APIs/infrastructure, upgrade plans, or purchase quota. Wait for free quota reset.
- YouTube upload must remain private-only and requires final human approval.
- Do not repeat completed Google OAuth consent or account authentication.
- Do not treat mocked CI, static HTML, or an older READY Preview as proof of live provider/device behavior.
- Do not use Work mode, Claude, Codex, or the separate Shorts repository for NEXUS work.


## Scheduled upload worker integration-test addition — 2026-11-30 15:00 KST

- Validated test head: `f476016ab9f762102c45654052219f8d872756ac`.
- Added `supabase/operations/test_due_scheduled_upload_claims.sh` and wired it into the isolated Supabase workflow after the migration replay and tenant RLS checks.
- The disposable PostgreSQL test verifies: no claim before `scheduled_at`; exactly one claimant while a second transaction overlaps the row lock; cancelled schedules are excluded from both due and immediate queues; expired leases without a persisted provider ID are quarantined and terminal; and a persisted provider video ID can be reclaimed solely for finalization after lease expiry.
- Test fixtures use a synthetic Auth user/workspace and are deleted on exit. No existing live user, live database, OAuth credential, or provider account is touched.
- The hosted upload worker remains disabled by default. No YouTube upload, live Supabase mutation, Production deployment, merge, main-branch write, paid service, Claude, or Codex use occurred.


## Scheduled upload SQL acceptance — exact-head CI passed

- Exact validated head: `f476016ab9f762102c45654052219f8d872756ac`.
- UI/runtime [#46277734309](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46277734309): SUCCESS. Regression tests, browser checks, production runtime image build, and offline MP4 render/inspection passed.
- Isolated Supabase [#46277734265](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46277734265): SUCCESS. Full empty-database migration replay, PKCE concurrency, tenant RLS isolation, scheduled-upload SQL lifecycle test, privileged ACL assertions, and DB lint passed.
- Scheduled-upload test output: “not-before, single concurrent claim, cancelled exclusion, ambiguous-outcome quarantine, and recorded-provider-ID recovery all passed.”
- The test uses disposable synthetic identities only. No live Supabase mutation, worker activation, YouTube upload, Production deployment, merge, main-branch write, force-push, or paid service occurred.


## Live Analytics acceptance — 2026-11-30

- The account owner completed the requested “실제 Analytics 새로고침” action in the authenticated NEXUS Preview.
- Read-only Supabase verification found 2 rows in `public.shorts_analytics_snapshots`; both belong to the same active workspace and linked YouTube channel. Latest `fetched_at`: `2026-11-29 17:13:24.27117+00` UTC. Stored `provider_channel_id` matches the channel row.
- The latest real provider result contains views/likes/comments/shares/watch minutes = 0 and subscriber count = 3. These are provider-returned values, not test fixtures.
- This verifies the authenticated provider refresh and durable snapshot write. The route's non-refresh GET path selects matching snapshots fetched within 12 hours, but the authenticated browser's cache-read/render result has not yet been independently confirmed.
- No OAuth re-consent, schema migration, worker activation, upload, merge, main write, paid plan, or Production deployment was performed. PR #11 remains Draft/Open/Unmerged.

## Discovery trend-to-topic save correction — 2026-11-30

- Fixed the Discovery “주제 저장” request to send the API/database-supported `trend_radar` source enum (previous UI value `trend-radar` was rejected by request validation).
- Added a browser contract regression test. Validated application/test head: `9425590cdf60751ec4b2e32ae4713d18a8fa1d97`.
- UI/runtime workflow [#46289980220](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46289980220): **SUCCESS** — 461 Python regression tests, Playwright browser interactions, desktop/mobile checks, Docker runtime image, and real MP4 render/inspection.
- Isolated Supabase workflow [#46289980237](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46289980237): **SUCCESS** — empty-database migration replay, PKCE concurrency, tenant RLS isolation, scheduled-upload lifecycle/recovery, privileged ACL assertions, and DB lint.
- Discovery/trend persistence, topic queue, and workspace preferences API/UI were reviewed against their migrations. No other actionable defect was confirmed in this pass.
- Live Supabase remains unchanged; hosted workers remain disabled; no upload, Production deployment, merge, main write, force-push, OAuth re-consent, or paid service occurred. PR #11 remains Draft/Open/Unmerged.

## Four reference-based visual themes — 2026-11-30

- Added four independently selectable visual themes based on the source design guidance in `VoltAgent/awesome-design-md`: Spotify, Pinterest, RunwayML, and Apple. Reference files are linked in `docs/NEXUS_VISUAL_THEMES.md`.
- Kept the existing A/B/C/D Intelligence, Creator, Global, and Operations structural layout selector independent from the new visual theme selector.
- Implemented distinct palette/surface/shape/type treatments, theme-specific accent defaults, immediate preview, accessible pressed states, and a single-column mobile picker. Existing user-editable accent, card style, density, font, and chart settings remain.
- Theme preferences continue to persist per authenticated user/workspace using the existing preferences API. A compatibility adapter maps the four new descriptive theme keys onto the existing database enum (`spotify→navy`, `pinterest→light`, `runwayml→black`, `apple→charcoal`), so no live schema migration or data mutation is needed.
- Added regression tests for all four theme selectors, distinct theme tokens, accent defaults, responsive/accessibility behavior, and backwards-compatible preference storage.
- No brand logos, proprietary font files, or brand artwork are bundled. No live DB changes, OAuth changes, paid services, Production deployment, merge, or main-branch write.

### Four-theme validation and Preview deployment gate — 2026-11-30

- Exact application/browser-test head `123a593e6a9bf5de810e38d856b2ce65d2289d0a`: UI/runtime workflow [#46291109023](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46291109023) **SUCCESS** (465 regression tests, Playwright desktop/mobile checks for four visual themes and independent layout presets, Docker runtime image, real MP4 render); isolated Supabase workflow [#46291108963](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46291108963) **SUCCESS**.
- The browser suite confirms four distinct visual theme palettes and mobile selection, while the existing A/B/C/D layout compositions remain independently selectable.
- Vercel Preview deployment creation was blocked by the Free API deployment quota (more than 100 deployments; retry after 24 hours). Existing branch Preview remains on prior deployment source `2b337ab6`; latest theme changes are validated in GitHub CI but are not yet served by the Preview URL.
- No paid plan/upgrade, Production deployment, live database mutation, or merge was attempted. Keep PR #11 Draft/Open/Unmerged.


## Hybrid daily production planning and platform adaptation — 2026-11-30

- Added \`production_plan.py\`: deterministic hybrid production planning with a default target of 30 outputs/day, minimum 5 per selected platform, balanced allocation, and configurable original-content share. The target expands to \`max(30, platform_count × 5)\`.
- Added authenticated tenant-scoped \`POST /api/hosted/workspaces/{workspace_id}/production-plan\`. It verifies workspace membership and rejects duplicate/unknown platform IDs. It is plan-only and does not insert jobs, render media, approve content, or publish.
- Added a Dashboard production-planner panel for platform IDs and original-content share. The panel displays planned totals and each platform's current adapter/connectability state.
- Added \`platform_adaptation.py\`: local FFmpeg transcode profiles for vertical platforms (1080×1920) and LinkedIn (1080×1350), H.264/AAC output, audio loudness normalization, safe output-path handling, metadata packaging, and per-platform failure isolation. It explicitly leaves upload and final review to existing guarded workflows.
- Added unit/API/UI contract tests and included both new modules in the CI compile list.
- Exact PR head \`60156268157b99e57161117473cc164075e98d01\`:
  - UI/runtime workflow [#46301954330](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46301954330): **SUCCESS** — 484 Python regression tests, browser JavaScript syntax, Playwright browser interactions, Docker production runtime build, and existing real MP4 render/inspection.
  - Isolated Supabase workflow [#46301954301](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46301954301): **SUCCESS** — empty-database migration replay, PKCE concurrency, two-user workspace RLS isolation, scheduled-upload lifecycle/recovery, privileged ACL validation, and DB lint.
- Platform adaptation is now connected to the hosted render worker, tenant-scoped variant inventory, private preview API, and Studio/Review UI. The LinkedIn derivative has a real FFmpeg/ffprobe integration test; YouTube/TikTok worker paths have mocked worker-level coverage plus real FFmpeg profile tests. Thirty-per-day throughput has not been benchmarked on the user's Windows/GPU machine.
- The current platform list is a provider capability catalogue, not a claim that every platform is connected or publish-ready. Instagram, Facebook, and LinkedIn are currently planning-only until their adapters and approvals are implemented.
- No live Supabase migration/data/ACL/Auth mutation, worker activation, actual upload, Production deployment, merge, main-branch write, force-push, OAuth re-consent, or paid service was performed. PR #11 remains Draft/Open/Unmerged.


## Hosted platform-variant pipeline integration — 2026-11-30

- Application/test source head before documentation reconciliation: `2c754eb7dcdd214b8bc8357bc1fda9448518defb`.
- Added repository migration `20261130030000_nexus_job_platform_variant_inventory.sql`:
  - tenant-scoped `shorts_job_platform_variants` inventory, composite workspace/job/channel foreign keys, RLS read isolation, and a review-pending asset-reference constraint;
  - authenticated `create_hosted_shorts_job` SECURITY DEFINER RPC checks workspace editor membership and creates the parent job plus platform targets atomically;
  - direct authenticated variant INSERT/UPDATE grants are withheld; writes occur through the validated RPC or server-side service role.
- Hosted job API accepts optional `platform_ids` and calls the atomic RPC. Existing clients that omit the field default to the explicitly selected source channel's platform. Duplicate, unknown, and not-yet-ready platform adapters are rejected before RPC execution.
- Hosted render worker now reads queued platform targets, runs the FFmpeg profile for each target, validates each derivative, uploads each file to private Storage, creates a `rendered_video` asset row, and records per-platform metadata/QA/status. A failed derivative is isolated and does not discard a valid master or successful sibling derivatives.
- Added a workspace-authorized variant inventory API that issues 5-minute signed preview URLs only for review-pending private assets. Studio UI now allows selecting connected target platforms; Review UI can display original and per-platform previews.
- Added API, worker, UI-contract, and migration tests, plus a real FFmpeg/ffprobe integration test for the LinkedIn 1080×1350 H.264/AAC profile. Added an isolated PostgreSQL shell test for atomic RPC creation, cross-workspace RLS, and denial of direct authenticated variant writes; wired it into the Supabase migration workflow.
- Verification status: **IMPLEMENTED_UNVERIFIED**. Exact current source head `2c754eb7dcdd214b8bc8357bc1fda9448518defb` has no completed exact-head GitHub Actions run recorded yet. The Vercel status remains blocked by the Free build-rate limit; no new Preview was deployed.
- Remaining integration gaps:
  - only YouTube and TikTok currently have channel schema/adapter foundations; Instagram, Facebook, and LinkedIn remain unavailable for hosted job targeting until provider/channel support is implemented;
  - non-source target platforms require exactly one active connected channel; the explicitly selected source channel disambiguates multiple accounts on the source platform;
  - Review previously updated the parent job and variant rows in separate requests; a new database RPC now performs both updates atomically, with exact-head CI validation pending. Variants remain non-independently publishable;
  - localized title/description metadata and local Ollama fallback are implemented; translated subtitles, voice tracks, and semantic video re-editing remain pending;
  - real Windows/GPU throughput for the 30/day hybrid target is not benchmarked.
- The new migration has **not** been applied to live Supabase. Hosted workers remain disabled. No real upload, public publishing, OAuth re-consent, Production deployment, paid service, merge, main-branch write, force-push, or history rewrite occurred. PR #11 remains Draft/Open/Unmerged.


### CI failure remediation and current verification gate — 2026-11-30

- The first UI/runtime run on source head `2c754eb7dcdd214b8bc8357bc1fda9448518defb` was [#46303355004](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46303355004): compile and browser JavaScript syntax passed; the Docker render-integration job passed; the Python regression job failed on three compatibility issues (legacy job-create test expected direct INSERT instead of the new RPC, the in-memory end-to-end worker fixture lacked the new empty-variant method, and an ambiguous-finish mock lacked an empty variant list).
- Fixed those three test-contract issues in subsequent commits. Also corrected a substantive QA issue: the existing Shorts QA gate requires 1080×1920, so LinkedIn 1080×1350 derivatives now use a profile-aware QA wrapper that retains codec/audio/duration checks while validating the correct target dimensions. The real FFmpeg/ffprobe integration test now runs that QA wrapper against the generated LinkedIn file.
- Final parent-job approval/rejection now synchronizes review-pending derivative states to approved/rejected through a tenant/job-scoped service-role update. If this secondary synchronization fails, the API returns an explicit pending status and the UI warns rather than claiming synchronization succeeded.
- Added a PostgreSQL integration script for atomic job+variant creation, source-channel selection, cross-tenant RLS, and denial of direct authenticated variant writes; wired it into the isolated Supabase workflow.
- Latest source/test head: `d6335bf7a7742b4dbfc7e2fbda8685d9317679c9`. No completed GitHub Actions run is recorded for this exact head yet. The earlier Supabase workflow [#46303354984](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46303354984) was cancelled before its jobs ran. Therefore the fixes and new SQL/FFmpeg tests remain **not yet CI-verified**.
- Vercel status remains blocked by the Free deployment/build-rate quota. No Preview or Production deployment was created. Continue to keep PR #11 Draft/Open/Unmerged and do not apply the migration to live Supabase or activate workers.


### Final review-state test alignment — 2026-11-30

- Updated the Review UI contract test to assert the new explicit variant-state synchronization result and warning message after owner/admin approval or rejection.
- Latest source/test head: `54873d7ac945d750df8f0037ccbcc9a2ac2cad5d`. This is a test-only change after `f3b1600f62ca2b140146787811a4b4098f4f8d03`; application code is unchanged.
- No exact-head GitHub Actions result is available yet. Status remains **IMPLEMENTED_UNVERIFIED** until both UI/runtime and isolated Supabase workflows pass on the current source/test head.


### Exact-head UI/runtime verification and Supabase migration verification — 2026-11-30

- Latest code/test head: `74bb7c33f6c87c1085a1e6f58d5cebf53fa23594`.
- UI/runtime workflow [#46303920943](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46303920943): **SUCCESS**.
  - 500 Python regression tests passed.
  - Python compile, browser JavaScript syntax, Playwright desktop/mobile interaction checks passed.
  - Docker production image build and all 3 real media integration tests passed, including the new FFmpeg/ffprobe LinkedIn 1080×1350 derivative and profile-aware QA.
- Isolated Supabase workflow [#46303845588](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46303845588): **SUCCESS** on source head `887906aaac4d26d057e397e81a1a44bce291e349`. It replayed all repository migrations from an empty database and passed PKCE concurrency, workspace RLS, the new atomic platform-variant RPC/direct-write-denial test, scheduled-upload recovery, privileged ACL checks, and DB lint. The only code/test change between that source head and `74bb7c3` is a unit-test assertion updating the expected REST RPC allowlist string.
- The exact-head isolated Supabase workflow [#46303920955](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46303920955) also **SUCCESS** on `74bb7c3`: empty-database migration replay, PKCE concurrency, workspace RLS, atomic platform-variant RPC/direct-write denial, scheduled-upload lifecycle/recovery, privileged ACL checks, and DB lint all passed.
- Vercel continues to report the Free build/deployment rate limit. No new Preview deployment was created.
- The platform-variant migration remains repository-only and has not been applied to live Supabase. Hosted workers remain disabled. PR #11 remains Draft/Open/Unmerged.


### Final exact-head CI result — 2026-11-30

- Code/test head `74bb7c33f6c87c1085a1e6f58d5cebf53fa23594`: UI/runtime [#46303920943](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46303920943) **SUCCESS** and isolated Supabase [#46303920955](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46303920955) **SUCCESS**.
- UI/runtime: 500 Python regression tests, compile checks, browser JavaScript syntax, Playwright interactions, production Docker image, and 3 real media integration tests all passed.
- Supabase: empty database replay of all migrations, PKCE concurrency, two-user workspace RLS, platform-variant atomic RPC + direct-write denial, scheduled-upload recovery, privileged ACL validation, and DB lint all passed.
- This confirms the new variant schema/RPC and real FFmpeg LinkedIn derivative path in isolated CI only. No live Supabase migration was applied and no worker was activated.
- Vercel remains blocked by the Free deployment/build quota. PR #11 remains Draft/Open/Unmerged.


### Platform copy localization extension — 2026-11-30

- Latest code/test head: `d6335bf7a7742b4dbfc7e2fbda8685d9317679c9`.
- Added optional per-platform BCP-47 locale preferences to hosted job creation, persisted on each `shorts_job_platform_variants.locale`, and exposed in Review.
- Added conservative internal platform copy targets for title/body/hashtag count and platform text-field mapping. These are NEXUS editorial targets, not claims about provider hard limits. Existing hashtags are deduplicated and capped; no tags or factual claims are invented.
- Added optional `local_ollama.py` translator using a configured local Ollama service only. The endpoint is restricted to localhost, `host.docker.internal`, private IPs, or `.local` hosts. No hosted or paid translation API is called. If no local endpoint is configured or translation fails, source-language copy is preserved and the localization state is explicitly recorded. Human review remains required.
- Added optional worker configuration: `NEXUS_OLLAMA_BASE_URL`, `NEXUS_OLLAMA_MODEL`, and `NEXUS_OLLAMA_TIMEOUT_SECONDS`. The worker was not activated and no Ollama process was started.
- UI/runtime workflow [#46305394104](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46305394104) **SUCCESS** on code head `6cb9074`: 509 Python regression tests, compile, browser JavaScript syntax, Playwright browser interactions, production Docker image, and 3 real FFmpeg media integration tests passed. The only subsequent change to reach `d6335bf` corrected SQL JSON fixture quoting in the isolated DB test script.
- Supabase workflow [#46305586431](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46305586431) is running for exact head `d6335bf`. A prior attempt failed because JSON double quotes were stripped by the shell in the SQL test fixture; the fixture now uses `jsonb_build_object` and is being revalidated. Do not mark exact-head Supabase validation complete until it finishes.
- No live Supabase migration, worker activation, public upload, publishing, Production deployment, paid service, merge, main write, force-push, or history rewrite. Vercel Preview remains blocked by the Free build-rate limit. PR #11 remains Draft/Open/Unmerged.


### Atomic human-review state transition — 2026-11-30

- Added `20261130040000_nexus_atomic_platform_variant_review.sql`.
- New authenticated SECURITY DEFINER RPC locks the parent job row, verifies owner/admin membership, rejects invalid or stale review decisions, and updates the parent approval state plus all `review_pending` platform variants in one database transaction.
- Approval and rejection API routes now call only this RPC through the verified user JWT. The former two-request parent update + service-role variant synchronization path has been removed.
- Added API tests for approve/reject RPC routing, REST RPC allowlist coverage, SQL migration contract assertions, and a PostgreSQL integration test for atomic parent/variant approval plus cross-workspace denial.
- Exact code/test head: `0224f17d25813f46e777dfe7b00a9bf4e2bb5a01`. UI/runtime workflow [#46307364304](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46307364304) **SUCCESS** and isolated Supabase workflow [#46307364300](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46307364300) **SUCCESS**. The UI workflow passed 512 Python regression tests, browser interaction checks, production Docker image build, and real MP4 render/inspection. The Supabase workflow replayed all migrations from an empty database, passed PKCE concurrency, workspace RLS, platform-variant creation/RLS, atomic parent+variant review, scheduled-upload lifecycle/recovery, privileged ACL validation, and DB lint.
- No live migration, worker activation, actual upload, publishing, merge, main write, or paid service. PR #11 remains Draft/Open/Unmerged.


### Atomic review exact-head verification — 2026-11-30

- Code/test head `0224f17d25813f46e777dfe7b00a9bf4e2bb5a01`.
- UI/runtime [#46307364304](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46307364304): **SUCCESS** — 512 Python regression tests, compile, browser JavaScript syntax, Playwright interactions, production Docker image build, and real MP4 render/inspection passed.
- Isolated Supabase [#46307364300](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46307364300): **SUCCESS** — full empty-database migration replay, PKCE concurrency, two-user RLS, platform variant RPC and direct-write denial, atomic parent/variant approval and tenant denial, scheduled-upload recovery, privileged ACL validation, and DB lint passed.
- This verifies the atomic review RPC in an isolated database only. The new migration remains unapplied to live Supabase. Worker activation, actual upload/publishing, and Production deployment remain disabled.
- PR #11 remains Draft/Open/Unmerged. No paid services or main-branch writes were used.


### Queue lease test stability and latest exact-head verification — 2026-11-30

- Test-only fix: changed the queue retry test's deliberately short 1-second lease to 60 seconds while retaining explicit expiry by setting the first lease deadline to zero. This removes scheduler/timing dependence without weakening stale-lease ownership checks.
- Latest code/test head: `1425d88448f4ac4d56f057e6b3e747db4ed84870`.
- UI/runtime [#46307900077](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46307900077): **SUCCESS** — 512 Python regression tests, browser interactions, Docker image build, and real MP4 render/inspection passed.
- Isolated Supabase [#46307899994](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46307899994): **SUCCESS** — migration replay, PKCE concurrency, workspace RLS, platform variant inventory/RLS, atomic review RPC, scheduled-upload recovery, privileged ACL validation, and DB lint passed.
- No live database migration, worker activation, actual upload/publishing, Production deployment, paid service, merge, or main write. PR #11 remains Draft/Open/Unmerged.


### Daily hybrid batch safeguards and local Ollama API wiring — 2026-11-30

- Tightened production-batch request validation and the atomic batch RPC to enforce at least 30 platform outputs per batch and at least 5 outputs per selected platform. The declared plan, master-job count, variant count, and per-platform allocation must reconcile inside the database transaction.
- Found a runtime wiring defect: `/production-batches/auto` executes in the `shorts-center` API container, but the Ollama environment had only been passed to the separate render-worker container. Added `NEXUS_OLLAMA_BASE_URL`, `NEXUS_OLLAMA_MODEL`, and `NEXUS_OLLAMA_TIMEOUT_SECONDS` to the API container environment.
- Added a regression test asserting all three Ollama settings are passed to the API service.
- Exact code/test head `89c97d179f28c58c6213c24a5098a69b62fad16b`: UI/runtime [#46313264710](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46313264710) **SUCCESS** — Docker Compose validation, Python regression suite, Playwright browser interactions, production Docker image, and real MP4 render/inspection.
- Isolated Supabase [#46313264719](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46313264719) **SUCCESS** — full migration replay, PKCE concurrency, workspace RLS isolation, atomic batch/variant RPC checks, scheduled-upload recovery, privileged ACL checks, and database lint.
- These are CI/isolated-environment results only. The user's Windows API/Ollama connectivity, generation quality/latency, hosted worker execution, and actual 30-output daily throughput remain unverified. No live migration, worker activation, upload/publishing, Production deployment, paid service, or merge was performed. PR #11 remains Draft/Open/Unmerged.


### Exact-head parallel completion — 2026-11-30

- Code/test head: `3008c3b2d336a2d6df209a7870dda9919e3c1715`.
- UI/runtime [#46318678911](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46318678911) **SUCCESS** — 551 regression tests, Python compile, Docker Compose, browser JS syntax, Playwright, desktop/mobile screenshots, production Docker build, real MP4 render/inspection.
- Supabase [#46318678914](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46318678914) **SUCCESS** — all 37 migrations replayed from empty local DB; PKCE concurrency; two-user RLS; canonical original/adaptation variant RPC; scheduled upload lifecycle/recovery; privileged ACL; DB lint.
- Upload internal cap 3/day removed; defaults 30/day and configurable; original/adaptation ratio dynamic; creative platform variants now require a local Ollama rewrite and lineage; local-only procedural visuals are topic/scene-specific; paid AI is opt-in only.
- Vercel Preview for this exact head is READY and returns HTTP 200.
- Live Supabase remains 27/37 migrations applied (10 pending). No live migration, worker activation, upload/publishing, Production deployment, paid service, or merge. PR #11 remains Draft/Open/Unmerged.
- Still unverified: Windows host/Ollama/GPU sustained throughput, 30 distinct eligible outputs/day, and actual provider publishing. Platform publishing adapters beyond YouTube remain incomplete; TikTok needs `video.publish` approval, and Meta/LinkedIn require their permissions/app reviews and adapters.


## 2026-11-30 — Current exact-head verification and provider capability correction

- Current integrated PR #11 head: `10a6d6e0e3778eefc5bdc190846b6e1c3751bcdd`. PR remains Draft / Open / Unmerged.
- Exact preceding code head `c8b1b0da6d930c50cbb2f4bff6f6d4afea0ffd4c` passed all three exact-head CI workflows: NEXUS UI/runtime [#46359151782](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46359151782), Shorts runtime [#46359151707](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46359151707), and isolated Supabase [#46359151695](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46359151695). UI/runtime and Shorts production Docker/MP4 render integrations passed; the Python regression suite passed 648 tests. Supabase fresh-stack migration replay, PKCE concurrency, two-user RLS, platform-variant RPC, scheduled-upload lifecycle/recovery, privileged ACL, DB lint, and clean stack shutdown all passed.
- A docs-only follow-up commit `af097dc072a0bbd978cd26c62e9f463a49a9c176` records these results and the provider-scope correction. Its exact-head NEXUS UI/runtime [#46360054879](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46360054879), Shorts runtime [#46360054854](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46360054854), and isolated Supabase [#46360054860](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46360054860) workflows all completed **SUCCESS**; the regression suite remained at 648 passing tests, browser/desktop/mobile checks and production MP4 rendering passed, and the full isolated database lifecycle suite passed.
- Vercel check on the preceding code head remains blocked by the Free deployment build-rate quota. The earlier READY Preview on head `3008c3b...` is not evidence for this newer head. No paid upgrade or Production deployment.
- Provider capability correction: TikTok **creator-inbox delivery** requires the Content Posting API `video.upload` approval plus the creator's explicit `video.upload` consent. TikTok **Direct Post/public publishing** is a separate path requiring `video.publish` approval and remains disabled. The inbox adapter is isolated and is not enabled for the hosted production worker until verified media URL ownership, consent UX, token/scope persistence, tenant routing, durable delivery state, reconciliation, rate budgets, and end-to-end provider validation pass.
- The 30-output/day acceptance harness is a local dry-run/benchmark plan, not a completed sustained throughput result. Windows/NVIDIA/Ollama hardware execution and real 30-distinct-output daily performance remain unverified. Format allocations across TikTok/Instagram/Facebook/LinkedIn do not imply connected or approved publishing accounts.
- No live Supabase migration, worker activation, real provider upload, public post, paid service, Production deployment, main write, PR merge, force-push, or history rewrite was performed.


## 2026-11-30 — TikTok Creator Inbox capability documentation reconciliation

- Reviewed the current hosted API implementation and its tests at integrated source head `6b14bb5aedd5896467daca4013fdf7dbc174f85b`. The owner/admin-triggered Creator Inbox path is wired through the hosted UI/API: per-transfer preview digest and consent, approved variant/destination checks, encrypted provider-bound credential refresh, short-lived verified-prefix signed media URL, durable idempotency/uncertain-outcome ledger, per-account rate budgets, delivery history, and owner/admin-triggered status reconciliation.
- Corrected `docs/SOCIAL_PLATFORM_INTEGRATIONS.md` and the current-status preamble in `docs/TIKTOK_INBOX_UPLOAD.md` so they no longer describe the consent UI/API and credential/status path as wholly unintegrated.
- Exact boundaries remain: the route is a synchronous, explicitly initiated Creator Inbox transfer, not a render-worker/queue dispatcher or scheduled publisher. TikTok Content Posting API app approval and creator-granted `video.upload` remain external gates; operator flags and verified media URL prefix remain fail-closed. Direct Post/public publishing remains disabled. Instagram/Facebook/LinkedIn remain non-connectable and require their own app approvals/adapters.
- Documentation-only commits: `08e11265061350f75d6152a2cb1080ca539ba56f` and `ef56622b703e29fde56859c5d20f3f61208f99bf`. No application code or database schema changed. No provider API call, live migration, worker activation, upload, public post, paid service, Production deployment, merge, main write, force-push, or history rewrite occurred.
- Exact-head PR-triggered workflow runs were not returned for the docs-only head at the time of this entry. The preceding integrated application head `6b14bb5aedd5896467daca4013fdf7dbc174f85b` remains validated by UI/runtime `46360471129`, Shorts runtime `46360471132`, and isolated Supabase `46360471146`, all **SUCCESS**. This documentation correction does not claim a new application-code validation.


### Analytics subscriber KPI correction — 2026-11-30

- Application/test head: `bb358ac6fb712f00c41f0dc1191d05a66d035ace`.
- Fixed a UI defect where the Analytics view displayed the total subscriber count twice. The fifth KPI now displays net subscriber change (subscribers gained minus subscribers lost), preserving the total subscriber count as a distinct metric.
- Added regression assertions that both metrics render and the total subscriber-count card appears exactly once.
- Exact-head NEXUS UI/runtime workflow [#46367710959](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46367710959) **SUCCESS** — 653 Python regression tests, browser JavaScript validation, Playwright desktop/mobile interactions, safe 30-output dry-run, Docker production image build, and 3 real MP4/FFmpeg integration tests.
- Exact-head Shorts runtime workflow [#46367710997](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46367710997) **SUCCESS** — Python/runtime and Windows setup checks, browser syntax, queue/auth/audit tests, Docker production image, real MP4 render and six-source Discovery connectivity diagnostic.
- Exact-head isolated Supabase workflow [#46367710972](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46367710972) **SUCCESS** — all 42 repository migrations replayed from an empty database; PKCE concurrency, two-user RLS, platform-variant RPC/RLS, scheduled-upload recovery, privileged ACL and DB lint passed.
- This is code/CI verification only. No live Supabase migration, worker activation, real upload, public publishing, Production deployment, paid service, merge or main-branch write occurred. PR #11 remains Draft/Open/Unmerged.
- Vercel remains blocked by the Free build-rate quota; no new Preview for this source head is claimed.


## 2026-12-01 — Authoritative engine and local delivery-plan reconciliation

This entry supersedes earlier statements in this file that PR #20's delivery-session/API/UI portion was not integrated.

- Current PR #11 source branch before this documentation reconciliation: `bac53b9bf2320720a418149bafcca8ee768cc615`.
- Direct source inspection confirms the engine/rendering path is present in PR #11: MoviePy-bundled FFmpeg resolution; NVENC auto-selection; strict explicit-NVENC behavior; CPU fallback; renderer integration; and bundled-FFmpeg/encoder regression tests.
- The 30-output dry-run/execution harness, throughput benchmark, script generation/quality, platform adaptation, subtitle layout/safe-area checks, media QA, and visual review tooling are also present. The owner's prior 30/30 Windows batch remains verified and was not repeated.
- Local delivery-session scope is present in PR #11: immutable media SHA-256 plan identity; idempotent SQLite store; bounded keyset-paginated list and summary/read APIs; local-only plan creation; startup reconciliation of planned sessions against job existence and media integrity; and regression tests for changed media and pagination. These endpoints do not call providers and explicitly keep upload/publish authorization false.
- Exact source-head Actions all succeeded: NEXUS UI/runtime [46642520678](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46642520678), Shorts runtime [46642520768](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46642520768), isolated Supabase [46642520774](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46642520774), and Graphify Windows [46642520701](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46642520701).
- ENG-001 is VERIFIED in PR #11. PR #20 remains Draft/Open/Unmerged on a divergent branch; do not merge it wholesale. Reopen only for a separately identified, non-duplicated delta or regression.
- No local batch rerun, provider upload, public post, worker activation, live database mutation, paid service, Production deployment, merge, main write, force-push, or history rewrite occurred.

## Authoritative verification update — 2026-12-02 (latest two-track candidate)

- Canonical repository: `justinhblee-prog/nexus_ai`; candidate [PR #33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, application/test head `b43ad4f7c23c2d373512a167f253ebb72588416e`.
- PR #33 independently rechecked **Draft / Open / Unmerged**. Source PRs #29–#32 also remain Draft/Open/Unmerged. No main write, merge, force-push, production deploy, live worker activation, or public upload.
- NEXUS UI/runtime [run #46784217999](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46784217999): **SUCCESS**; validate reported **876 tests, 2 skipped, 0 failures**. Render integration and Windows encrypted backup/isolated restore succeeded.
- Shorts runtime [run #46784218003](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46784218003): **SUCCESS**; Python checks and MP4 render integration passed. Public feed connectivity check reported **10/10 successful sources** (Google News KR/US/JP/UK, BBC News, Google Trends KR/US/JP/GB, Hacker News). This proves source connectivity during CI, not persistence into the owner's live Supabase project.
- Supabase local migration validation [run #46784218071](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46784218071): **SUCCESS**. Isolated migration replay, tenant-isolation/studio-settings checks, scheduled-upload claim safety, privileged ACL assertions (zero direct anon ACL entries for storage.objects and zero anon defaults in checked public objects), and schema lint all passed. No live Supabase project was mutated.
- Trend API fix evaluates freshness per KR/US/JP/GB market, preserves fresh shared records, and fills only missing/stale markets from optional read-only public-feed snapshots. Provenance is explicit (`shared_public_signals` / `on_demand_public_feeds`), with `fallback_regions` and market summaries. Regression test confirms KR preservation/no duplication while missing US/JP are filled. On-demand remains disabled by default.
- Operational acceptance remains outstanding: actual live Supabase ingestion/persistence, user's Windows/Ollama batch path, local machine rendering, authenticated provider private-upload E2E, and latest-head Vercel Preview. Hosted workers and publishing remain disabled; human approval remains mandatory. Vercel Preview build was blocked by the free build-rate limit; no paid upgrade or production deploy was attempted.


## Superseding reconciliation — 2026-12-02 (current PR #33 candidate)

This section supersedes older status entries above when they identify a different current PR head, application/test head, test count, or Preview status. Historical entries remain for audit only.

- Canonical repository: `justinhblee-prog/nexus_ai`; current integrated candidate: [PR #33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, base `integration/nexus-parallel-stack-reconcile-20261202`.
- Current PR head is documentation-only SHA `2cdebf4231ffb34d9a9b5921bbf61224ddcf1173`. The exact application/test SHA verified by the latest four workflows is `5b3fffae629fee7e5633dac985a4909c89a8c9db`; do not claim that the later documentation-only head itself received a fresh runtime CI run.
- Exact application/test-head workflows: NEXUS UI/runtime [46826883683](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883683), Shorts runtime [46826883651](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883651), isolated Supabase migration replay [46826883624](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883624), Graphify Windows [46826883622](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883622) — all **SUCCESS**. Python suite: 894 passed, 2 skipped. Browser PC/mobile and Discovery→Studio provenance flow, storyboard/voice preview, Windows encrypted backup/isolated restore, production MP4 render, isolated full migration replay and DB lint passed.
- PR #33 and source PRs #29–#32 are Draft/Open/Unmerged; mergeable. No merge, main write, force-push, history rewrite, Production deploy, live database mutation, worker activation, credential/ACL/Auth change, upload/publication, or paid upgrade.
- Latest READY Vercel Preview that could be verified is deployment `dpl_HkATzRXtkW1Vao47EtFNuMBxXJi1`, source SHA `9d9c970621b09e3bef82c455ed0a288ed90ad34a`; it is stale and is **not** evidence for application/test SHA `5b3fffae`. A newer deployment attempt was blocked by the Vercel Free daily deployment quota. No current-head Preview exists.
- Live Supabase remains read-only: 27 applied / 48 repository migrations / 21 pending; no live migration or data mutation. Live trend tables remain unpopulated; hosted trend worker remains disabled. The 46-market migration was validated in isolated CI only.
- Remaining owner-controlled acceptance: approved maintenance window + backup/rollback for 21 migrations; live trend ingestion and persistence; hosted two-user RLS E2E; user's Windows/Ollama and local MP4 verification; explicitly authorized private YouTube E2E; TikTok app/creator approval and provider E2E; fresh Preview after quota permits. Human approval remains mandatory before uploads.



---

## Current authoritative handover — 2026-12-02

- Canonical repository: `justinhblee-prog/nexus_ai`; PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`.
- Exact PR head verified immediately before this documentation update: `69a447375945217d1c3c56f67e0f2440f6cb239f`. PR #33 is Draft / Open / Unmerged / mergeable. Keep it that way; no merge, main write, force-push, or history rewrite.
- Four workflows completed SUCCESS on that exact application/test head: Graphify Local Knowledge Graph Validation (`46846288119`), NEXUS UI and runtime validation (`46846288164`), Shorts runtime checks (`46846288205`), and Supabase local migration validation (`46846288223`). The current-head regression run reported 901 Python tests passed and 2 skipped. These are CI results, not hosted/live acceptance.
- Frontend correction: the four presets are distinct dashboard/product systems, not navigation-only variants: A Spotify (dark/green, compact signal + queue hierarchy); B Pinterest (light/warm/red, discovery board); C RunwayML (near-black/silver, dense source/coverage analysis); D Apple (light/blue, spacious market overview). Palette, card treatment, navigation shell, dashboard emphasis and information hierarchy change by preset; underlying market data/provenance and approval-gated workflows remain consistent. Latest exact-head UI CI verifies all four theme palettes and dashboard content, settings, mobile theme picker/navigation, screenshots, render integration and encrypted Windows backup/restore.
- Backend safeguards remain: trend provenance is validated and passed from Discovery into Studio; human approval is mandatory; upload defaults private. No public auto-publish.
- Live Supabase is unchanged and not rollout-ready: 27/48 migrations applied (21 pending); trend signal tables currently empty and observation/settings schema is not yet fully deployed. No live migration/data/security/Auth/ACL mutation; worker remains disabled. Real trend ingestion and hosted two-user RLS E2E remain operational gates.
- Vercel Preview for current head remains unavailable due Free daily deployment quota. No retry, paid upgrade, or Production deployment.
- Still requires separate owner/device/provider acceptance: approved live DB maintenance+backup/rollback window, live 46-market ingestion, hosted two-user RLS E2E, user-device Windows/Ollama run, explicitly authorized private YouTube E2E, TikTok app/creator approval/provider E2E, and a fresh Preview after quota reset.
- No live DB mutation, worker activation, credential/ACL/Auth change, provider upload/publication, paid upgrade, Production deployment, merge or main-branch write was performed.


## 2026-12-02 — Parallel frontend customization + hosted production chunk orchestration

- Frontend `workspace.html`: dashboard widget choices are now editable per theme and ordered with up/down controls; order and visibility are stored in the existing tenant-scoped workspace preference payload. Theme defaults remain distinct (Spotify signal/queue, Pinterest discovery/ideas, RunwayML source/analysis, Apple operating/decision overview). Widgets continue to use the same underlying workspace data and provenance.
- AI Studio now accepts a user-entered total platform-output target (default 30, no arbitrary HTML/API upper bound), displays the number of atomic chunks, and can query chunk progress. If a multi-chunk request partially fails, the UI retains the original request key and parameters and offers a resume action; switching workspaces discards that pending retry state.
- Backend `api_server.py`: hosted auto-production target no longer has the previous 200-output Pydantic ceiling. It calculates the overall plan, partitions master jobs into balanced chunks of at most 100, enqueues each chunk through the existing atomic `create_hosted_shorts_job_batch` RPC, and uses a deterministic request fingerprint + per-chunk idempotency key. Previously committed chunks are reused on retry; later chunks can continue after a partial failure.
- Each chunk persists parent request ID, index/count, and expected total in its existing batch plan JSONB. Added a workspace-member/user-scoped progress endpoint that reports queued/rendering/review/failed chunk counts, expected/pending chunks, jobs and variants; reads are paginated in stable 1,000-row pages.
- Chunk partitioning validates that every chunk can meet the requested per-platform minimum and the existing 30-output minimum. When the request cannot be divided into valid <=100-master-job transactions while preserving those floors, the API rejects it before generation rather than silently changing the target.
- Manual single-transaction `/production-batches` remains capped at 100 master jobs, matching the database RPC constraint. The hosted auto route is the cumulative chunked path. This does not imply physically unlimited compute, queue throughput, storage, or platform publishing quotas.
- Regression coverage added for >200 output requests, 300-output/212-master chunking, chunk metadata, tenant-scoped progress, configurable UI volume, widget ordering, and same-key partial retry. Exact-head CI for application/test HEAD `bcc60548f06557d51d64c0cd549fd526855275ab` is currently running: NEXUS UI/runtime [46875607966](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46875607966), Shorts runtime [46875607996](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46875607996), Graphify [46875608045](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46875608045), isolated Supabase migration validation [46875608078](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46875608078). Do not mark verified until these exact-head runs complete.
- No real large-volume Ollama generation was executed; tests mock generation. No live Supabase migration/data mutation, worker activation, external TTS, account/credential change, upload/publication, deployment, merge, main write, force-push, or history rewrite. PR #33 remains Draft/Open/Unmerged.


## Exact-head follow-up — 2026-12-02

- Application/test candidate advanced to `1e0b9609a59cbebc766874387a90aea1ccb559cc` after correcting two test-fixture/assertion issues found by CI: exclusion arrays are now passed as immutable per-chunk snapshots (so later chunks do not mutate the prior generator call's recorded input), and the high-minimum rejection test now matches the API's actual validation message. No production behavior was weakened to make tests pass.
- Latest exact-head workflows have been queued: NEXUS UI/runtime [46877437841](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46877437841), Shorts runtime [46877437812](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46877437812), Graphify [46877437904](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46877437904), isolated Supabase migration validation [46877437805](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46877437805). These must complete successfully on this exact SHA before this follow-up is marked verified.
- PR #33 remains Draft/Open/Unmerged. No deployment, live migration, worker activation, external TTS, provider upload/publication, paid upgrade, merge, main write, force-push, or history rewrite.
