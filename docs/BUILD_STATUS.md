# NEXUS STUDIO PRO — Build Status

Last reconciled: 2026-11-29 10:34 UTC  
Repository: `justinhblee-prog/nexus_ai`  
Active branch: `feat/nexus-user-onboarding-web-oauth-20261127`  
Validated functional code head: `bff6b0fee8dad2d20488a94a404dcc1dce59c7a5`  
Integration PR: [#11 — Draft / Open / Unmerged](https://github.com/justinhblee-prog/nexus_ai/pull/11)

> Detailed tasks, dependencies, evidence and blockers are maintained in [DEVELOPMENT_WORK_LEDGER.md](DEVELOPMENT_WORK_LEDGER.md). This file is the current summary; older handover snapshots are historical.

## Exact-head CI and visual evidence

- [NEXUS UI/runtime CI #46252741560](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46252062379) passed on the exact validated code head:
  - 427 Python tests passed.
  - Google Analytics runtime dependency imports, Python compilation, browser JavaScript syntax, Docker Compose validation and governance guard passed.
  - Playwright passed all eight workspace views, four layout themes, mobile-width checks, navigation scroll-to-top, partial social-account inventory failure isolation, workspace preference persistence, job creation, topic persistence, approve/reject, explicit Analytics refresh and failure recovery.
  - Production Docker image built and offline vertical MP4 render/inspection passed (2 integration tests).
- [Supabase migration CI #46252741601](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46252062326) passed on the same exact code head: all 27 migrations replayed from an empty isolated database; privileged ACL assertions and schema lint passed. No live database migration was applied.
- Screenshot artifact [15306459353](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46252062379/artifacts/15306467908) contains 8 desktop workspace screenshots and a 390px mobile dashboard screenshot. These were downloaded and visually inspected. The layouts are coherent and no obvious horizontal overflow is visible; fixture-backed empty states are expected. They are not screenshots of the user's authenticated hosted browser.
- PR #11 remains Draft/Open/Unmerged. PR #12 remains untouched and Draft/Open/Unmerged.

## Preview deployment — blocked by Free quota

- Stable Preview alias: [NEXUS Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/).
- Latest observed READY deployment: `dpl_FtR8M9jdMEELmX8aXzuEBaPhhPYk`, commit `d360c3f9d8cb26dc10184e82043062abb2081714`; it is behind the validated code head.
- A new Preview deployment for current source was rejected with HTTP 402 `api-deployments-free-per-day`. Do not pay, upgrade, or deploy to Production to bypass the quota.
- The previous deployed Analytics route logged `ModuleNotFoundError: No module named 'google'`. The source dependency manifest now includes `google-auth`, `google-auth-oauthlib`, and `google-api-python-client`; exact-head runtime imports pass. Real authenticated Analytics refresh on the updated Preview remains unverified until Preview deployment is available.
- Static HTML fetch and CI fixture screenshots are not proof of the live user's current browser screen or real provider interactions.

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
| Windows local runtime/recovery | Not verified on user's device |
| TikTok/Meta/LinkedIn provider registration | Deferred by user |

## Release and safety gates

- Keep all PRs Draft/Open/Unmerged. No main push, merge, force-push, history rewrite, or Production deployment.
- No live migration/data/ACL/Auth change, hosted worker activation, account deletion, or YouTube upload without explicit approval.
- YouTube upload remains private-only and requires human approval.
- No paid APIs, infrastructure, plans, quota upgrades or paid restoration.
- Do not equate CI fixtures, static HTML, or a READY Preview deployment with real provider, browser or device verification.
