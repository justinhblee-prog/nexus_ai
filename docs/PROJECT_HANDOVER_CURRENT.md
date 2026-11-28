# NEXUS STUDIO PRO — Current Project Handover

Last reconciled: 2026-11-28 13:40 UTC  
Repository: `justinhblee-prog/nexus_ai`  
Working branch: `feat/nexus-user-onboarding-web-oauth-20261127`  
Integration PR: [#11 — Draft / Open / Unmerged](https://github.com/justinhblee-prog/nexus_ai/pull/11)

> This is the current hosted SaaS handover. Follow [DEVELOPMENT_OPERATING_PROCESS.md](DEVELOPMENT_OPERATING_PROCESS.md) and [DEVELOPMENT_WORK_LEDGER.md](DEVELOPMENT_WORK_LEDGER.md) before any development task. Older local single-user instructions are historical and are not the hosted SaaS baseline.

## 1. Current verified baseline

- Application code head: `70c7e1c899510233d3e15cdce324d9249b2bb756`.
- [UI/runtime CI #46147780841](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46147780841): 370 tests, Docker Compose validation, Python compile, browser JavaScript syntax, and Playwright interaction smoke passed.
- [Supabase migration CI #46147781018](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46147781018): all 25 migrations replayed from an empty isolated database; privileged ACL assertions passed; schema lint returned no errors.
- Last observed READY Vercel Preview: commit `38f817762e21e9766aa0745d7adb1ffdbacf6e83`, [Preview URL](https://neural-network-12vut9f9k-justinhblee-9540.vercel.app/). It predates the current hosted review API/UI and `workspace.html` template repair; do not present it as the current PR preview. A new Preview build was blocked by HTTP 402 `api-deployments-free-per-day` (retry after 24 hours); do not upgrade or retry before quota reset.
- No Production deployment, PR merge, live migration, live account deletion, or live upload was performed.
- Live OAuth/provider E2E, two-real-user tenant isolation, Windows Docker/FFmpeg, and approved-channel private upload remain unverified.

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

## 6. Current live Supabase state (read-only, 2026-11-28)

- Project is ACTIVE_HEALTHY, PostgreSQL 17.11, Seoul region (`ap-northeast-2`), Free plan.
- Live migration ledger is 23/26. Pending: `20261128110000_nexus_multi_platform_social_accounts.sql`, `20261128120000_nexus_upload_uncertain_outcome_quarantine.sql`, and `20261128130000_nexus_hosted_review_rejection_audit.sql`. All pass isolated CI but are not applied live.
- Current counts: 1 Auth user, 1 workspace, 1 membership; no Shorts channels/jobs, YouTube connections, or saved topics.
- Security advisors: 11 INFO private service-only RLS/no-policy findings, 2 WARN authenticated SECURITY DEFINER RPCs with intentional auth checks, 1 WARN leaked-password protection disabled. Performance: 35 INFO unused indexes; health: 0 findings.
- `anon` has direct table privileges on `storage.objects`, but no anon Storage policies were found and inspected buckets are private. 52 default ACL grants to anon remain across postgres/supabase_admin owners. Privileged cleanup requires secure admin access and explicit live-change approval.

## 7. Database and deployment boundaries

- CI migration replay is isolated and does not apply changes to live Supabase. The new upload uncertainty migration is not applied live.
- Before a live migration: perform a read-only live migration-ledger check, inspect SQL and recovery plan, and obtain explicit authorization.
- Preview deployments may be inspected. Production deployment requires separate approval.
- PR #11 remains Draft/Open/Unmerged. No main push, merge, force-push, history rewrite, or Production deployment.
- No live account deletion, hosted worker activation, or public publishing without explicit authorization. YouTube remains private-only and human-approved.

## 8. Remaining gates

- Authorized real-user OAuth/provider consent, refresh, revoke tests.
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
