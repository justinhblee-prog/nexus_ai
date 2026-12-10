#!/usr/bin/env bash
set -euo pipefail

export PGHOST="${PGHOST:-127.0.0.1}"
export PGPORT="${PGPORT:-${SUPABASE_DB_PORT:-55432}}"
export PGUSER="${PGUSER:-supabase_admin}"
export PGDATABASE="${PGDATABASE:-postgres}"
export PGPASSWORD="${PGPASSWORD:-postgres}"
psql_base=(psql --no-psqlrc --quiet --set ON_ERROR_STOP=1)
user_a="6a1b2c3d-4e5f-4a6b-8c9d-0e1f2a3b4c50"
user_b="7b2c3d4e-5f6a-4b7c-9d0e-1f2a3b4c5d60"
job_a="8c3d4e5f-6a7b-4c8d-9e0f-2a3b4c5d6e70"
job_b="9d4e5f6a-7b8c-4d9e-0f1a-3b4c5d6e7f80"
job_c="ae5f6a7b-8c9d-4e0f-1a2b-4c5d6e7f8092"
asset_c="be6f7a8b-9c0d-4e1f-2a3b-5c6d7e8f9012"
observation="ad5e6f7a-8b9c-4e0f-1a2b-4c5d6e7f8091"
cleanup() {
  "${psql_base[@]}" --command "DELETE FROM auth.users WHERE id IN ('$user_a', '$user_b');" >/dev/null 2>&1 || true
}
trap cleanup EXIT
"${psql_base[@]}" --set="user_a=$user_a" --set="user_b=$user_b" --set="job_a=$job_a" --set="job_b=$job_b" --set="job_c=$job_c" --set="asset_c=$asset_c" --set="observation=$observation" --file=supabase/operations/test_studio_settings_isolation.sql
