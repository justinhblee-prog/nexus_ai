# NEXUS STUDIO PRO — Build Status

Last reconciled: 2026-11-29 22:25 KST  
Repository: `justinhblee-prog/nexus_ai`  
Active branch: `feat/nexus-user-onboarding-web-oauth-20261127`  
Current PR head: `418f3bdc4b71fc6bdd4f7e0253a6d9b42b52700c`  
Latest fully validated application/test head: `dd35ee76834ba854cf995bc50083d6003eecb4b7`  
Integration PR: [#11 — Draft / Open / Unmerged](https://github.com/justinhblee-prog/nexus_ai/pull/11)

> The development work ledger is authoritative for task-level acceptance, dependencies, and evidence. This file is a concise current-state summary; historical snapshots below this point are intentionally not retained here to avoid contradictory status.

## Current verified implementation

- Product scope is NEXUS STUDIO PRO in `justinhblee-prog/nexus_ai`. The unrelated Shorts repository is not part of this project.
- The workspace UI contains eight views and four selectable layout themes. Desktop/mobile interaction and screenshot checks have passed; user-hosted browser visual acceptance remains separate.
- Google OAuth consent, account authentication, callback state consumption, YouTube connection creation, and encrypted refresh-credential persistence are **VERIFIED**. Live state previously confirmed one connected YouTube account, one active channel, and one encrypted refresh credential. Do not ask the account owner to repeat consent or authentication.
- PKCE verifier minimization is **VERIFIED in isolated CI**. The migration atomically consumes a state, returns its verifier once, clears the stored verifier, and safely handles concurrent consumers. Seven legacy consumed rows still require a separately approved live cleanup; no live migration has been applied.
- Workspace tenant RLS isolation is **VERIFIED in isolated CI** with two disposable users/workspaces/channels. API membership checks are also covered by regression tests.
- Google refresh-token rotation persistence, `invalid_grant` classification, Analytics channel-identity matching, snapshot-write failure reporting, and the Analytics UI persistence state are implemented and covered by tests. Actual authenticated provider refresh and live snapshot round-trip remain **IMPLEMENTED_UNVERIFIED**.
- Worker enablement is distinguished from observed process health; absent heartbeat telemetry is shown as unknown, not healthy. Live render/upload/trend workers remain disabled.
- PR #11 remains Draft/Open/Unmerged. Production, live Supabase schema/data, and live worker state have not been changed by this work.

## Exact-head validation evidence

The fully validated application/test head is `dd35ee76834ba854cf995bc50083d6003eecb4b7`. Two workflows passed on that exact head:

- [UI/runtime run #46266820619](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46266820619): 436 Python tests, browser checks, screenshots, production runtime image build, and offline MP4 render/inspection.
- [Supabase isolated validation #46266820637](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46266820637): empty-database migration replay, two-session PKCE concurrent-consume test, two-user workspace/channel RLS isolation test, privileged ACL assertions, and DB lint.

The latest PR head `16ed3db749c70e1df02da0a15e09d8d8f1d87fe7` contains documentation-only follow-ups after the validated application/test head. PR #11 is still Draft/Open/Unmerged. The latest Preview deployment is older than the current source; Vercel Free build-rate limiting blocks a new Preview build. Do not upgrade or deploy to Production.

## Current task status

| Area | Status | Remaining acceptance / blocker |
|---|---|---|
| Development governance and anti-repeat controls | VERIFIED | Preserve completion locks and exact evidence |
| Google OAuth consent and credential persistence | VERIFIED | No repeat consent/authentication |
| PKCE verifier cleanup | VERIFIED (isolated CI) | Live cleanup of seven legacy rows requires separate approval |
| Tenant RLS isolation | VERIFIED (isolated CI) | Live two-user browser E2E is a separate acceptance gate |
| API workspace membership guard | VERIFIED (code/tests) | Hosted browser acceptance remains pending |
| OAuth refresh/revocation and Analytics provider round-trip | IMPLEMENTED_UNVERIFIED | Requires current Preview and an authenticated read-only refresh |
| Analytics snapshot/cache implementation | VERIFIED (code/tests) | Live snapshot creation and subsequent cache read not yet observed |
| Eight workspace views / four themes / responsive layout | VERIFIED (fixture-based CI) | Current hosted Preview and user-browser visual acceptance pending |
| Workspace preferences | IMPLEMENTED_UNVERIFIED | Cross-device hosted acceptance pending |
| Discovery and saved-topic queue | IMPLEMENTED_UNVERIFIED | Live trend ingestion and topic persistence not observed; worker disabled |
| Create → render → QA pipeline | IMPLEMENTED_UNVERIFIED | Existing live job remains queued without rendered asset; hosted worker disabled |
| Human review lifecycle | IMPLEMENTED_UNVERIFIED | No live rendered review item or job event |
| Private YouTube upload | IMPLEMENTED_UNVERIFIED | Worker disabled; no live upload; human approval and private visibility remain mandatory |
| Scheduled publishing | NOT_STARTED | Scheduling API, queue, and provider lifecycle not implemented |
| Worker health/retry/recovery | IMPLEMENTED_UNVERIFIED | Workers disabled; live heartbeat/retry/recovery not proven |
| Live anonymous/default ACL hardening | BLOCKED | Requires secure DBA session and explicit approval |
| Leaked-password protection | BLOCKED | Supabase Free plan limitation; no paid upgrade authorized |
| Current-source Preview deployment | BLOCKED | Vercel Free build-rate limit; wait for quota reset |
| Windows local runtime / backup / restore | BLOCKED | Requires execution on the user's Windows host |
| External SNS provider registrations | DEFERRED_BY_USER | Batch registration later, as requested |

## Live-change and cost boundaries

- No live Supabase migration, data mutation, Auth/ACL change, worker activation, account deletion, or YouTube upload without explicit approval.
- The seven legacy PKCE verifier values are not cleaned in the live database yet. The migration and isolated concurrency test are ready and CI-verified; applying it to live Supabase is a separate operation.
- The live anonymous/default ACL findings require administrator-level access and explicit approval. Do not attempt to bypass role boundaries.
- YouTube upload remains private-only and requires final human approval.
- No paid API, infrastructure, plan upgrade, quota upgrade, or paid restoration. Do not resolve the Vercel build-rate limit by upgrading.
- Keep all PRs Draft/Open/Unmerged. No main push, merge, force-push, history rewrite, or Production deployment.
- Do not repeat completed Google OAuth consent or account authentication unless Google explicitly requires reauthorization.
- Do not claim mocked CI, static HTML, or a READY older Preview proves real provider/browser/device behavior.
