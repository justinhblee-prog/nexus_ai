#!/usr/bin/env bash
set -euo pipefail

PGHOST="${PGHOST:-127.0.0.1}"
PGPORT="${SUPABASE_DB_PORT:-${PGPORT:-55432}}"
PGUSER="${PGUSER:-supabase_admin}"
PGDATABASE="${PGDATABASE:-postgres}"
PGPASSWORD="${PGPASSWORD:-postgres}"
export PGHOST PGPORT PGUSER PGDATABASE PGPASSWORD

psql_base=(psql --no-psqlrc --quiet --tuples-only --no-align --set ON_ERROR_STOP=1)
user_id="6f3d4a10-2c5b-4d8e-9f01-112233445566"
connection_id="6f3d4a10-2c5b-4d8e-9f01-112233445567"
channel_id="6f3d4a10-2c5b-4d8e-9f01-112233445568"
job_due="6f3d4a10-2c5b-4d8e-9f01-112233445569"
job_cancelled="6f3d4a10-2c5b-4d8e-9f01-112233445570"
job_quarantine="6f3d4a10-2c5b-4d8e-9f01-112233445571"
job_recorded="6f3d4a10-2c5b-4d8e-9f01-112233445572"
job_retry="6f3d4a10-2c5b-4d8e-9f01-112233445573"
job_cap_due="6f3d4a10-2c5b-4d8e-9f01-112233445574"
job_cap_immediate="6f3d4a10-2c5b-4d8e-9f01-112233445575"
workspace_id=""
tmpdir="$(mktemp -d)"
first_output="$tmpdir/first.out"
second_output="$tmpdir/second.out"

cleanup() {
  "${psql_base[@]}" --command "DELETE FROM auth.users WHERE id = '$user_id';" >/dev/null 2>&1 || true
  rm -rf "$tmpdir"
}
trap cleanup EXIT

"${psql_base[@]}" --command "DELETE FROM auth.users WHERE id = '$user_id';"
"${psql_base[@]}" --command "
  INSERT INTO auth.users (
    id, aud, role, email, encrypted_password, email_confirmed_at,
    raw_app_meta_data, raw_user_meta_data, created_at, updated_at
  ) VALUES (
    '$user_id', 'authenticated', 'authenticated',
    'scheduled-upload-claims@nexus.invalid', '', now(),
    '{\"provider\":\"email\",\"providers\":[\"email\"]}'::jsonb,
    '{}'::jsonb, now(), now()
  );
"
workspace_id="$("${psql_base[@]}" --command "SELECT workspace_id FROM public.workspaces WHERE owner_id = '$user_id' ORDER BY created_at DESC LIMIT 1;")"
test -n "$workspace_id"

"${psql_base[@]}" --command "
  INSERT INTO public.youtube_connections (
    connection_id, workspace_id, provider, provider_account_id,
    display_name, status, scopes, connected_by
  ) VALUES (
    '$connection_id', '$workspace_id', 'youtube', 'scheduled-fixture-account',
    'Scheduled fixture', 'connected', ARRAY['youtube.upload'], '$user_id'
  );
  INSERT INTO public.shorts_channels (
    channel_id, workspace_id, connection_id, platform, provider_channel_id,
    display_name, created_by
  ) VALUES (
    '$channel_id', '$workspace_id', '$connection_id', 'youtube',
    'UC_SCHEDULED_FIXTURE', 'Scheduled fixture channel', '$user_id'
  );
  INSERT INTO public.shorts_jobs (
    job_id, workspace_id, channel_id, created_by, topic, title, script,
    output_storage_key, stage, approval_status, privacy_status,
    approved_by, approved_at
  ) VALUES
    ('$job_due', '$workspace_id', '$channel_id', '$user_id', 'due', 'Due job', 'fixture',
     '$workspace_id/$job_due/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.mp4', 'approved', 'approved', 'private', '$user_id', now()),
    ('$job_cancelled', '$workspace_id', '$channel_id', '$user_id', 'cancelled', 'Cancelled job', 'fixture',
     '$workspace_id/$job_cancelled/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb.mp4', 'approved', 'approved', 'private', '$user_id', now());
"

# Insert one due-test schedule as its workspace owner. It must not be claimable early.
"${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_id\",\"role\":\"authenticated\"}';
  INSERT INTO public.shorts_job_schedules(workspace_id, job_id, scheduled_at, created_by)
  VALUES ('$workspace_id', '$job_due', now() + interval '4 seconds', '$user_id');
  COMMIT;
"
early_count="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}';
  SELECT count(*) FROM public.claim_next_due_scheduled_shorts_job('schedule-early-check', 600, 2, 3);
  COMMIT;
")"
test "$early_count" = "0"

sleep 5

# Hold the first claim transaction open while a second worker attempts the same
# due row. SKIP LOCKED plus the active lease must ensure exactly one claimant.
first_sql="BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}'; SELECT job_id FROM public.claim_next_due_scheduled_shorts_job('schedule-concurrency-a', 600, 2, 3); SELECT pg_sleep(2); COMMIT;"
second_sql="BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}'; SELECT job_id FROM public.claim_next_due_scheduled_shorts_job('schedule-concurrency-b', 600, 2, 3); COMMIT;"
"${psql_base[@]}" --command "$first_sql" >"$first_output" &
first_pid=$!
sleep 0.2
"${psql_base[@]}" --command "$second_sql" >"$second_output"
wait "$first_pid"
first_value="$(grep -E '^[0-9a-f-]{36}$' "$first_output" | head -n 1 || true)"
second_value="$(grep -E '^[0-9a-f-]{36}$' "$second_output" | head -n 1 || true)"
test "$first_value" = "$job_due"
test -z "$second_value"

claimed_state="$("${psql_base[@]}" --command "SELECT execution_status FROM public.shorts_job_schedules WHERE job_id='$job_due' AND workspace_id='$workspace_id';")"
test "$claimed_state" = "claimed"

# A cancelled schedule must be excluded from both the due queue and the
# immediate/manual queue, even after its scheduled time has elapsed.
"${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_id\",\"role\":\"authenticated\"}';
  INSERT INTO public.shorts_job_schedules(workspace_id, job_id, scheduled_at, created_by)
  VALUES ('$workspace_id', '$job_cancelled', now() + interval '2 seconds', '$user_id');
  UPDATE public.shorts_job_schedules
  SET status='cancelled', cancelled_at=now()
  WHERE workspace_id='$workspace_id' AND job_id='$job_cancelled' AND status='scheduled';
  COMMIT;
"
sleep 3
cancelled_due="$("${psql_base[@]}" --command "
  BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}';
  SELECT count(*) FROM public.claim_next_due_scheduled_shorts_job('schedule-cancel-check', 600, 2, 3);
  COMMIT;
")"
cancelled_immediate="$("${psql_base[@]}" --command "
  BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}';
  SELECT count(*) FROM public.claim_next_approved_shorts_job('schedule-immediate-check', 600, 2, 3);
  COMMIT;
")"
test "$cancelled_due" = "0"
test "$cancelled_immediate" = "0"

# Add the remaining fixtures only after the immediate-queue assertion so they
# cannot be mistaken for eligible manual uploads before their schedules exist.
"${psql_base[@]}" --command "
  INSERT INTO public.shorts_jobs (
    job_id, workspace_id, channel_id, created_by, topic, title, script,
    output_storage_key, stage, approval_status, privacy_status,
    approved_by, approved_at
  ) VALUES
    ('$job_quarantine', '$workspace_id', '$channel_id', '$user_id', 'quarantine', 'Quarantine job', 'fixture',
     '$workspace_id/$job_quarantine/cccccccccccccccccccccccccccccccc.mp4', 'approved', 'approved', 'private', '$user_id', now()),
    ('$job_recorded', '$workspace_id', '$channel_id', '$user_id', 'recorded', 'Recorded job', 'fixture',
     '$workspace_id/$job_recorded/dddddddddddddddddddddddddddddddd.mp4', 'approved', 'approved', 'private', '$user_id', now()),
    ('$job_retry', '$workspace_id', '$channel_id', '$user_id', 'retry', 'Retry job', 'fixture',
     '$workspace_id/$job_retry/eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee.mp4', 'approved', 'approved', 'private', '$user_id', now());
"

# A pre-transfer failure may retry only within the configured attempt bound.
"${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_id\",\"role\":\"authenticated\"}';
  INSERT INTO public.shorts_job_schedules(workspace_id, job_id, scheduled_at, created_by)
  VALUES ('$workspace_id', '$job_retry', now() + interval '2 seconds', '$user_id');
  COMMIT;
"
sleep 3
retry_first="$("${psql_base[@]}" --command "
  BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}';
  SELECT job_id || '|' || attempts || '|' || lease_token
  FROM public.claim_next_due_scheduled_shorts_job('schedule-retry-a', 600, 2, 3);
  COMMIT;
")"
IFS='|' read -r retry_first_job retry_first_attempt retry_first_token <<< "$retry_first"
test "$retry_first_job" = "$job_retry"
test "$retry_first_attempt" = "1"
test -n "$retry_first_token"
retry_first_result="$("${psql_base[@]}" --command "
  BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}';
  SELECT public.finish_shorts_upload('$job_retry', '$retry_first_token', false, NULL, 'fixture_pre_transfer_failure', 2);
  COMMIT;
")"
test "$retry_first_result" = "approved"
retry_pending="$("${psql_base[@]}" --command "
  SELECT j.stage || '|' || s.execution_status
  FROM public.shorts_jobs j JOIN public.shorts_job_schedules s USING (workspace_id,job_id)
  WHERE j.workspace_id='$workspace_id' AND j.job_id='$job_retry';
")"
test "$retry_pending" = "approved|pending"
retry_second="$("${psql_base[@]}" --command "
  BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}';
  SELECT job_id || '|' || attempts || '|' || lease_token
  FROM public.claim_next_due_scheduled_shorts_job('schedule-retry-b', 600, 2, 3);
  COMMIT;
")"
IFS='|' read -r retry_second_job retry_second_attempt retry_second_token <<< "$retry_second"
test "$retry_second_job" = "$job_retry"
test "$retry_second_attempt" = "2"
retry_second_result="$("${psql_base[@]}" --command "
  BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}';
  SELECT public.finish_shorts_upload('$job_retry', '$retry_second_token', false, NULL, 'fixture_pre_transfer_failure', 2);
  COMMIT;
")"
test "$retry_second_result" = "failed"
retry_terminal="$("${psql_base[@]}" --command "
  SELECT j.stage || '|' || s.execution_status
  FROM public.shorts_jobs j JOIN public.shorts_job_schedules s USING (workspace_id,job_id)
  WHERE j.workspace_id='$workspace_id' AND j.job_id='$job_retry';
")"
test "$retry_terminal" = "failed|failed"

# An expired lease without a provider ID is ambiguous. Quarantine it and ensure
# both the job and schedule become terminal rather than automatically retrying.
"${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_id\",\"role\":\"authenticated\"}';
  INSERT INTO public.shorts_job_schedules(workspace_id, job_id, scheduled_at, created_by)
  VALUES ('$workspace_id', '$job_quarantine', now() + interval '2 seconds', '$user_id');
  COMMIT;
"
sleep 3
quarantine_claim="$("${psql_base[@]}" --command "
  BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}';
  SELECT job_id FROM public.claim_next_due_scheduled_shorts_job('schedule-quarantine', 600, 2, 3);
  COMMIT;
")"
test "$quarantine_claim" = "$job_quarantine"
"${psql_base[@]}" --command "
  UPDATE private.shorts_upload_leases
  SET lease_until=now()-interval '1 second'
  WHERE workspace_id='$workspace_id' AND job_id='$job_quarantine';
  BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}';
  SELECT public.quarantine_expired_shorts_uploads();
  COMMIT;
"
quarantine_state="$("${psql_base[@]}" --command "
  SELECT j.stage || '|' || s.execution_status || '|' || COALESCE(l.last_error,'')
  FROM public.shorts_jobs j
  JOIN public.shorts_job_schedules s USING (workspace_id,job_id)
  JOIN private.shorts_upload_leases l USING (workspace_id,job_id)
  WHERE j.workspace_id='$workspace_id' AND j.job_id='$job_quarantine';
")"
test "$quarantine_state" = "failed|failed|upload_outcome_unknown_manual_reconciliation_required"
# An ambiguous provider outcome still consumes today's quota even though
# the job is quarantined; otherwise another upload could exceed the real cap.
ambiguous_cap_count="$("${psql_base[@]}" --command "
  BEGIN;
  SELECT set_config('request.jwt.claims', json_build_object('role','service_role')::text, true);
  SELECT count(*) FROM public.claim_next_approved_shorts_job('ambiguous-cap-check', 600, 2, 2);
  COMMIT;
" | tail -n 1)"
echo "Ambiguous daily-cap assertion returned: [$ambiguous_cap_count]"
test "$ambiguous_cap_count" = "0"
# The quarantined outcome reserves today's cap because the provider may have
# accepted the request. Backdate this synthetic fixture only so the independent
# cross-queue cap test below starts with one published and one active reservation.
"${psql_base[@]}" --command "
  UPDATE private.shorts_upload_leases
  SET updated_at=now()-interval '1 day'
  WHERE workspace_id='$workspace_id' AND job_id='$job_quarantine';
"

# If a provider ID was durably recorded before a crash, expiry must not quarantine
# the job. The due queue may reclaim the lease solely to finalize that same ID.
"${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_id\",\"role\":\"authenticated\"}';
  INSERT INTO public.shorts_job_schedules(workspace_id, job_id, scheduled_at, created_by)
  VALUES ('$workspace_id', '$job_recorded', now() + interval '2 seconds', '$user_id');
  COMMIT;
"
sleep 3
recorded_first="$("${psql_base[@]}" --command "
  BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}';
  SELECT job_id FROM public.claim_next_due_scheduled_shorts_job('schedule-recorded-a', 600, 1, 3);
  COMMIT;
")"
test "$recorded_first" = "$job_recorded"
"${psql_base[@]}" --command "
  UPDATE private.shorts_upload_leases
  SET provider_video_id='fixture-provider-video-id',
      verified_channel_id='UC_SCHEDULED_FIXTURE',
      privacy_status='private',
      lease_until=now()-interval '1 second'
  WHERE workspace_id='$workspace_id' AND job_id='$job_recorded';
  BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}';
  SELECT public.quarantine_expired_shorts_uploads();
  COMMIT;
"
# The immediate queue may run as a fallback while the due queue is blocked
# (for example by the daily cap). It must not fail a scheduled job whose provider
# video ID is already durable; that job must remain available to the due queue.
immediate_fallback_count="$("${psql_base[@]}" --command "
  BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}';
  SELECT count(*) FROM public.claim_next_approved_shorts_job('schedule-immediate-fallback', 600, 1, 3);
  COMMIT;
")"
test "$immediate_fallback_count" = "0"
recorded_preserved="$("${psql_base[@]}" --command "
  SELECT j.stage || '|' || l.attempts || '|' || l.provider_video_id
  FROM public.shorts_jobs j
  JOIN private.shorts_upload_leases l USING (workspace_id,job_id)
  WHERE j.workspace_id='$workspace_id' AND j.job_id='$job_recorded';
")"
test "$recorded_preserved" = "uploading|1|fixture-provider-video-id"

recorded_claim="$("${psql_base[@]}" --command "
  BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}';
  SELECT job_id || '|' || provider_video_id
  FROM public.claim_next_due_scheduled_shorts_job('schedule-recorded-b', 600, 1, 3);
  COMMIT;
")"
test "$recorded_claim" = "$job_recorded|fixture-provider-video-id"
recorded_lease_token="$("${psql_base[@]}" --command "
  SELECT lease_token FROM private.shorts_upload_leases
  WHERE workspace_id='$workspace_id' AND job_id='$job_recorded';
")"
recorded_finish="$("${psql_base[@]}" --command "
  BEGIN; SET LOCAL request.jwt.claims = '{\"role\":\"service_role\"}';
  SELECT public.finish_shorts_upload('$job_recorded', '$recorded_lease_token', true, 'fixture-provider-video-id', NULL, 1);
  COMMIT;
")"
test "$recorded_finish" = "published"
recorded_state="$("${psql_base[@]}" --command "
  SELECT j.stage || '|' || s.execution_status
  FROM public.shorts_jobs j JOIN public.shorts_job_schedules s USING (workspace_id,job_id)
  WHERE j.workspace_id='$workspace_id' AND j.job_id='$job_recorded';
")"
test "$recorded_state" = "published|completed"

# The daily cap must reserve slots for in-flight claims across both queues.
# At this point one job is still uploading and one is published: with a cap of
# three, exactly one additional claim may win even when the queues race.
"${psql_base[@]}" --command "
  INSERT INTO public.shorts_jobs (
    job_id, workspace_id, channel_id, created_by, topic, title, script,
    output_storage_key, stage, approval_status, privacy_status,
    approved_by, approved_at
  ) VALUES
    ('$job_cap_due', '$workspace_id', '$channel_id', '$user_id', 'cap-due', 'Cap due job', 'fixture',
     '$workspace_id/$job_cap_due/ffffffffffffffffffffffffffffffff.mp4', 'approved', 'approved', 'private', '$user_id', now()),
    ('$job_cap_immediate', '$workspace_id', '$channel_id', '$user_id', 'cap-immediate', 'Cap immediate job', 'fixture',
     '$workspace_id/$job_cap_immediate/11111111111111111111111111111111.mp4', 'approved', 'approved', 'private', '$user_id', now());
"
"${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SELECT set_config('request.jwt.claims', json_build_object('sub','$user_id','role','authenticated')::text, true);
  INSERT INTO public.shorts_job_schedules(workspace_id, job_id, scheduled_at, created_by)
  VALUES ('$workspace_id', '$job_cap_due', now() + interval '2 seconds', '$user_id');
  COMMIT;
"
sleep 3
cap_due_sql="BEGIN; SELECT set_config('request.jwt.claims', json_build_object('role','service_role')::text, true); SELECT job_id FROM public.claim_next_due_scheduled_shorts_job('daily-cap-due', 600, 2, 3); COMMIT;"
cap_immediate_sql="BEGIN; SELECT set_config('request.jwt.claims', json_build_object('role','service_role')::text, true); SELECT job_id FROM public.claim_next_approved_shorts_job('daily-cap-immediate', 600, 2, 3); COMMIT;"
"${psql_base[@]}" --command "$cap_due_sql" >"$first_output" &
cap_due_pid=$!
"${psql_base[@]}" --command "$cap_immediate_sql" >"$second_output" &
cap_immediate_pid=$!
wait "$cap_due_pid"
wait "$cap_immediate_pid"
cap_due_claim="$(grep -oE '[0-9a-f-]{36}' "$first_output" | head -n 1 || true)"
cap_immediate_claim="$(grep -oE '[0-9a-f-]{36}' "$second_output" | head -n 1 || true)"
cap_claimed_count="$("${psql_base[@]}" --command "
  SELECT count(*) FROM public.shorts_jobs
  WHERE workspace_id='$workspace_id'
    AND job_id IN ('$job_cap_due','$job_cap_immediate')
    AND stage='uploading';
")"
test "$cap_claimed_count" = "1"
if [ -n "$cap_due_claim" ]; then test "$cap_due_claim" = "$job_cap_due"; fi
if [ -n "$cap_immediate_claim" ]; then test "$cap_immediate_claim" = "$job_cap_immediate"; fi
if [ -n "$cap_due_claim" ] && [ -n "$cap_immediate_claim" ]; then
  echo "Daily cap race allowed both queues to claim" >&2
  exit 1
fi
echo "Daily upload cap: concurrent scheduled/immediate claims share one atomic reservation and cannot oversubscribe."

echo "Scheduled upload claims: not-before, single concurrent claim, cancelled exclusion, bounded retry, ambiguous-outcome quarantine, and recorded-provider-ID finalization all passed."
