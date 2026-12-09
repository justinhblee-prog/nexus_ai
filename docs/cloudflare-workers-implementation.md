# Cloudflare Workers implementation notes

This document describes the first executable hosting slice. It is deliberately a frontend edge layer, not a Python-runtime migration.

## Repository evidence

The current application is a FastAPI/Python service, not a Node/Vite/Next application:

- `main.py` imports `vercel_entrypoint.py`, which enables hosted-auth mode and exposes `api_server:app`.
- `api_server.py` serves `workspace.html` at `/`, `signup.html` at `/signup` and `/login`, and first-party modules from `/frontend`.
- The workspace and account pages call same-origin `/api/hosted/*` endpoints and use the Supabase browser session.
- `Dockerfile` installs FFmpeg and runs both FastAPI and Streamlit. Compose also defines separate render, upload, trend, and account-deletion workers.
- The Python API includes tenant-scoped authorization, Supabase access, OAuth callbacks, job management, and review/approval workflows. Those are not edge-static responsibilities.

Consequently, the first Cloudflare increment does not attempt to run FastAPI, Streamlit, SQLite, FFmpeg, GPU inference, or the Python workers in a JavaScript Worker.

## Implemented slice

- `scripts/build_cloudflare_assets.py` packages `workspace.html`, `signup.html`, a root `index.html` copy of the workspace shell, and `frontend/` into `dist/cloudflare`.
- The legacy `index.html` operator dashboard, Python source, local databases, media outputs, secrets, and environment files are excluded.
- `cloudflare/worker.js` serves the workspace shell at `/`, the account shell at `/signup` and `/login`, and first-party static assets from the Workers Static Assets binding.
- The Worker forwards `/api`, `/output`, and FastAPI documentation paths to a configured HTTPS API origin. API responses are always marked private/no-store.
- The Worker rejects an explicit cross-origin browser request before forwarding it. For an accepted same-origin browser request, it rewrites the Origin header to the HTTPS upstream origin so the existing FastAPI same-origin check remains effective behind the reverse proxy.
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

Workers Preview URLs are enabled explicitly. Workers Builds creates a stable branch Preview URL that updates on each push, plus immutable deployment URLs; use the stable branch URL for Preview OAuth registration rather than a per-commit URL. The Worker requires the runtime variable `NEXUS_API_ORIGIN` in its Preview environment. Set it to the exact current Vercel Preview origin for the FastAPI service. It is an origin, not a path and not a secret. Do not commit a deployment URL or any secret into `wrangler.jsonc`.

A working Cloudflare-hosted login flow also requires coordinated Preview configuration on the existing FastAPI/Vercel service:

1. Set Preview `NEXUS_HOSTED_APP_URL` to the exact Cloudflare Worker Preview origin so the OAuth state record stores a return URI on the browser origin that owns the Supabase localStorage session.
2. Keep Preview `NEXUS_GOOGLE_OAUTH_REDIRECT_URI` and `NEXUS_TIKTOK_OAUTH_REDIRECT_URI` pointed at their existing Vercel API callback URLs. The current API stores the provider callback URI and the initiating app return URI separately in the one-time Supabase OAuth state record. The provider returns to Vercel; after state validation and token persistence, the callback redirects the browser to the stored Cloudflare `NEXUS_HOSTED_APP_URL`.
3. No Google or TikTok console callback URI change is required for this proxy arrangement, provided the existing Vercel callback URIs remain registered and unchanged.
4. Keep `NEXUS_HOSTED_APP_URL` change Preview-only. Do not alter Production app URLs or provider callback settings.

The OAuth callback does not need to pass through the Worker: the existing FastAPI callback consumes the one-time state from Supabase and redirects to the app return URI stored at flow initiation. Leaving Preview `NEXUS_HOSTED_APP_URL` pointed at Vercel would send the browser back to Vercel, where the Cloudflare-origin Supabase browser session is not available.

The Worker validates the browser Origin against the incoming Worker origin and rewrites it to the API origin only after that check. This preserves the API's existing same-origin mutation guard without requiring wildcard CORS. Do not remove this check or strip Origin without validation.

## Explicit non-goals

- No DNS/custom-domain change.
- No Production deploy or Vercel shutdown.
- No Supabase migration, schema change, or service-role key in the Worker.
- No moving FastAPI, OAuth secrets, Python collectors, SQLite, FFmpeg, GPU inference, render/upload workers, or long-running jobs to Workers.
- No automatic public publishing; human approval and private-by-default upload policy remain unchanged.
- No paid Cloudflare feature or plan upgrade.
