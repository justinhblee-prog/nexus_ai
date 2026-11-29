# NEXUS STUDIO PRO — Build Status

Last reconciled: 2026-11-29 (UTC)
Repository: `justinhblee-prog/nexus_ai`
Active implementation branch: `feat/nexus-user-onboarding-web-oauth-20261127`
Integration PR: [#11 — Draft / Open / Unmerged](https://github.com/justinhblee-prog/nexus_ai/pull/11)

> Detailed completion status, dependencies and blockers are in [DEVELOPMENT_WORK_LEDGER.md](DEVELOPMENT_WORK_LEDGER.md). Functional source baseline: `482655ef37fdeccc5ae662a8837cba4fb34b500f`; later documentation-only reconciliation commits do not change this code baseline.

## Current engineering baseline

<badge color="green">UI/runtime CI passed</badge>

- Functional source commit: `482655ef37fdeccc5ae662a8837cba4fb34b500f`.
- [NEXUS UI/runtime CI #46249385112](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46249385112) passed on that exact commit; validate and render-integration jobs passed:
  - 423 Python regression tests.
  - Python 3.12 Google Auth / Google API runtime import smoke, Docker Compose validation, Python compilation, browser JS syntax.
  - Playwright verified all eight workspace views, four layout themes, desktop/mobile widths, all eight mobile navigation links visible, no horizontal overflow, and scroll-to-top.
  - Functional browser interactions: partial account inventory failure isolation, workspace preference persistence, Shorts job creation, Discovery topic persistence, Human Review approve/reject, Analytics refresh and failure recovery.
  - Eight desktop screenshots and one mobile Dashboard screenshot captured.
  - Production runtime Docker image built; offline vertical MP4 render and ffprobe inspection passed.
- Added mocked end-to-end worker lifecycle test: queued → render/QA → private asset → review_pending → explicit human approval → token refresh → private YouTube upload → published. The upload worker is verified to refuse the job before human approval. This is not a live YouTube upload.
- Visual review fixed the unstyled layout cards, duplicate Settings layout selector, mobile brand wrapping, and clipped mobile navigation. Updated mobile menu is a 4×2 grid with all eight sections visible.
- Screenshot artifact: [GitHub Actions artifact #15304314616](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46249385112), expires 2026-12-06. It uses fixture data/local static preview and is not the user's hosted browser.
- The latest Supabase migration workflow for this source commit was cancelled by Actions concurrency. No migration files changed since [#46248446923](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46248446923), which replayed all 27 migrations, passed privileged ACL assertions and schema lint in an isolated database. A fresh exact-head migration run is triggered by the current documentation reconciliation commit; no live Supabase change was made.

## Preview deployment — not current to source head

- Stable Preview alias: [NEXUS Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/).
- Latest observed READY deployment: `dpl_FtR8M9jdMEELmX8aXzuEBaPhhPYk`, commit `d360c3f9d8cb26dc10184e82043062abb2081714`.
- The alias is behind the functional source baseline. Vercel Free daily deployment quota returned HTTP 402 `api-deployments-free-per-day` for the latest Preview deployment request. Do not upgrade or pay to bypass the quota; do not deploy to Production.
- The stable alias HTML returned HTTP 200 and contains all eight workspace sections and workspace-native account management. HTML fetch is not a visual screenshot or proof of authenticated interaction.
- A previous deployed Analytics route logged `ModuleNotFoundError: No module named 'google'`. Source manifests now include `google-auth`, `google-auth-oauthlib`, and `google-api-python-client`; exact-source CI import smoke passed. Real authenticated Analytics refresh on the updated hosted Preview remains unverified because the latest source is not deployed.

## Live Supabase — read-only snapshot

Project: `lmdhgqfqvfyymfrovaty`, Seoul region, Free plan. No live mutation was performed during this audit.

| Metric | Result |
|---|---:|
| Migrations | 27 / 27 |
| Auth users / workspaces / memberships | 2 / 2 / 2 |
| Connected YouTube accounts | 1 |
| Active YouTube channels | 1 |
| Encrypted refresh credentials | 1 |
| Shorts jobs | 1 |
| Rendered assets / provider upload IDs | 0 / 0 |
| Saved topics | 0 |
| Trend signals / scans | 0 / 0 |
| Analytics snapshots / job events | 0 / 0 |
| Consumed OAuth states retaining PKCE verifier | 7 |
| Valid unconsumed OAuth states | 0 |
| Workspace preferences | 1 |

- Connected YouTube account has `youtube.readonly`, `youtube.upload`, and `yt-analytics.readonly` scopes. Stored access token is expired; encrypted refresh credential exists. Real provider refresh/metrics retrieval has not been observed.
- One live Shorts job remains `queued`, approval pending, and private by default; it has no rendered asset or provider video ID. Hosted render/upload/trend workers remain disabled.
- Seven consumed OAuth states retain `code_verifier`; cleanup needs a CLI-generated migration, atomic consume/replay/concurrency tests, and separate live migration approval.
- `storage.objects` has 4 direct anon grants and no anon policies. Read-only default ACL inspection found 40 anon privilege entries across public/storage/graphql schemas. These are defense-in-depth findings, not proof of anonymous object access; remediation requires secure DBA access and explicit approval.
- Supabase Auth leaked-password protection remains disabled on the Free plan. Do not upgrade.

## Feature readiness

| Product area | Status |
|---|---|
| Signup/login and tenant workspace foundation | Implemented; real user/workspace rows exist; full session/recovery acceptance pending |
| Eight-view workspace UI and four layouts | Source UI and mocked desktop/mobile interactions verified; hosted Preview visual acceptance pending |
| Account/channel management | Tenant-scoped APIs and partial-failure handling verified with fixtures; hosted browser acceptance pending |
| Workspace preferences | Server persistence and UI interaction verified with fixtures; cross-device live acceptance pending |
| Discovery/topic queue | API/store/worker implemented; live signals, scans and saved topics are 0; worker disabled |
| AI Content Studio/render pipeline | Job creation and mocked full worker lifecycle pass; live job remains queued with no asset; worker disabled |
| Human Review | Approve/reject and approval gate verified with fixtures; live rendered review lifecycle unverified |
| Private YouTube publishing | Private-only worker, token refresh mock, and ambiguity quarantine pass tests; no live upload |
| Scheduled publishing | Not implemented; schema/API/queue/provider lifecycle absent |
| YouTube Analytics | Dependency imports and UI refresh/failure handling verified; real provider refresh/metrics unverified |
| Operations/recovery | UI/API foundations exist; live worker health/retry/recovery not proven |
| OAuth PKCE cleanup | Blocked: 7 consumed states retain verifier; no live migration |
| Tenant isolation | Blocked: two-user cross-tenant authenticated E2E not performed |
| Windows local runtime/recovery | Not verified on user's device |
| TikTok/Meta/LinkedIn provider review | Deferred by user |

## PR organization and release gates

- PRs #1 and #5–#12 remain Draft/Open/Unmerged. PR #11 is the active full-stack integration branch. PR #12 remains untouched; its base SHA is older than current PR #11 and it must not be rebased or modified without separate direction.
- No main push, merge, force-push, history rewrite, or Production deployment.
- No live migration/data/ACL/Auth mutation, hosted worker activation, account deletion, or YouTube upload without explicit approval.
- YouTube upload remains private-only and human-approved.
- No paid APIs, infrastructure, plan upgrades, quota upgrades, or paid restoration.
- Do not equate CI fixtures, HTML fetches, or READY Preview status with real provider/browser/device verification.
