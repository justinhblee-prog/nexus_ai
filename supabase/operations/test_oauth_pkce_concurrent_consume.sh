#!/usr/bin/env bash
set -euo pipefail

PGHOST="${PGHOST:-127.0.0.1}"
PGPORT="${PGPORT:-${SUPABASE_DB_PORT:-55432}}"
PGUSER="${PGUSER:-supabase_admin}"
PGDATABASE="${PGDATABASE:-postgres}"
PGPASSWORD="${PGPASSWORD:-postgres}"
export PGHOST PGPORT PGUSER PGDATABASE PGPASSWORD

psql_base=(psql --no-psqlrc --quiet --tuples-only --no-align --set ON_ERROR_STOP=1)

# The review specifically targets PostgreSQL 17 semantics. Fail closed if the
# disposable integration database is not PG17 so CI cannot silently test a
# different RETURNING/locking implementation.
server_version_num="$(${psql_base[@]} --command "SHOW server_version_num;")"
if (( server_version_num < 170000 || server_version_num >= 180000 )); then
  echo "PKCE concurrency test requires PostgreSQL 17; found server_version_num=${server_version_num}" >&2
  exit 1
fi
echo "PostgreSQL 17 PKCE integration: server_version_num=${server_version_num}"

fixture_user="9d7e6d2a-81b4-4b9c-9e62-2d8b6c8f1a01"
fixture_state="9d7e6d2a81b44b9c9e622d8b6c8f1a019d7e6d2a81b44b9c9e622d8b6c8f1a01"
fixture_verifier="fixture-verifier-not-a-secret"
tmpdir="$(mktemp -d)"
first_output="$tmpdir/first.out"
second_output="$tmpdir/second.out"

cleanup() {
  "${psql_base[@]}" --command "DELETE FROM auth.users WHERE id = '$fixture_user';" >/dev/null 2>&1 || true
  rm -rf "$tmpdir"
}
trap cleanup EXIT

"${psql_base[@]}" --command "DELETE FROM auth.users WHERE id = '$fixture_user';"
"${psql_base[@]}" --command "
  INSERT INTO auth.users (
    id, aud, role, email, encrypted_password, email_confirmed_at,
    raw_app_meta_data, raw_user_meta_data, created_at, updated_at
  ) VALUES (
    '$fixture_user', 'authenticated', 'authenticated',
    'pkce-concurrency-fixture@nexus.invalid', '', now(),
    '{\"provider\":\"email\",\"providers\":[\"email\"]}'::jsonb,
    '{}'::jsonb, now(), now()
  );
"
fixture_workspace="$("${psql_base[@]}" --command "SELECT workspace_id FROM public.workspaces WHERE owner_id = '$fixture_user' ORDER BY created_at DESC LIMIT 1;")"
test -n "$fixture_workspace"

"${psql_base[@]}" --command "
  INSERT INTO private.youtube_oauth_states (
    state_hash, user_id, workspace_id, provider, redirect_uri,
    return_uri, code_verifier, expires_at
  ) VALUES (
    '$fixture_state', '$fixture_user', '$fixture_workspace', 'youtube',
    'https://nexus.invalid/oauth/callback', 'https://nexus.invalid/settings',
    '$fixture_verifier', now() + interval '5 minutes'
  );
"

# Session A consumes the state but holds its transaction open. Session B
# starts while A owns the row lock and must observe zero rows after waiting.
first_sql="BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}'; SELECT code_verifier FROM public.consume_youtube_oauth_state('$fixture_state'); SELECT pg_sleep(2); COMMIT;"
second_sql="BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}'; SELECT code_verifier FROM public.consume_youtube_oauth_state('$fixture_state'); COMMIT;"

"${psql_base[@]}" --command "$first_sql" >"$first_output" &
first_pid=$!
sleep 0.2
"${psql_base[@]}" --command "$second_sql" >"$second_output"
wait "$first_pid"

first_value="$(tr -d '\r\n' < "$first_output")"
second_value="$(tr -d '\r\n' < "$second_output")"
test "$first_value" = "$fixture_verifier"
test -z "$second_value"

remaining="$("${psql_base[@]}" --command "SELECT count(*) FROM private.youtube_oauth_states WHERE state_hash = '$fixture_state' AND consumed_at IS NOT NULL AND code_verifier IS NULL;")"
test "$remaining" = "1"
echo "Concurrent PKCE consume: exactly one caller received the verifier; persisted verifier cleared."
