# NEXUS STUDIO PRO — Development Work Ledger

Last reconciled: 2026-11-29 10:34 UTC
Repository: `justinhblee-prog/nexus_ai`
Active implementation branch: `feat/nexus-user-onboarding-web-oauth-20261127`
Validated functional code head: `bff6b0fee8dad2d20488a94a404dcc1dce59c7a5`
Base: `integration/nexus-full-stack-20261127` (`be7c1c5913c74e0412dd1392bcd0c050cc10ccd4`)

> This ledger supersedes earlier status snapshots. Do not infer current status from historical entries in older handover documents. Follow `DEVELOPMENT_OPERATING_PROCESS.md` before changing code, data, deployments, or task status.

## 1. Product status at a glance

**The SaaS shell and major backend foundations exist, but the end-to-end Shorts product is not complete or release-ready.**

- One real YouTube connection, one active channel, and one encrypted refresh credential are persisted in live Supabase.
- One live Shorts job remains `queued`; it has no rendered asset, provider upload ID, or job event. Hosted render/upload/trend workers remain disabled.
- Live trend signals/scans, saved topics, and Analytics snapshots remain empty.
- The source UI has eight workspace views and four selectable layouts. Exact-head Playwright covers all views, account inventory partial-failure isolation, preferences, job/topic creation, review approve/reject, Analytics refresh/failure recovery, scroll-to-top, desktop/mobile widths, and layout picker rendering.
- Eight desktop view screenshots plus a 390px mobile Dashboard screenshot were captured in exact-head CI artifact #15306459353 and visually inspected. The screenshots use mocked workspace/provider data and a local static test server; they are not the user's hosted Preview or live browser.
- Analytics now persists real provider metrics per workspace channel using the server-only Supabase admin client, checks exact provider channel identity, and reuses a channel-scoped snapshot for 12 hours unless explicit refresh is requested. This is verified at code/test level; no live provider refresh has been performed.
- Stable Preview alias remains behind the latest source because Vercel's Free daily deployment quota returned HTTP 402. No upgrade or Production deployment was attempted.

## 2. Exact source, CI, and deployment evidence

- PR #11 remains Draft / Open / Unmerged. Current source head: `59d199c6eb3a8703a38bcf19f67521365b4c0ad1`; base remains `integration/nexus-full-stack-20261127`.
- Latest exact-head UI/runtime workflow [#46253762435](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46253762435):
  - Python regression test step: **success** (includes the API membership-guard matrix).
  - Production Docker image build and offline MP4 render/inspection: **success**.
  - Browser automation installation: still **in progress** at last inspection; Playwright UI flow and screenshot artifact have not yet completed on this head.
- Latest exact-head Supabase migration workflow [#46253762439](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46253762439): **success**. All 27 repository migrations replayed from an empty isolated database; privileged ACL assertions and schema lint passed. No live Supabase migration was applied.
- Prior fully green UI/runtime baseline [#46252062379](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46252062379) and migration baseline [#46252062326](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46252062326) passed on code head `bff6b0fee8dad2d20488a94a404dcc1dce59c7a5`. The run captured 8 desktop workspace screenshots and one 390px mobile Dashboard screenshot; artifact [#15306467908](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46252062379/artifacts/15306467908) was visually inspected.
- Stable Preview alias [NEXUS Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/) now maps to READY deployment `dpl_A2prSCASGHm4MLZCTsDDYFbqVJcj`, commit `3c61019d2f0eef6c40e03066be95c93bdc277bd5`. The deployment is newer than the prior `dpl_FtR8...` deployment and includes the Analytics snapshot lifecycle.
- Preview root and public auth-config both returned HTTP 200. The root HTML contains all eight workspace views and the explicit Analytics refresh control; the obsolete `/signup?manage=1` path is absent. This is an HTML/API smoke check, not a screenshot of the user's live browser.
- Current source head `59d199c` is ahead of the deployed Preview by the API membership-guard change and tests. Vercel's check for the current head is failing with `build-rate-limit`; keep the Free plan and wait for the quota reset. No upgrade or Production deployment was attempted.
- The previous Analytics runtime error `ModuleNotFoundError: No module named 'google'` belongs to an older deployment (`dpl_AaPm...`). The current READY deployment has no runtime logs in the inspected 30-minute window; real authenticated Analytics refresh remains unverified until the updated code is deployed and invoked with the already-connected account.
- Live Supabase RLS policies were read-only inspected: authenticated access to `shorts_channels`, `shorts_jobs`, `shorts_topic_queue`, `workspace_preferences`, and `youtube_connections` is already gated by `private.has_workspace_role`. The new API membership checks are defense-in-depth, not evidence that current tenant data was exposed.
- Worker lifecycle E2E remains fixture-backed: queued → render/QA → private asset → review_pending → explicit human approval → token refresh → private upload → published. It is not a live YouTube upload.
- Analytics snapshot work ANA-002 persists real provider metrics per workspace channel through the server-only Supabase admin client, validates exact provider-channel identity, and reuses a 12-hour workspace/channel cache. Real Google refresh and persisted live metrics remain unverified.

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
| CI-001 | Python, browser, Docker and MP4 CI | VERIFIED | Exact-head UI/runtime run #46252062379 and migration run #46252062326 both passed on validated code head |
| AUTH-001 | Signup/login/session/workspace bootstrap | IMPLEMENTED_UNVERIFIED | Hosted auth code and real user/workspace rows exist; full user-visible session and recovery path needs Preview acceptance |
| OAUTH-001 | Google OAuth, channel persistence and token refresh | IMPLEMENTED_UNVERIFIED | One real connection/channel/credential and required Analytics scopes exist; post-fix refresh/revoke round-trip not yet verified |
| OAUTH-002 | PKCE verifier retention cleanup | BLOCKED | 7 consumed rows retain verifier; needs local Supabase CLI-generated migration, concurrency test, and separate live migration approval |
| TENANT-001 | Multi-user tenant isolation | BLOCKED | Two users/workspaces exist, but two-user cross-tenant E2E has not been performed with authorized sessions |
| TENANT-002 | API-layer workspace membership defense-in-depth | VERIFIED | Exact source head `59d199c6eb3a8703a38bcf19f67521365b4c0ad1`; regression test step in UI/runtime run #46253762435 passed; 11 workspace-scoped read/write/preview routes reject non-members before resource access or signed URL issuance |
| CI-002 | Latest source-head full browser validation | IN_PROGRESS | Regression tests, Docker render integration, and migration workflow passed; Playwright installation/browser flow remains in progress on #46253762435 |
| UI-001 | Eight-view workspace source UI and responsive layouts | VERIFIED | Exact-head #46252062379: all eight views, four layout themes, desktop/mobile screenshots, no-overflow and scroll-to-top assertions passed; screenshots are fixture-driven |
| UI-002 | Workspace-native social account management | IMPLEMENTED_UNVERIFIED | Exact-head #46252062379 verifies platform/connection/channel requests and partial-failure resilience with fixtures; real hosted display still needs Preview verification |
| UI-RESP-001 | Layout picker and mobile navigation visual defects | VERIFIED | Exact-head #46252062379 captured and passed 2-column desktop / 1-column mobile layout picker, single-line mobile brand and no-overflow assertions |
| TEST-001 | Playwright hosted-flow fixture correctness | VERIFIED | Exact-head #46252062379 passes API request-method, preferences, create/topic, and approve/reject response assertions after correcting Playwright method/context misuse |
| PREF-001 | Workspace appearance preferences | IMPLEMENTED_UNVERIFIED | Preference API/migration and tests pass; one live preference row exists; cross-device user acceptance not observed |
| DISC-001 | Trend discovery and saved-topic queue | IMPLEMENTED_UNVERIFIED | API/store/worker code exists; live signals, scans and saved topics are all 0; trend worker is disabled |
| PIPE-001 | Create → render → QA pipeline | IMPLEMENTED_UNVERIFIED | Mocked worker lifecycle E2E passes in #46252062379; one live job is still queued without an asset and hosted render worker is disabled |
| PIPE-E2E-001 | Render → human approval → private upload worker lifecycle | VERIFIED | Exact-head #46252062379 passes mocked stateful lifecycle; upload worker is not eligible before explicit approval and final visibility remains private |
| REV-001 | Human review/approve/reject/audit | IMPLEMENTED_UNVERIFIED | UI approve/reject and worker lifecycle are fixture-tested in #46252062379; no live rendered review item or job event exists |
| PUB-001 | Approved private YouTube upload | IMPLEMENTED_UNVERIFIED | Mocked end-to-end private upload and ambiguity quarantine tests pass in #46252062379; worker disabled, no provider video ID or live upload |
| PUB-002 | Scheduled publishing | NOT_STARTED | UI explicitly labels scheduled posting as pending; scheduling API/queue/provider lifecycle not implemented |
| ANA-001 | Real YouTube Analytics provider refresh | IMPLEMENTED_UNVERIFIED | One real connection and encrypted refresh credential exist; provider token refresh, metric retrieval, and persistence from the real Google account remain unverified |
| ANA-002 | Analytics snapshot persistence and 12-hour workspace cache | VERIFIED | Exact-head #46252062379: tenant/channel validation, service-role snapshot insert, non-member denial, cached response, provider-channel identity check, and explicit refresh UI flow are covered by unit/Playwright tests; live snapshot table remains empty until a real refresh is run |
| OPS-001 | Worker health, retries, observability and recovery | IMPLEMENTED_UNVERIFIED | Operational UI/API foundations exist; live workers are disabled and runtime end-to-end behavior is not verified |
| DB-ACL-001 | Live anonymous/default ACL hardening | BLOCKED | 4 anon Storage grants and 40 default-ACL anon entries; requires secure DBA session and explicit approval |
| AUTH-SEC-001 | Leaked-password protection | BLOCKED | Disabled on current Free plan; no paid upgrade without approval |
| DEPLOY-001 | Latest source Preview deployment | BLOCKED | Current Preview is READY at `dpl_A2prSCASGHm4MLZCTsDDYFbqVJcj` on `3c61019`; current source `59d199c` is newer and Vercel reports `build-rate-limit`; wait for free quota reset, no upgrade |
| UI-SCREEN-001 | Actual hosted Preview and user-browser visual inspection | BLOCKED | CI fixture screenshots were visually inspected and current Preview HTML smoke passed; no screenshot of the user's authenticated browser is available, and latest API security patch is not yet deployed |
| LOCAL-001 | Windows Docker/FFmpeg/restart/backup/restore | BLOCKED | Requires user's Windows host; do not claim local verification |
| SNS-001 | TikTok/Meta/LinkedIn provider registration and review | DEFERRED_BY_USER | User requested to batch provider registrations and app reviews for a later session |

### Latest verified work — API-layer workspace membership defense-in-depth

- **Task:** TENANT-002 — require verified workspace membership before workspace-scoped API resource access.
- **Status:** VERIFIED at API code/test level; live two-user authenticated E2E remains a separate blocked gate (TENANT-001).
- **Branch / code SHA:** `feat/nexus-user-onboarding-web-oauth-20261127` / `59d199c6eb3a8703a38bcf19f67521365b4c0ad1`.
- **Changed paths:** `api_server.py`, `tests/test_api_sessions.py`, `tests/test_hosted_topic_queue_api.py`, `tests/test_hosted_workspace_preferences_api.py`.
- **Acceptance:** explicit membership check runs before channel/job lists, topic queue reads/writes, preferences reads/writes, overview counts, job creation, YouTube connection inventory, and service-role signed preview URL issuance. Non-members receive 404 before protected resource access.
- **Verification:** regression test step passed in exact-head UI/runtime run #46253762435; isolated 27-migration workflow #46253762439 passed; Docker/MP4 render integration in #46253762435 passed. Browser automation install remains pending.
- **Live RLS review:** Supabase already enforces membership through `private.has_workspace_role` policies on these tables. This change adds an application-level second gate; no live database changes were made.

### Latest verified work — Analytics snapshot lifecycle

- **Task:** ANA-002 — persist real provider metrics per workspace channel and serve a recent cache until explicit refresh.
- **Status:** VERIFIED at code/test level; real provider execution is tracked separately as ANA-001.
- **Branch / code SHA:** `feat/nexus-user-onboarding-web-oauth-20261127` / `410db6b16a43a0fdc84b43634c6d80437af3b7b7`.
- **Changed paths:** `api_server.py`, `supabase_admin.py`, `tests/test_api_sessions.py`, `tests/test_supabase_admin.py`.
- **Acceptance:** workspace membership is checked before connection/snapshot reads; metrics are associated only with the exact connected provider channel ID; snapshots are written through the server-only Supabase admin client; a workspace/channel-scoped snapshot younger than 12 hours is reused for ordinary reads; explicit `refresh=true` bypasses the cache; mismatched provider-channel IDs invalidate cache reuse.
- **Verification:** UI/runtime run #46252062379 (427 Python tests; Playwright smoke; production container build and offline MP4 integration) and migration run #46252062326 both succeeded on this exact code SHA.
- **Live state:** no real Analytics refresh was triggered by this audit; live `shorts_analytics_snapshots` remains 0 rows, one queued job remains queued, and no render/upload side effect occurred.
- **Next:** when the latest code is available in Preview, use the already-connected Google account to perform one explicit Analytics refresh, verify snapshot creation and a subsequent cache read. Do not ask for another OAuth consent unless Google explicitly returns reauthorization-required.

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
