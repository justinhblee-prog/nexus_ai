#!/usr/bin/env bash
set -euo pipefail

PGHOST="${PGHOST:-127.0.0.1}"
PGPORT="${PGPORT:-55432}"
PGUSER="${PGUSER:-supabase_admin}"
PGDATABASE="${PGDATABASE:-postgres}"
PGPASSWORD="${PGPASSWORD:-postgres}"
export PGHOST PGPORT PGUSER PGDATABASE PGPASSWORD
psql_base=(psql --no-psqlrc --quiet --tuples-only --no-align --set ON_ERROR_STOP=1)
user_a="6a1b2c3d-4e5f-4a6b-8c9d-0e1f2a3b4c50"
user_b="7b2c3d4e-5f6a-4b7c-9d0e-1f2a3b4c5d60"
job_a="8c3d4e5f-6a7b-4c8d-9e0f-2a3b4c5d6e70"
job_b="9d4e5f6a-7b8c-4d9e-0f1a-3b4c5d6e70"
cleanup() {
  "${psql_base[@]}" --command "DELETE FROM auth.users WHERE id IN ('$user_a', '$user_b');" >/dev/null 2>&1 || true
}
trap cleanup EXIT
"${psql_base[@]}" --command "DELETE FROM auth.users WHERE id IN ('$user_a', '$user_b');"
"${psql_base[@]}" --command "
  INSERT INTO auth.users (id,aud,role,email,encrypted_password,email_confirmed_at,raw_app_meta_data,raw_user_meta_data,created_at,updated_at)
  VALUES
    ('$user_a','authenticated','authenticated','studio-a@nexus.invalid','',now(),jsonb_build_object('provider','email','providers',jsonb_build_array('email')),'{}'::jsonb,now(),now()),
    ('$user_b','authenticated','authenticated','studio-b@nexus.invalid','',now(),jsonb_build_object('provider','email','providers',jsonb_build_array('email')),'{}'::jsonb,now(),now());
"
workspace_a="$("${psql_base[@]}" --command "SELECT workspace_id FROM public.workspaces WHERE owner_id='$user_a' ORDER BY created_at DESC LIMIT 1;")"
workspace_b="$("${psql_base[@]}" --command "SELECT workspace_id FROM public.workspaces WHERE owner_id='$user_b' ORDER BY created_at DESC LIMIT 1;")"
test -n "$workspace_a" && test -n "$workspace_b" && test "$workspace_a" != "$workspace_b"
channel_a="$("${psql_base[@]}" --command "INSERT INTO public.shorts_channels(workspace_id,platform,provider_channel_id,display_name,created_by) VALUES ('$workspace_a','youtube','studio-a-fixture','Studio A','$user_a') RETURNING channel_id;")"
channel_b="$("${psql_base[@]}" --command "INSERT INTO public.shorts_channels(workspace_id,platform,provider_channel_id,display_name,created_by) VALUES ('$workspace_b','youtube','studio-b-fixture','Studio B','$user_b') RETURNING channel_id;")"
"${psql_base[@]}" --command "
  INSERT INTO public.shorts_jobs(job_id,workspace_id,channel_id,created_by,topic,title,script,stage)
  VALUES ('$job_a','$workspace_a','$channel_a','$user_a','Studio A topic','Studio A','Draft A','queued'),
         ('$job_b','$workspace_b','$channel_b','$user_b','Studio B topic','Studio B','Draft B','queued');
"

own_save="$("${psql_base[@]}" --command "
  BEGIN; SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.save_hosted_shorts_job_studio_settings('$workspace_a','$job_a','{\"voice_profile\":\"ko-KR-InJoonNeural\",\"voice_rate\":8,\"scene_plan\":[\"Opening\"]}'::jsonb)->>'saved';
  COMMIT;")"
test "$own_save" = "true"

"${psql_base[@]}" --command "
  BEGIN; SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  DO \$\$ BEGIN
    PERFORM public.save_hosted_shorts_job_studio_settings('$workspace_b','$job_b','{}'::jsonb);
    RAISE EXCEPTION 'foreign workspace settings write unexpectedly succeeded';
  EXCEPTION WHEN insufficient_privilege THEN NULL; END \$\$;
  COMMIT;"

"${psql_base[@]}" --command "UPDATE public.shorts_jobs SET stage='rendering' WHERE workspace_id='$workspace_a' AND job_id='$job_a';"
"${psql_base[@]}" --command "
  BEGIN; SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  DO \$\$ BEGIN
    PERFORM public.save_hosted_shorts_job_studio_settings('$workspace_a','$job_a','{}'::jsonb);
    RAISE EXCEPTION 'post-claim settings edit unexpectedly succeeded';
  EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL; END \$\$;
  COMMIT;"

version="$("${psql_base[@]}" --command "SELECT studio_settings_version FROM public.shorts_jobs WHERE workspace_id='$workspace_a' AND job_id='$job_a';")"
test "$version" = "1"
settings_privileges="$("${psql_base[@]}" --command "SELECT has_table_privilege('authenticated','public.shorts_job_studio_settings','SELECT')::int || ':' || has_table_privilege('service_role','public.shorts_job_studio_settings','SELECT')::int;")"
test "$settings_privileges" = "0:1"
observation_privileges="$("${psql_base[@]}" --command "SELECT has_table_privilege('authenticated','public.public_trend_signal_observations','SELECT')::int || ':' || has_table_privilege('authenticated','public.public_trend_signal_observations','INSERT')::int || ':' || has_table_privilege('service_role','public.public_trend_signal_observations','INSERT')::int;")"
test "$observation_privileges" = "1:0:1"
"\${psql_base[@]}" --command "BEGIN; SET LOCAL ROLE service_role; INSERT INTO public.public_trend_signal_observations(observation_id,period_type,region,topic,source_name,source_score,source_score_label,observed_at) VALUES ('$observation','daily','KR','Studio test trend','Google Trends KR',120,'Google Trends approximate search traffic',now()); COMMIT;"
visible_observation="$("\${psql_base[@]}" --command "BEGIN; SET LOCAL ROLE authenticated; SET LOCAL request.jwt.claims = '{\\\"sub\\\":\\\"$user_a\\\",\\\"role\\\":\\\"authenticated\\\"}'; SELECT count(*) FROM public.public_trend_signal_observations WHERE observation_id='$observation'; COMMIT;")"
test "$visible_observation" = "1"
"\${psql_base[@]}" --command "BEGIN; SET LOCAL ROLE authenticated; SET LOCAL request.jwt.claims = '{\\\"sub\\\":\\\"$user_a\\\",\\\"role\\\":\\\"authenticated\\\"}'; DO \\\$\\\$ BEGIN INSERT INTO public.public_trend_signal_observations(period_type,region,topic,source_name,observed_at) VALUES ('daily','KR','No write','No write',now()); RAISE EXCEPTION 'authenticated trend history write unexpectedly succeeded'; EXCEPTION WHEN insufficient_privilege THEN NULL; END \\\$\\\$; COMMIT;"
echo "Studio settings: owner save succeeds; foreign workspace and post-claim edits are rejected; private settings remain inaccessible directly; service role writes trend history and authenticated users can read it without write access."
