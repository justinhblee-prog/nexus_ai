## Map-first dashboard cleanup — 2026-12-15

- PR #175 keeps the live Global Intelligence map as the dashboard's single primary surface. Retired duplicate hero, market summary, coverage, KPI, and legacy dashboard cards are hidden; the workspace selector and refresh/sample controls remain above the map.
- Added a UI contract regression preventing the old dashboard clutter from returning.
- Exact application/test head: `5bcafc1cfa081824fd46164143be7f5b9ee6e4e3`.
- Exact-head NEXUS validation and NEXUS UI/runtime workflows: SUCCESS. The change-scope filter skipped production MP4 render and Windows encrypted backup/restore because this was an HTML/CSS presentation-only change. No Graphify or isolated Supabase workflow was triggered for this head.
- Related map-country selection behavior remains verified on PR #178 exact head `ecad1092e4499b6c67752150dcdd2a7790d1dfc6`: NEXUS validation, UI/runtime, Graphify, and isolated Supabase workflows all SUCCESS.
- PR #175 remains OPEN / DRAFT / UNMERGED. No merge, live database change, worker activation, provider request/publication, production deployment, paid upgrade, or alternate hosting target.

---

## NEXUS-GLOBAL-MAP-RELATIONSHIP-EVIDENCE-COUNT-I18N-20261214

- **Status: IMPLEMENTED — exact-head CI pending.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`, application/test head `f4423cf7b3358a058cd7ae13e49dea76c7c34d8c`.
- Localized both populated evidence-panel counts: total verified relationships and observation evidence records. English and Japanese dictionary entries now accompany the Korean source labels; the map UI uses the translation helper for both counts.
- Added regression assertions for the populated relationship count, observation evidence count, and EN/JA dictionary entries. Re-read the branch files and confirmed all five expected code/test conditions are present at this head.
- GitHub Actions returned no workflow runs for the content-API commits at this check. Exact-head CI remains **NOT VERIFIED**; no local test execution is claimed.
- No live database write/migration, worker activation, provider request/publication, deployment, merge, main write, force-push, history rewrite, or paid upgrade.

---

## Latest implementation — localized populated relationship count — 2026-12-14

- PR #175 branch `fix/nexus-discussed-map-first-dashboard-20261211`, application/test head `1d9cda525c691fe5ed6c652824754d6de776e5b2`.
- The populated evidence-panel relationship count now uses the existing KO/EN/JA translation key instead of hard-coded Korean text; a UI contract assertion covers the localized expression.
- Exact-head GitHub Actions were not returned for the two content-API commits at this check. CI is **NOT VERIFIED**; no local execution is claimed.
- No live DB write/migration, worker activation, provider request/publication, deployment, merge, main write, force-push/history rewrite, or paid upgrade.

---

## Latest verified global-map route animation batch — 2026-12-14

- PR #175 exact application/test head: `f4440967ab83ad2a64e1d2f67a30d993063ce6f9`; PR remains OPEN / DRAFT / UNMERGED and mergeable.
- The map's evidence-backed relationship routes now reveal in a staggered sequence (capped delay), then animate a normalized dashed flow. SVG paths use `pathLength="1"`; dash pattern and flow offset are normalized to that path length. Reduced-motion mode remains static.
- Added UI contract assertions for route order/delay, normalized path length, dash pattern, and flow keyframe.
- Exact-head GitHub Actions: NEXUS validation SUCCESS; NEXUS UI/runtime SUCCESS; Graphify SUCCESS; Supabase local migration validation SUCCESS.
- This verifies CI/isolated checks only. It does not prove that a live account currently has reviewed relationship rows to display; routes remain hidden without source-backed evidence. Timeline playback is not proof of propagation.
- No live Supabase migration/data write, worker activation, provider publication, Vercel deployment, merge, main write, force-push, history rewrite, or paid upgrade.

---

## Latest verified batch — Supabase relationship reader and evidence retention — 2026-12-14

- PR #175 exact application/test head: `9ac167163cad18c312204dc55c734403b3cf603d`; PR remains OPEN / DRAFT / UNMERGED.
- Fixed the authenticated Supabase REST allowlist for `public_trend_market_relationships` and added a direct client regression test verifying the table read, user JWT authorization, publishable key, query limit, and absence of service-role credentials.
- This head also includes the cross-market evidence-retention migration and regression coverage. Referenced observation rows are locked during relationship validation and cannot later be deleted or have their identity/market changed while referenced.
- Exact-head GitHub Actions: NEXUS validation SUCCESS (frontend syntax + Python tests); NEXUS UI/runtime SUCCESS (render integration, validation, Windows encrypted backup/restore); Graphify SUCCESS; Supabase isolated migration replay/lint SUCCESS.
- Verification is CI/isolated only. No live Supabase migration or records, worker activation, provider publication, deployment, merge, main write, force-push, history rewrite, or paid upgrade.

---

## Latest handover — market empty-state rendering and reduced-motion fix — 2026-12-13

- Fixed selected-market empty-state rendering in `frontend/global-intelligence.js`: both no-trends and no-selected-market states now interpolate localized KO/EN/JA text. Added regression coverage; NAVER lookup busy animation respects reduced-motion preferences.
- Exact-head GitHub Actions for `7fb73399cc48c6a500438f2277ac451ed0c3ed5a` all passed: NEXUS validation, Graphify, NEXUS UI/runtime (all jobs), and Supabase local migration replay/lint. This is isolated CI, not live deployment/database validation.
- Vercel Preview remains blocked by Free/Hobby daily build quota; no paid upgrade.
- Canonical repository: `justinhblee-prog/nexus_ai`. Do not use the retired Shorts repository. PR #175 remains OPEN / DRAFT / UNMERGED. No live DB mutation/migration, worker activation, provider call/publication, production deployment, merge, main write, force-push, or history rewrite.

---


## Latest handover — global intelligence error-state localization — 2026-12-13

- Canonical repository `justinhblee-prog/nexus_ai`; PR #175 remains OPEN / DRAFT / UNMERGED on `fix/nexus-discussed-map-first-dashboard-20261211`. Do not use the retired Shorts repository.
- Initial global-intelligence request failure now renders a localized KO/EN/JA heading and retry button using DOM nodes, then reapplies the active locale. Contract coverage verifies the localized labels and safe DOM replacement.
- Selected-country request failures preserve the mounted world map and prior detail content; the right rail shows an accessible retry action.
- Implementation commits: `0f06ff7e38c37d43a27cba2d0ef55bb80d8c69dd`, `d3ce0cd5bc79aa929e31c33a214b00554360b8c1`.
- Exact-head workflow status: **not verified**. The GitHub workflow-run lookup returned no runs for the latest code commits; earlier successful workflow results belong to earlier SHAs. Do not claim this batch passed CI.
- Vercel Preview remains blocked by the Free/Hobby daily build limit. No paid upgrade or alternate host.
- No live DB mutation/migration, worker activation, provider publication, production deployment, merge, main-branch write, force-push/history rewrite, or paid upgrade.

---

## CI correction — evidence-retention migration — 2026-12-13

- The first isolated Supabase replay caught a malformed PL/pgSQL dollar-quote terminator in the new evidence-retention migration. Corrected to the required `$$` delimiter in commit `7e63da6813ef93d901505ce7bf72ff9e7bdfd0a8`.
- Earlier Supabase replay run failed and must remain visible as failed history. A fresh exact-head replay/lint run is pending; do not mark verified until it passes.

---

## Superseding handover — evidence observation retention — 2026-12-13

- PR #175 branch `fix/nexus-discussed-map-first-dashboard-20261211` adds migration `20261213180000_nexus_preserve_relationship_evidence.sql`.
- Relationship evidence UUIDs are now protected against concurrent deletion during relationship validation (`FOR KEY SHARE`) and against later deletion or mutation of the referenced observation UUID/market while a relationship cites it. Remove the reviewed relationship first through the authorized service-role path before deleting/changing its evidence.
- Static regression test added at `tests/test_relationship_evidence_retention_migration.py`. Exact-head GitHub Actions validation is pending; do not call this migration verified until isolated Supabase replay/lint and all required checks finish.
- No live Supabase request/write/migration, worker activation, provider publication, deploy, merge, main write, force-push, or history rewrite.

---

## Superseding handover — 2026-12-13 — relationship writer validation

- Canonical repository: `justinhblee-prog/nexus_ai`; PR #175 remains OPEN / DRAFT / UNMERGED on `fix/nexus-discussed-map-first-dashboard-20261211`. Never use the retired Shorts repository.
- Latest batch hardened `scripts/curate_market_relationship.py`: evidence observation UUIDs are lowercased before duplicate detection, matching PostgreSQL UUID equality. Regression tests cover mixed-case duplicates and normalized output.
- Code commits: `608f2320ecc8d1f3274a91faa421d2753ff4758a`, `98714675bded05846b9273e6cdb86d1143267b3e`; latest documentation tip at this entry: `e072a8e7b2fa328a671e6f408305316e32ad9fd9`.
- Exact-head CI for the code/test commit was running at handover. Recheck workflows for the latest branch tip; do not claim pass until verified.
- No database call/write, live migration, worker activation, provider publication, deployment, merge, main-branch write, force-push/history rewrite, or paid upgrade.

---

## Superseding handover — 2026-12-13 — relationship migration repair

- Canonical repository: `justinhblee-prog/nexus_ai`; Draft PR #175; branch `fix/nexus-discussed-map-first-dashboard-20261211`; latest verified commit `cbd91beb4a0f5ea3fdf32a30f4a2458db7483a69`. Keep PR OPEN / DRAFT / UNMERGED. Do not use the retired Shorts repository.
- Fixed `supabase/migrations/20261213160000_nexus_public_trend_market_relationships.sql`: removed an accidentally duplicated SQL tail that caused PostgreSQL syntax failure.
- Exact-commit CI is green: Supabase migration replay (49109386009), NEXUS validation (49109386040), UI/runtime (49109386087), and Graphify (49109386081).
- Vercel is still failing at the Free/Hobby daily deployment rate limit. Do not retry until the limit resets; no paid upgrade or alternate hosting. The current commit has no verified Preview deployment or authenticated browser acceptance.
- The relationship schema and manual dry-run curation path are code-level only. No live migration or relationship rows have been applied. Do not draw propagation arcs from matching titles, chronology, or co-occurrence.
- Outstanding owner/device gates: live Supabase migration requires explicit approval, verified restorable backup and change window; source-backed relationship records require human review; signed-in Preview journey and physical Windows GPU/TTS acceptance remain unverified; private-only YouTube E2E still requires explicit authorization.
- Safety: no live DB writes/migrations, worker activation, provider publication, production deployment, merge, main write, force-push/history rewrite, credential/ACL change, or paid upgrade.

---

## Superseding handover — 2026-12-13 — exact-head Preview build

- PR #175 remains OPEN / DRAFT / UNMERGED. Canonical repo `justinhblee-prog/nexus_ai`; branch `fix/nexus-discussed-map-first-dashboard-20261211`; base `integration/nexus-combined-runtime-studio-20261210`; current verified HEAD `dec6594f8a8da8bf95df2cf4ce7aa0c346f1cef2`.
- Exact-head GitHub Actions: NEXUS validation, UI/runtime, Graphify, and isolated Supabase migration validation all SUCCESS (runs 49100728728, 49100728682, 49100728709, 49100728681 respectively).
- Exact-head Vercel Preview deployment `dpl_8LrYLkPFZ5YPy9AgnvsZDp9f8GhP` is READY and targets Preview only. URL: https://neural-network-d1xsf59l6-justinhblee-9540.vercel.app . Build logs confirm deployment completed.
- The Preview is access-protected; unauthenticated retrieval returned login_required. Do not claim authenticated UI smoke tests or signed-in workflow acceptance.
- Cross-market map arcs remain evidence-gated. No actual source-backed relationship records are established by these checks; never infer propagation from matching titles or timestamp order.
- Remaining gates: authenticated Preview journey, relationship evidence ingestion, physical Windows GPU/Ollama/WhisperX/Qwen3-TTS acceptance, separately authorized live Supabase migrations, and private-only YouTube E2E approval.
- No production promotion, live DB write, worker activation, provider publication, merge, main write, force-push/history rewrite, paid upgrade, or alternate hosting.

---

## Current authoritative handover — 2026-12-13 — propagation evidence gate

### Repository and review state
- Canonical repository: `justinhblee-prog/nexus_ai`; use no retired Shorts repository.
- Current candidate: Draft PR [#175](https://github.com/justinhblee-prog/nexus_ai/pull/175), branch `fix/nexus-discussed-map-first-dashboard-20261211`, base `integration/nexus-combined-runtime-studio-20261210`. Keep OPEN / DRAFT / UNMERGED.

### Global Intelligence acceptance
- Country selection preserves the mounted map and updates the right-side analysis rail. Inline loading, request-race protection, and KO/EN/JA loading-state localization are covered by browser smoke tests.
- A chronological observation ledger is not a propagation path. The UI now renders directional map arcs only from explicit source-linked/documented relationships carrying `observed_relationship` status and immutable evidence IDs. Exact-title matches and timestamp order alone never create arcs.
- The current trend API does not yet provide those relationship records for ordinary cross-market exact-title groups. Consequently the truthful current UI is market nodes + source timeline + an explicit no-evidence route state; evidence-backed route ingestion remains unfinished.
- KO/EN/JA strings and static contract coverage were added. See `docs/global-trend-propagation-experience.md` and the newest entry in `docs/DEVELOPMENT_WORK_LEDGER.md`.

### Safety and remaining acceptance
- CI must pass on the final exact PR head before treating this change as verified. Do not treat an older Vercel Preview as containing the latest commit; the Free daily deployment limit has previously blocked new Preview builds.
- Real signed-in hosted journey, physical Windows GPU/Ollama/WhisperX/Qwen3-TTS acceptance, owner-approved live Supabase migration window, private-only YouTube E2E authorization, and TikTok app/creator approval remain separate gates.
- No live DB writes/migrations, worker activation, Auth/ACL/credential changes, provider publication, Production deployment, merge, main-branch write, force-push/history rewrite, paid upgrade, or alternate hosting. Human approval remains mandatory before publishing.

---

## Current authoritative handover — 2026-12-11 — PR #175 current application/test snapshot

### Repository and Preview
- Canonical repository: `justinhblee-prog/nexus_ai`; never use the retired Shorts repository.
- Draft PR [#175](https://github.com/justinhblee-prog/nexus_ai/pull/175), branch `fix/nexus-discussed-map-first-dashboard-20261211`, latest application/test snapshot `85881e6edacd07717d209b458b0d3f0a232430e7`, based on integration branch commit `3b77131c1333a0b50e3ef2f614f0bfac46faa7f0`. PR remains OPEN / DRAFT / UNMERGED. Subsequent branch updates in this reconciliation batch are documentation-only.
- Preview READY: https://neural-network-cntf5f5mz-justinhblee-9540.vercel.app — deployment `dpl_FqBgJNiMeyADKLUYzMFAXAUC33nV`, source SHA exactly matches the application/test snapshot `85881e6...`. No Production deploy.
- Exact application/test CI: NEXUS validation [48791542547](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48791542547), UI/runtime [48791542883](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48791542883), Graphify [48791542557](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48791542557), isolated Supabase [48791542718](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48791542718) — all SUCCESS. Coverage includes Python/frontend syntax, Playwright, desktop/mobile, real MP4, Windows encrypted backup/restore, Graphify integrity/privacy, fresh isolated DB replay, RLS/ACL and DB lint. A later documentation-only reconciliation commit also passed all four workflows.
- Recent retained runtime error/fatal query for this Preview returned no matching records. This is not authenticated end-to-end acceptance.

### Integrated implementation
- Map-first Global Intelligence dashboard, selected-country analysis based on measured data, and KO/EN/JA localization.
- Vercel-hosted Studio project/timeline persistence, immutable revisions, timeline editing, private job-scoped asset upload/preview/delete, atomic detach and durable cleanup retry journal.
- Subtitle cue editing, SRT/VTT import/export, optional local WhisperX transcription, local Qwen3-TTS adapter and multilingual KO/EN/JA voice/dubbing paths.
- Hosted renderer for video/image/audio tracks and timed captions; real MP4 render and inspection pass in CI.
- Member-scoped trend-context RPC for delegated production review; non-members denied and delegated editor review fails closed until live migration is approved/applied. Human approval remains mandatory.

### Live database and remaining acceptance
- Read-only live migration reconciliation: 62 repository files / 55 live entries; all 55 applied entries match exact repo version/name/SQL. Seven pending migrations remain: Naver search trend budget, multilingual topic identity, Studio asset job isolation, atomic asset delete, asset cleanup retry, atomic asset registration, member-scoped Studio trend context. Isolated replay passes; no live migration applied.
- Live trend snapshot: 1,100 signals / 10,000 observations / 46 markets. Last successful daily scan 2026-12-10; worker disabled.
- Supabase advisor reports 14 authenticated-executable SECURITY DEFINER findings, 14 RLS-enabled/no-policy informational findings and leaked-password protection disabled. Two private TikTok tables have RLS disabled but no anon/authenticated table grants in the read-only check; review as defense-in-depth, no automatic toggle.
- Outstanding: authenticated Studio save/reopen and private asset lifecycle; authenticated Global Intelligence request; approved live migration rollout with verified backup/window; user-device Windows/Ollama/WhisperX/Qwen3-TTS; explicitly authorized private-only YouTube E2E; TikTok app/creator approval. Google OAuth already complete.
- No live DB writes/migrations, Auth/ACL/credential changes, worker activation, provider upload/publication, merge, main write, force-push/history rewrite, Production deployment, paid upgrade or Cloudflare work.


## Current authoritative handover — 2026-12-11 — PR #174 exact HEAD

### Repository and exact-head validation
- Canonical repository: `justinhblee-prog/nexus_ai`; active PR [#174](https://github.com/justinhblee-prog/nexus_ai/pull/174), branch `integration/nexus-combined-runtime-studio-20261210`, exact HEAD `c067409667346a6d4ccd1411589a67d47b17adfa`.
- PR #174 remains **Draft / Open / Unmerged**. Do not merge or write to main without explicit authorization.
- All four exact-head workflows passed: NEXUS UI/runtime [48751302195](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48751302195), NEXUS validation [48751302249](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48751302249), Graphify [48751302202](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48751302202), and isolated Supabase migration validation [48751302233](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48751302233). Python: 1,160 tests, 7 skipped. Desktop/mobile UI, browser integration, actual MP4 render, Windows encrypted backup/restore, Graphify, and local migration replay/lint passed.
- Selected-country detail regression is covered: the country panel shows only trend rows for the selected ISO market; other markets are excluded from both displayed rows and fallback counts.

### Implemented in the integration branch
- Hosted FastAPI runtime and safe read-only trend diagnostics; workspace locale preferences and KO/EN/JA UI copy; country/global intelligence views and market-level source/freshness states.
- Studio versioned project documents and revision checks; timeline clip commands; subtitle cue editing/import/export; multilingual voice preview and dubbing; MP4 timeline render integration.
- Studio asset controls: job-scoped object keys and references, atomic metadata registration and detach, storage cleanup journal with retry acknowledgement, and upload rollback paths.
- Human approval gates and private-first publishing remain in place. Scheduled workflow currently records schedule intent; it does not imply public or unattended publication.

### Deployment and owner/device acceptance gates
- Vercel's latest verified READY Preview is for older commit `c4f63e4e6676f31129801d31f319b697c48b9777`, not PR #174's exact HEAD `c067409`. No exact-HEAD deployment record exists yet; the current Vercel status points to the Free daily deployment rate limit. Recheck only after the quota window; deploy Preview only, never Production without approval.
- Still requires: authenticated hosted two-user RLS E2E; real KR/US/JP trend ingestion; user-device Windows/Ollama acceptance; authenticated Studio upload/save/reopen/delete/retry; explicitly authorized private YouTube E2E; TikTok app/creator approval and provider E2E.
- Live Supabase state was not re-audited during this verification. No live migration/data/ACL/Auth change, worker activation, credential change, or provider upload/publication was performed.

### Safety
No merge, main write, force-push/history rewrite, Production deployment, live DB mutation, worker activation, credential/ACL/Auth changes, or public upload/publication. Keep human approval mandatory and YouTube private-first.

---

## Current authoritative handover — 2026-12-02 15:13 KST — PR #33 exact application/test head

### Repository and exact-head validation
- Canonical repository: `justinhblee-prog/nexus_ai`; PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, application/test HEAD `5b3fffae629fee7e5633dac985a4909c89a8c9db`.
- PR #33 remains Draft/Open/Unmerged/mergeable. Source PRs remain open/draft/unmerged.
- All exact-head CI SUCCESS: NEXUS UI/runtime [46826883683](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883683); Shorts runtime [46826883651](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883651); isolated Supabase [46826883624](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883624); Graphify Windows [46826883622](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883622). The Python suite ran 894 tests (2 skipped); browser/desktop/mobile, real MP4 render, encrypted backup/isolated restore, migration replay, ACL and DB lint all passed.
- UI behavior now preserves the approved Editorial Dark Intelligence hierarchy across A/B/C/D; mobile shows all eight workspace destinations and the Operations worker status. Discovery source provenance is carried into Studio, displayed, validated, and stored with the created job. Trend observation SQL accepts the exact 46-market collector registry.

### Live and external acceptance state
- Live Supabase remains **27 applied / 48 repository migrations / 21 pending**. No live migration or data/security setting changes. Trend worker remains disabled.
- Vercel Preview for this exact head remains unavailable due the Free daily deployment cap; prior preview URLs are stale for this head.
- Remaining: owner-approved live migration window and backup/rollback; actual trend ingestion; hosted two-user RLS E2E; user's Windows/Ollama and local MP4 acceptance; explicitly authorized private YouTube E2E; TikTok app/creator approval and provider E2E; fresh Preview after quota reset.
- No merge, main write, force-push/history rewrite, Production deployment, live DB mutation, worker activation, credential/ACL/Auth change, upload/publication, paid upgrade, or OAuth re-consent. Human approval remains mandatory before uploads.

---

## Current authoritative handover — exact PR #33 HEAD — 2026-12-02

### Repository and CI
- Canonical repository: `justinhblee-prog/nexus_ai`; PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, exact HEAD `216210da61fe0a79238d36e0dcdc02e0bfa8bdab`.
- PR #33 remains **Draft / Open / Unmerged / mergeable**. PRs #29–#32 remain Draft/Open/Unmerged.
- Exact-HEAD CI all **SUCCESS**, every job completed: NEXUS UI/runtime [46819354750](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46819354750); Shorts runtime [46819354658](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46819354658); isolated Supabase [46819354733](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46819354733); Graphify Windows [46819354775](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46819354775).
- Live Supabase: **27/48 migrations applied/present, 21 pending**; no live migration or data/security setting changes. Trend worker remains disabled. Vercel Preview for this exact HEAD is unavailable due Free daily deployment quota.

### Remaining acceptance gates
- Owner-approved live migration window with backup/rollback; live trend ingestion configuration after schema approval; authenticated two-user hosted RLS E2E; user-device Windows/Ollama generation and local MP4 verification; explicitly authorized private YouTube E2E; TikTok app/creator approval and provider E2E; fresh Preview after quota reset.
- Keep all PRs Draft/Open/Unmerged. No main write, merge, force-push/history rewrite, Production deployment, live DB mutation, worker activation, credential/ACL/Auth change, provider upload/publication, or paid upgrade. Human approval remains mandatory before upload.

---

## Current authoritative handover — 2026-12-02 (read-only live audit)

### Repository and exact verification
- Canonical repository: `justinhblee-prog/nexus_ai`; candidate PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202` → `integration/nexus-parallel-stack-reconcile-20261202`.
- Current PR head: this documentation-only handover reconciliation follows application/test head `f4daa9f6f8e26b82608af88f01bc3c1ca1a1e1a7`; use the live branch pointer for the exact documentation HEAD. PR #33 and source PRs #29–#32 remain Draft/Open/Unmerged.
- Exact application/test head `f4daa9f6f8e26b82608af88f01bc3c1ca1a1e1a7` passed all required workflows: NEXUS UI/runtime [46816306923](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46816306923), Shorts runtime [46816306888](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46816306888), isolated Supabase [46816306793](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46816306793), Graphify [46816306896](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46816306896). All jobs completed SUCCESS. The new docs-only head has no workflow run because path filters did not trigger one; do not claim the docs commit itself was re-tested.
  
### Live Supabase — read-only state
- Project `ai_studio` (`lmdhgqfqvfyymfrovaty`) is ACTIVE_HEALTHY, PostgreSQL 17.11, Free plan.
- Live migration ledger: **27 applied / 48 repository migrations; 21 pending**. Pending migrations cover OAuth PKCE cleanup; scheduled upload schema/worker; upload recovery and daily cap; platform variants and production batches; TikTok inbox budgets/consent/status/history; job retry/idempotency/revision; Studio settings; trend observations; atomic Studio job creation.
- Live row counts: `public_trend_signals=0`, `public_trend_scans=0`; one YouTube connection, one destination channel, one Shorts job, four analytics snapshots. `public_trend_signal_observations`, `shorts_job_studio_settings`, and Studio settings RPC are absent. No live schema/data change was made.
- Security findings: leaked-password protection disabled; two SECURITY DEFINER functions are executable by authenticated users but not anon. Read-only ACL query confirmed `anon=false`, `authenticated=true`; source review confirmed empty search_path and caller-specific `auth.uid()` checks. No ACL/Auth setting change was made.
- Trend worker remains disabled by default. Code/CI success does not establish live ingestion or persistence.

### Prepared operational runbook
- [Production migration rollout runbook](OPERATIONS_MIGRATION_ROLLOUT.md): exact 21-migration inventory, phased rollout, preflight, acceptance checks, stop conditions, and rollback gates. Prepared only; no production migration is approved or executed.

### Remaining acceptance gates
- Owner-approved live migration window plus backup/rollback plan; no automatic migration application.
- Live trend ingestion configuration/activation after schema approval.
- Authenticated two-user hosted RLS E2E.
- User-device Windows/Ollama batch generation and local MP4 artifact check.
- Explicitly authorized private YouTube upload E2E; TikTok app/creator approval and provider E2E.
- Fresh Preview for this candidate is blocked by the Vercel Free daily deployment cap. No paid upgrade.
- Do not repeat prior Google OAuth consent unless the provider explicitly reports reauthorization is required.

### Safety
No live DB writes/migrations, worker activation, credential/ACL/Auth changes, provider upload/publication, paid upgrade, Production deployment, merge, main write, force-push, or history rewrite. Keep all PRs Draft/Open/Unmerged and publishing private with Human-in-the-Loop approval.

---

## Current handover — 2026-12-02 (authoritative)

### Repository and review state
- Canonical repo: `justinhblee-prog/nexus_ai`; PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202` into `integration/nexus-parallel-stack-reconcile-20261202`.
- Latest PR HEAD: `4f7b6c48dc4fc926ce91faf21d45fdcf7cc330cc` (documentation-only commit after application/test head `c5f915200378d7d8d84d83932707b746b0361a34)). PR #33 and source PRs #29–#32 remain Draft/Open/Unmerged. Do not merge or deploy Production.

### Verified application and tests
- NEXUS UI/runtime [#46787904665](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46787904665): **SUCCESS** — 881 tests, 2 optional skips; Playwright desktop/mobile interaction smoke; browser JavaScript syntax; safe 30-output dry run; production image and real MP4 render/inspection; Windows encrypted backup and isolated restore.
- Shorts runtime [#46787904528](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46787904528): **SUCCESS** — 881 tests, 2 optional skips; local setup script parsing and real MP4 render/inspection.
- Isolated Supabase [#46787904671](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46787904671): **SUCCESS** — full migration replay from empty PostgreSQL; PKCE concurrency; two-user workspace RLS; platform variant RLS; Studio settings and trend history; scheduled upload lifecycle/recovery; privileged ACL and schema lint.
- Frontend flow is country-first (KR/US/JP/GB) → select trend → Creator Studio; mixed stored/on-demand provenance is labeled; unknown source health is shown as unconfirmed and cannot produce growth claims. Same topic from different sources is retained in both collection paths.

### Live Supabase — read only
- Active project: `ai_studio` (`lmdhgqfqvfyymfrovaty`), PostgreSQL 17.11, ACTIVE_HEALTHY.
- 27 migrations are applied in the live project; repository contains 48 SQL migrations (21 pending). The new Studio settings and trend-history migrations are not live-applied.
- Live `public_trend_signals` rows: 0; live `public_trend_scans` rows: 0. The live observation-history table and Studio settings table/RPC are absent. Consequently, isolated CI does not prove live trend ingestion, persistence, or settings persistence.
- No live migrations, schema/data/ACL/Auth settings, credentials, or workers were changed. Trend worker defaults to disabled.

### Deployment and remaining gates
- Latest PR HEAD has no Vercel Preview deployment. Vercel rejected further builds because the Free daily deployment cap was exceeded (`api-deployments-free-per-day`). No paid upgrade and no Production deployment.
- Still unverified: real live trend ingestion/persistence after owner-approved migrations; user's Windows/Ollama batch generation; local MP4 artifact on the user's machine; signed-in YouTube/TikTok private-upload E2E. Keep publishing private-only and require Human-in-the-Loop approval. Do not ask the user to rerun routine scripts; only escalate an actual owner-only external gate.
- Safety state: no main writes, merges, force-pushes, Production deploys, worker activation, public uploads, or publishing.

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
- The latest commits after the validated application/test head are documentation-only. Code/test head `a185443451ab8ca82ae0e90a2a63b6b5e920273f` passed all four required workflows: NEXUS UI/runtime [46644452433](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452433), Shorts runtime [46644452434](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452434), isolated Supabase [46644452635](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452635), and Graphify Windows [46644452260](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452260). Later commits `1892629`, `54aa2a9`, `ea204d1`, and this handover update are documentation-only and excluded by workflow path filters; no exact latest-doc-head CI is claimed.
- External acceptance gates remain: Windows/OneDrive backup restore and ACL acceptance; signed-in hosted two-user API/RLS E2E; owner-authorized YouTube private test upload; TikTok app/creator approval and provider E2E; owner decision and backup/rollback window for pending live migrations and Auth password-protection settings; deferred Meta/LinkedIn adapters if retained in scope.
- Live Supabase read-only audit (2026-12-01): 27 of 43 repository migrations are applied; 16 remain pending and were not applied. Security advisors report 11 private-schema tables with RLS enabled and no policies; direct table privileges for anon/authenticated are absent on all 11, anon has no private-schema USAGE, and only two internal lease/idempotency tables have service_role table privileges. Two authenticated SECURITY DEFINER RPC warnings were inspected: both set an empty search_path and enforce auth.uid(); the tombstone lookup is caller-bound, and ownership transfer requires the caller to be current owner and the target to be an existing admin. anon EXECUTE is false for both. Leaked-password protection remains disabled under the current Free-plan constraint. No live grants, migrations, Auth settings, or data were changed.
- No live database mutation, worker activation, provider upload/public post, paid upgrade, Production deployment, merge, main-branch write, force-push, or history rewrite. No routine user action is required for CI or documentation reconciliation.

---

## Latest exact-head handover — 2026-12-01 (KST)

- Canonical PR #11 is `Draft / Open / Unmerged`, branch `feat/nexus-user-onboarding-web-oauth-20261127` into `integration/nexus-full-stack-20261127`.
- Exact verified source/documentation head immediately before this handover update: `640a6373b6a13bc2f39e92307ccb1133434aa92c`. The preceding exact head `1faf009fad318a2f83f898c98dc0dcb2874a4e64` passed all four workflows: NEXUS UI/runtime #46627257289, Shorts runtime #46627257200, isolated Supabase #46627257300, and Graphify Windows #46627257353. This commit updates only handover documentation; its own exact-head workflow rerun must be checked before calling the new head validated.
- Application/test code head: `95afe1ffa10c2120bc13050f116eb288f109626b`; later changes are documentation-only.
- PKCE verifier cleanup migration `20261129140000_nexus_oauth_pkce_verifier_cleanup.sql` is present. PostgreSQL 17 integration test uses two separate sessions and verifies exactly one receives the verifier while the stored verifier becomes NULL. Callback handlers validate provider and exact redirect/return URIs. The related inline GitHub review thread is resolved.
- Latest PR #11 Preview is READY at deployment `dpl_2bXhYv6YBCDnmk5SawuPepZNSLh1`, built from docs-only commit `5c6591890d20ad3efb17f37d578a1a3c930affe0`; its application code matches validated code/test head `a185443451ab8ca82ae0e90a2a63b6b5e920273f`. Build logs show successful completion. The current docs-only head does not need a redeploy; the previous Hobby quota warning is no longer current. No upgrade or Production deployment.
- Outstanding real-world gates: Windows/OneDrive encrypted backup restore; authenticated hosted two-user API isolation; owner-authorized YouTube private test upload; TikTok app/creator approval and provider E2E; privileged live Supabase ACL cleanup; owner decision on pending live migrations and Auth password-protection setting.
- Do not repeat completed local Ollama/NVENC/content-batch checks or Google OAuth consent. No live DB mutation, worker activation, external upload/publication, paid upgrade, Production deployment, merge, main write, force-push, or history rewrite.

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

## Latest authoritative handover — 2026-12-01 (KST)

This section supersedes older snapshots below. Verified items must not be repeated as user tasks.

### Canonical repository and PR
- Repository: `justinhblee-prog/nexus_ai`.
- Main integration: [PR #11](https://github.com/justinhblee-prog/nexus_ai/pull/11), `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`.
- PR #11 remains Draft/Open/Unmerged. Current application/test HEAD is `be11102a71380391bb702ff7c05a6037a28d3d19`; subsequent PR commits in this reconciliation update documentation only.
- Exact application/test HEAD `be11102a71380391bb702ff7c05a6037a28d3d19` passed all four workflows: [NEXUS UI/runtime #46607186517](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186517), [Shorts runtime #46607186521](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186521), [isolated Supabase #46607186536](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186536), and [Graphify Windows graph validation #46607186538](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186538).

### Owner's Windows host — already verified
- Windows 11; Docker Desktop 29.9.3 / Compose 5.7.0; RTX 3070; driver 621.40 / CUDA 13.5; FFmpeg 9.1 with `h264_nvenc`; Ollama 0.40.17 with `qwen2.5-coder:7b`.
- Real Ollama inference passed (`NEXUS_LOCAL_INFERENCE_OK`).
- Real NVENC H.264 720p/30fps/3s encode passed (1,052,246 bytes).
- NEXUS Docker containers were observed running/healthy. Do not ask for repeat environment, inference, or NVENC checks.

### Separate active development tracks
- Engine PR #20 HEAD `934d686c67f7ab95e2876a03769707136af69229`: exact-head engine workflow [#46585156529](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46585156529) SUCCESS. It is stacked on `feat/nexus-nvenc-ci-20261130`, not the integration PR base; it is not integrated into PR #11.
- Graphify is integrated into PR #11 and passed Windows graph-build/privacy validation in [workflow #46607186538](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186538). Its sanitized HTML/report artifact is `nexus-graphify-visualization` (7-day retention). PR #21 remains open/draft but is functionally superseded; do not merge it separately.
- Preserve all PRs as Draft/Open/Unmerged. Do not force integration across diverged bases.

### Vercel Preview — verified
- Linked project: `neural-network`, Hobby plan, repo `justinhblee-prog/nexus_ai`.
- Last successful PR #11 Preview is [NEXUS STUDIO PRO Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/), deployment `dpl_GvsfEYpqMbJ2yEV1nbVqzj6vkXUy`, READY and smoke-tested (root/signup/auth-config 200; protected APIs 401 without bearer token). The Graphify-only PR update then hit the Vercel Hobby build-rate quota; no newer Preview was produced. No paid upgrade.
- Live smoke checks: root workspace HTML 200, signup page 200, hosted Supabase auth config 200. Protected session/workspace endpoints return 401 without a bearer token as expected.
- A separate stale Engine-track Preview on commit `d4a39c6...` returns 500 due to its legacy local FastAPI entrypoint; it is not the canonical product Preview.
- Production remains on older main SHA `af8aa82195c2642623b5461a623c8bd0a8c99336`; no production deploy/promotion or paid upgrade.

### Live Supabase — read-only
- Active project `ai_studio` / `lmdhgqfqvfyymfrovaty`, PostgreSQL 17.11.
- 27 migrations applied through `20261129050137`; 43 repository migrations, 16 pending live.
- Live read-only inventory: 2 confirmed Auth users, both signed in within 7 days; 2 workspaces / 2 memberships; 1 connected YouTube connection / 1 active channel; 1 queued/pending/private job with no provider video ID; 1 persisted `intelligence` / `navy` workspace preference; 4 Analytics snapshots. Real Windows Google OAuth refresh succeeded 2026-12-01 with refresh token and required upload/read-only scopes; do not reauthenticate.
- Advisor findings inspected: leaked-password protection disabled, two authenticated SECURITY DEFINER warnings, private-schema RLS informational findings, and unused-index informational findings.
- No live migrations, data, ACL, or auth configuration changed.

### Completed Windows engine acceptance — do not repeat
- Real end-to-end 13-master + 17-platform-adaptation batch on the owner's Windows machine: first attempt 27/30, then fixes for strict Ollama output validation, sentence normalization, bounded regeneration retries, and duplicate-script checks; follow-up **30/30 successful, 0 failed, 397.609 seconds (~271.6 outputs/hour)**. Report: `output\\content-batch-30\\content-batch-report.json`.
- This used local Ollama `qwen2.5-coder:7b`, TTS, rendering, and ffprobe QA with `--allow-cloud-tts`; Edge TTS/gTTS sent script text to external TTS services. No provider upload or public post occurred.
- Separate synthetic FFmpeg/NVENC benchmark: **30/30 passed in 14.275 seconds**, selected `h264_nvenc` (~7,565.91 outputs/hour). This is encoder-only, not full content production.
- The scoped PR #20 engine/rendering and local delivery-plan functionality is present in PR #11: batch runner/benchmark, script generation/quality, platform metadata, factuality evidence, enhanced video QA, safe subtitle layout, visual review, immutable delivery-plan store, bounded queue/list/summary APIs, and startup media-integrity reconciliation. The source and tests are present on PR #11 and its exact-code-head four-workflow CI passed. PR #20 remains a divergent Draft/Open branch; do not merge it wholesale. Its separate engine workflow references a missing Streamlit UI test whose expected strings are also absent from current `app.py`; do not port that stale workflow/test blindly. Do not ask for repeat runs.

### Remaining end-to-end acceptance
- Signed-in two-user API/RLS isolation test through the hosted Preview (current live accounts/workspaces/connections/preferences exist; isolated CI RLS tests pass).
- Real encrypted Windows/OneDrive backup and isolated restore.
- YouTube private test upload with provider privacy verification.
- TikTok app approval, creator `video.upload` consent, verified media URL and provider E2E.
- PR #20 scoped delivery-session/API/UI functionality is already present in PR #11. Keep the divergent branch unmerged; only selectively review unique documentation/workflow artifacts after validating them against current code.
- Deferred Instagram/Facebook/LinkedIn adapters and approvals if retained in scope.
- Separate owner decision for the 16 pending live Supabase migrations.

### Local operating safety
No live migration, worker activation, provider upload/public post, paid service, Production deployment, PR merge, main write, force-push, or history rewrite. Keep human approval before any external publication.

---


## 2026-12-01 current reconciliation — engine delta and operational handover

- Current authoritative repository remains `justinhblee-prog/nexus_ai`; PR #11 branch remains the sole integration track and Draft/Open/Unmerged.
- The full PR #20 patch inventory contains 56 changed paths. On PR #11, the engine/rendering, content-batch, platform metadata, factuality, subtitle/media QA, local delivery-session store/API, queue visibility, startup reconciliation, and their relevant tests are present. The PR #20-specific `.github/workflows/engine-validation.yml` and several documentation/test artifacts are not all ported; the workflow references `tests/test_streamlit_upload_reconciliation_ui.py`, which is absent from PR #11, and its expected Streamlit UI strings are absent from current `app.py`. That branch-only workflow/test is therefore stale relative to current UI and must not be copied blindly.
- `docs/LOCAL_BACKUP_RECOVERY.md` is the authoritative encrypted-backup procedure. It uses `scripts/nexus_backup.py`, AES-256-GCM/PBKDF2, verifies archive integrity, excludes `.env`, and restores only to a new destination. Real host restore/ACL proof remains a separate acceptance gate; no user machine was touched during this session.
- Local setup/security configuration is documented in `docs/LOCAL_API_AUTH_SETUP.md`; service definitions and default ports must be read from `.env.example` and `docker-compose.yml`, with any local `.env` overrides kept private. Never copy secrets into GitHub or chat.
- The existing 30/30 Windows content batch, local Ollama/NVENC tests, and Google OAuth refresh are already owner-verified. They were not repeated.
- Current outstanding external acceptance gates remain: authenticated two-user hosted tenant isolation; isolated Windows/OneDrive restore and ACL proof; explicit private-only YouTube upload approval; TikTok app/creator `video.upload` approval and provider E2E; owner-authorized live migration/ACL/Auth-setting window with backup/rollback; Vercel Hobby quota for a fresh Preview. Meta/Instagram/Facebook/LinkedIn remain deferred pending scope and provider approval.
- No user action is needed for further repository review, documentation, or CI. Only a true external authorization or a host-only acceptance step can require owner participation. Preserve all PRs Draft/Open/Unmerged; no main write, merge, force-push/rewrite, Production deployment, live DB mutation, worker activation, provider upload/publication, or paid service.

---

## Latest handover — 2026-11-30

This section is the current source of truth. Older records below are retained for audit and may describe superseded states.

## Authoritative current state — 2026-11-30

- Canonical repository: `justinhblee-prog/nexus_ai`; branch: `feat/nexus-user-onboarding-web-oauth-20261127`; PR [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11) remains **Draft / Open / Unmerged**, targeting `integration/nexus-full-stack-20261127`.
- Latest validated application/test head: `40ccff1df90e61d26d5cbed4628fb2b138b32ef5` (668 Python regression tests, including encrypted-backup destination-race coverage). All three workflows passed on that exact code/test head: NEXUS UI/runtime [#46386556737](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46386556737), Shorts runtime [#46386556603](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46386556603), and isolated Supabase [#46386556677](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46386556677). Latest documentation-only PR head `b70fdf413e082dc8508d7ca27a0da97cbb2383e7` also passed all three workflows: NEXUS UI/runtime [#46387468627](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46387468627), Shorts runtime [#46387468687](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46387468687), and isolated Supabase [#46387468622](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46387468622). Later commits in this pass are documentation-only.
- Both Python validation workflows passed **668 tests**. NEXUS UI/runtime also passed Playwright desktop/mobile interactions and screenshots, Docker production image, and real MP4/FFmpeg render integration. Shorts runtime passed PowerShell parsing for both local setup scripts, Docker image and real MP4 integration. Isolated Supabase replayed all 43 migrations and passed PKCE concurrency, workspace RLS, platform variant create/retry, scheduled upload recovery, privileged ACL and DB lint.
- **Local setup security fixed and verified:** .env.example contains no usable placeholder password/session secret; authentication is enabled; setup prompts securely for a non-placeholder operator password, generates a random session secret when absent/placeholder, updates existing settings without duplicate lines and never prints secret values. See `docs/LOCAL_API_AUTH_SETUP.md`.
- **Encrypted local backup/restore implemented and CI-verified:** `scripts/nexus_backup.py` backs up a consistent SQLite snapshot, generated outputs/exports and OAuth token files into an AES-256-GCM encrypted archive. PBKDF2-HMAC-SHA256 derives the key from a password that is never stored or logged. The archive excludes .env, verifies the authenticated tag and per-file hashes, and restores only into a new directory without overwriting existing data. See `docs/LOCAL_BACKUP_RECOVERY.md`.
- Backup/restore CI tests use synthetic local data. A real backup and restore of the user's Windows/OneDrive data and actual OAuth tokens has **not** been performed; do not claim host recovery is complete.
- Failed platform-variant retry remains verified end-to-end: review UI → role-checked API → authenticated atomic RPC. It retries only the failed derivative while preserving successful siblings and does not reopen approved/rejected content.
- Analytics subscriber KPI duplication remains fixed; subscriber count and net change are separate cards.
- The 30-output check remains a safe plan/dry-run (13 original master scripts + 17 adaptations across five profiles), not evidence of sustained local 30/day throughput.
- Live Supabase last read-only inventory: **27/43** migrations applied; 16 remain unapplied. No live migration was applied.
- Vercel check passed on the validated application/test head `40ccff1df90e61d26d5cbed4628fb2b138b32ef5`. The latest documentation-only PR head `b70fdf413e082dc8508d7ca27a0da97cbb2383e7` is blocked only by the Free build-rate quota; no Preview for that docs-only head is claimed. No upgrade or Production deployment.
- External provider approvals, real private upload, hosted worker activation, Windows/NVIDIA/Ollama throughput, local API/CORS and real host backup/restore remain unverified or deferred as stated in the ledger.
- Google OAuth consent/account authentication is already complete; do not request it again without a provider-confirmed reauthorization requirement.
- No live database mutation, worker activation, provider upload/public post, paid service, Production deployment, PR merge, main write, force-push or history rewrite occurred.


---s — superseded snapshots retained for audit

---s — superseded snapshots retained for audit

# NEXUS STUDIO PRO — Current Project Handover

Last reconciled: 2026-11-30 — authoritative status reconciliation  
Repository: `justinhblee-prog/nexus_ai`  
Working branch: `feat/nexus-user-onboarding-web-oauth-20261127`  
Integration PR: [#11 — Draft / Open / Unmerged](https://github.com/justinhblee-prog/nexus_ai/pull/11)

## Authoritative current status — 2026-11-30

This section supersedes older status snapshots and historical notes below. Use `docs/DEVELOPMENT_WORK_LEDGER.md` for task-level evidence and `docs/BUILD_STATUS.md` for exact CI and release evidence.

### Source, PR and CI
- Canonical repository: `justinhblee-prog/nexus_ai`; active branch: `feat/nexus-user-onboarding-web-oauth-20261127`.
- PR #11 remains **Draft / Open / Unmerged**. The current PR head contains documentation-only follow-up commits after validated application/test head `1010b53381e2e6c68ca02b2b1a3c82dd56cda649`. UI/runtime [#46292839934](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46292839934) and isolated Supabase [#46292839965](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46292839965) both **SUCCESS**. The Supabase test asserted PostgreSQL 17.11 (`server_version_num=170011`) and passed the two-session PKCE verifier consume/clear test. The PR's PKCE review thread is resolved.
- Exact validated-head UI/runtime workflow [#46292839934](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46292839934): **SUCCESS** — 467 regression tests, browser JS checks, Playwright desktop/mobile interactions, production runtime image build and real MP4 render/inspection.
- Exact validated-head isolated Supabase workflow [#46292839965](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46292839965): **SUCCESS** — full empty-database migration replay, PostgreSQL 17.11 PKCE verifier cleanup/concurrency, two-user tenant RLS, scheduled upload lifecycle/recovery, privileged ACL assertions and DB lint.
- Later commits `aca83060` and `5d160145` only reconcile documentation and PR metadata; they do not change app source, tests or migrations.

### Preview and Analytics
- Latest READY branch Preview deployment: `dpl_6QTpx6ZRXSeXGwjfqjcEUNz1ke6n`, source commit `ef413b8a5957bcad3e939cc1bebb42712c48812ee`; stable alias: [NEXUS Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/). The later validated commit is test-only, so deployed application source is unchanged.
- The account owner has already completed Google OAuth consent and account authentication. Never ask for repeat consent/login unless Google explicitly reports reauthorization is required.
- Live Analytics refresh has been performed. Read-only Supabase verification found **2 real saved snapshots** for the same active workspace/channel; latest `fetched_at` is `2026-11-29 17:13:24.27117+00` UTC (`2026-11-30 02:13 KST`). Provider channel identity matches the active YouTube channel. Real returned values include views/likes/comments/shares/watch minutes = 0 and subscriber count = 3.
- The non-refresh Analytics GET reads matching snapshots fetched within 12 hours and verifies provider-channel identity/common period. The initial workspace load calls this GET and renders the returned metrics. Exact-head regression tests now cover this code path. The authenticated browser's actual cached-response visual rendering has not yet been independently observed through available browser automation.

### Live database and remaining migrations
- Live Supabase migration history is **27/32**. Five later migrations are repository/isolated-CI verified but **not applied live**: PKCE verifier cleanup, approved-private schedule control plane, due-time scheduled upload worker, recorded-provider-ID recovery, and atomic daily upload quota.
- Do not apply these live migrations without separate explicit approval. CI replay uses an isolated disposable database and does not mutate the live project.
- Legacy consumed PKCE verifier cleanup and privileged live ACL follow-up remain gated. Supabase Free-plan leaked-password protection is unavailable; do not upgrade.

### Product and operational acceptance
- Eight workspace views, four independent structural layouts (A/B/C/D), and four independent visual themes (Spotify/Pinterest/RunwayML/Apple) are implemented. UI/runtime CI verifies navigation, theme/layout independence, browser interactions and desktop/mobile screenshots.
- Schedule management and due-time upload execution are implemented and isolated-DB tested, including cancellation, concurrency, uncertain-outcome quarantine, recorded-provider-ID recovery and shared daily quota reservation. **Hosted worker execution remains disabled** and no actual YouTube upload was performed.
- Live hosted acceptance remains pending for workspace preferences across devices, real discovery ingestion/topic persistence, hosted render/QA/review lifecycle, approved private test-channel upload, worker heartbeat/retry/recovery and scheduled provider execution.
- Windows Docker/FFmpeg startup, local rendering, restart, backup and restore must be verified on the user's Windows host; this environment cannot execute commands on that device.

### Non-negotiable safety
- Keep PR #11 Draft/Open/Unmerged. No main push, merge, force-push, history rewrite or Production deployment.
- No live Supabase schema/data/ACL/Auth mutation, worker activation, account deletion or YouTube upload without explicit approval.
- No paid APIs, infrastructure, plan upgrades or quota purchases. Existing OAuth consent is complete.
- YouTube publishing remains private-only and requires final human approval. External SNS registrations remain deferred by user request.
- Do not use Work mode, Claude, Codex or the separate Shorts repository for this NEXUS project.

> This is the current hosted SaaS handover. Follow [DEVELOPMENT_OPERATING_PROCESS.md](DEVELOPMENT_OPERATING_PROCESS.md) and [DEVELOPMENT_WORK_LEDGER.md](DEVELOPMENT_WORK_LEDGER.md) before any development task. Older local single-user instructions are historical and are not the hosted SaaS baseline.

## Authoritative whole-system audit — 2026-11-29

This section supersedes older status snapshots below. Detailed task status and acceptance evidence are in `docs/DEVELOPMENT_WORK_LEDGER.md`; release summary is `docs/BUILD_STATUS.md`.

### Source and exact-head CI
- PR #11 remains Draft/Open/Unmerged. Current source head: `a2beedcc7f2d2abe7d443b5cc661458e2e0bb5ab`; PR #12 remains untouched and Draft/Open/Unmerged.
- Exact-head UI/runtime run [#46255679291](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46255679291) passed: 428 Python tests, Playwright across all eight views/four themes, all-view 390px mobile no-overflow, navigation scroll-to-top, account partial-failure handling, preferences, Shorts job/topic creation, review approve/reject, Analytics refresh/failure recovery, and honest worker-status display.
- The same run built the production Docker image and passed offline MP4 render/inspection. It captured 8 desktop and 8 mobile screenshots; artifact [#15307542657](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46255679291/artifacts/15307542657) was visually inspected.
- Exact-head Supabase migration run [#46255679313](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46255679313) passed all 27 repository migrations in an isolated empty DB, privileged ACL assertions and schema lint. No live migration was applied.
- Current source includes API-level workspace membership checks on 11 workspace-scoped resource routes. Regression tests verify non-members are denied before resource access and service-role signed preview URL creation. Live Supabase RLS already enforces membership via `private.has_workspace_role`; the API layer is defense-in-depth, not a discovered data leak.
- Operations now shows worker enable flags separately from process health; it reports `관측 불가` until heartbeat telemetry exists, rather than claiming a worker is healthy from configuration alone.
- Mobile visual checks found and fixed two real defects: theme-specific Operations panels remained two columns at 390px, and short pages stretched an empty grid row between navigation and content. The exact-head Playwright run now passes all eight mobile views with no horizontal overflow and no oversized navigation gap.

### Preview deployment and live provider acceptance
- Stable Preview alias: [NEXUS Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/).
- Current READY Preview deployment: `dpl_A2prSCASGHm4MLZCTsDDYFbqVJcj`, source commit `3c61019d2f0eef6c40e03066be95c93bdc277bd5`. The current source head `a2beedc` is newer than this deployment.
- Preview root and public auth-config returned HTTP 200. Root HTML contains all eight workspace views and the explicit Analytics refresh control; the obsolete `/signup?manage=1` path is absent. HTML fetch is not a screenshot of the user's authenticated browser.
- Vercel reports `build-rate-limit` for the current source head. Wait for the Free quota reset; do not pay, upgrade, or deploy to Production.
- The earlier `ModuleNotFoundError: No module named 'google'` belongs to an older deployment. The current READY deployment had no runtime logs in the inspected 30-minute window. Real authenticated Analytics refresh remains unverified.
- The screenshots are fixture-driven; real Google consent, provider refresh, and the user's current authenticated browser remain external acceptance gates.

### Live Supabase — read-only snapshot
- Migrations: **27/27**. Auth users/workspaces/memberships: **2/2/2**.
- Connected YouTube account / active channel / encrypted refresh credential: **1/1/1**. Existing connection has `youtube.readonly`, `youtube.upload`, and `yt-analytics.readonly`; stored access token is expired, encrypted refresh credential exists, and real post-fix refresh has not been observed.
- Shorts pipeline: **1 queued job**, approval pending, private by default; **0 rendered assets**, **0 provider upload IDs**, **0 job events**. Hosted render/upload workers remain disabled.
- Discovery/Analytics: **0 saved topics, 0 trend signals, 0 trend scans, 0 Analytics snapshots**. Trend worker remains disabled.
- Workspace preferences: **1** server-persisted row.
- OAuth retention: **7 consumed states still retain `code_verifier`**, 0 valid unconsumed states. Cleanup needs a CLI-generated migration, atomic consume/replay/concurrency tests, and explicit live migration approval.
- ACL: `storage.objects` has 4 direct anon grants and 0 anon policies. Read-only default ACL inspection found 40 anon privilege entries across public/storage/graphql schemas. Secure DBA access and explicit approval are required before changes. Supabase Auth leaked-password protection remains disabled on the Free plan.

### Product readiness and remaining work
- Eight workspace views and four layouts are verified at source level with desktop and mobile fixture screenshots. Latest code is not yet deployed to Preview.
- Workspace-native account/channel management and partial API failure isolation pass fixture tests; live browser acceptance remains pending.
- Discovery/topic queue APIs and worker code exist, but live signals/scans/topics are empty and the worker is disabled.
- Create → render → QA → review → private upload lifecycle passes mocked worker E2E, including human approval and private-only guardrails. The one live job remains queued with no asset; hosted workers are disabled and no live upload was performed.
- Scheduled publishing is not implemented; schedule schema/API/queue/provider lifecycle is absent.
- Analytics snapshot/cache persistence and 12-hour workspace/channel cache are verified at code/test level; the real Google refresh has not yet been run and the live snapshot table remains empty.
- Multi-user cross-tenant authenticated E2E, actual worker heartbeat/retry/recovery, Windows local runtime/recovery, and real Google Analytics refresh remain pending.
- TikTok/Meta/LinkedIn provider registration and review remain deferred by user request.

### Non-negotiable safety
- All PRs remain Draft/Open/Unmerged. No main push, merge, force-push, history rewrite, or Production deployment.
- No live migration/data/ACL/Auth change, worker activation, account deletion, or upload without explicit approval.
- YouTube upload remains private-only and human-approved.
- No paid APIs, infrastructure, plans, quota upgrades, or paid restoration.
- SNS provider registration/review remains deferred by user request.

> Historical setup and operational notes below are retained for reference only. Where they conflict with this audit, use this section, `DEVELOPMENT_WORK_LEDGER.md`, and `BUILD_STATUS.md`.

## 1. Current verified baseline

- Latest application-code commit: `392d2ac7d1e75a16747056571022be0f2e128f8f`; exact PR CI validation head: `ca7340269f1f6fca378e17393127a8e59ee7e709`.
- [UI/runtime CI #46151338756](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46151338756): **386 tests**, governance exact-head guard, Compose validation, Python compile, browser JS syntax, Playwright smoke, production Docker image build, and real offline MP4 render/QA all passed.
- [Supabase migration CI #46151338767](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46151338767): all 26 repository migrations replayed from an empty isolated DB; privileged ACL assertions passed; schema lint had no errors.
- Live Supabase remains 23/26 migrations. Three pending migrations are not applied. No live schema/data change was performed in this validation.
- The stable branch alias [NEXUS Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/) maps to READY deployment `dpl_9554tGLEHG9czoY4tQCJpahUqJAa`, commit `b265c0daba91c6bc0f1ae1b53a77dc1f1d64620f`. It includes the current application code commit `392d2ac...`; later PR changes are governance/docs/CI-only.
- Preview branch environment variables for Google OAuth client ID/secret/redirect URI, hosted app URL, Supabase URL/publishable/secret keys, and token encryption key are present. Redirect URI and app URL host match the stable branch alias. Values were not exposed.
- Vercel Preview SSO protection is enabled for non-custom domains and password protection is enabled. These protections can intercept Preview session/OAuth callback routes; do not disable or weaken them without explicit authorization.
- No Production deployment, PR merge, live migration, live account deletion, live worker activation, or live YouTube upload was performed.
- Real OAuth/provider E2E, two-real-user tenant isolation, approved-channel private upload, and Windows Docker/FFmpeg/backup-recovery remain unverified.

## 2. Product architecture

- Browser SaaS UI: `workspace.html`, `signup.html`, `index.html`.
- Hosted API: FastAPI in `api_server.py`, served by `vercel_entrypoint.py`; hosted auth is forced on for Vercel.
- Identity and persistence: Supabase Auth, tenant-scoped Postgres/RLS, server-side RPCs, and private Storage.
- Server-only secrets: Supabase opaque secret key (preferred) or legacy service-role JWT, AES-256-GCM token-vault keyring, OAuth client secrets. Never expose them to browser code, logs, Git, or chat.
- Optional workers: `hosted_worker.py` (render), `hosted_upload_worker.py` (approved private YouTube upload), `hosted_trend_worker.py` (public trend collection), `account_deletion_worker.py` (account deletion). They are opt-in and disabled by default. Do not activate merely to test code.
- Local desktop app is separate: Streamlit `app.py` and local FastAPI run in Docker Compose. Windows-device verification remains pending.

## 3. User journey and safety

Signup/login → workspace → Discovery/topic queue → Shorts job → render → deterministic video QA → owner/admin human approval → private-only YouTube upload → official Analytics metrics.

Hosted Review rejection (2026-11-28): owner/admin reviewers can reject only a job still in `review_pending` with `approval_status=pending`; the API uses conditional updates and returns conflict on stale state. The confirmation-gated UI removes the item from the pending list. An AFTER UPDATE trigger atomically records `review.approved` or `review.rejected` in `shorts_job_events` with actor and transition details. Live rollout waits for the pending migration approval.

Upload uncertainty safeguard (2026-11-28): once an upload request may have reached YouTube, a timeout or failure to persist the video ID must not requeue the job. The worker leaves the lease unresolved. Before claiming more work, the admin adapter calls `quarantine_expired_shorts_uploads`. Expired `uploading` jobs without a persisted provider video ID become `failed` with an `upload.quarantined` audit event and no automatic retry. If a provider video ID was persisted, a retry finalizes without uploading again. Quarantined jobs require manual provider reconciliation.

## 4. Environment configuration

Start from `.env.example`; create a private `.env`. Never commit or paste secret values.

- Local browser session: `NEXUS_API_PASSWORD`, `NEXUS_SESSION_SECRET`, `NEXUS_AUTH_ENABLED`, `NEXUS_COOKIE_SECURE`.
- Supabase hosted auth: `NEXUS_HOSTED_AUTH_ENABLED`, `NEXUS_SUPABASE_URL`, `NEXUS_SUPABASE_PUBLISHABLE_KEY`, JWT issuer/JWKS/audience, `NEXUS_CORS_ALLOWED_ORIGINS`.
- Server-only persistence/security: `NEXUS_SUPABASE_SECRET_KEY` (preferred) or legacy `NEXUS_SUPABASE_SERVICE_ROLE_KEY`, `NEXUS_TOKEN_ENCRYPTION_KEY`, key version/keyring.
- Google OAuth: `NEXUS_GOOGLE_OAUTH_CLIENT_ID`, `NEXUS_GOOGLE_OAUTH_CLIENT_SECRET`, `NEXUS_GOOGLE_OAUTH_REDIRECT_URI`.
- TikTok Login Kit: `NEXUS_TIKTOK_CLIENT_KEY`, `NEXUS_TIKTOK_CLIENT_SECRET`, `NEXUS_TIKTOK_OAUTH_REDIRECT_URI`.
- Hosted origin: `NEXUS_HOSTED_APP_URL`.
- Worker switches: `NEXUS_HOSTED_WORKER_ENABLED`, `NEXUS_HOSTED_UPLOAD_ENABLED`, `NEXUS_TREND_WORKER_ENABLED`, `NEXUS_ACCOUNT_DELETION_WORKER_ENABLED`. Keep disabled unless the corresponding live safety gates have been reviewed.

Google OAuth setup already exists from the user's earlier configuration; do not ask them to repeat it. Real consent/refresh/revocation and approved private-upload E2E remain unverified. Remaining social-platform registration and app review are deferred to one later session by user decision.

## 5. Local Windows runtime

Repository scripts:

```powershell
pwsh -File .\scripts\setup-local-nexus.ps1
pwsh -File .\scripts\setup-local-nexus.ps1 -Start
pwsh -File .\scripts\verify-local-nexus.ps1
docker compose ps
```

Default Compose ports bind to loopback: Streamlit `127.0.0.1:28502`, FastAPI `127.0.0.1:28503`; check `.env` overrides. Do not run destructive volume cleanup or delete `data/`, `output/`, `tokens/`, or `.env`. This task did not execute the local scripts on the user's Windows device; mark local runtime checks pending until observed.

## 6. Current live Supabase state (read-only, 2026-11-28 13:39 UTC)

- Project is ACTIVE_HEALTHY, PostgreSQL 17.11, Seoul region (`ap-northeast-2`), Free plan.
- Live migration ledger is **23/26**. Pending: `20261128110000_nexus_multi_platform_social_accounts.sql`, `20261128120000_nexus_upload_uncertain_outcome_quarantine.sql`, and `20261128130000_nexus_hosted_review_rejection_audit.sql`. All 26 replay successfully in isolated CI; the three pending migrations remain unapplied to live.
- Live counts: **1 Auth user, 1 workspace, 1 workspace membership**; 0 Shorts channels, 0 Shorts jobs, 0 YouTube connections, 0 saved topics, and 0 job events. Four inspected Storage buckets are private.
- Security advisors: 11 INFO notices for private service-only RLS/no-policy tables; 2 WARN notices for authenticated SECURITY DEFINER functions with reviewed in-function authorization; 1 WARN for leaked-password protection disabled. Performance: 35 INFO unused-index notices. Health: **0 findings**.
- Direct anon privileges on `storage.objects` remain, although no anon Storage policies were found and inspected buckets are private. Privileged default ACL grants to anon also remain. Cleanup requires secure administrator access and explicit live-change approval; no role elevation or secret retrieval was attempted.
- Supabase leaked-password protection is unavailable on the current Free plan. Do not upgrade or claim the warning is remediated.

## 7. Database and deployment boundaries

- CI migration replay is isolated and does not apply changes to live Supabase. The new upload uncertainty migration is not applied live.
- Before a live migration: perform a read-only live migration-ledger check, inspect SQL and recovery plan, and obtain explicit authorization.
- Preview deployments may be inspected. Production deployment requires separate approval.
- PR #11 remains Draft/Open/Unmerged. No main push, merge, force-push, history rewrite, or Production deployment.
- No live account deletion, hosted worker activation, or public publishing without explicit authorization. YouTube remains private-only and human-approved.

## 8. Remaining gates

- Real Google OAuth consent/refresh/revoke round-trip remains pending; the Preview environment variables are already present and the callback/app URL host matches the branch alias. Do not ask the user to repeat OAuth setup.
- Preview SSO and password protection are enabled and can intercept session/OAuth callback routes. Any relaxation requires explicit authorization.
- Two-user tenant-isolation E2E (requires a second user-controlled test account and authorized test data).
- Approved test-channel private YouTube upload E2E (explicit human approval required).
- Windows Docker/FFmpeg startup, rendering, restart, backup, restore.
- Live Supabase privileged ACL cleanup requires secure administrator access; never retrieve or expose secrets.
- Supabase leaked-password protection is unavailable on the current Free plan; do not upgrade.
- Social platform registration/app review deferred by user request.

## 9. Source of truth

1. [DEVELOPMENT_OPERATING_PROCESS.md](DEVELOPMENT_OPERATING_PROCESS.md) — mandatory session-start, execution, verification, safety and communication rules.
2. [DEVELOPMENT_WORK_LEDGER.md](DEVELOPMENT_WORK_LEDGER.md) — task status, dependencies, blockers, exact evidence.
3. [BUILD_STATUS.md](BUILD_STATUS.md) — release and CI evidence; old live snapshots are historical.
4. `.env.example`, `docker-compose.yml`, and actual code/migrations — configuration and implementation source.

Never use an old handover or conversational statement as proof of current runtime state. Re-fetch GitHub, CI, Vercel, and live provider state before making claims.

## Current authoritative status — 2026-11-29 00:53 KST

This section supersedes older snapshots in this handover.

- PR #11 remains Draft/Open/Unmerged on `feat/nexus-user-onboarding-web-oauth-20261127`, current PR head `f82a240bc3bed38fb58ae0fe7b1057c46aa83e95` (documentation-only commits after application-code head `3576b678c857027a86024f0ff8f7c72bea40d78c`).
- Exact-head UI/runtime and isolated migration CI both pass: [UI/runtime run](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46162515022), [migration run](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46162515028). 386 tests, Playwright smoke, Docker image build, offline MP4/ffprobe QA, all 26 migration replay, privileged ACL assertions, and schema lint passed.
- Live Supabase is at 26/26 migrations. One YouTube account/channel and one encrypted refresh-token credential are persisted for the same workspace; OAuth state is consumed. No new Google consent is required unless the UI asks for reauthorization.
- Vercel Preview for application-code head `3576b678...` is READY; inspected runtime logs returned no matching records. Latest login change parallelizes auth/session checks and defers noncritical loads; perceived latency still requires user-side sign-in measurement.
- User-owned next acceptance: sign in to Preview, verify the connected YouTube channel is visible, and run Analytics refresh. External gates: second user account for tenant isolation; explicitly approved private test upload; Windows Docker/FFmpeg and backup/restore; privileged database ACL cleanup requiring secure admin access and approval.
- Keep all hosted workers disabled until their safety gates are approved. Preserve Draft/Open/Unmerged, no main write, no Production deployment, no public upload, no paid services, and SNS registration deferred.



## Authoritative verification update — 2026-11-29 00:18 UTC

This entry supersedes older snapshots in this file where they report an earlier PR head, Preview deployment, migration count, or OAuth connection state.

- PR [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11) remains **Draft / Open / Unmerged** on `feat/nexus-user-onboarding-web-oauth-20261127`. Application-code head verified: `1dd9fac73d99dc387fb2fb7d414aeb8059805e1f`; this documentation snapshot follows as a docs-only commit.
- Login/connect UX changes on the application-code head: auth-user and hosted-session checks run concurrently; noncritical connection and account-deletion preflight loads no longer block the initial workspace transition; password login and YouTube/TikTok connect actions show a busy/loading state; OAuth redirects fail closed unless they are HTTPS on `accounts.google.com` (YouTube) or `www.tiktok.com` (TikTok). Invalid redirect hosts are rejected and the connect button is restored on errors.
- Exact-head [NEXUS UI/runtime validation](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46205482314) **passed**: 386 Python regression tests, browser JavaScript syntax checks, Playwright interaction smoke, Docker runtime image build, and real offline MP4 render/QA integration all passed.
- Exact-head [isolated Supabase migration validation](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46205482151) **passed**: all 26 repository migrations replayed from an empty isolated database; privileged ACL verification confirmed zero direct `anon` grants on `storage.objects`; schema lint reported no errors. This was isolated CI only and did not modify the live database.
- Vercel Preview deployment `dpl_FAP1rgMPft1r5ZvSPFDcvekHTKgw` is **READY** for application-code head `1dd9fac73d99dc387fb2fb7d414aeb8059805e1f`: [exact deployment](https://neural-network-re0hysfjv-justinhblee-9540.vercel.app) · [stable branch Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/). Target is Preview only; no Production deployment was made.
- Latest read-only live Supabase evidence remains 26/26 migrations, one Auth user/workspace/membership, one connected YouTube account, one active channel, one encrypted refresh-token credential attached to the same connection/workspace, and no valid unconsumed OAuth state. No live migration or data mutation was performed during this update.
- Vercel runtime error query for the latest 15-minute window returned no runtime errors. No matching error/fatal log entries were found.
- **User-owned acceptance only:** sign in to the Preview, confirm the already-connected YouTube channel appears, and run the read-only Analytics refresh. Do not repeat Google consent unless the UI explicitly requests reauthorization.
- Remaining external gates: second test account for tenant-isolation E2E; explicit approval and a test channel for a private-only upload; the user's Windows host for Docker/FFmpeg and backup/restore checks; secure administrator access plus separate approval for live privileged ACL cleanup. Hosted workers remain disabled; SNS provider registration/reviews remain deferred as requested.
- Governance preserved: no merge, no main-branch write, no force-push/rewrite, no Production deployment, no public upload, no paid service/plan use, and no live data mutation.

## Current authoritative handover — 2026-12-02, latest CI

- Canonical repository: `justinhblee-prog/nexus_ai`. Current integration candidate: [PR #33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, tested code head `b43ad4f7c23c2d373512a167f253ebb72588416e`.
- PR #33 and source PRs #29–#32 remain Draft/Open/Unmerged. No main-branch write, merge, force-push, history rewrite, production deployment, live worker activation, or public upload occurred.
- Exact-head NEXUS UI/runtime [#46784217999](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46784217999) passed: 876 tests, 2 optional skips, render integration, and Windows encrypted backup/isolated restore.
- Exact-head Shorts runtime [#46784218003](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46784218003) passed Python checks and MP4 render integration. Feed connectivity was 10/10 at CI time; this is not evidence of live Supabase persistence.
- Exact-head isolated Supabase migration replay/lint [#46784218071](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46784218071) passed. Tenant-isolated studio settings, scheduled upload claim concurrency/cap/cancellation/retry/quarantine, privileged ACL hardening assertions, and schema lint passed. This workflow used an isolated local database and did not alter the live project.
- Backend trend fallback now evaluates each of KR/US/JP/GB separately: preserve fresh shared inventory, fill only markets lacking fresh signals from the optional read-only public snapshot, label provenance, and return fallback market metadata. Regression test preserves KR and fills missing US/JP without duplication. Feature flag remains false by default.
- Not yet live-accepted: real Supabase ingestion and persistence; user's local Windows/Ollama generation path; local MP4 artifact verification; signed-in YouTube/TikTok private test upload; latest-head Vercel Preview. Vercel build is currently blocked by the Free build-rate limit. Do not use an older Preview as current evidence.
- Safety: hosted workers/publishing stay disabled by default; no upload before explicit human approval; private-only test posture; no paid service or plan usage.


## Superseding reconciliation — 2026-12-02 (current PR #33 candidate)

This section supersedes older status entries above when they identify a different current PR head, application/test head, test count, or Preview status. Historical entries remain for audit only.

- Canonical repository: `justinhblee-prog/nexus_ai`; current integrated candidate: [PR #33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, base `integration/nexus-parallel-stack-reconcile-20261202`.
- Current PR head is documentation-only SHA `2cdebf4231ffb34d9a9b5921bbf61224ddcf1173`. The exact application/test SHA verified by the latest four workflows is `5b3fffae629fee7e5633dac985a4909c89a8c9db`; do not claim that the later documentation-only head itself received a fresh runtime CI run.
- Exact application/test-head workflows: NEXUS UI/runtime [46826883683](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883683), Shorts runtime [46826883651](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883651), isolated Supabase migration replay [46826883624](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883624), Graphify Windows [46826883622](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883622) — all **SUCCESS**. Python suite: 894 passed, 2 skipped. Browser PC/mobile and Discovery→Studio provenance flow, storyboard/voice preview, Windows encrypted backup/isolated restore, production MP4 render, isolated full migration replay and DB lint passed.
- PR #33 and source PRs #29–#32 are Draft/Open/Unmerged; mergeable. No merge, main write, force-push, history rewrite, Production deploy, live database mutation, worker activation, credential/ACL/Auth change, upload/publication, or paid upgrade.
- Latest READY Vercel Preview that could be verified is deployment `dpl_HkATzRXtkW1Vao47EtFNuMBxXJi1`, source SHA `9d9c970621b09e3bef82c455ed0a288ed90ad34a`; it is stale and is **not** evidence for application/test SHA `5b3fffae`. A newer deployment attempt was blocked by the Vercel Free daily deployment quota. No current-head Preview exists.
- Live Supabase remains read-only: 27 applied / 48 repository migrations / 21 pending; no live migration or data mutation. Live trend tables remain unpopulated; hosted trend worker remains disabled. The 46-market migration was validated in isolated CI only.
- Remaining owner-controlled acceptance: approved maintenance window + backup/rollback for 21 migrations; live trend ingestion and persistence; hosted two-user RLS E2E; user's Windows/Ollama and local MP4 verification; explicitly authorized private YouTube E2E; TikTok app/creator approval and provider E2E; fresh Preview after quota permits. Human approval remains mandatory before uploads.

## Authoritative NEXUS integration status — 2026-12-11 (PR #174)

- Canonical repository: `justinhblee-prog/nexus_ai`. Active branch: `integration/nexus-combined-runtime-studio-20261210`. Draft PR [#174](https://github.com/justinhblee-prog/nexus_ai/pull/174), base `feat/nexus-global-intelligence-command-center-20261208`; exact head `97048792bda0cd86d3c6c048885db291f71c4f9e`. PR is **OPEN / DRAFT / UNMERGED**, mergeable.
- Exact-head GitHub Actions: NEXUS validation [48679512341](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48679512341), UI/runtime [48679512204](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48679512204), isolated Supabase [48679512245](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48679512245), Graphify [48679512218](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48679512218) — all **SUCCESS**. Python suite: 1,112 tests executed successfully.
- UI/runtime evidence: all eight workspace views; desktop and mobile responsive behavior; trend-to-Studio and human-approval browser flows; Studio storyboard and voice-preview API; Windows encrypted backup/isolated restore; production runtime image build and real MP4 render all passed.
- Database evidence is isolated only: full migration replay from an empty local database, PKCE one-time state concurrency, synthetic two-user RLS, atomic platform variants, Studio settings and job-scoped assets, scheduled-upload claims/cancellation/recovery, admin ACL assertions, and schema lint passed. **No live Supabase mutation or migration was performed.**
- Exact-head Vercel Preview: [NEXUS STUDIO PRO](https://neural-network-clcunmry5-justinhblee-9540.vercel.app), deployment `dpl_UFYK9wc87pUryKPeYUvJVEEuYGvg`, state **READY**, source SHA matches this head. `/healthz` and `/` returned HTTP 200. Served HTML has one Studio create submit handler and one automatic project-load call. No runtime logs were returned for the checked window.
- Studio create flow fix: removed overwritten duplicate submit-handler assignments and now opens the newly created job's Studio project once. Regression test is registered and passed in the 1,112-test suite. PostgREST identity fallback also remains verified: it only retries for confirmed missing-column provider codes.
- Trend provider policy: Google News/Trends RSS and Hacker News public feeds are the current free-source collector set. NAVER API HUB Search Trend adapter exists but is disabled, ephemeral-only, and requires explicit server-side credentials plus a durable monthly budget reservation. Sometrend and retailDB remain excluded under free-only/commercial licensing constraints.
- Remaining owner/provider gates: live trend collection/persistence and any scheduled write approval; authenticated hosted two-user/provider E2E; user's Windows/Ollama and local TTS acceptance; explicitly authorized private-only YouTube E2E; TikTok app/creator approval and provider E2E. Human approval remains mandatory before any upload.
- Safety: no merge, main write, force-push, history rewrite, Production deployment, live Supabase mutation, hosted worker activation, credential change, public upload, or paid upgrade.

## Authoritative NEXUS integration status — 2026-12-11 (latest code head)

- Canonical repository: `justinhblee-prog/nexus_ai`; branch `integration/nexus-combined-runtime-studio-20261210`; Draft PR [#174](https://github.com/justinhblee-prog/nexus_ai/pull/174), base `feat/nexus-global-intelligence-command-center-20261208`; verified code head `1877e50fd08d4d7584d802f738fd1b71ecc04dcf`. PR remains **OPEN / DRAFT / UNMERGED**, mergeable.
- Exact-head workflows (each run's `head_sha` equals `1877e50fd08d4d7584d802f738fd1b71ecc04dcf`): NEXUS [48681415888](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48681415888), UI/runtime [48681415923](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48681415923), isolated Supabase [48681415912](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48681415912), Graphify [48681415894](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48681415894) — all **SUCCESS**. Python suite: 1,113 tests executed successfully.
- Studio source cleanup: removed overwritten duplicate voice-preview and voice rate/pitch event assignments. The Studio create form also has one handler and opens its new project once. Regression tests cover both requirements; a source scan confirms no duplicate simple `on*` event assignments across 49 element/event pairs.
- UI/runtime acceptance: all eight workspace views, desktop/mobile layout, trend-to-Studio approval handoff, storyboard/voice-preview, Windows encrypted backup/isolated restore, production runtime image build, and real MP4 render passed.
- Isolated database acceptance: empty-database migration replay, PKCE concurrency, synthetic two-user RLS, atomic platform variants, Studio settings/job-scoped assets, scheduled upload claims/cancellation/recovery, admin ACL assertions, and schema lint passed. No live Supabase mutation occurred.
- Exact-head Vercel Preview: [NEXUS STUDIO PRO](https://neural-network-990vsx6iq-justinhblee-9540.vercel.app), deployment `dpl_EAuz25XTJ3WSWBGzdC9Y8dHyZuoq`, **READY**. `/healthz` and `/` returned HTTP 200. Runtime-log query returned no records.
- Separate Cloudflare integration: its bot reports the `nexus-ai` Worker build **FAILED / NOT DEPLOYED** for this same commit. No Wrangler/Cloudflare config file exists in the repository tree, and the dashboard build log is not accessible through the connected tools; root cause remains **BLOCKED/UNKNOWN**. This did not affect the Vercel Preview, and no Cloudflare or Production deployment was made.
- Remaining owner/provider gates: live trend collection/persistence and scheduled-write approval; authenticated hosted two-user/provider E2E; user's Windows/Ollama and local TTS acceptance; explicitly authorized private-only YouTube E2E; TikTok app/creator approval and provider E2E. Google Trends/News RSS and Hacker News remain the free collector set; NAVER API HUB remains disabled/ephemeral-only; Sometrend and retailDB remain excluded by licensing/free-only policy.
- Safety: no merge, main write, force-push, history rewrite, Production deployment, live Supabase mutation, hosted worker activation, credential change, public upload, or paid upgrade.

## Authoritative NEXUS integration status — 2026-12-11

Implementation snapshot: `67aaddf2839ae19003c42d72c0d43edc5f4b7c8c` on `integration/nexus-combined-runtime-studio-20261210`. Draft PR [#174](https://github.com/justinhblee-prog/nexus_ai/pull/174), base `feat/nexus-global-intelligence-command-center-20261208`, remains **OPEN / DRAFT / UNMERGED**.

### Completed in this integration pass

- Graphify CI now rebuilds for application, frontend, tests, scripts, configuration, and Supabase SQL changes. Exact-head graph: **3,475 nodes, 7,878 edges, 292 source files**. Sanitized visualization artifact [16485415330](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48708127907/artifacts/16485415330).
- NEXUS workspace UI now has Korean / English / Japanese locale selection backed by an allowlisted translation layer. User locale is included in workspace preferences and the additive migration `20261203210000_nexus_workspace_ui_locale.sql`.
- Hosted voice-preview validation now accepts the seven offered KO/EN/JA Edge voice profiles; Playwright browser coverage exercises English/Japanese UI copy and multilingual voice choices.
- Backward compatibility is preserved before the locale migration is applied to the live database: the API retries preference reads/writes without only the missing locale column, other appearance preferences continue to save server-side, and UI locale remains browser-local with an explicit status message until migration approval/application.
- Optional local-only WhisperX ASR and Qwen3-TTS services are now included. They bind to loopback ports 8765/8766, have separate optional dependency files, origin-scoped CORS / Private Network Access handling, bounded uploads and model requests, and a local smoke benchmark requiring explicit model-download acknowledgement. They are not imported into Vercel/serverless startup and are not auto-started.
- Production Docker image includes Noto CJK fonts for Japanese caption rendering. Local speech-service setup is documented in [LOCAL_STUDIO_SPEECH_SERVICES.md](LOCAL_STUDIO_SPEECH_SERVICES.md).

### Exact-head verification — implementation snapshot `67aaddf2839ae19003c42d72c0d43edc5f4b7c8c`

All four GitHub Actions workflows completed **SUCCESS**:

- NEXUS validation [48708127846](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48708127846): **1,141 Python tests passed** and frontend syntax validation passed.
- NEXUS UI/runtime [48708127930](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48708127930): regression suite, browser interactions, all workspace views, multilingual Studio smoke checks, 8 desktop screenshots + mobile dashboard screenshot, Windows encrypted backup/restore, production runtime image, and real MP4 render/inspection passed. Screenshot artifact [16484372311](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48708127930/artifacts/16484372311).
- Isolated Supabase validation [48708127928](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48708127928): complete migration replay from empty isolated DB, PKCE concurrency, synthetic two-user RLS, tenant-scoped Studio/platform data, scheduled-upload lifecycle, admin ACL, and `supabase db lint --fail-on error` passed with **No schema errors found**.
- Graphify [48708127907](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48708127907): **SUCCESS**, 3,475 nodes / 7,878 edges / 292 source files.
- Vercel Preview for this implementation snapshot: **READY**, deployment [dpl_75EVvCXUbxK2YWHeEXW4UWDdnFvV](https://vercel.com/justinhblee-9540/neural-network/75EVvCXUbxK2YWHeEXW4UWDdnFvV), [Preview URL](https://neural-network-ibkoihrca-justinhblee-9540.vercel.app). Runtime warning/error query returned no records for the sampled recent window.

### Known limitations and remaining acceptance gates

- Graphify still reports seven files with no extracted symbols, including two SQL DDL files. Do not claim all DDL statements are represented in the graph; migration correctness is independently covered by isolated Supabase replay/lint.
- The locale migration is present and passes isolated validation, but **has not been applied to the live Supabase project**. Until an owner explicitly approves that live migration, the API preserves existing preference saves and stores the selected UI language in the browser only.
- Still requires authenticated hosted Studio save/reload and private-media lifecycle acceptance; reproduction of the reported authenticated Global Intelligence HTTP 400 with safe request evidence; owner-approved live Supabase migration and separately authorized trend-worker activation; user-device Windows/Ollama/WhisperX/Qwen3-TTS hardware acceptance; and explicitly authorized private-only YouTube end-to-end acceptance.
- Google OAuth is already completed; do not request re-consent without provider evidence. Human approval remains mandatory before publishing.

### Governance

Vercel is the sole active hosting/Preview target. No Cloudflare work is required. No merge, main write, force-push, history rewrite, Production deployment, live Supabase mutation, hosted worker activation, credential/Auth/ACL change, provider upload/publication, or paid upgrade was performed.


## Authoritative NEXUS integration status — 2026-12-11 (exact PR #174 HEAD `4c2fa84d72b56d762633b8dabb78b2a486898822`)

- Canonical source: `justinhblee-prog/nexus_ai`, branch `integration/nexus-combined-runtime-studio-20261210`, Draft PR [#174](https://github.com/justinhblee-prog/nexus_ai/pull/174), base `feat/nexus-global-intelligence-command-center-20261208`. PR remains **OPEN / DRAFT / UNMERGED**.
- Exact-head GitHub Actions all completed **SUCCESS** for SHA `4c2fa84d72b56d762633b8dabb78b2a486898822`: NEXUS validation [48710680064](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48710680064), UI/runtime [48710680109](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48710680109), isolated Supabase migration validation [48710680161](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48710680161), and Graphify [48710680034](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48710680034). Job-level checks passed for Python tests, frontend syntax, browser interactions/screenshots, Windows encrypted backup/isolated restore, production runtime image and real MP4 render, full isolated migration replay/RLS/ACL/DB lint, and Graphify integrity/privacy validation.
- Graphify report for this integration: 3,475 nodes, 7,878 edges, 292 source files. Seven files have no extracted symbols, including SQL DDL files; do not claim all DDL statements are represented in the graph. SQL correctness is separately validated by isolated migration replay/lint.
- Studio private-media cleanup hardening is included in this exact head: asset-row detachment and durable cleanup-journal insertion are transactional; repeated DELETE requests resume a pending Storage deletion; concurrent deletes serialize on the job row; missing Storage objects are idempotent; completion/failure acknowledgement is service-role-only. Retry is request-driven by repeating DELETE; this is **not** an autonomous background worker. Migration `20261211120000_nexus_studio_asset_storage_cleanup_retry.sql` is branch-only and has **not** been applied to live Supabase.
- Vercel is the sole active hosting/Preview target. Exact-head deployment lookup returned no Preview. The latest READY branch Preview is deployment `dpl_5rUJ9W2uxETQBQq3Cv8phuhs1XFt`, source SHA `f662820b9cdb86ebe24dd7dacbbfe37721e52da`, which is 17 commits behind the current head; it is not evidence for this code. Vercel reported `api-deployments-free-per-day` and “try again in 24 hours” at 2026-12-10 14:57:55 UTC. Do not retry before 2026-12-11 14:57:55 UTC (2026-12-11 23:57:55 KST); no paid upgrade or alternate deployment path.
- Runtime review: the previously observed `workspace_approval_policies` and `workspace_trend_approvals` unsupported-table failures belong to an older deployment; both tables are present in the current PostgREST allowlist and regression coverage passes. No matching current-preview authenticated request was available to reproduce the user's reported Global Intelligence HTTP 400. Do not claim live authenticated acceptance from CI or unauthenticated health checks.
- Live Supabase was not modified. Remaining owner-controlled acceptance: authenticated hosted Studio save/reload and private-media lifecycle; authenticated Global Intelligence request reproduction; approval and safe rollout of pending live migrations; separately authorized trend-worker activation and real trend persistence; user-device Windows/Ollama/WhisperX/Qwen3-TTS acceptance; explicitly authorized private-only YouTube end-to-end test. Google OAuth is already complete. Human approval remains mandatory before publishing.
- No merge, main write, force-push/history rewrite, Production deployment, live Supabase mutation, worker activation, credential/Auth/ACL change, provider upload/publication, paid upgrade, or Cloudflare deployment was performed. Cloudflare bot status is an external GitHub App check and is not a NEXUS deployment requirement.


## Exact-tip Vercel Preview verification — 2026-12-12

- Application-code commit deployed to Preview: `483bff361f16fc319826e3b791c95390600cf56b`; subsequent branch commits in this documentation section update handover/status records only.
- Exact-tip Vercel Preview is READY: https://neural-network-bt52om913-justinhblee-9540.vercel.app (deployment `dpl_9qct8P9fXqWbTgxg3awX6oYiT6A1`). Source SHA verified exactly; Vercel Preview-only environment values were set for Supabase URL, publishable key, and hosted auth enablement. Production and other branches were not changed.
- Live HTTP smoke: app root 200; `/api/hosted/auth-config` 200; unauthenticated `/api/hosted/me` and `/api/hosted/workspaces` return 401 with `Valid Supabase bearer token required`. This proves the hosted configuration endpoint and unauthenticated denial only; it does not prove a real signed-in user journey.
- Exact-tip CI: 1,183 Python tests; frontend syntax; UI/runtime browser tests and real MP4 rendering; Windows encrypted backup/restore; Graphify 3,582 nodes / 8,101 edges / 305 source files; isolated Supabase migration replay and DB lint all passed.
- PR #175 remains Draft/Open/Unmerged. Seven live migrations remain pending and were not applied. Live Auth/ACL settings, worker activation, YouTube private E2E, TikTok approval, Production deployment, and merge remain separately gated. No Cloudflare deployment.
- Next acceptance work: signed-in Preview session through trend → project → private media → timeline/keyframes → subtitles/dubbing → render/download → policy/review; Windows local speech stack/device acceptance; final product-wide dynamic KO/EN/JA accessibility/copy audit. Do not label these complete from CI or anonymous HTTP checks.


## Current follow-up — 2026-12-12

- Application/test tip: `dd4ee0a1c4c23218a96b8142fa23a9838b082434` (the latest branch commits after this SHA, if any, are documentation-only).
- Global Intelligence EN/JA dictionaries: 994 matching entries each. Added missing dynamic labels and interpolated count/evidence formatters; translation is applied to text nodes and accessibility attributes. Browser integration asserts dynamic counts in both EN and JA.
- Exact application/test-tip CI: 1,186 Python tests; frontend syntax; Playwright browser interaction; production-image real MP4 render integration; Windows encrypted backup/restore; Graphify 3,591 nodes / 8,114 edges / 305 source files; isolated Supabase migration replay, tenant RLS/ACL checks and DB lint all passed. DB lint: No schema errors found.
- The exact-tip Vercel Preview refresh was blocked by the Free daily deployment limit (HTTP 402, `api-deployments-free-per-day`, 24-hour retry). The latest READY Preview remains on application commit `483bff3` and does not contain the dynamic-localization follow-up. No paid upgrade or alternate host was attempted; Vercel remains the target.
- The existing Preview smoke check returned root 200, auth-config 200, and anonymous hosted API 401 as expected. It is not authenticated-user acceptance.
- Still gated: signed-in full creator journey; user-device WhisperX/Qwen3-TTS acceptance; live rollout of seven pending migrations; explicit private-only YouTube E2E authorization; TikTok app/creator approval. No live DB writes/migrations, worker activation, provider publication, Production deployment or merge.


## Preview follow-up correction — 2026-12-12

- Latest READY branch Preview: https://neural-network-bm4rg3kfi-justinhblee-9540.vercel.app, deployment `dpl_F2u7uhuD2ehCVD32apMSyX9ULLbF`, source commit `1c46151862179b3134c535d33c87c542eac4be93`. This Preview includes the base dynamic Global Intelligence count formatters but predates the later embedded-label translation refinement and EN/JA dynamic-count browser assertions in application/test tip `dd4ee0a1c4c23218a96b8142fa23a9838b082434`.
- A manual deployment request for the newer tip was rejected by Vercel with HTTP 402 `api-deployments-free-per-day` and a 24-hour retry window. No paid upgrade or alternative host was attempted.
- Latest READY Preview HTTP checks: root 200; `/api/hosted/auth-config` 200; unauthenticated `/api/hosted/me` and `/api/hosted/workspaces` 401 with `Valid Supabase bearer token required`. No authenticated-user journey was performed.


## Superseding verification — 2026-12-12, latest exact code/test HEAD

- Latest branch tip: `59221ac1332788b91689090a2e7d392dd515036c` (documentation-only commits after exact verified application/test HEAD `fa402beed8b4e694fb5ac4ab6d681683ef45f335`). PR #175 remains OPEN / DRAFT / UNMERGED.
- Expanded real MP4 keyframe acceptance: in the production runtime image, six integration tests passed. In addition to the existing actual-frame position test, the new encoded-MP4 tests verify scale, opacity, vertical position and rotation geometry on rendered frames. The first threshold was too strict; CI exposed it, it was calibrated to the observed encoded-frame bounds, and the corrected exact HEAD passed.
- Exact-HEAD NEXUS-owned checks all passed: **1,186 Python tests**, frontend syntax, browser interaction and responsive viewport validation, production-image MP4 render integration (**6/6**), Windows encrypted backup/isolated restore, Graphify (**3,593 nodes / 8,118 edges / 305 source files**), fresh isolated Supabase migration replay, PKCE concurrency, two-user RLS, Studio/schedule/ACL checks, and `supabase db lint --fail-on error` (**No schema errors found**).
- The separately installed Cloudflare Workers build check remains failed; it is not a NEXUS release target. No Cloudflare deployment was made; Vercel remains the only deployment target.
- Exact-HEAD Vercel Preview is READY: https://neural-network-b3ge0f3d2-justinhblee-9540.vercel.app (deployment `dpl_5ofGW3wAJB9agwc2Q1BreYWv1bxk`, source SHA exactly matches `fa402be`). Live checks: root 200; `/api/hosted/auth-config` 200; unauthenticated `/api/hosted/me` and `/api/hosted/workspaces` return 401 with `Valid Supabase bearer token required`. This does not constitute a signed-in user E2E session.
- Remaining gates: real signed-in creator journey and private asset lifecycle; user's Windows GPU/Ollama/WhisperX/Qwen3-TTS acceptance; explicit approval/change window for seven pending live Supabase migrations; explicitly authorized private-only YouTube E2E; TikTok app/creator approval. No live DB changes/migrations, worker activation, public publishing, merge, Production deployment or paid upgrade.

## Superseding verification — 2026-12-12, Studio media-bin localization and full CI

- Latest application/test branch tip: `fadbc275c23ac2e6b7245b438a9ed392474d305f`; PR #175 remains OPEN / DRAFT / UNMERGED.
- Added 29 English and Japanese translations for Studio media-bin search, empty states, timeline labels, recent projects, review actions, approval notices, and navigation/accessibility labels. Translation assignments remain inside the locale module scope. The browser regression now verifies the exact English and Japanese media-bin placeholder and heading strings.
- All four NEXUS-owned workflows completed SUCCESS on this exact HEAD:
  - NEXUS validation [48905611494](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48905611494): **1,200 Python tests**, frontend JavaScript syntax passed.
  - UI/runtime [48905611487](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48905611487): browser workspace/hosted OAuth/Global Intelligence/Studio locale flows passed; responsive desktop/mobile checks and screenshot capture passed; production-image MP4 render integration passed; Windows encrypted backup and isolated restore passed.
  - Graphify [48905611550](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48905611550): **3,617 nodes / 8,146 edges / 305 source files**, graph integrity and privacy exclusions passed.
  - Isolated Supabase [48905611472](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48905611472): fresh migration replay, concurrent one-time PKCE consumption, two-user workspace RLS isolation, platform variant isolation, Studio settings/trend history, scheduled upload claim/cancel/recovery, privileged ACL checks, and DB lint all passed; **No schema errors found**.
- Vercel's latest READY Preview remains deployment `dpl_3Tiop5qSNbJXS7AKr6iyd8etbZ49`, source `af2e94da2e079cf173076ae8caa8d9c4776c4a78`; it does not include the new media-bin locale patch at `fadbc275c23ac2e6b7245b438a9ed392474d305f`. No new deployment was forced; keep Preview deployment for the final integrated change set rather than deploying each small commit.
- Live Supabase remains unchanged. No production migration, worker activation, provider upload/publication, merge, main write, force-push/history rewrite, Production deployment, paid upgrade, or Cloudflare deployment was performed.
- Remaining acceptance gates: real signed-in user journey and private media lifecycle on the deployed Preview; user's Windows GPU/Ollama/WhisperX/Qwen3-TTS device acceptance; approved rollout window and restorable backup for seven pending live migrations; explicitly authorized private-only YouTube E2E; TikTok app/creator approval and provider E2E.

## Superseding dashboard update — 2026-12-12

- The primary dashboard surface is now a large global word cloud over the world map; compact KPIs and secondary analytics sit below it.
- Up to 24 global trend terms are positioned by observed market geography. Font size is based only on trend-record frequency; color denotes distinct observed market count. The right rail switches between global and selected-country word chips.
- Country selection preserves the map DOM and updates only the right rail; word selection reveals associated trend records and observed markets. The map word labels do not block country clicks.
- KO/EN/JA copy and accessibility labels are covered. Exact code HEAD `8f9ec977c89d81a17a5f48e6e7c9ebea942f2fbc` passed 1,201 Python tests, browser/responsive UI validation, MP4 render integration 6/6, Windows backup/restore, Graphify, and isolated Supabase migration/RLS/ACL validation (runs 48912299947, 48912299969, 48912299944, 48912300024).
- PR #175 remains Draft/Open. Vercel Preview has not yet been updated: its deployment API returned HTTP 402 `api-deployments-free-per-day` with a 24-hour retry window. Existing Preview alias remains on source SHA `cf2e7b1609762e22cd995f9a4d6ace9e58ac291b`; the word-cloud code is not visible at that URL yet. No Production deployment or live DB change.


## Superseding exact-HEAD verification — 2026-12-12, private Studio media-bin browser coverage

- Latest application/test HEAD: `36da42be3220b1bc45ab661e66947f60ebd0249d`; PR #175 remains OPEN / DRAFT / UNMERGED.
- Extended the real Playwright workspace/Studio browser smoke test to cover the private media-bin lifecycle after creating a Studio project: project initialization and revision save, workspace/job-scoped asset listing, signed-URL image preview, and authenticated asset deletion. Existing API tests separately cover server-side private upload, editor/stage authorization, storage cleanup on failed registration, membership-scoped signed URLs, and rejection of cross-job asset access.
- The same browser smoke run continues to cover Global Intelligence → first-stage trend approval → Studio brief with source provenance, live storyboard editing, KO/EN/JA voice-preview requests, and 13 responsive viewport widths.
- All four NEXUS-owned workflows completed SUCCESS on this exact HEAD:
  - NEXUS validation [48925444710](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48925444710): **1,206 Python tests** and frontend syntax passed.
  - UI/runtime [48925444719](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48925444719): browser workspace, trend-to-Studio, private media-bin preview/delete, locale and responsive checks passed; production-image MP4 render integration **6/6**; Windows encrypted backup and isolated restore passed.
  - Graphify [48925444701](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48925444701): **3,627 nodes / 8,156 edges / 305 source files**, graph integrity and privacy exclusions passed.
  - Isolated Supabase [48925444732](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48925444732): fresh migration replay, concurrent PKCE consumption, two-user RLS, Studio asset isolation, scheduled upload claim/cancel/recovery, privileged ACL checks, and database lint passed; **No schema errors found**.
- The browser run uses a mocked hosted session and fixture APIs. It is not a real signed-in account acceptance test. Remaining external/device gates: actual signed-in creator journey and private media upload on the deployed Preview; user's Windows GPU/Ollama/WhisperX/Qwen3-TTS acceptance; approved rollout window and restorable backup for seven pending live Supabase migrations; explicitly authorized private-only YouTube E2E; TikTok app/creator approval and provider E2E.
- PR remains Draft/Open/Unmerged. No Vercel deployment, live Supabase mutation/migration, worker activation, provider upload/publication, Production deployment, merge, or paid upgrade was performed.


## Superseding exact-HEAD verification — 2026-12-12, Studio private-media upload-to-cleanup flow

- Latest application/test HEAD: `1cafc815f59c55413f032c354c8637d19037c1c1`; PR #175 remains OPEN / DRAFT / UNMERGED.
- Extended the Playwright workspace/Studio smoke test beyond media-bin listing and signed preview to exercise the complete private-media lifecycle: create revisioned Studio project → list a private asset → open its short-lived signed preview → delete an unused asset → upload an image through the Studio UI → register and attach it to the revisioned timeline → preview the uploaded asset → remove the last timeline clip → verify the private object is deleted and the media bin refreshes empty.
- The same browser flow verifies trend selection and first-stage approval handoff into Studio with source provenance, storyboard edits, KO/EN/JA voice-preview API requests, and 13 responsive viewport widths. Browser smoke uses a mocked hosted session and fixture APIs; it is not a real signed-in account acceptance test.
- All four NEXUS-owned workflows completed SUCCESS on this exact application/test HEAD:
  - NEXUS validation [48925845755](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48925845755): **1,206 Python tests** and frontend syntax passed.
  - UI/runtime [48925845889](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48925845889): `privateMediaLifecycle` and `privateMediaUpload` browser assertions passed; trend-to-Studio, storyboard, voice-preview locale, and responsive checks passed; production-image MP4 render integration **6/6**; Windows encrypted backup and isolated restore passed.
  - Graphify [48925845738](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48925845738): **3,627 nodes / 8,156 edges / 305 source files**, graph integrity and privacy exclusions passed.
  - Isolated Supabase [48925845773](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48925845773): fresh migration replay, PKCE concurrency, two-user RLS, Studio asset isolation, scheduled upload claim/cancel/recovery, privileged ACL checks, and DB lint passed; **No schema errors found**.
- Remaining external/device gates: real signed-in creator journey and private media lifecycle on deployed Preview; user's Windows GPU/Ollama/WhisperX/Qwen3-TTS acceptance; approved rollout window and restorable backup for seven pending live Supabase migrations; explicitly authorized private-only YouTube E2E; TikTok app/creator approval and provider E2E.
- PR remains Draft/Open/Unmerged. No Vercel deployment, live Supabase mutation/migration, worker activation, provider upload/publication, Production deployment, merge, or paid upgrade was performed.


## Superseding handover — workspace role boundary and exact-head CI — 2026-12-14

- Canonical repo `justinhblee-prog/nexus_ai`; PR #175 remains OPEN / DRAFT / UNMERGED on `fix/nexus-discussed-map-first-dashboard-20261211`. Do not use the retired Shorts repository.
- Workspace member role updates are owner-only in the API; existing owner memberships cannot be changed through the ordinary role endpoint. Ownership transfer remains isolated to the dedicated locked/atomic `transfer_workspace_ownership` RPC. The membership RLS policy was reviewed and already restricts direct role updates to the owner and non-owner target rows with non-owner role values; no migration change was necessary.
- Regression tests cover rejection of admin role changes and refusal to modify owner membership through the ordinary endpoint.
- Application/test HEAD `330259c270db1a33a8b23f2d916749db53fc9f8d` had all four workflows successful: NEXUS validation (87 tests, 77 subtests; frontend syntax), UI/runtime (browser validation, render integration 6/6, Windows encrypted backup/isolated restore), Graphify, and isolated Supabase migration replay/lint (no schema errors).
- Documentation-only verification commits: `9ba1e348e6da566676affcfa8f143e23fc3f89db` (BUILD_STATUS), `34f056161d333502a4ad54bfa9f64a263e9f942a` (development ledger). Exact-head checks for the ledger tip `34f0561` also completed successfully across all four workflows: NEXUS validation, UI/runtime (all three jobs), Graphify, and isolated Supabase migration replay/lint.
- Vercel remains blocked by the Free/Hobby daily build-rate limit. No retry, paid upgrade, alternate host, or deployment. No live Supabase migration/write, worker activation, provider request/publication, Production deployment, merge, main write, force-push, or history rewrite.
- CI and mocked browser coverage do not replace real signed-in account acceptance, physical Windows GPU/Ollama/WhisperX/Qwen3-TTS acceptance, approved live Supabase rollout, or separately authorized private-only YouTube E2E.


## Handover update — 2026-12-14 — latest verified application/test HEAD

- Canonical repo: `justinhblee-prog/nexus_ai`; PR #175 branch `fix/nexus-discussed-map-first-dashboard-20261211`; PR remains OPEN / DRAFT / UNMERGED. Do not use the retired Shorts repository.
- Latest verified application/test HEAD: `56f3292f4762c71a806c04b4b6c3969d365c1585`. Documentation-only commits subsequently update the branch tip; they do not change the application/test HEAD.
- Exact application/test HEAD has all four NEXUS-owned workflows SUCCESS: Python/frontend validation; UI/runtime governance, browser/responsive checks, production-image MP4 render integration, Windows encrypted backup/isolated restore; Graphify; and isolated Supabase migration replay/RLS/ACL/database lint.
- B-track update: evidence timeline controls and accessibility/status copy are localized in KO/EN/JA; chronological playback is explicitly not a propagation path.
- C-track update: hosted trend cache is scoped by workspace and period, prunes expired entries, preserves deep-copy isolation, and is only accessed after membership validation.
- YouTube resumable upload URL authority restrictions were reviewed; this batch did not change the YouTube implementation.
- No live Supabase migration/write, worker activation, provider request/publication, production deployment, paid upgrade, merge, main write, force-push, or history rewrite. No claim of authenticated owner/device acceptance is made from CI.


## Current development handover — 2026-12-14

- Canonical repository: `justinhblee-prog/nexus_ai`; retired Shorts repository is not used.
- PR #175 remains OPEN / DRAFT / UNMERGED. Branch: `fix/nexus-discussed-map-first-dashboard-20261211`; base: `integration/nexus-combined-runtime-studio-20261210`.
- Latest verified application/test HEAD: `0fc70a28eba51a7d20e0676a91983c6a6af69fc6`. Exact-head CI run `49210680325` passed all three jobs: validate, browser/runtime + production MP4 integration, and Windows encrypted backup/isolated restore.
- Backend track: fixed observation clock provenance. Collector scan completion is explicitly `signal_record_created_at`; only source-provided timestamps may be `source_observed_at`. Additive migration backfills legacy rows. The live migration is not applied and the collector remains disabled.
- Global Intelligence map relationship filtering, evidence validation, replay lifecycle, KO/EN/JA copy, NAVER redirect protection, and Studio regressions remain included in the verified branch.
- Vercel Preview remains constrained by the free daily deployment limit; no deployment retry or paid upgrade was performed. CI is not authenticated Preview acceptance or local Windows GPU/TTS acceptance.
- No live database migration/write, worker activation, live provider request, provider publication, production deployment, merge, main write, force-push, or history rewrite.


## 2026-12-14 — Current continuation: clock-basis-safe analytics

- PR #175 remains OPEN / DRAFT / UNMERGED on `fix/nexus-discussed-map-first-dashboard-20261211`.
- Daily market time-series now keeps raw counts but suppresses day-over-day comparisons when the same day mixes timestamp bases or adjacent days use different bases. Each row exposes its clock basis; replay copy is localized.
- Per-signal growth now compares only prior observations whose `timestamp_basis` matches the current hosted scan's `signal_record_created_at` clock. Provider-observed history remains visible but cannot be selected as a prior sample for a NEXUS record-time score. History API entries expose the basis.
- Regression coverage includes mixed adjacent-day basis, mixed same-day basis, source-observed history excluded from growth, matching record-time growth retained, and localized replay labels.
- Application/test tip: `bbad8beb365a9b3df1e045b697a432e8336a1346`; documentation tip/current PR head: `53fe9284822130eb56ef5754d9cfe5f78f78dc55`.
- Prior application/test tip `00b1f799c21b0dc8af448a16e350943de7fc051c` passed all three CI jobs in run `49211628726`. Current exact-head run `49211966680` is in progress; do not claim its result until all three jobs complete.
- No live migration/write, worker activation, provider request/publication, production deployment, merge, main write, force-push, history rewrite, or paid upgrade was intentionally performed. Vercel Preview is not claimed updated.


## 2026-12-14 — Growth history ordering correction

- Follow-up review found the observations query is ordered newest-first by PostgREST. After filtering to NEXUS record-time samples, the growth code now sorts those samples chronologically before selecting the latest prior score.
- Regression test mirrors the production descending result order and includes a newer source-observed row to ensure the most recent comparable NEXUS record-time score is selected.
- Application/test commits: `32c5d2d9974625de440e5e5d26817bc14ad26843`, `e8d9065a1467f2f5e66fc601d77c87f9177b7483`. Exact-head CI pending.


## 2026-12-14 — Exact-head CI verification: growth history ordering

- Verified PR #175 head `f3dd041c19f467330ee87c338ca015b04f63d4b3` with workflow run `49212585489`.
- All three required jobs completed SUCCESS: `validate`, `render-integration`, and `Windows encrypted backup and isolated restore`.
- The growth-history ordering regression is now CI-verified at the exact current PR head. This validates the automated checks only; it does not authorize live database changes, collector activation, provider requests/publication, deployment, or merge.
- PR #175 remains OPEN / DRAFT / UNMERGED. No main write, force-push, history rewrite, or paid upgrade.