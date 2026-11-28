# NEXUS Development Work Ledger

Last reconciled: 2026-11-28 13:40 UTC
Repository: `justinhblee-prog/nexus_ai`
Integration PR: [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11)
Working branch: `feat/nexus-user-onboarding-web-oauth-20261127`
PR base: `integration/nexus-full-stack-20261127`

> This is a live work ledger, not a claim that every listed item is complete. Update statuses only with evidence. Follow `docs/DEVELOPMENT_OPERATING_PROCESS.md` before every work session.

## Current GitHub baseline

- PR #11: Open / Draft / Unmerged.
- Application safety-fix head: `70c7e1c899510233d3e15cdce324d9249b2bb756`; latest runtime configuration head: `4f411f01d180d7023c03d47532599486bdda4a42` (subsequent docs-only commits are recorded in Git history).
- PR #11 remains Open / Draft / Unmerged; repository permission API reports admin/maintain/push access for the connected GitHub identity.
- Current PR head UI run [#46148744241](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46148744241) passed: **371 tests**, Docker Compose validation, Python compile, browser JS syntax, Playwright interaction smoke.
- Latest 25-migration isolated replay [#46148482699](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46148482699) passed: all migrations, privileged ACL assertions, and schema lint. No migration files changed between that verified runtime/config commit and current docs-only head.
- Latest Vercel Preview observed is READY at commit `bbbd3232948f1e8ee278e97dad8fabafb3960c7f` (`neural-network-dxegdab60-justinhblee-9540.vercel.app`); there is no deployment record for current PR head `70c7e1c...`. Do not claim the current worker fix is present in the Preview until an exact-head deployment is observed.
- CI does not prove live OAuth, live hosted worker, private upload, Windows-device, or two-user tenant-isolation E2E.
- Live Supabase migration history was not changed; this task only replayed migrations in isolated CI.

## Active work items

| ID | Work item | Status | Acceptance / evidence required | Dependencies |
|---|---|---|---|---|
| GOV-001 | Mandatory development operating process | IMPLEMENTED_UNVERIFIED | Process committed; verify document links, branch protection constraints, and future session adherence | None |
| GOV-002 | Reconcile build status and handover snapshots | VERIFIED | Build status and current handover are reconciled; current live ACL/migration findings are being recorded and historical snapshots labeled | Current branch/PR/CI/deployment and read-only Supabase inspection |
| GOV-003 | CI governance guard | VERIFIED | PR CI checks operating process/ledger presence, Draft status, integration base, dedicated branch, .env tracking, and disabled worker defaults; exact-head run #46149236403 passed | Governance documents and PR event context |
| PIPE-001 | Hosted content generation through render completion | IMPLEMENTED_UNVERIFIED | Trace authenticated request -> durable job -> worker claim -> render -> asset persistence -> QA state; run focused and hosted E2E | Auth/workspace APIs, queue contract |
| REV-001 | Human review and approval lifecycle | IMPLEMENTED_UNVERIFIED | Tenant-authorized preview and owner/admin approval are implemented; hosted rejection endpoint/UI and atomic approval/rejection audit trigger added and CI-verified. Live review/rejection E2E remains pending | PIPE-001 |
| REV-002 | Hosted review rejection and audit trail | IMPLEMENTED_UNVERIFIED | Owner/admin-only conditional rejection from `review_pending`; stale-state conflicts; `review.rejected`/`review.approved` audit events inserted atomically by trigger; tests pass | REV-001, live migration approval |
| PUB-001 | Private YouTube upload lifecycle | IMPLEMENTED_UNVERIFIED | Approval-only queue claim, selected channel identity and private visibility checks are covered by code/tests. New safeguard prevents retry after ambiguous provider upload: uncertain leases without persisted video IDs are quarantined after expiry; real approved test-channel E2E remains pending | REV-001, authorized test channel |
| ID-001 | OAuth lifecycle and account/workspace security | IMPLEMENTED_UNVERIFIED | Verify live consent/refresh/revoke, disconnect, account deletion safeguards, two-user tenant isolation | Authorized provider consent and second test account |
| ANA-001 | Hosted Analytics and Discovery data | IMPLEMENTED_UNVERIFIED | Verify real authorized provider metrics, missing/scope/reauth states, trend freshness/provenance, tenant boundaries | Authorized OAuth scopes and provider data |
| OPS-001 | Hosted workers, scheduler, operational observability | IMPLEMENTED_UNVERIFIED | Verify worker activation controls, health/leases/retries, logs/metrics, restart/recovery under approved environment | Worker deployment environment |
| UX-001 | Seven-area workspace UI and responsive layouts | IMPLEMENTED_UNVERIFIED | Hosted Review reject UI and workspace template repair pass syntax/contract CI; current Preview is stale and desktop/mobile real-browser behavior remains pending | Vercel Preview quota reset |
| DEPLOY-001 | Current PR Preview deployment | BLOCKED | Current PR head `392d2ac` has no Vercel deployment. API returns `api-deployments-free-per-day`, retry after 24h; keep Free plan and do not upgrade | Vercel Hobby daily deployment API quota reset |
| DB-ACL-001 | Live Supabase anonymous ACL hardening | BLOCKED | Remove direct anon storage.objects grants and default ACL grants; read-only checks confirm 52 anon default grants remain and privileged cleanup needs secure administrator access | Secure admin/superuser access and explicit live-change approval |
| DB-MIG-001 | Apply pending live migrations | BLOCKED | Live database has 23/26 migrations; three pending migrations are CI-validated but not applied. Apply only after explicit approval and live recovery review | Explicit live migration approval |
| LOCAL-001 | Windows local runtime and recovery | BLOCKED | User-device Docker/FFmpeg startup, render, restart, backup and restore; this environment cannot operate local Windows host | User's local machine access |
| SNS-001 | External SNS provider registration and app review | DEFERRED_BY_USER | Batch provider registrations/OAuth reviews in one later session as requested | Explicit user scheduling/authorization |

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
