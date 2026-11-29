# NEXUS Development Work Ledger

Last reconciled: 2026-11-28 13:58 UTC
Repository: `justinhblee-prog/nexus_ai`
Integration PR: [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11)
Working branch: `feat/nexus-user-onboarding-web-oauth-20261127`
PR base: `integration/nexus-full-stack-20261127`

> This is a live work ledger, not a claim that every listed item is complete. Update statuses only with evidence. Follow `docs/DEVELOPMENT_OPERATING_PROCESS.md` before every work session.

## Current GitHub baseline

- PR #11: Open / Draft / Unmerged; base `integration/nexus-full-stack-20261127`.
- Last fully verified PR source head: `ca7340269f1f6fca378e17393127a8e59ee7e709`. Latest application-code commit: `392d2ac7d1e75a16747056571022be0f2e128f8f`; subsequent commits in that validation window are governance/CI-only.
- Exact-head UI/runtime run [#46152210465](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46152210465) passed: **386 Python tests**, governance guard, Docker Compose validation, Python compilation, browser JavaScript syntax, Playwright browser interaction smoke, production Docker image build, and real offline MP4 render + QA integration.
- Exact-head migration run [#46152210458](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46152210458) passed: all **26 repository migrations** replayed from an empty isolated Supabase database; privileged ACL operation assertions passed; schema lint reported no errors.
- The governance guard now compares the checked-out PR source/merge parents against the GitHub event's exact base/head SHA. Both UI/runtime and migration workflows invoke it. Stale/canceled runs are not accepted as evidence.
- The stable branch alias `neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app` currently maps to READY deployment `dpl_9554tGLEHG9czoY4tQCJpahUqJAa`, commit `b265c0daba91c6bc0f1ae1b53a77dc1f1d64620f`. That deployment includes the current app-code commit `392d2ac...`; later PR commits are governance/docs/CI-only. An earlier manual Preview attempt returned HTTP 402, but the subsequent Git-linked Preview deployment succeeded, so the active branch alias is current and no new build is needed.
- Vercel Preview environment variables for Google OAuth client ID/secret, OAuth redirect URI, hosted app URL, Supabase URL/publishable/secret keys, and token encryption key are present and scoped to this branch. The OAuth redirect URI and hosted app URL host both match the stable branch alias. Values were not exposed.
- Vercel project Preview protection currently has SSO enabled for all non-custom domains and password protection enabled. This can intercept Preview session/OAuth callback routes; do not weaken protection without explicit authorization.
- Live Supabase read-only state: **23/26 migrations** applied. Pending migrations are `20261128110000_nexus_multi_platform_social_accounts.sql`, `20261128120000_nexus_upload_uncertain_outcome_quarantine.sql`, and `20261128130000_nexus_hosted_review_rejection_audit.sql`. No live migration was applied.
- Live counts: 1 Auth user, 1 workspace, 1 membership; 0 Shorts channels, jobs, YouTube connections, saved topics, and job events. Four inspected Storage buckets are private.
- Current advisors: 11 INFO private service-only RLS/no-policy notices, 2 WARN authenticated SECURITY DEFINER functions with reviewed authorization checks, 1 WARN leaked-password protection disabled; 35 INFO unused-index notices; health 0 findings. Direct anon grants on `storage.objects` and privileged default ACL grants remain defense-in-depth blockers requiring secure administrator access.
- Real Google consent/refresh/revocation, live hosted worker execution, private test-channel upload, two-user tenant E2E, Windows-device Docker/FFmpeg, and backup/restore remain unverified. CI does not substitute for these provider/device checks.

## Active work items

| ID | Work item | Status | Acceptance / evidence required | Dependencies |
|---|---|---|---|---|
| GOV-001 | Mandatory development operating process | VERIFIED | Mandatory procedure, session-start checklist, exact-head CI verification, and Draft/safety boundaries are committed and enforced by CI | None |
| GOV-002 | Reconcile build status and handover snapshots | VERIFIED | Build status and current handover are reconciled; current live ACL/migration findings are being recorded and historical snapshots labeled | Current branch/PR/CI/deployment and read-only Supabase inspection |
| GOV-003 | CI governance guard | VERIFIED | UI and migration workflows validate event base/head SHA against checked-out PR source; also enforce required docs, Draft status, integration base, dedicated branch, .env hygiene, and disabled worker defaults. Exact-head runs #46152210465 and #46152210458 passed | Governance documents and PR event context |
| PIPE-001 | Hosted content generation through render completion | IMPLEMENTED_UNVERIFIED | Authenticated workspace job creation, durable queue, worker leases, render, private asset persistence, deterministic QA, and review_pending transition are implemented and covered by tests. Live hosted worker + real Supabase E2E remains pending because workers stay disabled | Auth/workspace APIs, queue contract, authorized hosted test environment |
| PIPE-002 | Offline production-image MP4 render and QA | VERIFIED | Docker production image builds; real vertical MP4 rendered and inspected with H.264/AAC, 1080x1920, duration/cleanup assertions; exact-head run #46152210465 passed | Renderer and Docker image |
| REV-001 | Human review and approval lifecycle | IMPLEMENTED_UNVERIFIED | Tenant-authorized preview and owner/admin approval are implemented; hosted rejection endpoint/UI and atomic approval/rejection audit trigger added and CI-verified. Live review/rejection E2E remains pending | PIPE-001 |
| REV-002 | Hosted review rejection and audit trail | IMPLEMENTED_UNVERIFIED | Owner/admin-only conditional rejection from `review_pending`; stale-state conflicts; `review.rejected`/`review.approved` audit events inserted atomically by trigger; tests pass | REV-001, live migration approval |
| PUB-001 | Private YouTube upload lifecycle | IMPLEMENTED_UNVERIFIED | Approval-only queue claim, selected channel identity and private visibility checks are covered by code/tests. New safeguard prevents retry after ambiguous provider upload: uncertain leases without persisted video IDs are quarantined after expiry; real approved test-channel E2E remains pending | REV-001, authorized test channel |
| ID-001 | OAuth lifecycle and account/workspace security | IMPLEMENTED_UNVERIFIED | Verify live consent/refresh/revoke, disconnect, account deletion safeguards, two-user tenant isolation | Authorized provider consent and second test account |
| ANA-001 | Hosted Analytics and Discovery data | IMPLEMENTED_UNVERIFIED | Verify real authorized provider metrics, missing/scope/reauth states, trend freshness/provenance, tenant boundaries | Authorized OAuth scopes and provider data |
| OPS-001 | Hosted workers, scheduler, operational observability | IMPLEMENTED_UNVERIFIED | Verify worker activation controls, health/leases/retries, logs/metrics, restart/recovery under approved environment | Worker deployment environment |
| UX-001 | Seven-area workspace UI and responsive layouts | IMPLEMENTED_UNVERIFIED | Static browser interaction and JS syntax pass on exact-head CI; stable branch alias is READY at deployment `dpl_9554...` and includes current app code. Actual user desktop/mobile and OAuth callback behavior remain unverified because Preview SSO/password protection is enabled | Authorized Preview access / protection decision |
| DEPLOY-001 | Current PR Preview deployment | BLOCKED | Current PR head `392d2ac` has no Vercel deployment. API returns `api-deployments-free-per-day`, retry after 24h; keep Free plan and do not upgrade | Vercel Hobby daily deployment API quota reset |
| DB-ACL-001 | Live Supabase anonymous ACL hardening | BLOCKED | Direct anon privileges on storage.objects and privileged default ACL grants remain; secure administrator access and explicit live-change approval required | Secure admin/superuser access and explicit live-change approval |
| DB-MIG-001 | Apply pending live migrations | BLOCKED | Live database has 23/26 migrations; three pending migrations are CI-validated on exact head but not applied. Apply only after explicit approval and live recovery review | Explicit live migration approval |
| LOCAL-001 | Windows local runtime and recovery | BLOCKED | User-device Docker/FFmpeg startup, render, restart, backup and restore; this environment cannot operate local Windows host | User's local machine access |
| SNS-001 | External SNS provider registration and app review | DEFERRED_BY_USER | Batch provider registrations/OAuth reviews in one later session as requested | Explicit user scheduling/authorization |

## Latest governance and runtime verification (2026-11-28 13:49 UTC)

- Exact-head UI/runtime run #46151338756 passed 386 tests, governance guard, Compose validation, Python compilation, browser JS syntax, Playwright interaction smoke, production Docker image build, and real offline MP4 render/QA integration.
- Exact-head migration run #46151338767 replayed all 26 migrations in an empty isolated DB; privileged ACL operation assertions and schema lint passed. No live migration was applied.
- Governance checks now fail closed if the CI checkout does not match the PR event's exact source head/base. This closes the stale-green-check gap that allowed old run results to be mistaken for current evidence.
- Read-only Supabase recheck: 23/26 migrations; 1 Auth user/workspace/membership; no Shorts jobs/channels/YouTube connections/topics/events; health advisor 0. Security/performance findings and pending ACL cleanup are listed in the baseline above.
- Vercel Preview environment variables are already configured for this branch; callback and hosted app URL host match the stable branch alias. Preview SSO/password protection is enabled. Latest READY deployment remains older than current app code; the last Preview attempt was rate-limited (HTTP 402, 24-hour retry window), so no retry or upgrade was made.

## Latest verified defect correction (2026-11-28)

- Finding: if YouTube accepted an upload but persisting/receiving the provider video ID failed, the previous worker could return the job to `approved` and upload a duplicate.
- Correction: worker now leaves the lease unresolved once an upload request may have reached YouTube; before any new claim, the admin adapter invokes `quarantine_expired_shorts_uploads`. The migration moves expired `uploading` jobs without a persisted provider video ID to `failed`, records `upload.quarantined`, and disables automatic retry. Jobs with a persisted provider video ID can safely resume finalization without re-upload.
- Hosted review gap: the hosted UI had no reject action or endpoint. Added owner/admin-only conditional reject route, a confirmation-gated Review button, and an AFTER UPDATE audit trigger that atomically records `review.approved`/`review.rejected` with actor and state. The new migration is isolated-CI verified; live rollout remains pending.
- Hosted workspace script was malformed: a multiline HTML assignment used a single-quoted string, and `render()` redeclared `const an`. Converted the shell to a template literal and removed the duplicate declaration; `workspace.html` is now included in Node syntax validation.
- Changed paths: `hosted_upload_worker.py`, `supabase_admin.py`, `supabase/migrations/20261128120000_nexus_upload_uncertain_outcome_quarantine.sql`, `tests/test_hosted_upload_worker.py`, `tests/test_supabase_admin.py`, `tests/test_upload_uncertain_quarantine_migration.py`.
- Verification: current UI/runtime run #46150383099 (385 tests + Playwright) passed at `392d2ac...`; exact current 26-migration replay + ACL + lint passed in #46150383085. No live provider or device E2E was performed.
- Preview deployment attempt: Vercel returned HTTP 402 `api-deployments-free-per-day`, retry after 24 hours. No further attempt, plan upgrade, or payment was made.
- Additional configuration defect: Docker Compose had not forwarded the preferred opaque `NEXUS_SUPABASE_SECRET_KEY` to the local API and three hosted workers, even though the admin adapter supports it. The key is now forwarded to all five runtime services (local API, render, account deletion, upload, trend); legacy key fallback remains. Regression test added in `tests/test_account_deletion_compose.py`.
- Governance enforcement: `scripts/check-development-governance.py` now runs in PR CI and fails closed if required operating/ledger documents are missing, PR is not Draft, base/head branch violates the project rule, `.env` is tracked, or worker defaults are enabled. The negative non-Draft test and full governance check passed in run #46149236403.
- Live database migration and live YouTube upload were intentionally not performed.

## Parallel execution plan

- Track A: PIPE-001 (content generation/rendering).
- Track B: REV-001 and PUB-001 (review/upload); interface work may proceed, but final integration depends on Track A job/asset state contract.
- Track C: ID-001 (OAuth/account lifecycle and tenant security).
- Track D: ANA-001 and OPS-001 (analytics/discovery/operations); provider E2E depends on Track C authorization.
- Track E: UX-001 and GOV-002 (UI and release documentation).
- Integration owner: reconcile API/data contracts, migrations, test fixtures, and exact-head CI. Do not edit the same files concurrently. Parallelize only when write sets and dependencies are independent.

## Safety gates

- PR #11 remains Draft/Open/Unmerged.
- No main push, merge, force-push, history rewrite, or Production deployment.
- No live migrations/data mutation, hosted worker activation, account deletion, public publishing, SNS registration, paid API/infrastructure/plan upgrade without separate explicit authorization.
- YouTube upload must remain private and require human approval.
- Secrets must never be copied into this ledger, chat, logs, or Git.

## Evidence update template

For each item, append/update:
- Status and timestamp
- Exact branch + commit SHA
- Changed paths
- Acceptance criteria passed/failed
- Focused test command/result
- Exact GitHub Actions run IDs
- Live/device/provider verification (or explicit pending reason)
- Blocker and next safe action

Do not change a status to VERIFIED based solely on a passing unrelated or older CI run.

## Authoritative correction — 2026-11-29 00:53 KST

This section supersedes older status snapshots above where they conflict. Evidence was re-fetched from the current PR, exact-head workflow runs, live Supabase verification comment, and Vercel runtime logs.

- PR #11 is **Draft / Open / Unmerged**. Current source head: `f82a240bc3bed38fb58ae0fe7b1057c46aa83e95` (documentation-only commits after the application-code head `3576b678c857027a86024f0ff8f7c72bea40d78c`); base: `integration/nexus-full-stack-20261127`.
- Exact-head required CI: [NEXUS UI and runtime validation](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46162515022) and [Supabase local migration validation](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46162515028) — both succeeded. UI/runtime: 386 regression tests, Compose validation, Python compilation, browser JS syntax, Playwright interaction smoke, production Docker image build, offline MP4 render/ffprobe QA. Migration CI: all 26 migrations replayed from empty isolated DB, privileged ACL assertions and schema lint passed.
- Live Seoul Supabase: migration ledger **26/26**. Read-only verification confirms one connected YouTube account, one active channel, and one encrypted refresh-token credential on the same connection/workspace; no valid unconsumed OAuth state remains. This supersedes every older snapshot reporting zero connections or 23/26 migrations.
- The application-code Preview for commit `3576b678...` is READY; the later `f82a240...` commits only reconcile documentation and do not change the deployed application code. Runtime logs for the inspected 45-minute window returned no matching records. Login responsiveness change is included in this head: auth/session checks run concurrently, noncritical connection/deletion preflight loads no longer block initial studio display, and password login shows an animated loading state. Actual user-perceived login timing has not been measured.
- Remaining user-owned acceptance: sign in to the Preview studio and confirm the already-connected YouTube account appears; run the read-only Analytics refresh. No new Google consent is needed unless the UI explicitly requests reauthorization.
- Remaining external/device gates: two-user tenant-isolation E2E needs a second user-controlled test account; private upload E2E needs an explicitly approved test video/channel action; Windows Docker/FFmpeg/render/restart/backup/restore requires the user's Windows host; live `storage.objects`/privileged default-ACL cleanup needs a secure administrator connection and explicit approval.
- Safety: workers remain disabled; no account deletion, private/public upload, SNS registration, Production deployment, merge, main write, paid service, or live data mutation was performed. Leaked-password protection remains unavailable on the current Free plan; do not upgrade.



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
