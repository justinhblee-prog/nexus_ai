# NEXUS STUDIO PRO — Cloudflare Migration Plan

**Status (2026-12-09):** Cloudflare account connection and GitHub App authorization for `justinhblee-prog/nexus_ai` are complete. A Worker named `nexus-ai` exists, but no verified branch-isolated Preview deployment, DNS change, production cutover, or paid service activation has occurred.
**Repository:** `justinhblee-prog/nexus_ai`
**Preparation baseline:** Global Intelligence PR #143 head `b2ab351f40bb10c4529975e417ef50fa655ec8cd`
**Decision:** Cloudflare is the target hosting platform; Vercel is excluded from the target and runtime architecture. The Cloudflare Worker has no hardcoded API origin; API routes fail closed until a verified Python/API runtime is configured. No production cutover is approved.

## 1. Target architecture

| Concern | Target | Migration boundary |
|---|---|---|
| Source of truth | GitHub `nexus_ai` | Never use the retired `shorts` repository |
| Frontend hosting and Preview | Cloudflare Workers with Static Assets / Workers Builds | Prefer Workers for a new Git-connected full-stack app; choose Pages only if the actual build/runtime proves it is the lower-risk fit |
| Existing application API | Keep the current Python service/runtime initially | Do not port Python business logic to Workers as part of frontend hosting migration |
| Data and authentication | Existing Supabase project | No auth provider, schema, RLS, or database migration in this phase |
| Trend collection and analysis | Existing Python collector/worker | Keep provider adapters, SQLite processing, identity review, and scheduled collection outside the edge frontend |
| Video and voice pipeline | Existing Python/media engine | Keep GPU, FFmpeg, model, and rendering workloads on their current supported runtime |
| DNS and public domain | Existing routing until approved cutover | No DNS mutation during Preview validation |

## 2. Workers first, Pages as compatibility fallback

Cloudflare's current guidance favors Workers for new Git-connected static and full-stack projects. Workers Builds can connect to GitHub and produce branch/PR deployments; Static Assets can serve the frontend while a Worker handles only edge-compatible routes.

Pages remains a valid fallback for a purely static build or where repository framework compatibility makes it materially simpler. A Pages Git-integrated project cannot later be converted to Direct Upload, so the deployment mode must be chosen deliberately.

Do not select a framework preset, build command, output directory, compatibility date, or runtime binding until the repository's actual manifests, scripts, routing, and server entry points have been inspected.

## 2A. Verified Cloudflare account state (2026-12-09)

- GitHub App authorization is restricted to the single repository `justinhblee-prog/nexus_ai`.
- Cloudflare Worker `nexus-ai` is connected to that repository; the configured Production branch is `main`.
- The supplied Cloudflare build log (build `4ae562dc-f14c-4cc2-86ef-2883afe3bb82`, 2026-12-09) confirms dependency installation succeeded, then the Production build executed `npx wrangler preview` directly and failed because `./dist/cloudflare` did not exist. The log contains no execution of `npm run build:cloudflare`; therefore the static asset packaging step was skipped in that run. This is a confirmed build-command sequencing/configuration failure, not a dependency-installation failure. The Production Deploy command must be `npx wrangler deploy`; the Preview command must be `npx wrangler preview`; and the separate Workers Builds Build command must run `npm run build:cloudflare` before either command.
- The repository CI validates the bundle and Wrangler configuration with `wrangler deploy --dry-run`; this does not create a Cloudflare deployment.
- The current `wrangler.jsonc` declares the Static Assets directory (`./dist/cloudflare`) but **does not declare a `build.command` hook**. `package.json` provides `build:cloudflare` (`python scripts/build_cloudflare_assets.py`), and `preview:cloudflare` (`npm run build:cloudflare && wrangler preview`). GitHub Actions explicitly runs the asset script before `wrangler deploy --dry-run`; this proves repository compatibility only and does not configure Workers Builds. Configure the Workers Builds commands independently: Build command `npm run build:cloudflare`; Production Deploy command `npx wrangler deploy`; Preview command `npx wrangler preview`. Do not put `npx wrangler preview` in the Production Deploy command. Confirm the next branch Preview is tied to the intended branch and commit before treating it as operational.
- An earlier dashboard deployment attempt failed. Later dashboard inspection showed no Preview build for branch `docs/cloudflare-migration-plan-20261209` at commit `1925e2f1e29f4f326370689052cf6207a3453ae9`. Therefore a live Cloudflare Preview URL and end-to-end application validation are still outstanding.
- Dashboard Preview settings and the one-time legacy-to-Worker-Previews transition have not been verified as completed. Do not initiate that irreversible transition without separate explicit approval.
- **Owner action required for a real branch Preview:** in Cloudflare Dashboard → Workers & Pages → `nexus-ai` → Settings → Build, set Build command to `npm run build:cloudflare`, Production Deploy command to `npx wrangler deploy`, and Preview command to `npx wrangler preview`; enable Preview builds for non-production branches. Keep Production branch `main`; do not push or promote to it. This setting lives in Workers Builds and cannot be supplied by `wrangler.jsonc`. At this revision, `wrangler.jsonc` has no Wrangler `build.command` fallback. Cloudflare Workers Builds and Wrangler custom builds are separate; do not assume one configures the other. No dashboard setting was changed from this repository workflow.
- The dashboard showed version URLs, but a version URL is not proof of a branch-isolated Preview. Treat them as version URLs unless a Preview deployment tied to the intended branch and commit is confirmed.
- The repository no longer hardcodes an API Preview origin. Worker API routes remain unavailable until a verified non-Vercel Python/API runtime is configured. No DNS, Production route, OAuth provider callback, or billing setting has been changed.

## 3. Phased migration

### Phase A — repository compatibility audit (no external side effects)

- Inspect application entry points, package/build manifests, Python service startup, route ownership, OAuth callback URLs, static asset paths, and environment-variable inventory.
- Classify routes as static frontend, edge-safe request handling, Python API, OAuth callback, webhook, streaming/media, or long-running job.
- Identify edge-incompatible assumptions: filesystem writes, SQLite access, subprocess/FFmpeg, GPU/model execution, long-lived tasks, Python-only dependencies, and local network access.
- If needed, record the temporary bridge behavior only as a migration diagnostic; a stale Preview is not validation of a newer commit.
- Produce an explicit route/runtime compatibility matrix before adding deployment configuration.

### Phase B — isolated Cloudflare Preview

- Connect Cloudflare to GitHub with repository access restricted to `justinhblee-prog/nexus_ai`.
- Create a non-production Workers project from the audited build configuration.
- Use branch/PR Preview deployments only. Keep Production deployment disabled or unpromoted.
- Add only minimum Preview environment variables. Enter secrets through Cloudflare's secret interface; never commit them or copy them into logs.
- Keep Supabase URLs, auth settings, OAuth redirect configuration, and API origins environment-specific. Do not silently redirect the existing production OAuth callback.
- Add health/build checks and document rollback to the last approved Cloudflare Preview release; do not make Vercel a rollback dependency.

### Phase C — end-to-end acceptance

1. Sign-up, login, session refresh, logout, and Google OAuth start/callback/state handling.
2. Dashboard loads real Global Intelligence data; no fabricated market values and no null-to-zero coercion.
3. Map, market selection, source evidence, history replay, and reduced-motion behavior.
4. Trend selection follows the existing approval boundary: pending approval stays in Operations; only approved context enters Studio.
5. AI Content Studio, Review, Publishing, Analytics, and Operations navigation and API calls.
6. Supabase RLS and workspace membership under owner/admin/editor/member roles.
7. Existing Python API and engine remain reachable; create/approve/render flows do not depend on Workers filesystem or CPU execution.
8. Upload remains private by default; human approval remains mandatory; no automatic public publishing.
9. CORS, cookies, CSRF/state validation, HTTPS redirects, cache headers, error handling, and logs contain no tokens or personal secrets.
10. Responsive layout, browser console, network failures, accessibility, and reduced-motion checks.

Acceptance requires real data and actual API responses. A static page render or successful deployment alone is insufficient.

### Phase D — controlled cutover (separate explicit approval required)

- Compare Cloudflare Preview against recorded application behavior and API contract tests on the same application commit; Vercel is not a required comparison target.
- Confirm OAuth redirect URI registration, callback behavior, cookie domain/samesite settings, API origins, webhook URLs, and cache bypass rules.
- Prepare a reversible DNS/route switch with a documented rollback.
- Switch production traffic only after explicit user approval.
- Configure Cloudflare API origins only after the non-Vercel replacement passes acceptance; retain no Vercel runtime bridge.

### Phase E — remove the Vercel runtime dependency (mandatory; Vercel is not a target)

The current Workers implementation is a **frontend/static-asset host plus a lightweight API proxy**. It is not yet independently operable: no non-Vercel Python/API runtime is configured. The repository no longer supplies a Vercel API origin and Worker API routes fail closed until an approved runtime is configured. Do not add Vercel-specific behavior.

- Before commercial Production, move all required FastAPI routes, OAuth callback handling, webhooks, and scheduled backend tasks to a Python-capable runtime whose free allowance, commercial-use terms, persistent storage, availability, and concurrency have been verified.
- Do not assume the Workers Free plan can run the existing FastAPI service, SQLite workflows, Python native dependencies, background threads, FFmpeg, GPU inference, or long-running media jobs.
- Do not select a paid Cloudflare Containers plan or another paid host without explicit approval. A free-tier host that sleeps, has no durable storage, or cannot support required background work is not an acceptable production replacement.
- Do not restore a Vercel Preview bridge. Free Python-host candidates and their operational limits are compared in `docs/python-backend-hosting-options.md`; no provider has been selected.
- The Vercel runtime dependency has been removed from the repository configuration, but full hosting migration is not complete until a non-Vercel Python/API runtime serves all required app routes and callbacks and passes end-to-end acceptance.


## 4. Free-tier guardrails

Verify current plan limits in the Cloudflare dashboard and official documentation before each deployment or service addition. Do not assume a feature is free merely because a basic Workers or Pages tier exists.

- Workers Free has daily request and per-request CPU/memory/subrequest limits; it is suitable for static delivery and lightweight edge work, not NEXUS video rendering or heavy Python processing.
- Pages Free has build-count, concurrency, and build-time limits; static asset delivery and build usage have different accounting from Worker execution.
- Workers Static Assets have file-count and per-file size constraints. Large media artifacts belong in object storage or the existing media pipeline, not bundled into the frontend.
- Account-level limits and feature availability may change. No paid upgrade, add-on, or usage-based service may be enabled without explicit approval.

## 5. Security and operational constraints

- Keep Supabase as the identity/data authority for this migration phase.
- Never expose service-role keys, OAuth client secrets, refresh tokens, or provider credentials to browser bundles.
- Keep OAuth state validation and callback handling server-side.
- Do not cache authenticated workspace/API responses publicly. Cache only versioned static assets unless a route has an explicit safe cache policy.
- Do not move privileged database access into a public Worker without explicit authorization and RLS/security review.
- Keep optional GDELT evidence lookup disabled by default unless separately configured and approved.
- Preserve source provenance, unknown coverage, and non-causal wording in Global Intelligence.
- No scraping expansion, paid API, production deployment, DNS change, migration application, worker activation, or publishing is authorized by this document.

## 6. Completion gates

Cloudflare migration is **not complete** until all are true:

- [ ] Repository runtime/build audit is committed.
- [x] Cloudflare GitHub authorization is restricted to `justinhblee-prog/nexus_ai`.
- [ ] Workers Preview deploys from the intended branch and exact commit.
- [ ] All Phase C acceptance checks pass with recorded evidence.
- [ ] A non-Vercel Python/API runtime is selected and passes auth/RLS, OAuth, API, job, render, and recovery tests.
- [ ] Free-tier usage and limits are checked against the actual account.
- [ ] Rollback path to the previous approved non-Vercel release is tested/documented; Vercel is not the target rollback architecture.
- [ ] User explicitly approves production cutover.

## 7. Official references

- Workers: https://developers.cloudflare.com/workers/
- Workers Builds: https://developers.cloudflare.com/workers/ci-cd/builds/
- Static Assets: https://developers.cloudflare.com/workers/static-assets/
- Pages Git integration: https://developers.cloudflare.com/pages/configuration/git-integration/
- Workers pricing and limits: https://developers.cloudflare.com/workers/platform/pricing/
- Pages limits: https://developers.cloudflare.com/pages/platform/limits/

## 8. Free-tier comparison (official limits checked 2026-12-09)

These are published plan limits, not a guarantee of the connected account's remaining quota or resource availability. Check the account dashboard before enabling builds or runtime services.

| Area | Cloudflare Workers Free + Workers Builds | Cloudflare Pages Free (alternative) | OCI Always Free A1 (Python API candidate) |
|---|---:|---:|---:|
| Main role | Static assets + lightweight edge proxy | Static assets + optional Workers Functions | ARM64 Linux VM for FastAPI and lightweight background services |
| Dynamic requests | 100,000 Worker invocations/day | Pages Functions share Workers quota | No equivalent per-request free allowance; bounded by VM capacity and Always Free eligibility |
| CPU / memory | 10 ms CPU and 128 MB per Worker request | Same Workers limits for Functions | Up to 2 OCPU and 12 GB RAM equivalent for eligible A1 Always Free resources |
| Storage | Static assets; no general-purpose persistent filesystem | Static assets; no general-purpose persistent filesystem | Up to 200 GB total Always Free block volume in the home region, subject to capacity and eligibility |
| Static asset requests | Free and unlimited | Free and unlimited | Served through Cloudflare, not the VM |
| Build minutes | 3,000/month | 500 builds/month, 1 concurrent, 20-minute timeout | No OCI build-minute allowance assumed; use the existing GitHub ARM64 artifact build |
| Build concurrency | 1 | 1 | Not applicable to the VM runtime |
| Deployment/runtime caveat | Free limits apply to Worker execution; not suitable for Python media/GPU jobs | Pages Functions share Workers execution limits | A1 capacity is not guaranteed in every home region; idle-instance reclamation policy applies |
| Billing guardrail | Pause/fail safely at free quota; no auto-upgrade | Pause/fail safely at free quota; no auto-upgrade | Use only resources explicitly marked Always Free; no paid upgrade or non-free shape |

### Practical interpretation for NEXUS

- **Cloudflare Workers is the frontend/edge fit under the free limits:** HTML/CSS/JS assets are served by the static asset router; Worker execution is reserved for lightweight API proxying and edge checks. It is not a place to run trend ingestion, Python business logic, SQLite workflows, video/voice rendering, or GPU inference.
- **The 100,000/day Worker invocation ceiling applies to proxied API calls.** Keep the proxy to one upstream subrequest and minimal request handling. Large media uploads must not pass through this proxy; use the existing local media pipeline or a separately approved direct-to-storage design.
- **Workers Builds have a 3,000-minute monthly allowance and one concurrent build.** The NEXUS asset packaging step is small, but avoid unnecessary branch pushes and builds; verify actual account usage before enabling more build automation.
- **Pages Free is not the chosen implementation.** Its 500-build/month and 20-minute timeout are comparison points only; Workers remain the selected Cloudflare frontend approach.
- **OCI Always Free A1 is the current Python API candidate, not an approved or provisioned host.** The published allowance is up to 2 OCPU, 12 GB RAM equivalent, and 200 GB total block volume in the home region. Capacity may be unavailable; OCI's idle-instance reclamation policy is a material reliability risk for a quiet service. Confirm the actual tenancy's home region, capacity, resource eligibility, and no-charge status before creating anything.
- **Keep GPU inference and rendering on the local Windows/NVIDIA machine.** OCI A1 is CPU-only for this architecture. Use authenticated outbound job polling; never expose the home PC's management port.
- No paid upgrade is authorized. If any Cloudflare or OCI free allowance is unavailable or exceeded, pause the affected feature rather than enabling paid usage.

Official sources:
- Cloudflare Workers limits: https://developers.cloudflare.com/workers/platform/limits/
- Cloudflare Workers static asset billing: https://developers.cloudflare.com/workers/static-assets/billing-and-limitations/
- Cloudflare Workers Builds limits: https://developers.cloudflare.com/workers/ci-cd/builds/limits-and-pricing/
- Cloudflare Pages limits: https://developers.cloudflare.com/pages/platform/limits/
- OCI Always Free resources: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- OCI Free Tier terms and billing: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier.htm

---
**Current state:** planning artifact on a separate documentation branch; no application runtime change or deployment.


## Preview OAuth origin consistency gate

Before exercising hosted sign-in or provider connection flows on a Cloudflare Preview, configure the API Preview environment's `NEXUS_HOSTED_APP_URL` to the exact HTTPS Cloudflare Preview origin (no path, query, or fragment). The hosted API uses this value as the canonical browser origin and as the return destination after YouTube/TikTok OAuth callbacks. The Worker forwards the callback response's `Location` header to the browser, so a stale application-origin value can send the user away from the Preview even when API proxying succeeds.

Acceptance checks:

- Confirm the API Preview's `NEXUS_HOSTED_APP_URL` equals the intended Cloudflare Preview origin; do not copy a Production value into Preview.
- Confirm the provider callback URI stored in the API Preview's OAuth configuration exactly matches an already registered provider redirect URI. Do not change Google/TikTok provider-console settings as part of this check.
- Start OAuth from the Cloudflare Preview and verify the provider returns to the configured callback, the callback response redirects to that same Preview's `/signup`, and the session is visible on the Preview origin that initiated the flow.
- Verify a denied or failed OAuth attempt also returns to the same Preview origin without exposing authorization codes, state, tokens, or secrets in logs.
- If the provider redirect URI cannot be safely exercised in an isolated Preview, mark OAuth end-to-end acceptance as blocked; do not treat the generic Worker proxy test as proof of a real provider round trip.

This is a Preview-only configuration and acceptance gate. It does not authorize changes to Production OAuth callbacks, provider settings, DNS, or public publishing.