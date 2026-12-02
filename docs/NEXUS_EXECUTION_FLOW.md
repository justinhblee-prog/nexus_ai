# NEXUS STUDIO PRO — Authoritative Execution Flow

Updated: 2026-12-01 (KST)  
Canonical repository: `justinhblee-prog/nexus_ai`  
Integration PR: [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11)  
Execution branch: `feat/nexus-user-onboarding-web-oauth-20261127`  
Base: `integration/nexus-full-stack-20261127`

This file is the active dependency-ordered execution queue for the remaining NEXUS completion work. It supplements (and does not replace) `docs/DEVELOPMENT_OPERATING_PROCESS.md`, `docs/DEVELOPMENT_WORK_LEDGER.md`, `docs/BUILD_STATUS.md`, and `docs/PROJECT_HANDOVER_CURRENT.md`.

## Operating invariants

- Only this repository and the integration branch/PR above are in scope.
- Preserve all PRs as Draft/Open/Unmerged. Never write to `main`, merge, force-push, rewrite history, or deploy to Production.
- No live Supabase migration/data/ACL/Auth-setting mutation, worker activation, public posting, or provider upload without the required owner authorization.
- YouTube OAuth consent/account authentication is already complete; do not repeat it absent a provider-reported reauthorization failure.
- Do not repeat verified Windows Docker/GPU/Ollama/NVENC checks or the verified 30-output local batch absent regression evidence.
- Free-tier/local-first only. No paid service, quota upgrade, or quota circumvention.
- Every task must carry evidence on the exact commit/environment. A green CI run on an older SHA is not evidence for a newer SHA.

## Current verified baseline

- Latest documentation HEAD verified before this update: `7e59260c4304fb76b456fe3a384de0bdf3b0418f`. Latest documentation HEAD `7e59260c4304fb76b456fe3a384de0bdf3b0418f` passed all four required workflows: NEXUS UI/runtime [46647425850](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46647425850), Shorts runtime [46647425888](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46647425888), isolated Supabase [46647425880](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46647425880), and Graphify Windows [46647425815](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46647425815). All four completed SUCCESS. The next update is documentation-only.
- The current execution flow, work ledger, build status, and handover are synchronized; the next update is documentation-only.
- Exact-HEAD Actions runs all succeeded:
  - NEXUS UI/runtime: [46631656231](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656231)
  - Shorts runtime: [46631656339](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656339)
  - Isolated Supabase migrations/RLS: [46631656299](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656299)
  - Graphify Windows validation: [46631656470](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656470)
- PR #11 was recorded as Draft/Open/Unmerged, targeting `integration/nexus-full-stack-20261127`.
- Local Windows baseline, Ollama/NVENC, and 30/30 output batch are already owner-supplied and recorded as verified. Google OAuth is already authenticated.
- These are baseline facts only. Latest documentation HEAD `7e59260c4304fb76b456fe3a384de0bdf3b0418f` passed all four required workflows: NEXUS UI/runtime [46647425850](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46647425850), Shorts runtime [46647425888](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46647425888), isolated Supabase [46647425880](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46647425880), and Graphify Windows [46647425815](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46647425815). All four completed SUCCESS. The next update is documentation-only.

## Execution queue

| ID | Priority | Work item / acceptance criteria | Dependencies | Status | Verification / next safe action |
|---|---|---|---|---|---|
| FLOW-001 | P0 | Establish this dependency-ordered queue and link it from the work ledger. Every task has an ID, status, acceptance criteria, dependencies, and evidence. | Current PR/ledger/status reconciliation | VERIFIED | The flow and ledger are committed on PR #11. The latest code/test head `a185443451ab8ca82ae0e90a2a63b6b5e920273f` passed all four required workflows; later changes are documentation-only and excluded by workflow path filters. |
| FLOW-002 | P0 | Maintain exact-head CI integrity: NEXUS UI/runtime, Shorts runtime, isolated Supabase migration/RLS, and Graphify Windows checks all pass on the same current PR source SHA. | FLOW-001 | VERIFIED | All four workflows completed SUCCESS on code/test head `a185443451ab8ca82ae0e90a2a63b6b5e920273f`: NEXUS UI/runtime [46644452433](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452433), Shorts runtime [46644452434](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452434), isolated Supabase [46644452635](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452635), Graphify Windows [46644452260](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452260). Subsequent documentation-only commits were excluded by workflow path filters. |
| HOST-001 | P1 | Perform signed-in hosted two-user API/RLS E2E. Prove user A cannot read or mutate user B's workspace; verify session lifecycle and expected authorization failures. | Two independently authenticated test-user sessions; current Preview access | BLOCKED | Continue source/CI checks. Do not substitute unauthenticated 401 checks for tenant-isolation proof. Resume when authorized sessions are available. |
| WIN-001 | P1 | Restore an encrypted backup into an isolated Windows target; verify files, database, tokens/config preservation, and restrictive ACLs with before/after evidence. | Existing backup artifact and isolated Windows target | BLOCKED | Run only against a separate restore target; never overwrite the live working data. Existing Windows environment checks are already verified and must not be repeated. |
| YT-001 | P1 | Complete one explicitly approved YouTube test upload and verify returned video ID plus `privacyStatus=private`, audit record, and no duplicate retry. | Existing completed OAuth; owner authorization for the specific private test upload; test channel/job ready | BLOCKED | Keep private-only and human-approved. Do not upload or publish without explicit authorization. |
| TT-001 | P1 | Complete TikTok Creator Inbox/provider E2E with approved app, creator `video.upload` consent, verified media URL, delivery/status reconciliation, and idempotency evidence. | TikTok app approval and creator consent; provider test access | BLOCKED | Continue local/isolated code tests; do not simulate provider approval or send an unapproved delivery. |
| DB-001 | P1 | Decide and execute the pending live Supabase migration/security-setting rollout only after a reviewed migration order, backup, rollback plan, and owner authorization. | Current live migration inventory; backup/rollback plan; explicit owner approval | BLOCKED | Keep live Supabase read-only. Isolated CI replay is not authorization to mutate production. |
| SCOPE-001 | P2 | Decide whether Meta/Instagram/Facebook and LinkedIn adapters remain in the launch scope; if retained, implement and verify each provider adapter and approval flow. | Product scope decision and provider approvals | BLOCKED | The repository records these adapters as deferred if retained, but no explicit current scope decision is available in this execution context. Do not treat this as user-approved deferral or activate providers. |
| PREVIEW-001 | P2 | Maintain a usable PR #11 Preview for the latest application source and verify the deployed source/desktop/mobile behavior. | Preview deployment ready; authenticated browser visual acceptance | IMPLEMENTED_UNVERIFIED | Branch Preview `dpl_2bXhYv6YBCDnmk5SawuPepZNSLh1` is READY from docs-only commit `5c6591890d20ad3efb17f37d578a1a3c930affe0`; its application source matches validated code/test head `a185443451ab8ca82ae0e90a2a63b6b5e920273f`. Build logs confirm success. Prior root/signup/auth-config smoke checks passed; authenticated browser visual acceptance was not repeated. No Hobby quota block is currently observed. |


## Parallel PR reconciliation

These are distinct branches and must not be merged or force-integrated. Reconcile them against the canonical PR #11 branch in dependency order.

| ID | PR / track | Current evidence | Status | Next safe action |
|---|---|---|---|---|
| UI-001 | [PR #12](https://github.com/justinhblee-prog/nexus_ai/pull/12) — connected YouTube next-step UI | The connected-state heading/description, hidden reconnect action, Shorts Studio CTA, topic-input focus behavior, and regression assertions are already present in PR #11. Exact-head UI/browser validation passed in run [46640257615](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46640257615). PR #12 remains Draft/Open/Unmerged on an older base. | VERIFIED | Functionally superseded by the integrated PR #11 code and tests. Keep PR #12 unmerged; no forward-port is needed. |
| GOV-001 | [PR #19](https://github.com/justinhblee-prog/nexus_ai/pull/19) — TikTok capability wording and PR checkout governance | TikTok `video.upload` versus Direct Post `video.publish` wording is present in PR #11. The allowlisted onboarding stack base and base-advance ancestry validation were forward-ported to `scripts/check-development-governance.py`; regression tests cover accepted and rejected stack bases. Exact-head validation passed in NEXUS UI/runtime run [46641725124](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46641725124). | VERIFIED | Governance fix is integrated into PR #11. PR #19 remains Draft/Open/Unmerged and is not required as a separate merge. |
| SEC-001 | [PRs #17/#18](https://github.com/justinhblee-prog/nexus_ai/pull/17) — audit-event credential redaction | Recursive key redaction and inline Bearer/Basic/access-token/API-key patterns are present in PR #11 `audit_log.py`; audit regression tests cover nested and inline credential values. Exact-head regression validation passed in run [46640257615](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46640257615). | VERIFIED | Functionally integrated into PR #11. Keep the older PRs Draft/Open/Unmerged; do not port duplicate code. |
| ENG-001 | [PR #20](https://github.com/justinhblee-prog/nexus_ai/pull/20) — local rendering, throughput, and local delivery-plan engine | PR #11 code/test head `a185443451ab8ca82ae0e90a2a63b6b5e920273f` contains the scoped engine and delivery-plan implementation; exact-head NEXUS UI/runtime [46644452433](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452433), Shorts runtime [46644452434](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452434), isolated Supabase [46644452635](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452635), and Graphify Windows [46644452260](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452260) all SUCCESS. The prior Windows 30/30 batch remains verified and is not repeated. | VERIFIED | Keep PR #20 Draft/Open/Unmerged; its divergent branch is not to be merged wholesale. Reopen only for a newly identified, non-duplicated feature delta or regression. |
| ENG-002 | [PR #20](https://github.com/justinhblee-prog/nexus_ai/pull/20) — complete 56-path delta reconciliation | Reviewed all 56 changed paths against PR #11. Scoped runtime engine, batch, media QA, local delivery-plan API/store, and related tests are present. Remaining branch-only workflow references missing `tests/test_streamlit_upload_reconciliation_ui.py`; its asserted UI strings are absent from current `app.py`. Branch-only operations runbook has older manual backup steps, while PR #11's `docs/LOCAL_BACKUP_RECOVERY.md` is the current encrypted backup procedure. Other branch-only engine docs contain stale/inconsistent status claims. | VERIFIED | No missing runtime feature was found in the reviewed scope. Do not port stale workflow/test/docs or merge the divergent PR. Keep PR #20 Draft/Open/Unmerged. |\n| TT-002 | [PR #16](https://github.com/justinhblee-prog/nexus_ai/pull/16) — earlier TikTok inbox adapter | Draft/Open/Unmerged; older base `feat/backend-followup-orchestration`. Its `tiktok_inbox_upload.py` is an earlier 6.8 KB implementation; PR #11 has a newer 12.8 KB implementation with verified-media URL validation and status reconciliation. | VERIFIED | Superseded by the more complete PR #11 implementation. Keep PR #16 unmerged; do not port the older implementation over the current one. |
| GRAPH-001 | [PR #21](https://github.com/justinhblee-prog/nexus_ai/pull/21) — Graphify | Graphify implementation is included in PR #11; exact-head Windows Graphify validation [46639296045](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46639296045) SUCCESS. | VERIFIED | PR #21 is functionally superseded. Keep it Draft/Open/Unmerged; no separate merge is required. |


## Dependency order

1. FLOW-001 → FLOW-002: establish the queue, then verify this exact branch head with all required CI workflows.
2. In parallel, continue safe repository-only checks for HOST-001, WIN-001, YT-001, TT-001, and DB-001 without crossing their external authorization boundaries.
3. Execute HOST-001 and WIN-001 only in isolated, authenticated test environments; neither may alter production data.
4. Execute YT-001 and TT-001 only after their respective provider/owner gates are satisfied.
5. DB-001 is a separate release gate; isolated migration CI never authorizes live migration application.
6. SCOPE-001 remains BLOCKED pending an explicit product scope decision. PREVIEW-001 is non-production and must remain within the free quota.
7. Close the flow only when every non-deferred item is VERIFIED or its external blocker has been explicitly resolved and retested. Do not report the whole product as complete while a required acceptance gate remains BLOCKED.

## Status semantics

- `NOT_STARTED`: not yet begun.
- `READY`: dependencies are satisfied and safe execution can begin.
- `IN_PROGRESS`: work is actively being performed.
- `BLOCKED`: a concrete external dependency or authorization prevents completion.
- `IMPLEMENTED_UNVERIFIED`: change exists but exact acceptance evidence is not yet available.
- `VERIFIED`: all acceptance criteria passed on the exact commit/environment.
- `DEFERRED_BY_USER`: intentionally outside current scope until the owner changes the decision.

## Reporting rule

The final completion report must include: exact PR/branch/head, exact-head workflow run links, verified task IDs, blocked/deferred IDs with their concrete gates, and explicit confirmation that no protected operation (main write, merge, Production deploy, live DB mutation, worker activation, or public upload) occurred.


## Authoritative PR #20 reconciliation — 2026-12-01 (KST)

- Re-read the current PR #11 source branch rather than relying on the older PR #20 comparison note. Current source branch resolves to `bac53b9bf2320720a418149bafcca8ee768cc615`.
- Confirmed in PR #11 source: `video_maker.py` imports and calls `write_video_with_fallback`; `video_encoding.py` resolves MoviePy's bundled FFmpeg before PATH, selects NVENC/CPU, and retains explicit-NVENC fail-closed behavior; `tests/test_video_encoding.py` covers bundled FFmpeg discovery and fallback.
- Confirmed in PR #11 source: 30-output dry-run/execution harness and benchmark, subtitle layout and media QA, local delivery-session store/state/preflight, idempotent plan creation/read/list/summary endpoints, startup reconciliation of planned sessions against job existence and immutable media SHA-256, and regression tests including pagination beyond 100 records.
- PR #11 exact source-head workflows all completed SUCCESS: NEXUS UI/runtime `46642520678`, Shorts runtime `46642520768`, isolated Supabase `46642520774`, Graphify Windows `46642520701`.
- The older ledger statement that these files/routes were absent from PR #11 is stale and superseded by the live branch contents and exact-head CI above.
- Matching build-status reconciliation was recorded in `docs/BUILD_STATUS.md` at commit `189262969a1652c18ec7777cd0c2f74bd7044591`. PR #20 remains Draft/Open/Unmerged; its 428-ahead/1,733-behind divergence makes wholesale integration unsafe and unnecessary for the scoped features already present.
- The previously owner-verified Windows 30/30 batch is retained as evidence; it was not rerun. No upload, publish, worker activation, live DB mutation, paid service, Production deployment, merge, main write, force-push, or history rewrite was performed.


## 2026-12-01 — PR #20 full delta review closure

- Completed a 56-path inventory of PR #20 against the current PR #11 source branch. The scoped runtime and test features are present in PR #11; the unique engine workflow/test artifacts are not safe to port as-is because the workflow invokes a test file and Streamlit UI strings absent from the current application. The branch-only operations runbook also contains an older manual backup procedure superseded by the encrypted `scripts/nexus_backup.py` flow in `docs/LOCAL_BACKUP_RECOVERY.md`.
- ENG-002 is VERIFIED as a review/triage task. No feature gap was identified that justifies merging PR #20 wholesale. Retain both PRs Draft/Open/Unmerged.


## 2026-12-01 — Preview deployment status recheck

- Vercel linked project `neural-network` remains on Hobby plan and connected to `justinhblee-prog/nexus_ai`.
- Current branch Preview deployment `dpl_2bXhYv6YBCDnmk5SawuPepZNSLh1` is READY. Build logs show Git clone of commit `5c6591890d20ad3efb17f37d578a1a3c930affe0`, successful Python dependency install, `Build Completed`, and `Deployment completed`.
- That deployment commit is documentation-only relative to validated application/test head `a185443451ab8ca82ae0e90a2a63b6b5e920273f`; the newer current branch commit is also documentation-only. No application deployment is needed solely for those documentation changes.
- PREVIEW-001 is IMPLEMENTED_UNVERIFIED, not BLOCKED by quota: the Preview exists and is READY; only fresh authenticated-browser visual acceptance remains unverified. No paid upgrade or Production deployment.


## 2026-12-02 — Parallel-track exact-head and ancestry reconciliation

Canonical repository: `justinhblee-prog/nexus_ai`. This addendum records repository evidence checked on 2026-12-02 (KST). It does not merge or integrate any parallel PR.

### Canonical PR #11 exact head

- PR #11 remains Draft/Open/Unmerged on `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`.
- Exact head checked: `4ab846f4e46b20a53f873d33359f765c5f8d449e`.
- All four workflows on this exact head completed SUCCESS:
  - NEXUS UI/runtime: [46658670814](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46658670814)
  - Shorts runtime: [46658670755](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46658670755)
  - Isolated Supabase migration/RLS: [46658670910](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46658670910)
  - Graphify Windows: [46658670719](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46658670719)

### Parallel PR exact-head CI evidence

All listed PRs remain Draft/Open/Unmerged. Green CI below verifies each listed SHA independently; it does not establish that sibling branches have been integrated together.

| PR | Head SHA | Exact-head successful workflows |
|---|---|---|
| #22 — tenant-safe job event history | `bb832a125e065f8fb9b7241ede823b8f4782514c` | UI/runtime [46675227848](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46675227848); Shorts runtime [46675227309](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46675227309); isolated Supabase [46675226536](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46675226536) |
| #23 — frontend workspace refresh resilience | `d720b92cf8960ea90d4cf88998adceaab4c27ef9` | UI/runtime [46687716219](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46687716219); Shorts runtime [46687716150](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46687716150); isolated Supabase [46687716137](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46687716137) |
| #25 — cached Analytics null semantics | `2bdd9f7c24f65a32bef57052d9d3ef4bf7632bc3` | UI/runtime [46675393737](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46675393737); Shorts runtime [46675393666](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46675393666) |
| #26 — short-lease render-worker heartbeat | `cd53aaf1e78ed4eb77e3034cfc254fa1eddc7efb` | UI/runtime [46675401122](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46675401122); Shorts runtime [46675401003](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46675401003) |
| #27 — upload-worker heartbeat resilience | `8df71252592596edf47b7a9eb18c4268f9050686` | UI/runtime [46675415869](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46675415869); Shorts runtime [46675415613](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46675415613) |

PRs #25–#27 did not have an isolated Supabase workflow run in the commit-associated workflow results checked here; no Supabase result is claimed for those heads.

### Frontend and review-flow inspection — PR #23

- Changed source includes `workspace.html`, `api_server.py`, the isolated migration `20261201020000_nexus_review_revision_jobs.sql`, and focused UI/API/migration tests.
- Workspace switching invalidates in-flight request generations for workspace data, preferences, social accounts, Analytics refresh, TikTok inbox, and settings saves; it clears the prior workspace snapshot before fetching the next workspace.
- Partial refresh failures preserve the last successful optional-panel data; unqueried topics/trends/schedules remain distinguishable from confirmed empty results. Missing Analytics values remain null rather than being coerced to zero.
- Rejected jobs remain immutable. A revision creates a new idempotent job with a parent-job reference and audit event, then returns to rendering and QA before human review. The RPC requires an authenticated owner/admin/editor workspace role and grants execution to authenticated users only.
- The PR #23 UI/runtime workflow passed its browser interaction checks, uploaded desktop/mobile screenshots, and built the production runtime image and rendered/inspected a real MP4. Its isolated Supabase workflow replayed migrations and passed synthetic two-user RLS and related database checks.
- Screenshot artifact: `nexus-workspace-ui-screenshots`, artifact ID `15508702960`, 24 PNGs, created 2026-12-01 and expiring 2026-12-08. These are Playwright static-preview captures, not signed-in live Preview acceptance or proof of live account data.

### Critical branch ancestry finding — integration remains pending

- PR #22's current head `bb832a125e065f8fb9b7241ede823b8f4782514c` is 7 commits ahead of its recorded base point `e6dad7a7ba422f48e5f357d73e0a6d0ea34874da`.
- PRs #23, #25, #26, and #27 were based on that older `e6dad7a7ba422f48e5f357d73e0a6d0ea34874da` point. Comparing each head against PR #22's current head reports divergence:
  - #23: 45 commits ahead / 7 behind
  - #25: 5 ahead / 7 behind
  - #26: 6 ahead / 7 behind
  - #27: 6 ahead / 7 behind
- Therefore their individual green CI results must not be represented as combined-stack validation. Do not merge, force-push, or rewrite these branches. The next integration-safe engineering step is a separate candidate branch from the latest approved integration parent, selectively porting each non-duplicate feature and resolving the 7-commit ancestry gap, then running all required workflows on the exact candidate head. Keep all source PRs Draft/Open/Unmerged.

### External acceptance gates remain distinct

- HOST-001: signed-in hosted two-user API/RLS E2E.
- WIN-001: encrypted Windows/OneDrive backup restore into an isolated target and ACL verification.
- YT-001: owner-authorized private test upload with provider privacy verification; existing OAuth must not be repeated.
- TT-001: TikTok app approval, creator `video.upload` consent, verified media URL, and provider E2E.
- DB-001: owner-authorized live Supabase migration/security rollout with backup and rollback plan; isolated CI is not live authorization.
- SCOPE-001: explicit scope decision for Meta/Instagram/Facebook and LinkedIn.
- PREVIEW-001: authenticated live Preview visual acceptance; static Playwright screenshots are not a substitute.

No main write, PR merge/close, force-push, history rewrite, Production deployment, live database mutation, worker activation, provider upload/publication, paid upgrade, or OAuth re-consent was performed during this reconciliation.


## 2026-12-02 — Market-to-Studio candidate and voice-preview hardening

### Current canonical branch and integrated candidate

- Canonical repository is `justinhblee-prog/nexus_ai`; PR #11 remains the active canonical Draft/Open/Unmerged PR. Its feature branch was at docs-only HEAD `7a057584b9e4358d558ba89ae61c5c287b3e8daf` at the start of this correction; application/test head remains `dbaffb50d99f0dd183b1f82dbaddedf4fc21ac8c`. The immediately preceding branch head `4642c34c721e478d47def5f8d03dfeb56183a219` passed NEXUS UI/runtime 46691477432, Shorts runtime 46691477398, isolated Supabase 46691477445 and Graphify Windows 46691477412; Vercel SUCCESS. Latest docs-head Actions were queued/pending at the last check.
- Frontend PR #29 and backend PR #30 remain Draft/Open/Unmerged source tracks.
- Integrated candidate PR #31 remains Draft/Open/Unmerged on `integration/nexus-two-track-product-20261202`. Its actual base is `feat/nexus-job-event-progress-20261201` at `bb832a125e065f8fb9b7241ede823b8f4782514c`; the current code/test head after voice-preview hardening is `20f4a1a71e35945869878fba9cf77d89c17cc737`. Exact comparison is 152 ahead / 0 behind, merge base equals the actual base SHA, the governance guard explicitly allowlists this stack base, and GitHub reports mergeable=true. PR #31 is stacked on PR #22, not based on PR #11.
- The earlier 205-ahead/5-behind comparison used PR #11 as a non-base reference; it was not PR #31's actual base and must not be used as a mergeability result. No merge/rebase/force-push/history rewrite occurred.
- PR #31 integrated baseline code/test head `0d436814f5c6a1cc2bd2310b3466962219293fae` passed NEXUS UI/runtime 46773553129, Shorts runtime 46773553090, and isolated Supabase 46773553171. Baseline docs-only head `55429be0fa0b3ce2a7315a16a6133f98c9bd912a` passed 46773690602, 46773690639 and 46773690526. The new code/test head `20f4a1` has exact-head Actions in progress: NEXUS UI/runtime 46777918797 and Shorts runtime 46777918876 are IN_PROGRESS; isolated Supabase 46777918743 is PENDING.
- PR #31 Vercel check remains blocked by HTTP 402 Free-plan daily deployment quota. The available integrated Preview is on older HEAD `ff899743ca1aed61db0077b777673d57ac50bf62`; do not claim it previews the latest candidate. No upgrade or quota bypass.

### DAG state and next safe node

1. PR/HEAD/CI collection: completed for PR #11, #29, #30 and #31. The separate legacy `shorts` repository remains ToS-blocked and is not used as the NEXUS source.
2. Dependency graph: frontend market UI, backend trend observations and Studio settings/voice-preview contracts are independently verified in exact-head CI; PR #31 composes them on its approved PR #22 stack base.
3. Implementation: added whitespace-only voice-preview rejection (422 before provider call or temp file) and a regression proving partial temporary audio is deleted when the provider fails.
4. Verification: exact-head CI for `9ee7614` was not yet returned at the last check; previous integrated baseline `0d436` and docs head `55429` have successful exact-head workflows. No new pass is claimed.
5. Evidence: ledger, build status and handover distinguish code/CI completion from live-feed, authenticated-user, provider, Windows and deployment acceptance.
6. Next safe node: inspect exact-head CI for `9ee7614`, analyze and fix any failure, then re-run. After CI, keep PR #31 Draft/Open/Unmerged and wait for an authorized exact-head Preview/owner acceptance; do not deploy Production or bypass Vercel quota.

External gates remain HOST-001, WIN-001, YT-001, TT-001, DB-001, SCOPE-001 and PREVIEW-INT-001. Mocked provider tests, isolated RLS tests and CI render fixtures do not satisfy live provider, owner-device or production acceptance.

