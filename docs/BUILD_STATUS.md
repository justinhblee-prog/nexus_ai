# NEXUS STUDIO PRO — Build Status

Last reconciled: 2026-11-29 13:25 UTC  
Repository: `justinhblee-prog/nexus_ai`  
Active branch: `feat/nexus-user-onboarding-web-oauth-20261127`  
Latest validated application/runtime head: `9618eb6b0b0a34d879994531c9c5cf42514a8760`  
Integration PR: [#11 — Draft / Open / Unmerged](https://github.com/justinhblee-prog/nexus_ai/pull/11)

> Detailed tasks, dependencies, evidence and blockers are maintained in [DEVELOPMENT_WORK_LEDGER.md](DEVELOPMENT_WORK_LEDGER.md). This file is the current summary; older handover snapshots are historical.

## Exact-head CI and visual evidence

- Current source head at last full CI: `22a4235c2e3e60030bb3e0cffbc0e338b039ffc9`; PR #11 remains Draft/Open/Unmerged and PR #12 remains untouched.
- Exact-head UI/runtime run [#46255679291](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46255679291) passed:
  - 428 Python regression tests.
  - Python 3.12 runtime imports, compilation, browser JS syntax, Docker Compose validation and development governance.
  - Playwright: all eight workspace views, four layout themes, all-view mobile no-overflow at 390px, navigation scroll-to-top, account inventory partial-failure handling, preferences, job/topic creation, review approve/reject, Analytics refresh/failure recovery, and honest worker-status reporting.
  - 8 desktop and 8 mobile screenshots captured; artifact [#15307542657](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46255679291/artifacts/15307542657) visually inspected.
  - Production Docker image and offline vertical MP4 render/inspection passed.
- Exact-head Supabase migration run [#46255679313](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46255679313) passed: all 27 migrations replayed from an empty isolated database, privileged ACL assertions and schema lint passed. No live database migration was applied.
- The API-layer workspace membership guard is included in this exact source head; non-members are rejected before workspace-scoped resource access and signed preview URL issuance. Live RLS already enforced workspace membership; this is defense-in-depth.
- Stable Preview alias [NEXUS Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/) is READY at deployment `dpl_A2prSCASGHm4MLZCTsDDYFbqVJcj`, source commit `3c61019d2f0eef6c40e03066be95c93bdc277bd5`.
- Preview root and public auth-config returned HTTP 200. Root HTML contains all eight views and the explicit Analytics refresh control; the obsolete `/signup?manage=1` path is absent. The latest source head is newer than the deployed Preview; Vercel reports `build-rate-limit`. Wait for the Free quota reset; do not upgrade or deploy to Production.
- The previous `ModuleNotFoundError: No module named 'google'` belongs to an older deployment. The current READY deployment had no runtime logs in the inspected 30-minute window; real authenticated Analytics refresh remains unverified.
- Live RLS policies require `private.has_workspace_role` for authenticated access to channels, jobs, topic queue, preferences, and YouTube connections. The API membership checks are defense-in-depth, not evidence of current data exposure.
- Operations now shows worker enable flags separately from actual process health; it labels health `관측 불가` until heartbeat telemetry exists. It does not claim workers are healthy based on configuration alone.

## Live Supabase — read-only snapshot

Project: `lmdhgqfqvfyymfrovaty`, Seoul region, Free plan. No live mutation was made.

| Measure | Current result |
|---|---:|
| Applied migrations | 27 / 27 |
| Auth users / workspaces / memberships | 2 / 2 / 2 |
| Connected YouTube accounts / active channels | 1 / 1 |
| Encrypted YouTube refresh credentials | 1 |
| Shorts jobs | 1 queued |
| Rendered assets / provider upload IDs | 0 / 0 |
| Saved topics | 0 |
| Trend signals / scans | 0 / 0 |
| Analytics snapshots / job events | 0 / 0 |
| Consumed OAuth states retaining PKCE verifier | 7 |
| Valid unconsumed OAuth states | 0 |
| Workspace preference rows | 1 |

- The connected YouTube account has `youtube.readonly`, `youtube.upload`, and `yt-analytics.readonly` scopes. Its stored access token is expired; an encrypted refresh credential exists. Real refresh and metrics retrieval have not yet been observed.
- The queued Shorts job remains pending approval and private by default; it has no rendered asset or provider video ID. Hosted render/upload/trend workers remain disabled.
- Seven consumed OAuth states retain `code_verifier`. Cleanup needs a CLI-generated migration, atomic consume/replay/concurrency tests, and separate approval before any live migration.
- `storage.objects` has 4 direct anon grants and no anon policies. Read-only default ACL inspection found 40 anon privilege entries across public/storage/graphql schemas. These are defense-in-depth findings, not proof of anonymous object access; remediation requires secure DBA access and explicit approval.
- Supabase Auth leaked-password protection remains disabled on the Free plan. No upgrade is authorized.

## Product readiness

| Area | Status |
|---|---|
| Signup/login/workspace foundation | Implemented; real users/workspaces exist; full session and recovery acceptance pending |
| Eight-view UI and four layouts | Source UI and mocked desktop/mobile interactions verified; current hosted Preview visual acceptance pending |
| Worker status and all-view mobile UI | Verified on exact head: disabled/configured worker flags are distinct from unobserved process health; all 8 views pass 390px no-overflow checks; 8 desktop + 8 mobile screenshots captured |
| Account/channel management | Tenant-scoped API and partial-failure handling verified with fixtures; hosted browser acceptance pending |
| Workspace preferences | Persistence and UI interaction verified with fixtures; cross-device live acceptance pending |
| Discovery/topic queue | API/store/worker code exists; live trends/scans/topics are empty; worker disabled |
| Create → render → QA pipeline | Mocked lifecycle verified; one live job remains queued without render; worker disabled |
| Human Review | Approve/reject and approval gate verified with fixtures; live rendered review lifecycle unverified |
| Private YouTube publishing | Private-only worker, token-refresh mock and ambiguity quarantine tests pass; no live upload |
| Scheduled publishing | Not implemented; schema/API/queue/provider lifecycle absent |
| YouTube Analytics provider refresh | Implemented but unverified against real Google account; refresh credential exists |
| Analytics snapshot/cache lifecycle | Verified in exact-head tests: tenant/channel identity validation, server-side persistence, 12-hour cache and explicit refresh path |
| Operations/recovery | UI/API foundations exist; live worker health/retry/recovery not proven |
| OAuth PKCE verifier cleanup | Blocked: 7 consumed states retain verifier; migration not created/applied |
| Multi-user tenant isolation | Blocked: full two-user cross-tenant authenticated E2E not performed |
| API-layer workspace membership checks | Verified: 11 workspace-scoped routes reject non-members before protected resource access; live RLS also enforces membership |
| API-layer workspace membership checks | Verified at code/test level on `59d199c`; 11 workspace-scoped routes reject non-members before protected resource access; live two-user E2E remains pending |
| Windows local runtime/recovery | Not verified on user's device |
| TikTok/Meta/LinkedIn provider registration | Deferred by user |

## Release and safety gates

- Keep all PRs Draft/Open/Unmerged. No main push, merge, force-push, history rewrite, or Production deployment.
- No live migration/data/ACL/Auth change, hosted worker activation, account deletion, or YouTube upload without explicit approval.
- YouTube upload remains private-only and requires human approval.
- No paid APIs, infrastructure, plans, quota upgrades or paid restoration.
- Do not equate CI fixtures, static HTML, or a READY Preview deployment with real provider, browser or device verification.


## Superseding current-head and OAuth reconciliation — 2026-11-29 12:20 UTC

- Governance documentation was validated on PR head `0c13cc6f201e66a0caf9c62fe0e6f91f9c1a41b1` (documentation-only changes after the validated runtime head `b255beef1a0269f1104b0e3615c67cf36be7029b`).
- The preceding runtime head `b255beef1a0269f1104b0e3615c67cf36be7029b` passed UI/runtime run [#46260668650](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46260668650) and isolated Supabase migration run [#46260668647](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46260668647). The governance-only head passed exact-head UI/runtime run [#46262468193](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46262468193) and isolated Supabase migration run [#46262468171](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46262468171).
- Preview deployment `dpl_44ttT9rPYkmfKzrECvQp2yUkisQ5` is READY on the preceding runtime head. The new commits only change repository operating documentation and task evidence, not application runtime. Production remains untouched.
- **Google OAuth consent/account authentication is complete.** Live evidence includes 1 YouTube connection, 1 active channel, 1 encrypted refresh credential, OAuth state creation (HTTP 204), state consumption (HTTP 200), encrypted credential persistence (HTTP 204), and later credential read (HTTP 200). Do not request another consent/authentication action unless Google explicitly requires reauthorization or a reproducible failure invalidates this evidence.
- Remaining OAuth work is separated: actual provider refresh/revocation and Analytics snapshot retrieval remain unverified; PKCE verifier minimization remains a separate pending remediation.
- Development completion lock is now documented in `AGENTS.md` and `docs/DEVELOPMENT_OPERATING_PROCESS.md`. See the ledger's OAUTH-003 and GOV-002 entries for acceptance and status.


## Latest OAuth error-state hardening and exact-head verification — 2026-11-29

- Latest validated source head: `22a4235c2e3e60030bb3e0cffbc0e338b039ffc9` (PR #11, Draft/Open/Unmerged).
- Google `invalid_grant` refresh failures now produce `reauth_required`, persist that connection state within its workspace, remain visible on subsequent Analytics reads, and bypass stale cached metrics. Transient refresh failures remain generic errors. No token material is logged.
- Exact-head UI/runtime run [#46263975396](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46263975396) passed: 431 Python tests, browser verification, 20 screenshots in artifact [#15311327330](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46263975396/artifacts/15311327330), production runtime image, and offline MP4 render/inspection.
- Exact-head isolated Supabase migration validation [#46263975472](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46263975472) passed. No live migration or database mutation was performed.
- Read-only live state: required Analytics scopes present, 1 connected YouTube account, 1 active channel, 1 encrypted refresh credential, 0 saved Analytics snapshots, and 7 consumed OAuth states retaining PKCE verifier.
- Security advisor review: the 2 authenticated SECURITY DEFINER notices are guarded by `auth.uid()` and intentionally authenticated; anon execution is false. All 11 private tables checked have no anon/authenticated table privileges. Leaked-password protection remains disabled on the Free plan and is not changed.
- Vercel Preview deployment was not attempted because the account's build-rate limit blocks new deployments; Production remains untouched.


## PKCE verifier retention remediation — implementation pending CI

- Added migration `20261129140000_nexus_oauth_pkce_verifier_cleanup.sql`: one-time OAuth state consumption now locks the row, returns the verifier from a local copy, and clears its persisted value in the same transaction. Previously consumed/expired verifier values are cleared by the migration.
- The RPC remains service-role-only. Added static regression tests for concurrency-safe consume semantics and legacy cleanup.
- Status: implementation awaiting isolated Supabase replay and exact-head CI. No live Supabase migration was applied. Production migration requires separate approval.


## Analytics channel isolation and PKCE cleanup — 2026-11-29

- Latest fully validated application head: `9618eb6b0b0a34d879994531c9c5cf42514a8760`.
- Analytics now requires an active workspace channel whose provider channel ID and connection ID both match Google's verified account response before reporting or persisting metrics. Missing/mismatched mapping is `channel_mismatch`, not `connected`.
- PKCE migration `20261129140000_nexus_oauth_pkce_verifier_cleanup.sql` locks the OAuth state row, returns verifier once from a local variable, clears stored verifier in the same transaction, and clears already-consumed/expired legacy verifier values. Runtime concurrent double-consume verification and live application remain pending.
- Exact-head UI/runtime run [#46265080761](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46265080761) passed 434 Python tests, browser checks, 20 screenshots (artifact [#15311747077](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46265080761/artifacts/15311747077)), production runtime image, and offline MP4 render/inspection.
- Exact-head isolated Supabase validation [#46265080724](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46265080724) passed migration replay from an empty DB, privileged ACL checks, and database lint. No live Supabase change was performed.
- Live Analytics refresh and snapshot persistence are still unverified; the live DB previously showed zero saved snapshots. Google OAuth consent is already complete; no repeat consent was requested.


## Concurrent PKCE consume verification — 2026-11-29

- Latest fully verified source head: `032520e9d5a04f9f9b30f79a86a55a1455caca55`.
- Added isolated two-session PostgreSQL test `supabase/operations/test_oauth_pkce_concurrent_consume.sh`: transaction A consumes and holds the row lock; transaction B waits and must receive no verifier. The test also confirms the stored verifier is null after commit and removes all fixture rows.
- Exact-head UI/runtime [#46265843905](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46265843905) passed 434 Python tests, browser checks, screenshot captures, production runtime image build and MP4 render/inspection.
- Exact-head Supabase [#46265843950](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46265843950) passed full empty-database migration replay, concurrent PKCE consumption integration test, privileged ACL checks and DB lint.
- OAUTH-002 implementation is verified in isolated CI. Live Supabase remains unchanged; the 7 legacy consumed verifier values require a separately approved production migration.
- Actual authenticated Google Analytics refresh and snapshot persistence remain unverified (0 saved live snapshots in the last read-only audit). OAuth consent/account authentication is already complete; do not request it again.


## Analytics persistence and two-user tenant isolation — 2026-11-29

- Latest fully validated implementation/test head: `dd35ee76834ba854cf995bc50083d6003eecb4b7`.
- Google refresh-token rotation is persisted encrypted via the existing service-role RPC before further provider calls when Google returns a replacement token.
- Analytics snapshot write failures are explicit (`snapshot_persisted` per channel, top-level `snapshot_persistence`, overall `partial` status); workspace UI shows the save result rather than implying every live metric was persisted.
- Added isolated RLS integration test using two synthetic auth users/workspaces/channels. Under each user's authenticated JWT, each sees its own membership and channel and zero foreign-workspace rows.
- Exact-head UI/runtime [#46266820619](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46266820619) passed 436 Python tests, browser checks, screenshots, production image and MP4 render.
- Exact-head Supabase [#46266820637](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46266820637) passed full migration replay, two-session PKCE consume concurrency, two-user workspace/channel RLS isolation, privileged ACL assertions and DB lint.
- OAUTH-002 and TENANT-001 are verified in isolated CI. No live Supabase mutation was made; legacy PKCE verifier cleanup still needs separate production approval.
- Actual authenticated Google Analytics refresh and saved-snapshot round-trip remain unverified. The current Preview is on an older source head, no authenticated requests appeared in the latest available runtime-log window, and Vercel Free build-rate limit blocks deploying current source. Do not upgrade or repeat OAuth consent.
