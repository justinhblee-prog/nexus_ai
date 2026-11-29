# NEXUS STUDIO PRO — Development Work Ledger

Last reconciled: 2026-11-29 (UTC)
Repository: `justinhblee-prog/nexus_ai`
Active implementation branch: `feat/nexus-user-onboarding-web-oauth-20261127`
Integration PR: [#11 — Draft / Open / Unmerged](https://github.com/justinhblee-prog/nexus_ai/pull/11)
Current source head at reconciliation: `018550247dae5df8791efebc84a84485b9287074`
Base: `integration/nexus-full-stack-20261127` (`be7c1c5913c74e0412dd1392bcd0c050cc10ccd4`)

> This ledger supersedes earlier status snapshots. Do not infer current status from historical entries in older handover documents. Follow `DEVELOPMENT_OPERATING_PROCESS.md` before changing code, data, deployments, or task status.

## 1. Product status at a glance

**The SaaS shell and major backend foundations exist, but the end-to-end Shorts product is not complete or release-ready.**

- The user has one real YouTube connection, one active channel, and one encrypted refresh credential persisted in live Supabase.
- Live Supabase contains one Shorts job in `queued`; it has no rendered asset, no upload ID, and no job event. Hosted render/upload/trend workers remain disabled.
- Trend signals/scans, saved topics, and Analytics snapshots currently contain zero rows.
- The UI has eight workspace views and four selectable layouts. The current source branch's Playwright smoke covers all eight views, mobile width, layout selection, scroll-to-top, OAuth-return simulation, and optional-data failure isolation.
- The current Preview alias is behind the latest source head. A Preview deployment for the latest source was blocked by Vercel's Free daily deployment quota (HTTP 402, retry after 24 hours). No plan upgrade or Production deployment was attempted.
- The actual in-app browser screenshot has not been captured by this audit. CI Playwright uses mocked auth/provider/data fixtures; it is not proof of the user's current rendered screen or real Google token refresh.

## 2. Exact source, CI, and deployment evidence

- PR #11: Draft / Open / Unmerged; head `018550247dae5df8791efebc84a84485b9287074`.
- UI/runtime workflow [#46245621336](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46245621336): **success** on the exact head. Validate job passed; 422 Python tests passed; browser JS syntax passed; Google Analytics runtime imports passed; Playwright hosted OAuth/workspace smoke passed; Docker production image and offline MP4 render/inspection passed.
- The exact-head Playwright output explicitly passed: `allEightWorkspaceViews`, `optionalTopicQueueFailureIsolation`, `navigationScrollToTop`, `fourLayoutThemesAndMobileWidth`, cross-tab session restore, and missing-session fallback. Google consent remains mocked in this test.
- Supabase migration workflow [#46245621322](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46245621322): **success** on the exact head; all 27 repository migrations replayed in an isolated empty local database; privileged ACL assertions and schema lint passed. This did not change live Supabase.
- Vercel READY Preview deployment `dpl_FtR8M9jdMEELmX8aXzuEBaPhhPYk` is for commit `d360c3f9d8cb26dc10184e82043062abb2081714`, not the latest source head. The stable alias is associated with that older deployment.
- Latest source includes additional UI failure-isolation and browser-test changes after `d360c3f`. A new Preview deployment request for `0185502` returned HTTP 402 `api-deployments-free-per-day`, retry after 24 hours. Keep the Free plan; do not retry through paid upgrade or switch to Production.
- The previous deployed app emitted a real Analytics runtime error: `ModuleNotFoundError: No module named 'google'`. The Vercel dependency manifest omitted Google packages even though `requirements.txt` included them. Source fix added `google-auth`, `google-auth-oauthlib`, and `google-api-python-client` to `pyproject.toml`; the READY deployment `dpl_FtR8...` includes that dependency change. Post-fix authenticated Analytics refresh is still unverified.
- An initial CI attempt using `pip install -e .` exposed setuptools flat-layout auto-discovery failure (`supabase` and `integration_tests`). The CI step was corrected to install and import the three Google runtime libraries directly; the exact-head run then passed. Editable package installation is not a supported app deployment path and is not used by Vercel.

## 3. Live Supabase snapshot — read-only

Project: `lmdhgqfqvfyymfrovaty` (Seoul, Free plan). No live mutation was performed during this audit.

| Measure | Current result |
|---|---:|
| Applied migrations | 27 / 27 |
| Auth users / workspaces / memberships | 2 / 2 / 2 |
| Active YouTube connections | 1 |
| Active YouTube channels | 1 |
| Encrypted YouTube refresh credentials | 1 |
| Shorts jobs | 1 |
| Jobs with rendered asset | 0 |
| Jobs with provider upload ID | 0 |
| Saved topics | 0 |
| Shared trend signals / scans | 0 / 0 |
| Analytics snapshots | 0 |
| Job events | 0 |
| Consumed OAuth states still retaining PKCE verifier | 7 |
| Valid unconsumed OAuth states | 0 |
| Workspace preference rows | 1 |

- The existing YouTube connection includes `youtube.readonly`, `youtube.upload`, and `yt-analytics.readonly` scopes. Its stored access-token expiry is in the past; an encrypted refresh credential is present. Analytics code refreshes credentials on demand, but a successful real provider refresh has not yet been observed.
- The one Shorts job is still `queued`, `approval_status=pending`, `privacy_status=private`; it has no output asset and no provider video ID. Do not delete or automatically retry it during this audit.
- OAuth retention: 7 consumed states still have non-null `code_verifier`; 0 valid unconsumed states remain. Remediation needs a new CLI-generated migration and atomic single-use/concurrency tests. Do not edit historical migrations or mutate live state without approval.
- Storage ACL: `anon` has 4 direct grants on `storage.objects`; no anon Storage policies were found. Read-only default-ACL inspection returned 40 anon privilege entries across `public`, `storage`, and `graphql` schemas (owners include `postgres` and `supabase_admin`). These are defense-in-depth findings, not proof of anonymous object access. Secure DBA access and explicit approval are required before changes.
- Supabase Auth leaked-password protection remains disabled. Do not upgrade the Free plan or claim the warning is remediated.
- Health advisor previously reported 0 findings. Two authenticated SECURITY DEFINER warnings were reviewed as intentional, auth-bound application call paths; do not revoke their execution grants without replacing those call paths.

## 4. Work items and acceptance status

Every work item must retain these evidence fields: **acceptance criteria**, **dependencies**, **exact branch + commit SHA**, **exact GitHub Actions run IDs**, and **blocker and next safe action**. Do not mark a task VERIFIED without evidence for its stated acceptance criteria on the exact relevant commit/environment.

Statuses use only: `NOT_STARTED`, `READY`, `IN_PROGRESS`, `BLOCKED`, `IMPLEMENTED_UNVERIFIED`, `VERIFIED`, `DEFERRED_BY_USER`.

| ID | Area | Status | Evidence / acceptance still required |
|---|---|---|---|
| GOV-001 | Development guardrails and PR safety | VERIFIED | Governance guard passed on exact head; keep all PRs Draft/Open/Unmerged |
| CI-001 | Python, browser, Docker, MP4 and migration CI | VERIFIED | Exact-head runs #46245621336 and #46245621322 passed |
| AUTH-001 | Signup/login/session/workspace bootstrap | IMPLEMENTED_UNVERIFIED | Hosted auth code and real user/workspace rows exist; full user-visible session and recovery path needs Preview acceptance |
| OAUTH-001 | Google OAuth, channel persistence and token refresh | IMPLEMENTED_UNVERIFIED | One real connection/channel/credential and required Analytics scopes exist; post-fix refresh/revoke round-trip not yet verified |
| OAUTH-002 | PKCE verifier retention cleanup | BLOCKED | 7 consumed rows retain verifier; needs local Supabase CLI-generated migration, concurrency test, and separate live migration approval |
| TENANT-001 | Multi-user tenant isolation | BLOCKED | Two users/workspaces exist, but two-user cross-tenant E2E has not been performed with authorized sessions |
| UI-001 | Eight-view hosted workspace and four layouts | IMPLEMENTED_UNVERIFIED | Exact-head mocked Playwright covers all eight views, mobile width, layouts, and navigation; actual Preview screenshot and real-data UI acceptance remain pending |
| UI-002 | Workspace-native social account management | IMPLEMENTED_UNVERIFIED | Settings uses tenant-scoped platform/connection/channel APIs; live DB has one account/channel; post-deployment browser display needs confirmation |
| PREF-001 | Workspace appearance preferences | IMPLEMENTED_UNVERIFIED | Preference API/migration and tests pass; one live preference row exists; cross-device user acceptance not observed |
| DISC-001 | Trend discovery and saved-topic queue | IMPLEMENTED_UNVERIFIED | API/store/worker code exists; live signals, scans and saved topics are all 0; trend worker is disabled |
| PIPE-001 | Create → render → QA pipeline | IMPLEMENTED_UNVERIFIED | One live job is queued but has no rendered asset; hosted render worker is disabled |
| REV-001 | Human review/approve/reject/audit | IMPLEMENTED_UNVERIFIED | API/UI and migration tests pass; no live job events or rendered review item exists |
| PUB-001 | Approved private YouTube upload | IMPLEMENTED_UNVERIFIED | Private-only worker and ambiguity quarantine code/tests exist; worker disabled, no provider video ID, no approved live upload E2E |
| PUB-002 | Scheduled publishing | NOT_STARTED | UI explicitly labels scheduled posting as pending; scheduling API/queue/provider lifecycle not implemented |
| ANA-001 | Real YouTube Analytics | IMPLEMENTED_UNVERIFIED | Scope and refresh credential exist; Google package omission fixed in source/Preview dependency manifest; authenticated real refresh and metric persistence still pending |
| OPS-001 | Worker health, retries, observability and recovery | IMPLEMENTED_UNVERIFIED | Operational UI/API foundations exist; live workers are disabled and runtime end-to-end behavior is not verified |
| DB-ACL-001 | Live anonymous/default ACL hardening | BLOCKED | 4 anon Storage grants and 40 default-ACL anon entries; requires secure DBA session and explicit approval |
| AUTH-SEC-001 | Leaked-password protection | BLOCKED | Disabled on current Free plan; no paid upgrade without approval |
| DEPLOY-001 | Latest source Preview deployment | BLOCKED | Vercel Free daily deployment quota returned HTTP 402; retry after 24h; no upgrade |
| UI-SCREEN-001 | Actual Preview visual inspection | BLOCKED | No direct screenshot from the user's in-app browser is available to this audit; CI browser is mocked and HTML fetch is not a visual screenshot |
| LOCAL-001 | Windows Docker/FFmpeg/restart/backup/restore | BLOCKED | Requires user's Windows host; do not claim local verification |
| SNS-001 | TikTok/Meta/LinkedIn provider registration and review | DEFERRED_BY_USER | User requested to batch provider registrations and app reviews for a later session |

## 5. Pull-request and branch organization

All listed PRs remain Draft/Open/Unmerged. Do not close, merge, rebase, or rewrite them without explicit direction.

- PR #1: `fix/shorts-runtime-security-bootstrap` → `main` (foundation).
- PR #6: `feat/backend-followup-orchestration` → PR #1 branch.
- PR #7: `fix/nexus-passwordless-local-default` → PR #1 branch.
- PR #5: `feat/nexus-workspace-ui-four-layouts` → PR #6 branch.
- PR #8: `integration/nexus-ui-backend-20261127` → PR #6 branch.
- PR #9: `integration/nexus-local-access-policy-20261127` → PR #6 branch.
- PR #10: `integration/nexus-full-stack-20261127` → PR #6 branch.
- PR #11: `feat/nexus-user-onboarding-web-oauth-20261127` → PR #10 branch; current active implementation branch.
- PR #12: `fix/youtube-connected-next-step-20261129` → PR #11 branch. Its recorded base SHA is older than current PR #11 head. **Leave PR #12 untouched** per user instruction; assess/rebase only in a separately authorized task.

Several stacked PRs intentionally touch common paths (`api_server.py`, `index.html`, `docker-compose.yml`, `tests/test_api_sessions.py`). Treat them as a dependency chain, not independent merge candidates. Use PR #11 as the current hosted SaaS integration branch; do not duplicate features on PR #5/#8/#9/#10.

## 6. Execution order

1. **Deploy/verify gate:** wait for the Free Preview deployment quota reset; deploy exact source head to Preview only; inspect actual desktop/mobile screen and run authenticated read-only API checks. No Production deployment.
2. **Runtime dependency and dashboard resilience:** keep the Google dependency smoke test and optional-data failure isolation; verify Analytics refresh and topic-queue requests on the updated Preview.
3. **Core product pipeline:** diagnose why the existing queued job has not rendered; only after an authorized Preview worker test environment is safe, verify job claim → render → QA → private asset → review_pending. Do not activate live workers automatically.
4. **Review and private publishing:** exercise owner/admin approval/rejection and audit trail; private upload only after explicit approval and designated test channel.
5. **Discovery/Analytics/Operations:** verify fresh trend ingestion, saved-topic persistence, real YouTube Analytics refresh, worker health/retry/recovery.
6. **Security:** prepare CLI-generated PKCE retention migration and DBA ACL hardening plan; no live DDL/ACL/Auth changes without explicit approval.
7. **Release acceptance:** tenant isolation, Windows runtime/recovery, and actual screenshot-based visual review; keep SNS registrations deferred.

## 7. Non-negotiable safety boundaries

- PRs remain Draft/Open/Unmerged; no main push, merge, force-push, history rewrite, or Production deployment.
- No live DB migration/data mutation, Auth/ACL change, worker activation, account deletion, or upload without explicit approval.
- YouTube upload remains private-only and human-approved.
- No paid API, infrastructure, plan, quota upgrade, or paid restoration.
- Do not ask the user to repeat a completed Google setup or consent unless the UI explicitly requests reauthorization.
- Never report CI mocks, static HTML, or a READY deployment as proof of real provider/browser/device behavior.
