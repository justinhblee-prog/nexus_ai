# Cloudflare / Supabase hosted API runtime assessment

**Date:** 2026-12-10  
**Scope:** Read-only assessment of the current `fix/cloudflare-edge-auth-diagnostics-20261210` source branch and official platform limits. This document does not authorize or perform a production deployment, Supabase migration, secret change, or account setting change.

## Current runtime decision — supersedes this assessment

The proposed Supabase Edge control-plane migration is not the active implementation path. Restore and retain the established architecture: Vercel hosts the authenticated FastAPI/API and OAuth callbacks; Supabase remains the auth/data authority; the Windows workstation remains the local GPU/media and collector worker. Cloudflare may be used for optional static/edge delivery only and must not replace the Python API. No production cutover, DNS change, live Supabase migration, or paid service activation is authorized by this assessment.

The remainder of this document is retained as historical technical analysis only. Do not treat its proposed Edge Function migration steps as current implementation instructions.

## Historical assessment

1. **Cloudflare Worker:** continue serving the static NEXUS UI and act as a same-origin router.
2. **Supabase Auth + Postgres + Storage:** remain the hosted identity, tenant data, and durable file services already used by the project.
3. **Supabase Edge Functions (Deno/TypeScript):** implement the hosted control-plane API incrementally, using the caller's verified Supabase JWT and RLS for user-scoped operations; use server-side Supabase secrets only for explicitly privileged operations.
4. **Local Windows/NVIDIA agent:** retain rendering, TTS, FFmpeg, model inference, and other long-running/heavy production work locally. It should claim authorized jobs and report results through narrowly scoped authenticated operations.
5. **Python FastAPI:** keep as the local/dev API during migration; do not make the browser depend on an unhosted FastAPI origin.

This is a phased migration, not a claim that the hosted app is already functional. The existing 96 FastAPI routes need to be inventoried and moved by domain, with response-contract and authorization tests for each group.

## Findings from the current source branch

### Current Cloudflare edge slice

- `wrangler.jsonc` selects `cloudflare/worker.js` and static assets under `dist/cloudflare`.
- It intentionally contains neither `NEXUS_API_ORIGIN` nor `NEXUS_OAUTH_API_ORIGIN`.
- The Worker proxies API paths to those HTTPS origins and fails closed with 503 when they are absent.
- `/api/hosted/auth-config` is a separate public configuration endpoint. It only returns the Supabase URL and browser-safe publishable key when the hosted-auth flag and both public values pass validation.
- `/_nexus/edge-health` reports non-secret configuration booleans. It does not expose values.
- The existing Cloudflare tests cover the public config endpoint, safe-key rejection, edge diagnostics, routing, cookie stripping, and fail-closed behavior.

### Existing Python API is not a drop-in Python Worker

The current branch has a `main.py` entrypoint that imports `api_server:app`. The API source is approximately 285 KB and exposes 96 FastAPI route decorators. Hosted mode skips some local video/analytics imports, but the remaining API still contains runtime assumptions that conflict with a serverless isolate:

- SQLite database access to `data/studio_data.db` remains in the hosted API path. SQLite data on an isolate-local filesystem would not be shared or durable.
- The API contains `threading.Event`, `threading.Thread`, and `threading.Lock` usage for lease heartbeats, radar/background activity, and shared clients.
- It writes and reads temporary voice-preview files through `tempfile.NamedTemporaryFile` and `Path.read_bytes()`.
- It serves static and output directories through FastAPI `StaticFiles` and `FileResponse`.
- The API dependency set includes `requests`, Google auth/client libraries, PyJWT with crypto extras, and `cryptography`; compatibility must be tested against the Workers/Pyodide package ecosystem rather than assumed.
- The API uses privileged Supabase REST operations for OAuth state/credentials, job leases, account deletion, and storage signing. Those paths require strict server-only secret handling and must not be moved into browser code.

Cloudflare now documents FastAPI support in Python Workers, so the framework itself is not the blocker. However, Python Workers run on Pyodide; Cloudflare documents that `threading` is non-functional and the filesystem is ephemeral and isolate-local. Those constraints directly conflict with the current API's threading and SQLite/file assumptions.

### Cloudflare Free plan is not a viable unchanged monolith host

The current Workers Free limits include 10 ms CPU time per invocation, 128 MB memory, 100,000 requests/day, and a 64 MiB uncompressed Worker size. FastAPI can run on Workers, but the free CPU ceiling and the API's initialization/dependency graph make a full monolith port an unsafe assumption. Workers Paid is not an acceptable default because it adds a monthly cost.

### Why not use a free Render instance as the permanent API host

Render Free web services spin down after 15 minutes without inbound traffic, take about a minute to wake, have an ephemeral filesystem, and do not support persistent disks or background worker services. A free Render Postgres instance also expires after 30 days. This is unsuitable as the durable always-available API + worker runtime for NEXUS.

## Why Supabase Edge Functions are the best free-tier prototype target

The existing project already uses Supabase Auth, Postgres/RLS, Storage, and SQL RPCs. Supabase Edge Functions provide a Deno/TypeScript serverless execution environment without adding another hosting vendor or requiring a continuously running Python server.

Documented Free-plan function limits include 500,000 invocations, 256 MB memory, 2 seconds of CPU time per isolate, and a 150-second wall-clock duration. Those limits are suitable for short control-plane requests and bounded orchestration, not for video rendering, TTS, or long-running jobs. The existing local GPU worker remains the correct place for those tasks.

At the time of this assessment, the inspected branch had Supabase SQL migrations but no `supabase/functions/` directory. The follow-on Draft PR #167 now adds a source-level prototype for the session and workspace bootstrap endpoints. This is still not a deployed service: the live Supabase project currently reports no deployed Edge Functions, and the PR remains unmerged.

### Live database migration inventory (read-only check, 2026-12-10)

The live project's migration history currently ends at `20261204142256_nexus_approval_rls_initplan_fix`. The repository branch contains three later migrations that are not recorded as applied in the live project:

- `20261208140000_nexus_naver_search_trend_budget`
- `20261209010000_nexus_multilingual_topic_identity`
- `20261210100000_nexus_studio_asset_job_isolation`

These are not prerequisites for the two bootstrap GET routes in this PR. They remain unapplied; this assessment and PR do not authorize applying them. Before any future database change, review each migration's dependencies and test it against a disposable/local database, then obtain explicit approval for live application.

## Proposed migration order

### Phase 0 — no live changes (this assessment)

- Keep PRs Draft and unmerged.
- Do not alter Supabase project settings, secrets, schema, or data.
- Do not alter Cloudflare environment variables or Production.
- Preserve the current 503 fail-closed behavior until a real API implementation is available.

### Phase 1 — hosted identity and workspace bootstrap

Implement a Supabase Edge Function endpoint group for:

- `GET /api/hosted/session`
- `GET /api/hosted/workspaces`
- `GET /api/hosted/workspaces/{workspace_id}/members`

Requirements:
- Validate the bearer token against Supabase Auth; never accept a caller-supplied user ID as identity.
- Use the caller JWT for user-scoped PostgREST operations so existing RLS remains authoritative.
- Match the exact response shapes and error semantics currently returned by FastAPI.
- Add tests for missing, malformed, expired, and cross-tenant tokens; no service-role access for ordinary reads.
- Route only these implemented paths from the Cloudflare Worker to the Supabase Function. Return an explicit 501/503 for paths not yet migrated; never silently forward them to an unverified origin.

### Phase 2 — workspace CRUD and review control plane

Migrate in small route groups, reusing existing SQL RPCs and RLS policies:
- workspace preferences and channels
- topic queue and trend approvals
- production approvals, approval policy, delegation, and audit events
- job metadata, event history, and studio project JSON

Keep human approval mandatory. A job must not transition into production or publishing merely because a request reached an endpoint.

### Phase 3 — OAuth and secure credentials

- Move OAuth state creation/consumption and credential persistence behind server-side functions.
- Use existing provider-bound OAuth RPCs and encrypted credential storage where possible.
- Keep callback URIs exact and provider registrations unchanged unless separately approved.
- Test PKCE/state replay rejection, tenant binding, token encryption, disconnect, and reconnect.
- Never expose Supabase secret/service-role keys or provider refresh tokens to the browser.

### Phase 4 — local production agent and private publishing

- Keep GPU inference, TTS, FFmpeg, and video rendering on the local Windows/NVIDIA machine.
- Use short-lived, lease-based jobs and idempotent completion reporting.
- Preserve the mandatory human review gate and private-by-default YouTube uploads.
- Do not enable hosted workers or public uploads as part of the API migration.

## Acceptance gates

A phase is not complete until all of the following are true:

1. Route contract tests pass against both the old FastAPI implementation and the new Edge Function implementation.
2. RLS/tenant-isolation tests prove that user A cannot read or mutate user B's workspace.
3. Privileged operations use server-only secrets and narrow allowlisted RPCs.
4. The Cloudflare Worker routes only to a verified Supabase Function path; no arbitrary origin is configured.
5. Preview signup, session retrieval, workspace bootstrap, refresh, logout, and failure states pass real browser tests.
6. No database migration is applied to the live project without explicit approval.
7. No Production deploy, OAuth provider-console change, public publishing, or paid plan is performed without separate explicit approval.

## Official platform references

- Cloudflare FastAPI on Python Workers: https://developers.cloudflare.com/workers/languages/python/packages/fastapi/
- Cloudflare Python standard library and filesystem/threading limitations: https://developers.cloudflare.com/workers/languages/python/stdlib/
- Cloudflare Workers Free limits: https://developers.cloudflare.com/workers/platform/limits/
- Supabase Edge Functions limits: https://supabase.com/docs/guides/functions/limits
- Supabase Edge Functions pricing: https://supabase.com/docs/guides/functions/pricing
- Render Free instance limitations: https://render.com/docs/free

## Current conclusion

The immediate signup error remains a Cloudflare Worker configuration/runtime issue, not a user password issue. The code-level endpoint exists, but the required Cloudflare environment values have not been verified or changed. Separately, even after public auth config becomes available, the app cannot complete workspace bootstrap until the session/workspace API routes have a real backend. The phased Supabase Edge Function control-plane approach is the lowest-friction free-tier path to prototype, while the current Python API and GPU pipeline remain local until each hosted capability has been migrated and accepted.
