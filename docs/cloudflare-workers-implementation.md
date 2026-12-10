# Cloudflare Workers implementation notes

This document describes the Cloudflare frontend/edge slice and its boundary with the platform-neutral Python API. It does not claim that the full hosted application is deployed or that the Python runtime has been selected.

## Repository runtime boundary

- **main.py** is the platform-neutral ASGI entrypoint for the authenticated hosted workspace. It forces **NEXUS_HOSTED_AUTH_ENABLED=true** before importing **api_server:app**.
- **Dockerfile.api** packages the CPU-only FastAPI service and starts **main:app**. GPU inference, FFmpeg rendering, and local production workers remain outside this container.
- **app.py** remains the local Streamlit application; the hosted ASGI entrypoint does not replace it.
- The Python API owns tenant authorization, Supabase access, OAuth state/callback handling, job management, and review/approval workflows. Those are not static asset or edge responsibilities.
- Cloudflare Workers Free serves static assets and lightweight JavaScript edge logic. It is not a drop-in runtime for the current Python API, SQLite workflows, background workers, FFmpeg, or GPU inference.

## Implemented Cloudflare slice

- **scripts/build_cloudflare_assets.py** packages **workspace.html**, **signup.html**, a root workspace shell, and **frontend/** into **dist/cloudflare**.
- The legacy operator dashboard, Python source, local databases, media outputs, secrets, and environment files are excluded.
- **cloudflare/worker.js** serves the workspace/account shells and first-party static assets.
- The Worker forwards **/api**, **/output**, and FastAPI documentation paths to an environment-configured HTTPS API origin. OAuth connect/callback paths may use a separately configured OAuth API origin.
- The Worker validates browser Origin before rewriting it to the selected upstream, forwards the Supabase bearer token, strips cross-origin browser cookies and upstream Set-Cookie headers, and marks API responses private/no-store.
- Missing, malformed, non-HTTPS, path-bearing, or same-host API origins fail closed with HTTP 503. **/_nexus/edge-health** returns only non-secret booleans for API/OAuth origin presence and hosted-auth readiness; it never returns configured origin strings, Supabase URLs, or keys. Hosted-auth readiness uses the same validation as **/api/hosted/auth-config**.
- **/api/hosted/auth-config** is a public configuration endpoint, not a session or workspace API. It returns HTTP 503 unless **NEXUS_HOSTED_AUTH_ENABLED=true**, a valid HTTPS **NEXUS_SUPABASE_URL**, and a safe Supabase publishable/legacy anon key are configured on that Worker environment. A successful response only enables the browser to initialize Supabase Auth; it does not prove that the Python API routes are available.
- Node tests cover static routing, API/OAuth proxy routing, bearer-token forwarding, cookie stripping, same-origin enforcement, fail-closed configuration, and cache headers.

## Runtime configuration

The repository intentionally contains **no hardcoded API host**. **wrangler.jsonc** does not set **NEXUS_API_ORIGIN** or **NEXUS_OAUTH_API_ORIGIN** by default. Configure those as environment-specific Cloudflare Worker variables only after a non-Vercel Python API host has been selected and passed its acceptance tests.

- **NEXUS_API_ORIGIN**: root HTTPS origin for the hosted FastAPI service.
- **NEXUS_OAUTH_API_ORIGIN**: root HTTPS origin for the service that owns the configured Google/TikTok OAuth credentials and callbacks. It may be the same API host once OAuth configuration is safely consolidated.
- **NEXUS_HOSTED_APP_URL**: set on the Python API runtime to the exact Cloudflare application origin (scheme + host only) so OAuth state and callback return destinations match the browser origin.
- Keep Preview and Production variables isolated. Do not copy secrets into wrangler.jsonc, source control, build logs, or browser bundles.
- Until both API origins are configured to a verified non-Vercel service, Worker API routes intentionally return 503. A successful static asset build is not full application acceptance.

## OAuth acceptance boundary

A real provider round trip requires the Python API to own the registered callback URI, validate one-time OAuth state, persist credentials safely, and redirect to the Cloudflare origin recorded at initiation.

- Verify that the chosen Python host has the existing OAuth client credentials and secure token/state storage.
- Verify that its configured callback URI exactly matches an already registered provider redirect URI.
- Set **NEXUS_HOSTED_APP_URL** to the exact Cloudflare Preview origin on the Python API runtime.
- Exercise connect, callback, state consumption, failure return, and Supabase browser-session continuity in an isolated Preview.
- Do not change Google/TikTok provider-console callback registrations or Production URLs without separate explicit approval. If the existing callback cannot safely be used from an isolated Preview, record OAuth acceptance as blocked.

## Build and deployment boundary

- Cloudflare Workers Builds settings are managed in the Cloudflare dashboard.
- Repository CI builds the static bundle, runs Worker tests, and runs Wrangler dry-run validation. It has no Cloudflare deployment token and cannot deploy.
- A Preview build or static asset response does not prove that a Python API host, OAuth callback, database, or render worker is operational.
- No Production deploy, DNS change, provider-console change, database migration, paid service, or public publishing is authorized by this implementation note.

## Remaining gates

1. Select and validate a free/local-first Python runtime; no provider is selected by this document.
2. Pass ARM64 container build and backend test suite.
3. Verify Supabase JWT/RLS, workspace isolation, OAuth state/callback, persistent storage, restart recovery, and scheduler behavior.
4. Verify authenticated outbound job polling to the local Windows/NVIDIA render engine; never expose its management port.
5. Configure Cloudflare Preview API origins and run real authenticated browser acceptance.
6. Keep human approval mandatory and YouTube publishing private by default.
