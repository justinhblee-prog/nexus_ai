# NEXUS STUDIO PRO — Build Status

Last reconciled: 2026-11-29 (UTC)
Repository: `justinhblee-prog/nexus_ai`
Active implementation branch: `feat/nexus-user-onboarding-web-oauth-20261127`
Integration PR: [#11 — Draft / Open / Unmerged](https://github.com/justinhblee-prog/nexus_ai/pull/11)

> This is the current build/release summary. The detailed completion register, dependencies and blockers are in [DEVELOPMENT_WORK_LEDGER.md](DEVELOPMENT_WORK_LEDGER.md). The functional source baseline below is commit `b67ab589fe6a8e648eabb449d0409725fc5ed3de`; later documentation-only reconciliation commits do not change that code baseline.

## Current engineering baseline

<badge>Code CI passed</badge>

- Functional source commit: `b67ab589fe6a8e648eabb449d0409725fc5ed3de`.
- [NEXUS UI/runtime CI #46248446926](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46248446926) passed on that exact commit. Both `validate` and `render-integration` jobs passed:
  - 422 Python regression tests; Python 3.12 runtime dependency imports; Docker Compose validation; Python compilation; browser JavaScript syntax.
  - Playwright verified all eight workspace views; four selectable layout themes; desktop/mobile widths; no mobile horizontal overflow; navigation scroll-to-top.
  - Interaction coverage: account inventory partial-failure isolation, workspace preference persistence, Shorts job creation, Discovery topic persistence, Human Review approve/reject, Analytics refresh success and failure recovery.
  - Eight desktop screenshots and one mobile Dashboard screenshot were captured.
  - Production runtime Docker image built; offline vertical MP4 render and ffprobe inspection passed.
- [Supabase migration CI #46248446923](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46248446923) passed on the exact functional commit: all 27 migrations replayed from an empty isolated database, privileged ACL assertions and schema lint passed. No live Supabase changes were made.
- CI screenshots were visually inspected. This found two genuine UI defects and the code was fixed: layout-choice cards lacked styling and overlapped; mobile brand/navigation wrapped. The updated screen shows a two-column desktop picker, one-column mobile picker, single-line brand, and no horizontal overflow.
- The Playwright test harness also contained two defects that hid API interaction failures: it compared the `Request.method` function instead of calling `Request.method()`, and attempted to read Node-side counters in the browser page context. Both were corrected; the exact-head run now passes preference persistence, create/topic requests, and review approve/reject responses.
- Screenshot artifact: [GitHub Actions artifact #15304569369](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46248446926) (`nexus-workspace-ui-screenshots`, expires 2026-12-06). These are fixture-driven local static-preview screenshots, not the user's live hosted browser or real provider data.

## Preview deployment — not current to source head

- Stable Preview alias: [NEXUS Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/).
- Latest observed READY deployment: `dpl_FtR8M9jdMEELmX8aXzuEBaPhhPYk`, commit `d360c3f9d8cb26dc10184e82043062abb2081714`.
- The alias is behind the functional source baseline. A new Preview deployment request returned HTTP 402 `api-deployments-free-per-day` (Vercel Free daily quota). Do not upgrade, pay to bypass quota, or deploy to Production.
- The stable alias HTML returned HTTP 200 and contains all eight workspace sections and workspace-native account management. This is an HTML response, not proof of current visual appearance or authenticated interaction.
- A previous deployed Analytics route logged `ModuleNotFoundError: No module named 'google'`. Source/dependency manifests now include `google-auth`, `google-auth-oauthlib`, and `google-api-python-client`; exact-source CI import smoke passed. Real authenticated Analytics refresh on the updated hosted Preview remains unverified because the latest source cannot yet be deployed under the Free quota.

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

- The connected YouTube account has `youtube.readonly`, `youtube.upload`, and `yt-analytics.readonly` scopes. The stored access token has expired; an encrypted refresh credential exists. Real Google refresh and metric retrieval have not been observed.
- One live Shorts job remains `queued`, `approval_status=pending`, `privacy_status=private`; it has no rendered asset or provider video ID. Hosted render/upload/trend workers remain disabled.
- OAuth retention: 7 consumed states still retain `code_verifier`; 0 valid unconsumed states remain. Cleanup needs a CLI-generated migration, atomic consume/replay/concurrency tests, and separate approval before live application.
- `storage.objects` has 4 direct anon grants and no anon policies. Read-only default ACL inspection found 40 anon privilege entries across public/storage/graphql schemas. These are defense-in-depth findings, not proof of anonymous object access. Secure DBA access and explicit approval are required for remediation.
- Supabase Auth leaked-password protection remains disabled on the Free plan. Do not upgrade.

## Feature readiness

| Product area | Status |
|---|---|
| Signup/login and tenant workspace foundation | Implemented; real user/workspace rows exist; full session/recovery acceptance pending |
| Eight-view workspace UI and four layouts | Source UI, desktop/mobile structure and mocked interactions verified in exact-head CI; hosted Preview visual acceptance pending |
| Workspace account/channel management | Tenant-scoped API and partial-failure handling verified with fixtures; actual hosted browser acceptance pending |
| Workspace preferences | Server persistence path and UI interaction verified with fixtures; cross-device live acceptance pending |
| Discovery and topic queue | API/store/worker implemented; live signals, scans and saved topics are 0; trend worker disabled |
| AI Content Studio and render pipeline | Job creation verified in CI; one live job remains queued without rendered asset; render worker disabled |
| Human Review | Approve/reject interactions verified with fixtures; live rendered review lifecycle not exercised |
| Private YouTube publishing | Private-only worker and ambiguity quarantine code/tests exist; worker disabled; no live upload |
| Scheduled publishing | Not implemented; schema/API/queue/provider lifecycle absent |
| YouTube Analytics | Dependency imports and UI refresh/failure handling verified; real provider refresh/metrics unverified |
| Operations and recovery | UI/API foundations exist; live worker health/retry/recovery not proven |
| OAuth PKCE cleanup | Blocked: 7 consumed states retain verifier; migration not applied |
| Tenant isolation | Blocked: two-user cross-tenant authenticated E2E not performed |
| Windows local runtime/recovery | Not verified on user's device |
| TikTok/Meta/LinkedIn provider review | Deferred by user |

## PR organization and release gates

- PRs #1, #5–#12 remain Draft/Open/Unmerged. PR #11 is the active full-stack integration branch. PR #12 remains untouched; its base SHA is older than current PR #11 and must not be rebased or modified without separate direction.
- No main push, merge, force-push, history rewrite, or Production deployment.
- No live migration/data/ACL/Auth mutation, hosted worker activation, account deletion, or YouTube upload without explicit approval.
- YouTube upload remains private-only and human-approved.
- No paid APIs, infrastructure, plan upgrades, quota upgrades, or paid restoration.
- Do not equate CI fixtures, HTML fetches, or READY Preview status with real provider/browser/device verification.
- Next safe order: deploy latest source to Preview only after Free quota reset; verify authenticated read-only flows; then address queued render job in a separate safe test environment; then review/private upload; then PKCE/ACL remediation and scheduling architecture.
