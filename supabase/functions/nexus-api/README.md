# NEXUS hosted bootstrap Edge Function

This function is an isolated, source-only first migration slice for the hosted account bootstrap API.

## Implemented routes

- `GET /api/hosted/session`
- `GET /api/hosted/workspaces`

The Supabase gateway exposes the function under `/functions/v1/nexus-api`; the handler strips that function-name prefix before matching the existing FastAPI route paths.

## Security model

- The platform's default `verify_jwt` gate remains enabled.
- The handler independently calls Supabase Auth `/auth/v1/user` to derive the canonical user identity from the supplied bearer token.
- The publishable key is sent only in `apikey`; it is never treated as a bearer token.
- Workspace and membership reads forward the caller's JWT to PostgREST, so the existing RLS policies remain authoritative.
- The membership filter is derived from the Auth-verified user ID. A caller-supplied user ID is ignored.
- No service-role or secret key is read or used.
- Unknown routes and non-GET methods fail closed.

## Runtime configuration contract

The Edge Function reads only public project configuration:

| Runtime | Variable | Purpose |
|---|---|---|
| Supabase Edge Function | `SUPABASE_URL` | Project HTTPS origin |
| Supabase Edge Function | `SUPABASE_PUBLISHABLE_KEYS` | Preferred named-key JSON; the handler selects its `default` string |
| Supabase Edge Function | `SUPABASE_PUBLISHABLE_KEY` | Direct publishable-key fallback |
| Supabase Edge Function | `SUPABASE_ANON_KEY` | Legacy anon-key fallback only |
| Cloudflare Worker | `NEXUS_HOSTED_AUTH_ENABLED=true` | Enables hosted auth routes |
| Cloudflare Worker | `NEXUS_SUPABASE_URL` | Same Supabase project HTTPS origin |
| Cloudflare Worker | `NEXUS_SUPABASE_PUBLISHABLE_KEY` | Same public publishable key used for the `apikey` header |

Never configure a Supabase secret or service-role key in the Worker. The Worker key validator and function key validator reject `sb_secret_*` and legacy JWTs whose role is not exactly `anon`.

The Worker still uses `NEXUS_API_ORIGIN` for API routes not migrated in this slice and `NEXUS_OAUTH_API_ORIGIN` for the existing OAuth connect/callback proxy. These are separate HTTPS origins and are not replaced by the Supabase function route.

## Gateway JWT verification

The repository branch contains neither `supabase/config.toml` nor `supabase/config.jsonc`; therefore there is no checked-in per-function `verify_jwt` override in either supported config format. Keep the Supabase Edge gateway JWT verification enabled (the platform default) when deploying this function. Do not deploy it with the CLI's `--no-verify-jwt` option. The handler also validates the bearer token with Supabase Auth `/auth/v1/user` and enforces project issuer, authenticated audience, subject, and role parity.

## Local tests

Run with Deno:

```sh
deno test supabase/functions/nexus-api/index_test.ts
```

## Deployment boundary

This PR is source-only. It does not deploy the function, modify project secrets, change database schema/data, or alter deployed Worker configuration. The PR branch updates Worker source to route only these two GET endpoints to the function and inject the public publishable key as `apikey`; all other API paths keep their existing upstream routing.

Before any deployment, configure the public variables above, deploy the function with gateway JWT verification enabled, and complete Preview plus browser signup/login/session/workspace verification. The deployed Worker remains fail-closed until these gates pass. No live deployment or project configuration change is authorized by this documentation.
