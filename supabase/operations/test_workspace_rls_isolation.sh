#!/usr/bin/env bash
set -euo pipefail

PGHOST="${PGHOST:-127.0.0.1}"
PGPORT="${PGPORT:-${SUPABASE_DB_PORT:-55432}}"
PGUSER="${PGUSER:-supabase_admin}"
PGDATABASE="${PGDATABASE:-postgres}"
PGPASSWORD="${PGPASSWORD:-postgres}"
export PGHOST PGPORT PGUSER PGDATABASE PGPASSWORD

psql_base=(psql --no-psqlrc --quiet --tuples-only --no-align --set ON_ERROR_STOP=1)
user_a="8b1c4d20-3f7a-4c8b-9d2e-6f0a1b2c3d40"
user_b="9c2d5e31-4a8b-4d9c-8e3f-7a1b2c3d4e50"
tmpdir="$(mktemp -d)"

cleanup() {
  "${psql_base[@]}" --command "DELETE FROM auth.users WHERE id IN ('$user_a', '$user_b');" >/dev/null 2>&1 || true
  rm -rf "$tmpdir"
}
trap cleanup EXIT

"${psql_base[@]}" --command "DELETE FROM auth.users WHERE id IN ('$user_a', '$user_b');"
"${psql_base[@]}" --command "
  INSERT INTO auth.users (
    id, aud, role, email, encrypted_password, email_confirmed_at,
    raw_app_meta_data, raw_user_meta_data, created_at, updated_at
  ) VALUES
    ('$user_a', 'authenticated', 'authenticated', 'tenant-a@nexus.invalid', '', now(),
     '{\"provider\":\"email\",\"providers\":[\"email\"]}'::jsonb, '{}'::jsonb, now(), now()),
    ('$user_b', 'authenticated', 'authenticated', 'tenant-b@nexus.invalid', '', now(),
     '{\"provider\":\"email\",\"providers\":[\"email\"]}'::jsonb, '{}'::jsonb, now(), now());
"

workspace_a="$("${psql_base[@]}" --command "SELECT workspace_id FROM public.workspaces WHERE owner_id = '$user_a' ORDER BY created_at DESC LIMIT 1;")"
workspace_b="$("${psql_base[@]}" --command "SELECT workspace_id FROM public.workspaces WHERE owner_id = '$user_b' ORDER BY created_at DESC LIMIT 1;")"
test -n "$workspace_a"
test -n "$workspace_b"
test "$workspace_a" != "$workspace_b"

"${psql_base[@]}" --command "
  INSERT INTO public.shorts_channels (
    workspace_id, platform, provider_channel_id, display_name, created_by
  ) VALUES
    ('$workspace_a', 'youtube', 'tenant-a-fixture-channel', 'Tenant A fixture', '$user_a'),
    ('$workspace_b', 'youtube', 'tenant-b-fixture-channel', 'Tenant B fixture', '$user_b');
"

as_user_a_own="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT count(*) FROM public.workspace_members WHERE workspace_id = '$workspace_a' AND user_id = '$user_a';
  COMMIT;
")"
as_user_a_foreign="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT count(*) FROM public.workspace_members WHERE workspace_id = '$workspace_b';
  COMMIT;
")"
as_user_b_own="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_b\",\"role\":\"authenticated\"}';
  SELECT count(*) FROM public.workspace_members WHERE workspace_id = '$workspace_b' AND user_id = '$user_b';
  COMMIT;
")"
as_user_b_foreign="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_b\",\"role\":\"authenticated\"}';
  SELECT count(*) FROM public.workspace_members WHERE workspace_id = '$workspace_a';
  COMMIT;
")"

test "$as_user_a_own" = "1"
test "$as_user_a_foreign" = "0"
test "$as_user_b_own" = "1"
test "$as_user_b_foreign" = "0"

channel_a_own="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT count(*) FROM public.shorts_channels WHERE workspace_id = '$workspace_a';
  COMMIT;
")"
channel_a_foreign="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT count(*) FROM public.shorts_channels WHERE workspace_id = '$workspace_b';
  COMMIT;
")"
channel_b_own="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_b\",\"role\":\"authenticated\"}';
  SELECT count(*) FROM public.shorts_channels WHERE workspace_id = '$workspace_b';
  COMMIT;
")"
channel_b_foreign="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_b\",\"role\":\"authenticated\"}';
  SELECT count(*) FROM public.shorts_channels WHERE workspace_id = '$workspace_a';
  COMMIT;
")"

test "$channel_a_own" = "1"
test "$channel_a_foreign" = "0"
test "$channel_b_own" = "1"
test "$channel_b_foreign" = "0"
echo "Workspace RLS isolation: each synthetic user sees its own membership and channel, and zero foreign rows."
