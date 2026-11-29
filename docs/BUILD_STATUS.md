# NEXUS STUDIO PRO — Build Status

Last reconciled: 2026-11-29 10:50 UTC  
Repository: `justinhblee-prog/nexus_ai`  
Active branch: `feat/nexus-user-onboarding-web-oauth-20261127`  
Current source head: `59d199c6eb3a8703a38bcf19f67521365b4c0ad1`  
Integration PR: [#11 — Draft / Open / Unmerged](https://github.com/justinhblee-prog/nexus_ai/pull/11)

> Detailed tasks, dependencies, evidence and blockers are maintained in [DEVELOPMENT_WORK_LEDGER.md](DEVELOPMENT_WORK_LEDGER.md). This file is the current summary; older handover snapshots are historical.

## Exact-head CI and visual evidence

- Current source head: `59d199c6eb3a8703a38bcf19f67521365b4c0ad1`; PR #11 remains Draft/Open/Unmerged and PR #12 remains untouched.
- Exact-head UI/runtime run [#46253762435](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46253762435):
  - Python regression test step passed, including the new workspace-membership denial matrix.
  - Production Docker image and offline MP4 render/inspection passed.
  - Playwright installation was still running at last check; browser flow and screenshot artifact are pending.
- Exact-head Supabase migration run [#46253762439](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46253762439) passed: all 27 migrations replayed from an empty isolated database; privileged ACL assertions and schema lint passed. No live database migration was applied.
- Previous fully green UI/runtime baseline [#46252062379](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46252062379) and migration baseline [#46252062326](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46252062326) passed on code head `bff6b0fee8dad2d20488a94a404dcc1dce59c7a5`: 427 Python tests, all eight workspace views, four layout themes, mobile checks, Analytics refresh/failure recovery, and Docker/MP4 integration.
- Screenshot artifact [#15306467908](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46252062379/artifacts/15306467908) contains 8 desktop workspace screenshots and one 390px mobile Dashboard screenshot; they were visually inspected. These are fixture-backed screenshots, not the user's authenticated browser.
- Current Preview alias [NEXUS Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/) is READY at deployment `dpl_A2prSCASGHm4MLZCTsDDYFbqVJcj`, source commit `3c61019d2f0eef6c40e03066be95c93bdc277bd5`.
- Preview root and public auth-config both returned HTTP 200. The root HTML contains all eight workspace views and the Analytics refresh control; the legacy `/signup?manage=1` path is absent. HTML/API smoke is not visual screenshot proof.
- Current source head `59d199c` is ahead of the deployed Preview. Vercel reports `build-rate-limit` for the new head; wait for the Free quota reset. Do not upgrade or deploy to Production.
- The old `ModuleNotFoundError: No module named 'google'` belongs to an earlier deployment. The current READY deployment had no runtime logs in the inspected 30-minute window; real authenticated Analytics refresh remains unverified.
- Live RLS policies already require `private.has_workspace_role` for authenticated access to channels, jobs, topic queue, preferences, and YouTube connections. The new API membership checks add defense-in-depth; no current data exposure was established.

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
| API-layer workspace membership checks | Verified at code/test level on `59d199c`; 11 workspace-scoped routes reject non-members before protected resource access; live two-user E2E remains pending |
| Windows local runtime/recovery | Not verified on user's device |
| TikTok/Meta/LinkedIn provider registration | Deferred by user |

## Release and safety gates

- Keep all PRs Draft/Open/Unmerged. No main push, merge, force-push, history rewrite, or Production deployment.
- No live migration/data/ACL/Auth change, hosted worker activation, account deletion, or YouTube upload without explicit approval.
- YouTube upload remains private-only and requires human approval.
- No paid APIs, infrastructure, plans, quota upgrades or paid restoration.
- Do not equate CI fixtures, static HTML, or a READY Preview deployment with real provider, browser or device verification.
