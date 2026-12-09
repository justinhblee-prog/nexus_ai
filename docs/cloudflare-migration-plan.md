# NEXUS STUDIO PRO — Cloudflare Migration Plan

**Status (2026-12-09):** Cloudflare account connection and GitHub App authorization for `justinhblee-prog/nexus_ai` are complete. A Worker named `nexus-ai` exists, but no verified branch-isolated Preview deployment, DNS change, production cutover, or paid service activation has occurred.
**Repository:** `justinhblee-prog/nexus_ai`
**Preparation baseline:** Global Intelligence PR #143 head `b2ab351f40bb10c4529975e417ef50fa655ec8cd`
**Decision:** Cloudflare is the target hosting platform and Vercel is excluded from the final NEXUS architecture. The current Vercel API endpoint is a temporary migration bridge only; it must be replaced by a verified non-Vercel Python/API runtime before Cloudflare Preview can be considered independently operable. No production cutover is approved.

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
- The dashboard's Production build command was observed empty and its deploy command was `npx wrangler deploy`. The repository's deterministic asset build command is `npm run build:cloudflare`; this mismatch explains why an earlier dashboard build failed before a static asset bundle was available.
- The repository CI validates the bundle and Wrangler configuration with `wrangler deploy --dry-run`; this does not create a Cloudflare deployment.
- An earlier dashboard deployment attempt failed. Later dashboard inspection showed no Preview build for branch `docs/cloudflare-migration-plan-20261209` at commit `1925e2f1e29f4f326370689052cf6207a3453ae9`. Therefore a live Cloudflare Preview URL and end-to-end application validation are still outstanding.
- Dashboard Preview settings and the one-time legacy-to-Worker-Previews transition have not been verified as completed. Do not initiate that irreversible transition without separate explicit approval.
- The dashboard showed version URLs, but a version URL is not proof of a branch-isolated Preview. Treat them as version URLs unless a Preview deployment tied to the intended branch and commit is confirmed.
- The current Vercel Preview/API is only a temporary migration bridge while the non-Vercel Python/API runtime is built. It is not an approved target or rollback architecture. No DNS, Production route, OAuth provider callback, or billing setting has been changed.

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
- Retain the temporary Vercel bridge only until the non-Vercel replacement passes acceptance; remove the bridge after the replacement's rollback window is complete.

### Phase E — remove the Vercel runtime dependency (mandatory; Vercel is not a target)

The current Workers implementation is a **frontend/static-asset host plus a lightweight API proxy**. It is not yet independently operable: FastAPI endpoints and the existing OAuth callback runtime still execute on a temporary Vercel Preview bridge. This bridge is migration scaffolding only, not an approved hosting choice or fallback for the final architecture. Do not add new product features that depend on Vercel-specific behavior.

- Before commercial Production, move all required FastAPI routes, OAuth callback handling, webhooks, and scheduled backend tasks to a Python-capable runtime whose free allowance, commercial-use terms, persistent storage, availability, and concurrency have been verified.
- Do not assume the Workers Free plan can run the existing FastAPI service, SQLite workflows, Python native dependencies, background threads, FFmpeg, GPU inference, or long-running media jobs.
- Do not select a paid Cloudflare Containers plan or another paid host without explicit approval. A free-tier host that sleeps, has no durable storage, or cannot support required background work is not an acceptable production replacement.
- Keep the existing Vercel Preview bridge only as a short-lived migration aid while implementing and validating a replacement; it is not part of the target architecture and must not be used as the basis for new integrations. Free Python-host candidates and their operational limits are compared in `docs/python-backend-hosting-options.md`; no provider has been selected.
- Full Vercel retirement is complete only when the Cloudflare/approved replacement serves all required app routes and callbacks, and Vercel is no longer a runtime dependency. The current PR does not claim that milestone.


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

These are published plan limits, not a guarantee of the connected account's current remaining quota. Check the dashboard before enabling builds or runtime services.

| Area | Cloudflare Workers Free + Workers Builds | Cloudflare Pages Free (alternative) | Vercel Hobby |
|---|---:|---:|---:|
| Dynamic requests | 100,000 Worker invocations/day | Pages Functions share Workers quota | 1,000,000 Function invocations/month with Fluid Compute; 100,000 on legacy Functions |
| Worker/function CPU | 10 ms CPU per Worker request | Same Workers limits for Functions | Hobby Function duration: 10–60 seconds on legacy Functions; up to 300 seconds with Fluid Compute |
| Memory | 128 MB per Worker | Same Workers limits for Functions | Up to 2 GB per Function; 360 GB-hours provisioned memory/month included with Fluid Compute |
| Subrequests | 50 per Worker request | Same Workers limits for Functions | Different platform accounting |
| Static asset requests | Free and unlimited | Free and unlimited | Up to 1,000,000 Edge Requests/month; 100 GB Fast Data Transfer included |
| Static asset files | 20,000 per Worker version | 20,000 per site | 100 MB static upload limit per CLI deployment |
| Individual static file | 25 MiB | 25 MiB | 100 MB static upload limit applies to deployment payload |
| Build minutes | 3,000/month | 500 builds/month, 1 concurrent, 20-minute timeout | 6,000 build minutes/month, 1 concurrent, 45-minute build timeout |
| Build concurrency | 1 | 1 | 1 |
| Build timeout | 20 minutes | 20 minutes | 45 minutes |
| Deployment/build rate | Build-minute quota | 500 builds/month | 100 deployments/day; 32 builds/hour on Hobby |
| Project/worker count | 100 Workers/account | 100 Pages projects/account | 200 projects/account |

### Practical interpretation for NEXUS

- **Cloudflare Workers is the better static frontend fit under free limits:** the HTML/CSS/JS asset path is served by the static asset router and those requests are free/unlimited. The Worker runs only for unmatched API/proxy/alias/health routes because `run_worker_first` is intentionally omitted.
- **The 100,000/day Worker invocation ceiling still applies to proxied API calls.** The proxy is deliberately lightweight (one upstream subrequest, no rendering, no CPU-heavy parsing); network wait time does not count toward Worker CPU time. It is not a place to run trend ingestion, video/voice rendering, or GPU inference. Cloudflare Free also has a 100 MB incoming request-body limit on Free zones, so large media uploads should use the existing media pipeline or a separately approved direct-to-storage flow rather than being sent through this proxy.
- **Workers Builds have a smaller monthly build-minute allowance than Vercel Hobby**, but the NEXUS asset packaging step is a small file-copy operation. Keep one concurrent build and avoid unnecessary branch pushes; verify actual usage in the account.
- **Pages Free is not the chosen implementation.** Its 500-build/month and 20-minute timeout are useful comparison points, but Workers are the current Cloudflare recommendation for new Git-connected full-stack apps.
- **Vercel Hobby is restricted to personal, non-commercial use** in Vercel's plan documentation. If NEXUS is operated as a commercial SaaS, Hobby is not the correct long-term plan even if its technical quotas appear sufficient.
- Vercel's Hobby Function invocation allowance depends on Fluid Compute: 1M/month with Fluid Compute, but 100K/month on legacy Functions. Its published Hobby build limits are 6,000 build minutes/month, one concurrent build, 45-minute timeout, and 100 deployments/day. Vercel's Hobby plan is restricted to personal/non-commercial use; NEXUS's intended commercial SaaS operation would require a plan that permits commercial use. The account-specific build-rate-limit gate has already blocked the current Preview check and is separate from the published generic plan quotas.
- No paid upgrade is authorized. If any Cloudflare Free quota is exceeded, the feature should fail safely or pause; do not auto-upgrade or enable paid usage.

Official sources:
- Cloudflare Workers limits: https://developers.cloudflare.com/workers/platform/limits/
- Cloudflare Workers static asset billing: https://developers.cloudflare.com/workers/static-assets/billing-and-limitations/
- Cloudflare Workers Builds limits: https://developers.cloudflare.com/workers/ci-cd/builds/limits-and-pricing/
- Cloudflare Pages limits: https://developers.cloudflare.com/pages/platform/limits/
- Vercel limits: https://vercel.com/docs/limits
- Vercel Hobby plan and non-commercial restriction: https://vercel.com/docs/plans/hobby


---
**Current state:** planning artifact on a separate documentation branch; no application runtime change or deployment.


## Preview OAuth origin consistency gate

Before exercising hosted sign-in or provider connection flows on a Cloudflare Preview, configure the API Preview environment's `NEXUS_HOSTED_APP_URL` to the exact HTTPS Cloudflare Preview origin (no path, query, or fragment). The hosted API uses this value as the canonical browser origin and as the return destination after YouTube/TikTok OAuth callbacks. The Worker forwards the callback response's `Location` header to the browser, so a stale Vercel or Production value can send the user away from the Preview even when API proxying succeeds.

Acceptance checks:

- Confirm the API Preview's `NEXUS_HOSTED_APP_URL` equals the intended Cloudflare Preview origin; do not copy a Production value into Preview.
- Confirm the provider callback URI stored in the API Preview's OAuth configuration exactly matches an already registered provider redirect URI. Do not change Google/TikTok provider-console settings as part of this check.
- Start OAuth from the Cloudflare Preview and verify the provider returns to the configured callback, the callback response redirects to that same Preview's `/signup`, and the session is visible on the Preview origin that initiated the flow.
- Verify a denied or failed OAuth attempt also returns to the same Preview origin without exposing authorization codes, state, tokens, or secrets in logs.
- If the provider redirect URI cannot be safely exercised in an isolated Preview, mark OAuth end-to-end acceptance as blocked; do not treat the generic Worker proxy test as proof of a real provider round trip.

This is a Preview-only configuration and acceptance gate. It does not authorize changes to Production OAuth callbacks, provider settings, DNS, or public publishing.
