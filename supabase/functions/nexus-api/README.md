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

## Environment

Supabase Edge Functions provide `SUPABASE_URL` and the publishable key configuration. The handler supports `SUPABASE_PUBLISHABLE_KEYS` (named-key JSON), `SUPABASE_PUBLISHABLE_KEY`, and the legacy `SUPABASE_ANON_KEY` compatibility variable.

## Local tests

Run with Deno:

```sh
deno test supabase/functions/nexus-api/index_test.ts
```

This PR does not deploy the function, modify project secrets, change database schema/data, or alter the deployed Worker configuration. The PR branch updates the Worker source to route only these two GET endpoints to the function and inject the public publishable key as `apikey`; all other API paths keep their existing upstream routing. The deployed Worker remains fail-closed until the function is deployed, the existing public Worker variables are configured, and Preview/browser verification passes.
