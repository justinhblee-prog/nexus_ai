# Hosted runtime environment contract (OCI candidate; not deployed)

This document records the environment contract derived from the current hosted API, OAuth, token-vault, and trend-worker code. It contains variable names and safe defaults only; **never commit real values**.

## 1. Python API container

| Variable | Required | Contract |
|---|---:|---|
| `NEXUS_HOSTED_AUTH_ENABLED` | Yes | Set to `true`. The Docker image defaults this on; keep it explicit in the deployment environment. |
| `NEXUS_SUPABASE_URL` | Yes | HTTPS Supabase project URL, without a trailing path. |
| `NEXUS_SUPABASE_PUBLISHABLE_KEY` | Yes | Browser-safe Supabase publishable key. Must not be a service-role or `sb_secret_*` key. |
| `NEXUS_SUPABASE_SECRET_KEY` | Yes | Server-only Supabase `sb_secret_*` key. The legacy `NEXUS_SUPABASE_SERVICE_ROLE_KEY` is accepted only for backward compatibility. Prefer the opaque secret key. Never send this to the browser or Cloudflare. |
| `NEXUS_SUPABASE_JWT_ISSUER` | Optional | Defaults to `<NEXUS_SUPABASE_URL>/auth/v1`. Must be HTTPS. |
| `NEXUS_SUPABASE_JWKS_URL` | Optional | Defaults to `<issuer>/.well-known/jwks.json`. Must be HTTPS. |
| `NEXUS_SUPABASE_JWT_AUDIENCE` | Optional | Defaults to `authenticated`. |
| `NEXUS_HOSTED_APP_URL` | Yes | Exact HTTPS Cloudflare app origin only; no path, query, or fragment. This is the canonical browser origin. |
| `NEXUS_GOOGLE_OAUTH_CLIENT_ID` | YouTube connect | Existing Google OAuth Web client ID. |
| `NEXUS_GOOGLE_OAUTH_CLIENT_SECRET` | YouTube connect | Existing Google OAuth Web client secret; server-side only. |
| `NEXUS_GOOGLE_OAUTH_REDIRECT_URI` | YouTube connect | Exact HTTPS callback URL on the public Cloudflare app origin: `<NEXUS_HOSTED_APP_URL>/api/hosted/youtube/callback`. Cloudflare proxies this path to the Python API. It must exactly match the already registered Google callback; do not change provider settings as part of this runbook. |
| `NEXUS_TOKEN_ENCRYPTION_KEYS_JSON` | YouTube token persistence | Recommended versioned JSON keyring, e.g. `{"v1":"<base64url-encoded-32-byte-key>"}`. Store only in the server secret manager. |
| `NEXUS_TOKEN_ENCRYPTION_KEY_VERSION` | With keyring | Defaults to `v1`; must name an existing keyring entry. |
| `NEXUS_TOKEN_ENCRYPTION_KEY` | Alternative | Single-key fallback when no keyring is configured. Must decode to exactly 32 bytes. Prefer a versioned keyring for rotation. |
| `NEXUS_CORS_ALLOWED_ORIGINS` | Optional | Comma-separated exact HTTPS origins. The configured hosted app origin is already added automatically; do not use wildcards. |
| `NEXUS_TREND_ON_DEMAND_ENABLED` | Optional | Leave `false` initially. If enabled later, the code performs read-only public-feed fallback for markets without fresh shared signals; it is not a scheduled collector. |

The API image runs as UID/GID `10001:10001`, listens on port `8503`, and exposes `/healthz` for process liveness. Hosted startup intentionally skips local SQLite initialization, local queue workers, and the local radar scheduler. Do not mount the trend-worker SQLite volume into the API container.

## 2. Trend-worker container

| Variable | Required | Contract |
|---|---:|---|
| `NEXUS_HOSTED_AUTH_ENABLED` | Image default | The image sets this to `true`; the worker does not serve browser/API traffic. |
| `NEXUS_SUPABASE_URL` | Yes | Same HTTPS project URL as the API. |
| `NEXUS_SUPABASE_SECRET_KEY` | Yes | Same server-only Supabase secret key; never expose it to the browser. |
| `NEXUS_TREND_RADAR_DB_PATH` | Yes | Absolute path on the mounted persistent volume, currently `/var/lib/nexus/data/studio_data.db`. Startup refuses a missing/non-mounted/unwritable parent directory. |
| `NEXUS_TREND_WORKER_ENABLED` | Yes | Keep `false` until all worker acceptance gates and a separate enablement approval are complete. |
| `NEXUS_TREND_WORKER_POLL_SECONDS` | Optional | Defaults to 21600 seconds; code clamps the interval to 3600–86400 seconds. |

Only one worker may use the SQLite database. Run the worker as UID/GID `10001:10001`; the mounted directory must be writable by that identity. Keep the database, WAL, and SHM files on the same persistent block volume.

## 3. Cloudflare Worker variables

| Variable | Required to serve API | Contract |
|---|---:|---|
| `NEXUS_API_ORIGIN` | Yes | HTTPS origin of the reviewed Python API service, with no path/query/fragment. |
| `NEXUS_OAUTH_API_ORIGIN` | Yes for OAuth | HTTPS origin of the reviewed Python API service, with no path/query/fragment. Keep separate so OAuth routing can be independently fail-closed. |

These are origin URLs, not credentials. Until a non-Vercel API origin has passed acceptance, leave both unset: API requests must return 503 rather than route to an unverified or retired service. Do not place Supabase keys, Google client secrets, or token-encryption keys in Cloudflare variables.

## 4. Initial deployment posture

- YouTube is the only provider in the initial acceptance scope. Keep TikTok credentials and inbox-upload flags unset; do not change provider-console configuration.
- Keep `NEXUS_TREND_WORKER_ENABLED=false` and `NEXUS_TREND_ON_DEMAND_ENABLED=false`.
- Do not start upload, publishing, or content-production workers in OCI. Local Windows/NVIDIA remains the inference/rendering worker.
- Keep API port `8503` bound to loopback behind a separately reviewed TLS/Cloudflare origin path; do not expose it directly to the Internet.
- Store secrets in a root-readable environment file or supported secret manager. Do not put secrets in Git, Docker build args, image layers, shell history, Cloudflare Worker variables, or logs.
- Before enabling any provider flow, validate Supabase auth/RLS, token-vault encrypt/decrypt and key rotation, OAuth callback/state replay protection, account/workspace authorization, and restart/restore behavior against a non-production test project.
- No account, server, volume, secret, callback, DNS, or deployment is created by this contract.
