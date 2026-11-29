# NEXUS STUDIO PRO — Build Status

Last reconciled: 2026-11-29 22:47 KST
Repository: `justinhblee-prog/nexus_ai`
Active branch: `feat/nexus-user-onboarding-web-oauth-20261127`
Latest fully validated application/test head: `06528e3508d7b4e74ad891a64ed5bcf353e41b54`
Integration PR: [#11 — Draft / Open / Unmerged](https://github.com/justinhblee-prog/nexus_ai/pull/11)

> The development work ledger is authoritative for task-level acceptance and dependencies. This summary is reconciled against the live PR and exact-head CI on 2026-11-29.

## Verified source and CI

- Product/repository identity is NEXUS STUDIO PRO in `justinhblee-prog/nexus_ai`. The separate `justinhblee-prog/shorts` repository is unrelated and must never be used for this project.
- Latest exact application/test CI head: `06528e3508d7b4e74ad891a64ed5bcf353e41b54`; later branch commits reconcile documentation only. PR #11 targets `integration/nexus-full-stack-20261127` and remains Draft/Open/Unmerged.
- Exact-head UI/runtime workflow [#46268541982](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46268541982): SUCCESS. Production runtime image build, offline MP4 render/inspection, Python regression suite, browser JS syntax, Playwright interactions, and desktop/mobile screenshot steps passed.
- Exact-head isolated Supabase workflow [#46268542018](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46268542018): SUCCESS. Empty-database migration replay, concurrent one-time PKCE consumption, two-user workspace/channel RLS isolation, privileged ACL assertions, and schema lint passed.
- These runs were triggered by and validate the exact PR head `06528e3508d7b4e74ad891a64ed5bcf353e41b54`. Both workflows and all jobs completed successfully. Any later documentation-only commit must be checked separately for exact-head CI before claiming it validated. The Vercel status remains subject to the Free-plan build-rate limit; do not upgrade or bypass it. No live Supabase mutation or Production deployment was made by these checks.

## Current product status

- Eight workspace views and four selectable themes are implemented. Fixture-driven desktop/mobile browser and screenshot checks pass; current hosted Preview/user-browser visual acceptance remains separate.
- Google OAuth consent and account authentication were completed by the account owner. Existing provider evidence confirms the YouTube connection and encrypted refresh credential. Do not ask for repeat consent/authentication unless Google explicitly requires reauthorization.
- PKCE verifier minimization and tenant RLS isolation are VERIFIED in isolated CI. Seven legacy consumed PKCE rows still need a separately approved live cleanup; do not apply it without approval.
- Analytics refresh-token rotation persistence, revocation classification, provider-channel identity checks, snapshot failure visibility, and cache behavior are covered by code/tests. A fresh authenticated provider refresh and live snapshot round-trip remain IMPLEMENTED_UNVERIFIED.
- Workspace preferences, discovery/topic queue, create-render-QA, human review, private upload, and worker retry/recovery have implementation/test foundations but lack required live hosted acceptance. Hosted workers remain disabled.
- Scheduled publishing is NOT_STARTED: scheduling API, durable scheduling queue, cancellation/reschedule lifecycle, and provider execution path are not implemented. It must remain behind explicit human approval and private-only upload safeguards.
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
| Scheduled publishing | NOT_STARTED | Implement API/schema/queue/state lifecycle and tests; no provider execution until separately authorized |
| Worker health/retry/recovery | IMPLEMENTED_UNVERIFIED | Live heartbeat, lease expiry, bounded retry, idempotency, and recovery evidence |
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
