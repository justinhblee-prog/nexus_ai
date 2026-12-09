# Cloudflare Workers implementation notes

This document describes the first executable hosting slice. It is deliberately a frontend edge layer, not a Python-runtime migration.

## Repository evidence

The current application is a FastAPI/Python service, not a Node/Vite/Next application:

- `main.py` imports `vercel_entrypoint.py`, which enables hosted-auth mode and exposes `api_server:app`.
- `api_server.py` serves `workspace.html` at `/`, `signup.html` at `/signup` and `/login`, and first-party modules from `/frontend`.
- The workspace and account pages call same-origin `/api/hosted/*` endpoints and use the Supabase browser session.
- `Dockerfile` installs FFmpeg and runs both FastAPI and Streamlit. Compose also defines separate render, upload, trend, and account-deletion workers. A separate CPU-only `Dockerfile.api` now packages only the FastAPI service for ARM64-host compatibility evaluation; it does not replace the local NVIDIA render worker.
- The Python API includes tenant-scoped authorization, Supabase access, OAuth callbacks, job management, and review/approval workflows. Those are not edge-static responsibilities.

Consequently, the first Cloudflare increment does not attempt to run FastAPI, Streamlit, SQLite, FFmpeg, GPU inference, or the Python workers in a JavaScript Worker.

## Implemented slice

- `scripts/build_cloudflare_assets.py` packages `workspace.html`, `signup.html`, a root `index.html` copy of the workspace shell, and `frontend/` into `dist/cloudflare`.
- The legacy `index.html` operator dashboard, Python source, local databases, media outputs, secrets, and environment files are excluded.
- `cloudflare/worker.js` serves the workspace shell at `/`, the account shell at `/signup` and `/login`, and first-party static assets from the Workers Static Assets binding.
- The Worker forwards `/api`, `/output`, and FastAPI documentation paths to a configured HTTPS API origin. API responses are always marked private/no-store.
- The Worker rejects an explicit cross-origin browser request before forwarding it. For an accepted same-origin browser request, it rewrites the Origin header to the HTTPS upstream origin so the existing FastAPI same-origin check remains effective behind the reverse proxy. It forwards the Supabase bearer token but strips browser Cookie headers and upstream Set-Cookie responses; hosted authentication uses the Supabase browser session plus bearer tokens, not Vercel-origin session cookies.
- The upstream origin must be a root HTTPS origin, cannot contain credentials/path/query/fragment, and cannot equal the public Worker host. Missing or invalid configuration fails closed with HTTP 503.
- `/_nexus/edge-health` reports only whether an API origin is configured; it never returns the origin value.
- Node tests cover static route mapping, bearer token forwarding, body/method/query preservation, no-store behavior, same-origin mutation forwarding, cross-origin rejection, invalid upstream rejection, and health output.
- `wrangler.jsonc` uses Workers Static Assets with the default asset-first routing; no global `run_worker_first` override is set. `wrangler` is pinned in `package.json`.
- A GitHub Actions validation workflow builds the static bundle, runs the Worker tests, and runs Wrangler's dry-run bundle validation. It has no Cloudflare token and cannot deploy.

## Workers Builds settings

For a Cloudflare Workers Git integration, use these settings only after the account connection is available:

| Setting | Value |
|---|---|
| Repository | `justinhblee-prog/nexus_ai` |
| Root directory | repository root |
| Production branch | `main` (do not set a feature branch as production) |
| Build command | `npm run build:cloudflare` |
| Deploy command | `npx wrangler deploy` |
| Preview command | `npx wrangler preview` |
| Preview builds | enabled |
| Production deployment | keep disabled/unpromoted until separately approved |

Workers Builds settings live in Cloudflare, not in Wrangler configuration. A Preview command creates a Preview URL without promoting the Worker to production. Do not replace it with `wrangler versions upload` if branch-isolated Preview resources are required.

## Runtime configuration and OAuth dependency

Workers Preview URLs are enabled explicitly. Workers Builds creates a stable branch Preview URL that updates on each push, plus immutable deployment URLs; use the stable branch URL for Preview OAuth registration rather than a per-commit URL. The Worker requires `NEXUS_API_ORIGIN` and `NEXUS_OAUTH_API_ORIGIN` only in the Wrangler `previews.vars` block. They are set to the verified stable Vercel Preview branch aliases for the Global Intelligence API and the existing OAuth-enabled onboarding API, respectively. These are public HTTPS origins, not secrets. The top-level Production configuration deliberately defines neither variable, so an accidental Production deployment fails closed rather than proxying to Preview services. The branch aliases update when Vercel publishes a newer READY deployment for their branches.

The Vercel environment inventory confirms the Global Intelligence branch has hosted Supabase auth settings but does not have the Google/TikTok OAuth credentials, while the onboarding branch has the existing OAuth callback configuration. The separate OAuth origin reuses that existing callback runtime without copying client secrets to another branch or changing provider-console callback registrations.

A working Cloudflare-hosted login flow also requires coordinated Preview configuration on the existing FastAPI/Vercel service:

1. Set Preview `NEXUS_HOSTED_APP_URL` on the OAuth-enabled onboarding Vercel branch to the exact Cloudflare Worker Preview origin so the OAuth state record stores a return URI on the browser origin that owns the Supabase localStorage session.
2. Set Cloudflare Preview `NEXUS_OAUTH_API_ORIGIN` to that existing onboarding Vercel Preview origin. The Worker routes only YouTube/TikTok connect initiation (and optional callback proxy paths) there. All other API traffic uses `NEXUS_API_ORIGIN`, the Global Intelligence Vercel Preview origin.
3. Keep Preview `NEXUS_GOOGLE_OAUTH_REDIRECT_URI` and `NEXUS_TIKTOK_OAUTH_REDIRECT_URI` pointed at their existing onboarding Vercel callback URLs. The provider returns to that callback runtime; after state validation and token persistence, the callback redirects the browser to the Cloudflare `NEXUS_HOSTED_APP_URL` stored at initiation.
4. No Google or TikTok console callback URI change is required; existing registered callback URIs remain unchanged. Do not copy OAuth client secrets into the Global Intelligence branch.
5. Keep `NEXUS_HOSTED_APP_URL` change Preview-only. Do not alter Production app URLs or provider callback settings.

The OAuth callback normally remains on the existing Vercel onboarding callback URL and does not need to pass through the Worker. Its API origin is kept separate because that branch already owns the configured OAuth credentials and callback URIs. The callback consumes the one-time state from Supabase and redirects to the Cloudflare app return URI stored at flow initiation. Leaving Preview `NEXUS_HOSTED_APP_URL` pointed at Vercel would send the browser back to Vercel, where the Cloudflare-origin Supabase browser session is not available. The current onboarding branch Preview variable is confirmed to point at `https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app`; it must be changed to the stable Cloudflare Worker Preview origin only after that origin exists, followed by a fresh Preview deployment. Do not change it before the Cloudflare Preview URL is known.

The Worker validates the browser Origin against the incoming Worker origin and rewrites it to the API origin only after that check. This preserves the API's existing same-origin mutation guard without requiring wildcard CORS. Do not remove this check or strip Origin without validation.

## Current Preview freshness gate

The configured stable Global Intelligence Vercel alias is `neural-network-git-feat-nexus-global-in-0606f9-justinhblee-9540.vercel.app`. Its latest confirmed READY deployment is commit `962f38a50f3c60dbb90b1cb7ee3fc8b69e00ba66`, while Global Intelligence PR #143 is currently at `b2ab351f40bb10c4529975e417ef50fa655ec8cd`. The alias will follow a newer successful Vercel deployment, but until then the Cloudflare Preview would call a backend older than the frontend and must not be treated as final end-to-end acceptance.

The OAuth onboarding alias has a READY deployment at commit `4642c34c721e478d47def5f8d03dfeb56183a219` and its Preview branch contains the existing Google/TikTok OAuth credentials and callback configuration. Its `NEXUS_HOSTED_APP_URL` is currently the onboarding Vercel alias (not Cloudflare). Do not update it until a stable Cloudflare Worker Preview URL exists.

A read-only Preview smoke check against the current Global Intelligence deployment confirmed `/api/hosted/auth-config` returns 200 and `/api/session/status` returns 200. An unauthenticated request to `/api/hosted/workspaces` returns 401 (`Valid Supabase bearer token required`), as expected. The old unscoped `/api/overview` and `/api/health` routes return 503 (`Hosted tenant-scoped API is not enabled for this route yet`) by design while hosted-auth mode is enabled; these are not valid hosted-app health checks. The actual dashboard uses workspace-scoped routes such as `/api/hosted/workspaces/{workspace_id}/intelligence` and requires a valid Supabase bearer token. A full authenticated end-to-end check still needs a real browser session on the Cloudflare Preview.

The Vercel deployment API currently rejects new deployment requests with HTTP 402 because the free daily deployment allowance has exceeded 100; the response requests a 24-hour wait. A Vercel Preview deployment was not created for PR #143's latest head. No paid upgrade was made or authorized.


## Explicit non-goals

- No DNS/custom-domain change.
- No Production deploy or Vercel shutdown.
- No Supabase migration, schema change, or service-role key in the Worker.
- No moving FastAPI, OAuth secrets, Python collectors, SQLite, FFmpeg, GPU inference, render/upload workers, or long-running jobs to Workers. The separate ARM64 API image is a candidate for a Python-capable VM only; its build is validated independently and does not deploy.
- No automatic public publishing; human approval and private-by-default upload policy remain unchanged.
- No paid Cloudflare feature or plan upgrade.
