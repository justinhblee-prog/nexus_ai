# NEXUS STUDIO PRO — Current Project Handover

Last reconciled: 2026-11-29 (UTC)  
Repository: `justinhblee-prog/nexus_ai`  
Working branch: `feat/nexus-user-onboarding-web-oauth-20261127`  
Integration PR: [#11 — Draft / Open / Unmerged](https://github.com/justinhblee-prog/nexus_ai/pull/11)

> This is the current hosted SaaS handover. Follow [DEVELOPMENT_OPERATING_PROCESS.md](DEVELOPMENT_OPERATING_PROCESS.md) and [DEVELOPMENT_WORK_LEDGER.md](DEVELOPMENT_WORK_LEDGER.md) before any development task. Older local single-user instructions are historical and are not the hosted SaaS baseline.

## Authoritative whole-system audit — 2026-11-29

This section supersedes older status snapshots below where branch heads, CI, Preview deployments, migration counts, account counts, or OAuth state differ. Detailed task status is in `docs/DEVELOPMENT_WORK_LEDGER.md`; release summary is `docs/BUILD_STATUS.md`. Functional source baseline: `482655ef37fdeccc5ae662a8837cba4fb34b500f`.

### Source and CI
- PR #11 remains Draft/Open/Unmerged; functional source baseline is `482655ef37fdeccc5ae662a8837cba4fb34b500f`.
- Exact-head UI/runtime CI [46249385112](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46249385112) passed: 423 Python tests; Python 3.12 Google dependency imports; Docker Compose validation; Python compilation; browser JS validation; all eight views; four layouts; mobile 4×2 navigation with all eight links visible; no horizontal overflow; preference persistence; account partial-failure recovery; Shorts job/topic creation; review approve/reject; Analytics refresh/failure recovery; Docker image build; offline MP4 render/inspection.
- A mocked worker lifecycle E2E test now covers queued → render/QA → private asset → review_pending → explicit human approval → token refresh → private upload → published. It verifies no upload before approval and private visibility. This is not a live YouTube upload.
- Eight desktop screenshots and one mobile Dashboard screenshot were generated and visually inspected. Artifact [#15304314616](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46249385112) expires 2026-12-06. Screenshots use mocked fixture data and a local static server, not the user's live hosted browser.
- Visual inspection found and fixed the missing layout-choice CSS, duplicate Settings layout selector, mobile brand wrapping, and clipped mobile navigation. The current mobile nav displays all eight sections in a 4×2 grid.
- The Playwright test harness bugs around `Request.method()`, Node/browser variable context, and stale review fixtures were corrected. Exact-head browser tests now verify the intended API requests rather than only checking static elements.
- The migration workflow for this exact source commit was cancelled by Actions concurrency before producing a result. No migration files changed since [46248446923](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46248446923), which passed all 27 migrations, privileged ACL assertions, and schema lint in an isolated database. A fresh exact-head migration workflow is triggered by the current documentation reconciliation commit. No live DB change was made.
- Stable Preview alias still maps to READY deployment `dpl_FtR8M9jdMEELmX8aXzuEBaPhhPYk`, commit `d360c3f9d8cb26dc10184e82043062abb2081714`. Latest source is not deployed. Vercel Free daily quota returned HTTP 402 `api-deployments-free-per-day`; do not upgrade or pay to bypass. No Production deployment.
- Previous deployed Analytics route logged `ModuleNotFoundError: No module named 'google'`. Source manifests now include `google-auth`, `google-auth-oauthlib`, and `google-api-python-client`; exact-source CI import smoke passed. Real authenticated Analytics refresh on the latest hosted Preview remains unverified.
- Current browser tests use mocked provider/session/data. They are not proof of real Google consent, real user data, or the user's current hosted browser.

### Live Supabase — read-only
- Migration ledger: **27/27**.
- Current counts: **2 Auth users, 2 workspaces, 2 memberships, 1 active YouTube connection, 1 active YouTube channel, 1 encrypted refresh credential**.
- Existing YouTube connection has `youtube.readonly`, `youtube.upload`, and `yt-analytics.readonly` scopes. Stored access token is expired; encrypted refresh credential exists. Real post-fix refresh/Analytics retrieval has not been observed.
- Shorts pipeline: **1 queued job**, approval pending, private by default; **0 rendered assets**, **0 provider upload IDs**, **0 job events**. Hosted render/upload workers remain disabled.
- Discovery/Analytics: **0 saved topics, 0 trend signals, 0 trend scans, 0 Analytics snapshots**. Trend worker remains disabled.
- Workspace preferences: **1** server-persisted row.
- OAuth retention: **7 consumed OAuth states still retain `code_verifier`**; 0 valid unconsumed states. Cleanup requires a CLI-generated migration, atomic consume/replay/concurrency tests, and explicit live migration approval.
- ACL: `storage.objects` has 4 direct anon grants and 0 anon policies. Read-only default ACL inspection found 40 anon privilege entries across public/storage/graphql schemas. Secure DBA access and separate approval are required before changes. Supabase Auth leaked-password protection remains disabled on the Free plan.

### Product readiness and incomplete work
- Workspace source UI has eight views: Dashboard, Discovery, AI Content Studio, Review, Publishing, Analytics, Operations, Settings. Four layout themes and workspace appearance preferences are implemented; mocked desktop/mobile UI and interactions pass.
- Settings manages YouTube/TikTok platform state, connections, and channels inside the authenticated workspace. Partial API failures do not hide healthy platform/channel data; actual hosted screen acceptance remains pending.
- Discovery/topic queue APIs and worker code exist, but live trend signals/scans and saved topics are zero; trend worker is disabled.
- The one live Shorts job remains queued without rendered output. Worker lifecycle is now covered by a mocked E2E test, but the hosted render worker is disabled; no live job-to-review lifecycle has been run.
- Review approve/reject and private upload code exists. No live rendered review or approved private upload has been exercised. YouTube upload remains private-only and human-approved.
- Scheduled publishing is not implemented: live `shorts_jobs` has no schedule timestamp/state columns and there is no scheduling API/queue/provider lifecycle.
- Analytics UI refresh and failure recovery are tested; real refresh-token renewal and metrics retrieval remain unverified.
- Multi-user cross-tenant authenticated E2E, Windows local runtime/recovery, and actual hosted Preview visual acceptance remain pending.
- PR #12 remains untouched; its base SHA is older than current PR #11. Do not rebase or modify it without a separate instruction.
- TikTok/Meta/LinkedIn provider registration and app review remain deferred by user request.

### Non-negotiable safety
- All PRs remain Draft/Open/Unmerged. No main push, merge, force-push, history rewrite, or Production deployment.
- No live migration/data/ACL/Auth change, worker activation, account deletion, or upload without explicit approval.
- No paid APIs, infrastructure, plan or quota upgrade.
- SNS provider registration/review remains deferred by user request.

> The historical setup and operational notes below are retained for reference. Where they conflict with this audit, use this section, `DEVELOPMENT_WORK_LEDGER.md`, and `BUILD_STATUS.md`.

## 1. Current verified baseline

- Latest application-code commit: `392d2ac7d1e75a16747056571022be0f2e128f8f`; exact PR CI validation head: `ca7340269f1f6fca378e17393127a8e59ee7e709`.
- [UI/runtime CI #46151338756](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46151338756): **386 tests**, governance exact-head guard, Compose validation, Python compile, browser JS syntax, Playwright smoke, production Docker image build, and real offline MP4 render/QA all passed.
- [Supabase migration CI #46151338767](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46151338767): all 26 repository migrations replayed from an empty isolated DB; privileged ACL assertions passed; schema lint had no errors.
- Live Supabase remains 23/26 migrations. Three pending migrations are not applied. No live schema/data change was performed in this validation.
- The stable branch alias [NEXUS Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/) maps to READY deployment `dpl_9554tGLEHG9czoY4tQCJpahUqJAa`, commit `b265c0daba91c6bc0f1ae1b53a77dc1f1d64620f`. It includes the current application code commit `392d2ac...`; later PR changes are governance/docs/CI-only.
- Preview branch environment variables for Google OAuth client ID/secret/redirect URI, hosted app URL, Supabase URL/publishable/secret keys, and token encryption key are present. Redirect URI and app URL host match the stable branch alias. Values were not exposed.
- Vercel Preview SSO protection is enabled for non-custom domains and password protection is enabled. These protections can intercept Preview session/OAuth callback routes; do not disable or weaken them without explicit authorization.
- No Production deployment, PR merge, live migration, live account deletion, live worker activation, or live YouTube upload was performed.
- Real OAuth/provider E2E, two-real-user tenant isolation, approved-channel private upload, and Windows Docker/FFmpeg/backup-recovery remain unverified.

## 2. Product architecture

- Browser SaaS UI: `workspace.html`, `signup.html`, `index.html`.
- Hosted API: FastAPI in `api_server.py`, served by `vercel_entrypoint.py`; hosted auth is forced on for Vercel.
- Identity and persistence: Supabase Auth, tenant-scoped Postgres/RLS, server-side RPCs, and private Storage.
- Server-only secrets: Supabase opaque secret key (preferred) or legacy service-role JWT, AES-256-GCM token-vault keyring, OAuth client secrets. Never expose them to browser code, logs, Git, or chat.
- Optional workers: `hosted_worker.py` (render), `hosted_upload_worker.py` (approved private YouTube upload), `hosted_trend_worker.py` (public trend collection), `account_deletion_worker.py` (account deletion). They are opt-in and disabled by default. Do not activate merely to test code.
- Local desktop app is separate: Streamlit `app.py` and local FastAPI run in Docker Compose. Windows-device verification remains pending.

## 3. User journey and safety

Signup/login → workspace → Discovery/topic queue → Shorts job → render → deterministic video QA → owner/admin human approval → private-only YouTube upload → official Analytics metrics.

Hosted Review rejection (2026-11-28): owner/admin reviewers can reject only a job still in `review_pending` with `approval_status=pending`; the API uses conditional updates and returns conflict on stale state. The confirmation-gated UI removes the item from the pending list. An AFTER UPDATE trigger atomically records `review.approved` or `review.rejected` in `shorts_job_events` with actor and transition details. Live rollout waits for the pending migration approval.

Upload uncertainty safeguard (2026-11-28): once an upload request may have reached YouTube, a timeout or failure to persist the video ID must not requeue the job. The worker leaves the lease unresolved. Before claiming more work, the admin adapter calls `quarantine_expired_shorts_uploads`. Expired `uploading` jobs without a persisted provider video ID become `failed` with an `upload.quarantined` audit event and no automatic retry. If a provider video ID was persisted, a retry finalizes without uploading again. Quarantined jobs require manual provider reconciliation.

## 4. Environment configuration

Start from `.env.example`; create a private `.env`. Never commit or paste secret values.

- Local browser session: `NEXUS_API_PASSWORD`, `NEXUS_SESSION_SECRET`, `NEXUS_AUTH_ENABLED`, `NEXUS_COOKIE_SECURE`.
- Supabase hosted auth: `NEXUS_HOSTED_AUTH_ENABLED`, `NEXUS_SUPABASE_URL`, `NEXUS_SUPABASE_PUBLISHABLE_KEY`, JWT issuer/JWKS/audience, `NEXUS_CORS_ALLOWED_ORIGINS`.
- Server-only persistence/security: `NEXUS_SUPABASE_SECRET_KEY` (preferred) or legacy `NEXUS_SUPABASE_SERVICE_ROLE_KEY`, `NEXUS_TOKEN_ENCRYPTION_KEY`, key version/keyring.
- Google OAuth: `NEXUS_GOOGLE_OAUTH_CLIENT_ID`, `NEXUS_GOOGLE_OAUTH_CLIENT_SECRET`, `NEXUS_GOOGLE_OAUTH_REDIRECT_URI`.
- TikTok Login Kit: `NEXUS_TIKTOK_CLIENT_KEY`, `NEXUS_TIKTOK_CLIENT_SECRET`, `NEXUS_TIKTOK_OAUTH_REDIRECT_URI`.
- Hosted origin: `NEXUS_HOSTED_APP_URL`.
- Worker switches: `NEXUS_HOSTED_WORKER_ENABLED`, `NEXUS_HOSTED_UPLOAD_ENABLED`, `NEXUS_TREND_WORKER_ENABLED`, `NEXUS_ACCOUNT_DELETION_WORKER_ENABLED`. Keep disabled unless the corresponding live safety gates have been reviewed.

Google OAuth setup already exists from the user's earlier configuration; do not ask them to repeat it. Real consent/refresh/revocation and approved private-upload E2E remain unverified. Remaining social-platform registration and app review are deferred to one later session by user decision.

## 5. Local Windows runtime

Repository scripts:

```powershell
pwsh -File .\scripts\setup-local-nexus.ps1
pwsh -File .\scripts\setup-local-nexus.ps1 -Start
pwsh -File .\scripts\verify-local-nexus.ps1
docker compose ps
```

Default Compose ports bind to loopback: Streamlit `127.0.0.1:28502`, FastAPI `127.0.0.1:28503`; check `.env` overrides. Do not run destructive volume cleanup or delete `data/`, `output/`, `tokens/`, or `.env`. This task did not execute the local scripts on the user's Windows device; mark local runtime checks pending until observed.

## 6. Current live Supabase state (read-only, 2026-11-28 13:39 UTC)

- Project is ACTIVE_HEALTHY, PostgreSQL 17.11, Seoul region (`ap-northeast-2`), Free plan.
- Live migration ledger is **23/26**. Pending: `20261128110000_nexus_multi_platform_social_accounts.sql`, `20261128120000_nexus_upload_uncertain_outcome_quarantine.sql`, and `20261128130000_nexus_hosted_review_rejection_audit.sql`. All 26 replay successfully in isolated CI; the three pending migrations remain unapplied to live.
- Live counts: **1 Auth user, 1 workspace, 1 workspace membership**; 0 Shorts channels, 0 Shorts jobs, 0 YouTube connections, 0 saved topics, and 0 job events. Four inspected Storage buckets are private.
- Security advisors: 11 INFO notices for private service-only RLS/no-policy tables; 2 WARN notices for authenticated SECURITY DEFINER functions with reviewed in-function authorization; 1 WARN for leaked-password protection disabled. Performance: 35 INFO unused-index notices. Health: **0 findings**.
- Direct anon privileges on `storage.objects` remain, although no anon Storage policies were found and inspected buckets are private. Privileged default ACL grants to anon also remain. Cleanup requires secure administrator access and explicit live-change approval; no role elevation or secret retrieval was attempted.
- Supabase leaked-password protection is unavailable on the current Free plan. Do not upgrade or claim the warning is remediated.

## 7. Database and deployment boundaries

- CI migration replay is isolated and does not apply changes to live Supabase. The new upload uncertainty migration is not applied live.
- Before a live migration: perform a read-only live migration-ledger check, inspect SQL and recovery plan, and obtain explicit authorization.
- Preview deployments may be inspected. Production deployment requires separate approval.
- PR #11 remains Draft/Open/Unmerged. No main push, merge, force-push, history rewrite, or Production deployment.
- No live account deletion, hosted worker activation, or public publishing without explicit authorization. YouTube remains private-only and human-approved.

## 8. Remaining gates

- Real Google OAuth consent/refresh/revoke round-trip remains pending; the Preview environment variables are already present and the callback/app URL host matches the branch alias. Do not ask the user to repeat OAuth setup.
- Preview SSO and password protection are enabled and can intercept session/OAuth callback routes. Any relaxation requires explicit authorization.
- Two-user tenant-isolation E2E (requires a second user-controlled test account and authorized test data).
- Approved test-channel private YouTube upload E2E (explicit human approval required).
- Windows Docker/FFmpeg startup, rendering, restart, backup, restore.
- Live Supabase privileged ACL cleanup requires secure administrator access; never retrieve or expose secrets.
- Supabase leaked-password protection is unavailable on the current Free plan; do not upgrade.
- Social platform registration/app review deferred by user request.

## 9. Source of truth

1. [DEVELOPMENT_OPERATING_PROCESS.md](DEVELOPMENT_OPERATING_PROCESS.md) — mandatory session-start, execution, verification, safety and communication rules.
2. [DEVELOPMENT_WORK_LEDGER.md](DEVELOPMENT_WORK_LEDGER.md) — task status, dependencies, blockers, exact evidence.
3. [BUILD_STATUS.md](BUILD_STATUS.md) — release and CI evidence; old live snapshots are historical.
4. `.env.example`, `docker-compose.yml`, and actual code/migrations — configuration and implementation source.

Never use an old handover or conversational statement as proof of current runtime state. Re-fetch GitHub, CI, Vercel, and live provider state before making claims.

## Current authoritative status — 2026-11-29 00:53 KST

This section supersedes older snapshots in this handover.

- PR #11 remains Draft/Open/Unmerged on `feat/nexus-user-onboarding-web-oauth-20261127`, current PR head `f82a240bc3bed38fb58ae0fe7b1057c46aa83e95` (documentation-only commits after application-code head `3576b678c857027a86024f0ff8f7c72bea40d78c`).
- Exact-head UI/runtime and isolated migration CI both pass: [UI/runtime run](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46162515022), [migration run](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46162515028). 386 tests, Playwright smoke, Docker image build, offline MP4/ffprobe QA, all 26 migration replay, privileged ACL assertions, and schema lint passed.
- Live Supabase is at 26/26 migrations. One YouTube account/channel and one encrypted refresh-token credential are persisted for the same workspace; OAuth state is consumed. No new Google consent is required unless the UI asks for reauthorization.
- Vercel Preview for application-code head `3576b678...` is READY; inspected runtime logs returned no matching records. Latest login change parallelizes auth/session checks and defers noncritical loads; perceived latency still requires user-side sign-in measurement.
- User-owned next acceptance: sign in to Preview, verify the connected YouTube channel is visible, and run Analytics refresh. External gates: second user account for tenant isolation; explicitly approved private test upload; Windows Docker/FFmpeg and backup/restore; privileged database ACL cleanup requiring secure admin access and approval.
- Keep all hosted workers disabled until their safety gates are approved. Preserve Draft/Open/Unmerged, no main write, no Production deployment, no public upload, no paid services, and SNS registration deferred.



## Authoritative verification update — 2026-11-29 00:18 UTC

This entry supersedes older snapshots in this file where they report an earlier PR head, Preview deployment, migration count, or OAuth connection state.

- PR [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11) remains **Draft / Open / Unmerged** on `feat/nexus-user-onboarding-web-oauth-20261127`. Application-code head verified: `1dd9fac73d99dc387fb2fb7d414aeb8059805e1f`; this documentation snapshot follows as a docs-only commit.
- Login/connect UX changes on the application-code head: auth-user and hosted-session checks run concurrently; noncritical connection and account-deletion preflight loads no longer block the initial workspace transition; password login and YouTube/TikTok connect actions show a busy/loading state; OAuth redirects fail closed unless they are HTTPS on `accounts.google.com` (YouTube) or `www.tiktok.com` (TikTok). Invalid redirect hosts are rejected and the connect button is restored on errors.
- Exact-head [NEXUS UI/runtime validation](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46205482314) **passed**: 386 Python regression tests, browser JavaScript syntax checks, Playwright interaction smoke, Docker runtime image build, and real offline MP4 render/QA integration all passed.
- Exact-head [isolated Supabase migration validation](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46205482151) **passed**: all 26 repository migrations replayed from an empty isolated database; privileged ACL verification confirmed zero direct `anon` grants on `storage.objects`; schema lint reported no errors. This was isolated CI only and did not modify the live database.
- Vercel Preview deployment `dpl_FAP1rgMPft1r5ZvSPFDcvekHTKgw` is **READY** for application-code head `1dd9fac73d99dc387fb2fb7d414aeb8059805e1f`: [exact deployment](https://neural-network-re0hysfjv-justinhblee-9540.vercel.app) · [stable branch Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/). Target is Preview only; no Production deployment was made.
- Latest read-only live Supabase evidence remains 26/26 migrations, one Auth user/workspace/membership, one connected YouTube account, one active channel, one encrypted refresh-token credential attached to the same connection/workspace, and no valid unconsumed OAuth state. No live migration or data mutation was performed during this update.
- Vercel runtime error query for the latest 15-minute window returned no runtime errors. No matching error/fatal log entries were found.
- **User-owned acceptance only:** sign in to the Preview, confirm the already-connected YouTube channel appears, and run the read-only Analytics refresh. Do not repeat Google consent unless the UI explicitly requests reauthorization.
- Remaining external gates: second test account for tenant-isolation E2E; explicit approval and a test channel for a private-only upload; the user's Windows host for Docker/FFmpeg and backup/restore checks; secure administrator access plus separate approval for live privileged ACL cleanup. Hosted workers remain disabled; SNS provider registration/reviews remain deferred as requested.
- Governance preserved: no merge, no main-branch write, no force-push/rewrite, no Production deployment, no public upload, no paid service/plan use, and no live data mutation.
