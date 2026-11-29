# NEXUS STUDIO PRO — Build Status

Last reconciled: 2026-11-30 15:00 KST
Repository: `justinhblee-prog/nexus_ai`
Active branch: `feat/nexus-user-onboarding-web-oauth-20261127`
Latest fully validated application/test head before scheduled-worker integration tests: `f4f4d0ba418d5713eb91e04b8aa9839baf3cf96a`
Integration PR: [#11 — Draft / Open / Unmerged](https://github.com/justinhblee-prog/nexus_ai/pull/11)

> The development work ledger is authoritative for task-level acceptance and dependencies. This summary is reconciled against the live PR and exact-head CI on 2026-11-29.

## Verified source and CI

- Product/repository identity is NEXUS STUDIO PRO in `justinhblee-prog/nexus_ai`. The separate `justinhblee-prog/shorts` repository is unrelated and must never be used for this project.
- Latest previously validated application/test head: `f4f4d0ba418d5713eb91e04b8aa9839baf3cf96a`; UI/runtime workflow [#46271736062](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46271736062) and isolated Supabase workflow [#46271736124](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46271736124) both succeeded. A new isolated scheduled-worker PostgreSQL integration test was added afterward; current test-harness head `6221fa8c2186340fafa8d086492fd88d5e18ff0b` awaits exact-head CI. PR #11 targets `integration/nexus-full-stack-20261127` and remains Draft/Open/Unmerged.
- Latest application/test head UI/runtime workflow [#46270561754](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46270561754): SUCCESS; `validate` and `render-integration` jobs passed, including regression tests, schedule UI contract tests, browser interactions/screenshots, production runtime image, and real MP4 render/inspection.
- New schedule migration replay on source head `9b6dc14c9217705102e301d86b850cf512b1c510` [#46269936456](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46269936456): SUCCESS; isolated local Supabase migration replay and lint passed. The later `21124227` commit only corrects a Python API-test fixture; no migration changed. Exact-head Supabase workflow [#46270561730](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46270561730) completed SUCCESS on `aa5bd9302c0eb67db281df28fde9a6c77e92ad31`; the isolated migration replay and lint job passed.
- The latest UI/runtime run validates exact application/test head `211242271bd449de1d84e5bf18e2f2168204e8c0`. The schedule migration replay passed on `9b6dc14c9217705102e301d86b850cf512b1c510`; the only subsequent source/test change was a Python test-fixture correction, with no SQL migration changes. The exact-head Supabase workflow [#46269988336](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46269988336) subsequently completed SUCCESS on `211242271bd449de1d84e5bf18e2f2168204e8c0`. Documentation-only commits after `21124227` have not been independently CI-verified. No live Supabase mutation or Production deployment was made.

## Current product status

- Eight workspace views and four selectable themes are implemented. Fixture-driven desktop/mobile browser and screenshot checks pass; current hosted Preview/user-browser visual acceptance remains separate.
- Google OAuth consent and account authentication were completed by the account owner. Existing provider evidence confirms the YouTube connection and encrypted refresh credential. Do not ask for repeat consent/authentication unless Google explicitly requires reauthorization.
- PKCE verifier minimization and tenant RLS isolation are VERIFIED in isolated CI. Seven legacy consumed PKCE rows still need a separately approved live cleanup; do not apply it without approval.
- Analytics refresh-token rotation persistence, revocation classification, provider-channel identity checks, snapshot failure visibility, and cache behavior are covered by code/tests. A fresh authenticated provider refresh and live snapshot round-trip remain IMPLEMENTED_UNVERIFIED.
- Workspace preferences, discovery/topic queue, create-render-QA, human review, private upload, and worker retry/recovery have implementation/test foundations but lack required live hosted acceptance. Hosted workers remain disabled.
- Scheduled publishing control plane and execution integration are IMPLEMENTED_UNVERIFIED: durable owner/admin schedule management; due-time-only claim RPC; schedule-specific lease/claim; immediate-queue exclusion for all scheduled/cancelled jobs; provider-ID reuse to finalize without duplicate upload; and uncertain-outcome quarantine are implemented. The worker prioritizes due schedules and actual execution remains disabled by default. A new isolated PostgreSQL test covers not-before timing, concurrent claim, cancellation exclusion from due and immediate queues, ambiguous expired-lease quarantine, and recovery using a persisted provider video ID. This new test is pending exact-head CI; live hosted acceptance remains pending.
- Live render/upload/trend workers remain disabled. The existing live job must not be automatically retried or deleted.

## Remaining acceptance and blockers

| Area | Status | Required next acceptance / blocker |
|---|---|---|
| OAuth provider refresh + Analytics round-trip | IMPLEMENTED_UNVERIFIED | Authenticated read-only refresh and persisted snapshot/cache read on a current Preview |
| Workspace preferences | IMPLEMENTED_UNVERIFIED | Hosted cross-device persistence acceptance |
| Discovery and saved-topic queue | IMPLEMENTED_UNVERIFIED | Real trend ingestion and topic persistence; worker is disabled |
| Create → render → QA | IMPLEMENTED_UNVERIFIED | Authorized hosted render and asset verification; worker is disabled |
| Human review lifecycle | IMPLEMENTED_UNVERIFIED | Live rendered review item, approve/reject, and audit event |
| Private YouTube upload | IMPLEMENTED_UNVERIFIED | Explicit human approval and approved private test-channel upload; no public visibility |
| Scheduled publishing control plane | IMPLEMENTED_UNVERIFIED | API/schema and schedule lifecycle tests implemented; latest UI/runtime CI passed. Isolated migration replay passed on the migration-bearing commit. UI integration is implemented and CI-tested; live hosted acceptance remains pending. |
| Scheduled execution worker | IMPLEMENTED_UNVERIFIED | Due-time claim/lease, cancellation exclusion, retry/quarantine and provider-ID recovery are implemented. Isolated PostgreSQL integration test added at current test-harness head; exact-head CI pending. Live provider execution remains disabled and requires separate operational approval |\n| Worker health/retry/recovery | IMPLEMENTED_UNVERIFIED | Mocked worker lifecycle and SQL integration coverage; exact-head scheduled-claim test pending. Live heartbeat/hosted recovery remains unverified |
| Live PKCE legacy cleanup | BLOCKED | Seven legacy rows; separate explicit live-migration approval required |
| Live anonymous/default ACL hardening | BLOCKED | Secure DBA session and explicit approval required |
| Leaked-password protection | BLOCKED | Supabase Free-plan limitation; no paid upgrade authorized |
| Current-source Preview deployment | BLOCKED | Vercel Free build-rate/quota; do not upgrade or bypass |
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

- Current test-harness head: `6221fa8c2186340fafa8d086492fd88d5e18ff0b` (new isolated SQL test script plus CI workflow wiring); exact-head CI is pending.
- Added `supabase/operations/test_due_scheduled_upload_claims.sh` and wired it into the isolated Supabase workflow after the migration replay and tenant RLS checks.
- The disposable PostgreSQL test verifies: no claim before `scheduled_at`; exactly one claimant while a second transaction overlaps the row lock; cancelled schedules are excluded from both due and immediate queues; expired leases without a persisted provider ID are quarantined and terminal; and a persisted provider video ID can be reclaimed solely for finalization after lease expiry.
- Test fixtures use a synthetic Auth user/workspace and are deleted on exit. No existing live user, live database, OAuth credential, or provider account is touched.
- The hosted upload worker remains disabled by default. No YouTube upload, live Supabase mutation, Production deployment, merge, main-branch write, paid service, Claude, or Codex use occurred.
