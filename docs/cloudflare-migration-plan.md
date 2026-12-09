# NEXUS STUDIO PRO — Cloudflare Migration Plan

**Status:** preparation only; no Cloudflare account connection, deployment, DNS change, production cutover, or paid service activation has occurred.
**Repository:** `justinhblee-prog/nexus_ai`
**Preparation baseline:** Global Intelligence PR #143 head `b2ab351f40bb10c4529975e417ef50fa655ec8cd`
**Decision:** Cloudflare is the target hosting platform; Vercel remains the existing fallback until Cloudflare Preview is verified and a separate cutover is approved.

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

## 3. Phased migration

### Phase A — repository compatibility audit (no external side effects)

- Inspect application entry points, package/build manifests, Python service startup, route ownership, OAuth callback URLs, static asset paths, and environment-variable inventory.
- Classify routes as static frontend, edge-safe request handling, Python API, OAuth callback, webhook, streaming/media, or long-running job.
- Identify edge-incompatible assumptions: filesystem writes, SQLite access, subprocess/FFmpeg, GPU/model execution, long-lived tasks, Python-only dependencies, and local network access.
- Record current Vercel Preview behavior as a fallback baseline; a stale Preview is not validation of a newer commit.
- Produce an explicit route/runtime compatibility matrix before adding deployment configuration.

### Phase B — isolated Cloudflare Preview

- Connect Cloudflare to GitHub with repository access restricted to `justinhblee-prog/nexus_ai`.
- Create a non-production Workers project from the audited build configuration.
- Use branch/PR Preview deployments only. Keep Production deployment disabled or unpromoted.
- Add only minimum Preview environment variables. Enter secrets through Cloudflare's secret interface; never commit them or copy them into logs.
- Keep Supabase URLs, auth settings, OAuth redirect configuration, and API origins environment-specific. Do not silently redirect the existing production OAuth callback.
- Add health/build checks and document rollback to the existing Vercel Preview.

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

- Compare Cloudflare Preview against the current Vercel fallback on the same application commit.
- Confirm OAuth redirect URI registration, callback behavior, cookie domain/samesite settings, API origins, webhook URLs, and cache bypass rules.
- Prepare a reversible DNS/route switch with a documented rollback.
- Switch production traffic only after explicit user approval.
- Retain Vercel fallback until post-cutover monitoring and rollback window are complete.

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
- [ ] Cloudflare GitHub authorization is restricted to `justinhblee-prog/nexus_ai`.
- [ ] Workers Preview deploys from the intended branch and exact commit.
- [ ] All Phase C acceptance checks pass with recorded evidence.
- [ ] Free-tier usage and limits are checked against the actual account.
- [ ] Rollback path to Vercel is tested/documented.
- [ ] User explicitly approves production cutover.

## 7. Official references

- Workers: https://developers.cloudflare.com/workers/
- Workers Builds: https://developers.cloudflare.com/workers/ci-cd/builds/
- Static Assets: https://developers.cloudflare.com/workers/static-assets/
- Pages Git integration: https://developers.cloudflare.com/pages/configuration/git-integration/
- Workers pricing and limits: https://developers.cloudflare.com/workers/platform/pricing/
- Pages limits: https://developers.cloudflare.com/pages/platform/limits/

---
**Current state:** planning artifact on a separate documentation branch; no application runtime change or deployment.
