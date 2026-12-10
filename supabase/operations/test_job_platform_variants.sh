#!/usr/bin/env bash
set -euo pipefail

PGHOST="${PGHOST:-127.0.0.1}"
PGPORT="${PGPORT:-${SUPABASE_DB_PORT:-55432}}"
PGUSER="${PGUSER:-supabase_admin}"
PGDATABASE="${PGDATABASE:-postgres}"
PGPASSWORD="${PGPASSWORD:-postgres}"
export PGHOST PGPORT PGUSER PGDATABASE PGPASSWORD

psql_base=(psql --no-psqlrc --quiet --tuples-only --no-align --set ON_ERROR_STOP=1)
user_a="a12b4c60-3f7a-4c8b-9d2e-6f0a1b2c3d40"
user_b="b23c5d71-4a8b-4d9c-8e3f-7a1b2c3d4e50"
user_c="c34d6e82-5b9c-4e0d-9f4a-8b2c3d4e5f60"
tmpdir="$(mktemp -d)"

trap 'status=$?; echo "test_job_platform_variants.sh failed at line ${LINENO}: ${BASH_COMMAND}" >&2; exit "$status"' ERR

cleanup() {
  "${psql_base[@]}" --command "DELETE FROM auth.users WHERE id IN ('$user_a', '$user_b', '$user_c');" >/dev/null 2>&1 || true
  psql --no-psqlrc --quiet --set ON_ERROR_STOP=1 --command "DROP FUNCTION IF EXISTS public.nexus_test_create_hosted_shorts_job(text,text,uuid,text,text,text,text[],jsonb);" >/dev/null 2>&1 || true
  rm -rf "$tmpdir"
}
trap cleanup EXIT

"${psql_base[@]}" --command "DELETE FROM auth.users WHERE id IN ('$user_a', '$user_b', '$user_c');"
"${psql_base[@]}" --command "
  INSERT INTO auth.users (
    id, aud, role, email, encrypted_password, email_confirmed_at,
    raw_app_meta_data, raw_user_meta_data, created_at, updated_at
  ) VALUES
    ('$user_a', 'authenticated', 'authenticated', 'variant-a@nexus.invalid', '', now(),
     '{\"provider\":\"email\",\"providers\":[\"email\"]}'::jsonb, '{}'::jsonb, now(), now()),
    ('$user_b', 'authenticated', 'authenticated', 'variant-b@nexus.invalid', '', now(),
     '{\"provider\":\"email\",\"providers\":[\"email\"]}'::jsonb, '{}'::jsonb, now(), now()),
    ('$user_c', 'authenticated', 'authenticated', 'variant-c@nexus.invalid', '', now(),
     '{\"provider\":\"email\",\"providers\":[\"email\"]}'::jsonb, '{}'::jsonb, now(), now());
"

workspace_a="$("${psql_base[@]}" --command "SELECT workspace_id FROM public.workspaces WHERE owner_id = '$user_a' ORDER BY created_at DESC LIMIT 1;")"
workspace_b="$("${psql_base[@]}" --command "SELECT workspace_id FROM public.workspaces WHERE owner_id = '$user_b' ORDER BY created_at DESC LIMIT 1;")"
test -n "$workspace_a"
test -n "$workspace_b"

trend_approval_id="22222222-2222-4222-8222-222222222222"
"\${psql_base[@]}" --command "
  INSERT INTO public.workspace_trend_approvals (
    approval_id, workspace_id, trend_key, topic, region, category,
    source_name, source_url, requested_by, status, reviewed_by, reviewed_at
  ) VALUES (
    '$trend_approval_id', '$workspace_a', repeat('a', 64),
    'Approved integration-test trend', 'KR', 'Technology',
    'Google Trends KR', 'https://trends.google.com/', '$user_a',
    'approved', '$user_c', now()
  );

  CREATE OR REPLACE FUNCTION public.nexus_test_create_hosted_shorts_job(
    p_workspace_id text,
    p_idempotency_key text,
    p_channel_id uuid,
    p_topic text,
    p_title text,
    p_script text,
    p_platform_ids text[],
    p_platform_locales jsonb DEFAULT '{}'::jsonb
  )
  RETURNS jsonb
  LANGUAGE sql
  AS \$function\$
    SELECT public.create_hosted_shorts_job_with_studio_settings(
      p_workspace_id, p_idempotency_key, p_channel_id, p_topic,
      p_title, p_script, p_platform_ids, p_platform_locales,
      jsonb_build_object('trend_context', jsonb_build_object(
        'trend_approval_id', '$trend_approval_id'
      ))
    );
  \$function\$;
  GRANT EXECUTE ON FUNCTION public.nexus_test_create_hosted_shorts_job(
    text, text, uuid, text, text, text, text[], jsonb
  ) TO authenticated;
"

# A separate workspace admin must review the creator's job; self-approval is forbidden.
"${psql_base[@]}" --command "
  INSERT INTO public.workspace_members (workspace_id, user_id, role)
  VALUES ('$workspace_a', '$user_c', 'admin');
"

channels="$("${psql_base[@]}" --command "
  INSERT INTO public.shorts_channels (
    workspace_id, platform, provider_channel_id, display_name, created_by
  ) VALUES
    ('$workspace_a', 'youtube', 'variant-a-youtube', 'Variant A YouTube', '$user_a'),
    ('$workspace_a', 'tiktok', 'variant-a-tiktok', 'Variant A TikTok', '$user_a')
  RETURNING platform || ':' || channel_id;
")"
youtube_channel="$(printf '%s\n' "$channels" | awk -F: '$1=="youtube"{print $2}')"
test -n "$youtube_channel"

job_id="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.nexus_test_create_hosted_shorts_job(
    '$workspace_a', 'variant-integration-job-0001', '$youtube_channel', 'Variant inventory integration test',
    'Variant title', 'Variant script', ARRAY['youtube','tiktok']::text[],
    jsonb_build_object('tiktok','ja-JP')
  )->>'job_id';
  COMMIT;
")"
test -n "$job_id"

replayed_job_id="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.nexus_test_create_hosted_shorts_job(
    '$workspace_a', 'variant-integration-job-0001', '$youtube_channel',
    'Variant inventory integration test', 'Variant title', 'Variant script',
    ARRAY['youtube','tiktok']::text[], jsonb_build_object('tiktok','ja-JP')
  )->>'job_id';
  COMMIT;
")"
test "$replayed_job_id" = "$job_id"
single_job_count="$("${psql_base[@]}" --command "
  SELECT count(*) FROM public.shorts_jobs
   WHERE workspace_id = '$workspace_a'
     AND created_by = '$user_a'
     AND idempotency_key = 'variant-integration-job-0001';
")"
test "$single_job_count" = "1"
single_job_conflict="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.nexus_test_create_hosted_shorts_job(
    '$workspace_a', 'variant-integration-job-0001', '$youtube_channel',
    'Different topic with same key', 'Variant title', 'Variant script',
    ARRAY['youtube','tiktok']::text[], jsonb_build_object('tiktok','ja-JP')
  )->>'error';
  COMMIT;
")"
test "$single_job_conflict" = "idempotency_conflict"

own_variant_count="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT count(*) FROM public.shorts_job_platform_variants
   WHERE workspace_id = '$workspace_a' AND job_id = '$job_id';
  COMMIT;
")"
test "$own_variant_count" = "2"

locale_count="$("${psql_base[@]}" --command "
  SELECT count(*) FROM public.shorts_job_platform_variants
   WHERE workspace_id = '$workspace_a' AND job_id = '$job_id'
     AND platform_id = 'tiktok' AND locale = 'ja-JP';
")"
test "$locale_count" = "1"

original_role_count="$("${psql_base[@]}" --command "
  SELECT count(*) FROM public.shorts_job_platform_variants
   WHERE workspace_id = '$workspace_a' AND job_id = '$job_id'
     AND platform_id = 'youtube' AND metadata ->> 'output_role' = 'original';
")"
adaptation_role_count="$("${psql_base[@]}" --command "
  SELECT count(*) FROM public.shorts_job_platform_variants
   WHERE workspace_id = '$workspace_a' AND job_id = '$job_id'
     AND platform_id = 'tiktok' AND metadata ->> 'output_role' = 'adaptation'
     AND (metadata ->> 'requires_creative_adaptation')::boolean = true;
")"
test "$original_role_count" = "1"
test "$adaptation_role_count" = "1"


# Put both derivatives into review_pending with private asset references, then
# verify one authenticated RPC updates the parent job and every variant atomically.
"${psql_base[@]}" --command "
  INSERT INTO public.shorts_assets (
    workspace_id, created_by, asset_kind, storage_key, media_type, size_bytes, checksum_sha256
  )
  SELECT workspace_id, '$user_a', 'rendered_video',
         workspace_id || '/' || job_id || '/' || platform_id || '.mp4',
         'video/mp4', 2048, repeat('a', 64)
    FROM public.shorts_job_platform_variants
   WHERE workspace_id = '$workspace_a' AND job_id = '$job_id';
  UPDATE public.shorts_job_platform_variants AS v
     SET status = 'review_pending',
         asset_id = a.asset_id,
         storage_key = a.storage_key
    FROM public.shorts_assets AS a
   WHERE v.workspace_id = '$workspace_a' AND v.job_id = '$job_id'
     AND a.workspace_id = v.workspace_id
     AND a.storage_key = v.workspace_id || '/' || v.job_id || '/' || v.platform_id || '.mp4';
  UPDATE public.shorts_jobs
     SET stage = 'review_pending'
   WHERE workspace_id = '$workspace_a' AND job_id = '$job_id';
"
if psql --no-psqlrc --quiet --tuples-only --no-align --set ON_ERROR_STOP=1 --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.review_hosted_shorts_job('$job_id', 'approve');
  COMMIT;
" >/dev/null 2>&1; then
  echo "A creator must not approve their own job." >&2
  exit 1
fi
reviewed_variant_count="$(psql --no-psqlrc --quiet --tuples-only --no-align --set ON_ERROR_STOP=1 --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_c\",\"role\":\"authenticated\"}';
  SELECT public.review_hosted_shorts_job('$job_id', 'approve')->>'variant_count';
  COMMIT;
")"
test "$reviewed_variant_count" = "2"
approved_parent_count="$(psql --no-psqlrc --quiet --tuples-only --no-align --set ON_ERROR_STOP=1 --command "
  SELECT count(*) FROM public.shorts_jobs
   WHERE workspace_id = '$workspace_a' AND job_id = '$job_id'
     AND approval_status = 'approved' AND approved_by = '$user_c';
")"
approved_variant_count="$("${psql_base[@]}" --command "
  SELECT count(*) FROM public.shorts_job_platform_variants
   WHERE workspace_id = '$workspace_a' AND job_id = '$job_id'
     AND status = 'approved';
")"
test "$approved_parent_count" = "1"
test "$approved_variant_count" = "2"

if "${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_b\",\"role\":\"authenticated\"}';
  SELECT public.review_hosted_shorts_job('$job_id', 'reject');
  COMMIT;
" >/dev/null 2>&1; then
  echo "A user outside the workspace must not review another tenant's job." >&2
  exit 1
fi

foreign_variant_count="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_b\",\"role\":\"authenticated\"}';
  SELECT count(*) FROM public.shorts_job_platform_variants
   WHERE workspace_id = '$workspace_a';
  COMMIT;
")"
test "$foreign_variant_count" = "0"

if "${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.nexus_test_create_hosted_shorts_job(
    '$workspace_a', 'variant-invalid-locale-key-0001', '$youtube_channel', 'Mismatched locale attempt',
    '', '', ARRAY['youtube']::text[], jsonb_build_object('tiktok','ja-JP')
  );
  COMMIT;
" >/dev/null 2>&1; then
  echo "A locale must map to one of the selected target platforms." >&2
  exit 1
fi

if "${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.nexus_test_create_hosted_shorts_job(
    '$workspace_a', 'variant-invalid-syntax-key-0001', '$youtube_channel', 'Invalid locale syntax attempt',
    '', '', ARRAY['youtube']::text[], jsonb_build_object('youtube','not a locale')
  );
  COMMIT;
" >/dev/null 2>&1; then
  echo "Platform locale values must use BCP-47 language tags." >&2
  exit 1
fi

if "${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  INSERT INTO public.shorts_job_platform_variants (
    workspace_id, job_id, platform_id, target_channel_id
  ) VALUES ('$workspace_a', '$job_id', 'facebook', '$youtube_channel');
  COMMIT;
" >/dev/null 2>&1; then
  echo "Authenticated clients must not directly insert platform variant inventory." >&2
  exit 1
fi

if "${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.nexus_test_create_hosted_shorts_job(
    '$workspace_b', 'variant-foreign-workspace-key-0001', '$youtube_channel', 'Foreign workspace attempt',
    '', '', ARRAY['youtube']::text[]
  );
  COMMIT;
" >/dev/null 2>&1; then
  echo "A workspace member must not create a job in another tenant." >&2
  exit 1
fi


# Verify all-or-nothing hybrid batch creation and idempotent replay.
batch_plan="jsonb_build_object(
  'daily_target', 30,
  'original_content_count', 15,
  'adapted_variant_count', 15,
  'minimum_per_site', 5,
  'site_targets', jsonb_build_object('youtube', 15, 'tiktok', 15),
  'trend_approval_ids', jsonb_build_array('$trend_approval_id')
)"
batch_jobs="(SELECT jsonb_agg(jsonb_build_object(
  'channel_id', '$youtube_channel',
  'topic', 'Atomic batch topic ' || job_no,
  'title', 'Batch ' || job_no,
  'script', 'Batch script ' || job_no,
  'platform_ids', jsonb_build_array('youtube','tiktok'),
  'platform_locales', CASE WHEN job_no = 1 THEN jsonb_build_object('tiktok','ja-JP') ELSE '{}'::jsonb END,
  'trend_approval_id', '$trend_approval_id'
) ORDER BY job_no) FROM generate_series(1,15) AS jobs(job_no))"
mismatch_jobs="(SELECT jsonb_agg(jsonb_build_object(
  'channel_id', '$youtube_channel',
  'topic', 'Different payload topic ' || job_no,
  'title', '',
  'script', '',
  'platform_ids', jsonb_build_array('youtube','tiktok'),
  'trend_approval_id', '$trend_approval_id'
) ORDER BY job_no) FROM generate_series(1,15) AS jobs(job_no))"
rollback_jobs="((SELECT jsonb_agg(jsonb_build_object(
  'channel_id', '$youtube_channel',
  'topic', 'Rollback valid topic ' || job_no,
  'title', '',
  'script', '',
  'platform_ids', jsonb_build_array('youtube','tiktok'),
  'platform_locales', '{}'::jsonb,
  'trend_approval_id', '$trend_approval_id'
) ORDER BY job_no) FROM generate_series(1,14) AS jobs(job_no))
|| jsonb_build_array(jsonb_build_object(
  'channel_id', '$youtube_channel',
  'topic', 'Rollback invalid fifteenth topic',
  'title', '',
  'script', '',
  'platform_ids', jsonb_build_array('youtube','tiktok'),
  'platform_locales', jsonb_build_object('instagram','ja-JP'),
  'trend_approval_id', '$trend_approval_id'
)))"
batch_id="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.create_hosted_shorts_job_batch(
    '$workspace_a', 'batch-idempotency-20261130',
    $batch_plan, $batch_jobs
  )->>'batch_id';
  COMMIT;
")"
test -n "$batch_id"
batch_counts="$("${psql_base[@]}" --command "
  SELECT job_count || ':' || variant_count || ':' || cardinality(job_ids)
    FROM public.shorts_production_batches
   WHERE batch_id = '$batch_id' AND workspace_id = '$workspace_a';
")"
test "$batch_counts" = "15:30:15"
batch_variant_count="$("${psql_base[@]}" --command "
  SELECT count(*)
    FROM public.shorts_job_platform_variants AS variant
    JOIN public.shorts_production_batches AS batch
      ON variant.job_id = ANY(batch.job_ids)
   WHERE batch.batch_id = '$batch_id'
     AND variant.workspace_id = '$workspace_a';
")"
test "$batch_variant_count" = "30"
batch_original_count="$("${psql_base[@]}" --command "
  SELECT count(*)
    FROM public.shorts_job_platform_variants AS variant
    JOIN public.shorts_production_batches AS batch
      ON variant.job_id = ANY(batch.job_ids)
   WHERE batch.batch_id = '$batch_id'
     AND variant.workspace_id = '$workspace_a'
     AND variant.metadata ->> 'output_role' = 'original';
")"
batch_adaptation_count="$("${psql_base[@]}" --command "
  SELECT count(*)
    FROM public.shorts_job_platform_variants AS variant
    JOIN public.shorts_production_batches AS batch
      ON variant.job_id = ANY(batch.job_ids)
   WHERE batch.batch_id = '$batch_id'
     AND variant.workspace_id = '$workspace_a'
     AND variant.metadata ->> 'output_role' = 'adaptation'
     AND (variant.metadata ->> 'requires_creative_adaptation')::boolean = true;
")"
test "$batch_original_count" = "15"
test "$batch_adaptation_count" = "15"

replayed_batch_id="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.create_hosted_shorts_job_batch(
    '$workspace_a', 'batch-idempotency-20261130',
    $batch_plan, $batch_jobs
  )->>'batch_id';
  COMMIT;
")"
test "$replayed_batch_id" = "$batch_id"
batch_total="$("${psql_base[@]}" --command "
  SELECT count(*) FROM public.shorts_production_batches
   WHERE workspace_id = '$workspace_a' AND idempotency_key = 'batch-idempotency-20261130';
")"
test "$batch_total" = "1"

mismatch_error="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.create_hosted_shorts_job_batch(
    '$workspace_a', 'batch-idempotency-20261130',
    $batch_plan,
    $mismatch_jobs
  )->>'error';
  COMMIT;
" 2>/dev/null
)"
test "$mismatch_error" = "idempotency_conflict"

if "${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_b\",\"role\":\"authenticated\"}';
  SELECT public.create_hosted_shorts_job_batch(
    '$workspace_a', 'foreign-batch-20261130', $batch_plan, $batch_jobs
  );
  COMMIT;
" >/dev/null 2>&1; then
  echo "A user outside the workspace must not create a production batch." >&2
  exit 1
fi

# A later invalid item must roll back the earlier job and the batch row.
jobs_before_rollback="$("${psql_base[@]}" --command "SELECT count(*) FROM public.shorts_jobs WHERE workspace_id = '$workspace_a';")"
if "${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.create_hosted_shorts_job_batch(
    '$workspace_a', 'batch-rollback-20261130',
    $batch_plan,
    $rollback_jobs
  );
  COMMIT;
" >/dev/null 2>&1; then
  echo "An invalid later batch item must roll back the entire batch." >&2
  exit 1
fi
jobs_after_rollback="$("${psql_base[@]}" --command "SELECT count(*) FROM public.shorts_jobs WHERE workspace_id = '$workspace_a';")"
rollback_batches="$("${psql_base[@]}" --command "SELECT count(*) FROM public.shorts_production_batches WHERE workspace_id = '$workspace_a' AND idempotency_key = 'batch-rollback-20261130';")"
test "$jobs_before_rollback" = "$jobs_after_rollback"
test "$rollback_batches" = "0"


# Verify an owner/editor can requeue exactly one failed derivative while the
# parent job is awaiting human review; the worker will claim the parent again.
retry_job_id="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT (public.nexus_test_create_hosted_shorts_job(
    '$workspace_a', 'variant-retry-job-key-0001', '$youtube_channel', 'Failed variant retry integration test',
    'Retry title', 'Retry script', ARRAY['youtube']::text[], '{}'::jsonb
  )->>'job_id');
  COMMIT;
")"
test -n "$retry_job_id"
retry_variant_id="$("${psql_base[@]}" --command "
  UPDATE public.shorts_jobs SET stage='review_pending'
   WHERE workspace_id='$workspace_a' AND job_id='$retry_job_id';
  UPDATE public.shorts_job_platform_variants
     SET status='failed',failure_code='ffmpeg_failed'
   WHERE workspace_id='$workspace_a' AND job_id='$retry_job_id'
  RETURNING variant_id;
")"
test -n "$retry_variant_id"
retry_result="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.retry_failed_shorts_job_platform_variant(
    '$workspace_a','$retry_job_id','$retry_variant_id'
  )->>'status';
  COMMIT;
")"
test "$retry_result" = "queued"
retry_state="$("${psql_base[@]}" --command "
  SELECT j.stage || ':' || v.status || ':' || COALESCE(v.failure_code,'')
    FROM public.shorts_jobs AS j
    JOIN public.shorts_job_platform_variants AS v
      ON v.workspace_id=j.workspace_id AND v.job_id=j.job_id
   WHERE j.workspace_id='$workspace_a' AND j.job_id='$retry_job_id'
     AND v.variant_id='$retry_variant_id';
")"
test "$retry_state" = "queued:queued:"
not_retryable="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.retry_failed_shorts_job_platform_variant(
    '$workspace_a','$retry_job_id','$retry_variant_id'
  )->>'error';
  COMMIT;
")"
test "$not_retryable" = "not_retryable"

if "${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_b\",\"role\":\"authenticated\"}';
  SELECT public.retry_failed_shorts_job_platform_variant(
    '$workspace_a','$retry_job_id','$retry_variant_id'
  );
  COMMIT;
" >/dev/null 2>&1; then
  echo "A user outside the workspace must not retry a failed platform variant." >&2
  exit 1
fi


# Verify rejected-job revisions are isolated from ordinary idempotent job creation.
collision_key="revision-collision-key-20261202"
normal_collision_job_id="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.nexus_test_create_hosted_shorts_job(
    '$workspace_a', '$collision_key', '$youtube_channel',
    'Revision collision topic', 'Revision title', 'Revision script',
    ARRAY['youtube']::text[], '{}'::jsonb
  )->>'job_id';
  COMMIT;
")"
test -n "$normal_collision_job_id"

rejected_parent_job_id="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.nexus_test_create_hosted_shorts_job(
    '$workspace_a', 'revision-parent-job-key-0001', '$youtube_channel',
    'Rejected revision parent', 'Parent title', 'Parent script',
    ARRAY['youtube']::text[], '{}'::jsonb
  )->>'job_id';
  COMMIT;
")"
test -n "$rejected_parent_job_id"
"${psql_base[@]}" --command "
  INSERT INTO public.shorts_assets (
    workspace_id, created_by, asset_kind, storage_key, media_type, size_bytes, checksum_sha256
  )
  SELECT workspace_id, '$user_a', 'rendered_video',
         workspace_id || '/' || job_id || '/revision-parent-' || platform_id || '.mp4',
         'video/mp4', 2048, repeat('b', 64)
    FROM public.shorts_job_platform_variants
   WHERE workspace_id='$workspace_a' AND job_id='$rejected_parent_job_id';
  UPDATE public.shorts_job_platform_variants AS variant
     SET status='review_pending',
         asset_id=asset.asset_id,
         storage_key=asset.storage_key
    FROM public.shorts_assets AS asset
   WHERE variant.workspace_id='$workspace_a'
     AND variant.job_id='$rejected_parent_job_id'
     AND asset.workspace_id=variant.workspace_id
     AND asset.storage_key=variant.workspace_id || '/' || variant.job_id || '/revision-parent-' || variant.platform_id || '.mp4';
  UPDATE public.shorts_jobs
     SET stage='review_pending'
   WHERE workspace_id='$workspace_a' AND job_id='$rejected_parent_job_id';
"
if "${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.review_hosted_shorts_job('$rejected_parent_job_id', 'reject');
  COMMIT;
" >/dev/null 2>&1; then
  echo "A creator must not reject their own job." >&2
  exit 1
fi
"${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_c\",\"role\":\"authenticated\"}';
  SELECT public.review_hosted_shorts_job('$rejected_parent_job_id', 'reject');
  COMMIT;
"
rejected_parent_state="$("${psql_base[@]}" --command "
  SELECT stage || ':' || approval_status
    FROM public.shorts_jobs
   WHERE workspace_id='$workspace_a' AND job_id='$rejected_parent_job_id';
")"
test "$rejected_parent_state" = "cancelled:rejected"

collision_error="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.create_hosted_shorts_job_revision(
    '$workspace_a', '$rejected_parent_job_id'::uuid, '$collision_key',
    'Revision collision topic', 'Revision title', 'Revision script',
    ARRAY['youtube']::text[], '{}'::jsonb
  )->>'error';
  COMMIT;
")"
test "$collision_error" = "revision_idempotency_conflict"
normal_job_parent="$("${psql_base[@]}" --command "
  SELECT COALESCE(revision_of_job_id::text, '')
    FROM public.shorts_jobs
   WHERE workspace_id='$workspace_a' AND job_id='$normal_collision_job_id';
")"
test -z "$normal_job_parent"

revision_job_id="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.create_hosted_shorts_job_revision(
    '$workspace_a', '$rejected_parent_job_id'::uuid, 'revision-valid-key-20261202',
    'Revised topic', 'Revised title', 'Revised script',
    NULL, '{}'::jsonb
  )->'job'->>'job_id';
  COMMIT;
")"
test -n "$revision_job_id"
revision_replay="$("${psql_base[@]}" --command "
  BEGIN;
  SET LOCAL ROLE authenticated;
  SET LOCAL request.jwt.claims = '{\"sub\":\"$user_a\",\"role\":\"authenticated\"}';
  SELECT public.create_hosted_shorts_job_revision(
    '$workspace_a', '$rejected_parent_job_id'::uuid, 'revision-valid-key-20261202',
    'Revised topic', 'Revised title', 'Revised script',
    NULL, '{}'::jsonb
  )->>'idempotent_replay';
  COMMIT;
")"
test "$revision_replay" = "true"
revision_parent="$("${psql_base[@]}" --command "
  SELECT revision_of_job_id::text
    FROM public.shorts_jobs
   WHERE workspace_id='$workspace_a' AND job_id='$revision_job_id';
")"
test "$revision_parent" = "$rejected_parent_job_id"
revision_child_count="$("${psql_base[@]}" --command "
  SELECT count(*) FROM public.shorts_jobs
   WHERE workspace_id='$workspace_a' AND revision_of_job_id='$rejected_parent_job_id';
")"
test "$revision_child_count" = "1"

echo "Platform variants, production batches, and rejected-job revisions: atomic creation, idempotent replay, rollback, tenant isolation, and failed-variant retry passed."
