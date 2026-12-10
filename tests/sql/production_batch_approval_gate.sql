\set ON_ERROR_STOP on

CREATE SCHEMA auth;
CREATE SCHEMA private;

CREATE TABLE public.workspace_members (
  workspace_id text NOT NULL,
  user_id uuid NOT NULL,
  role text NOT NULL,
  PRIMARY KEY (workspace_id, user_id)
);

CREATE TABLE public.workspace_trend_approvals (
  approval_id uuid PRIMARY KEY,
  workspace_id text NOT NULL,
  topic text NOT NULL,
  region text,
  category text,
  source_name text,
  source_url text,
  status text NOT NULL
);

CREATE TABLE public.shorts_production_batches (
  batch_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL,
  created_by uuid NOT NULL,
  idempotency_key text NOT NULL,
  request_fingerprint text NOT NULL,
  plan jsonb NOT NULL,
  job_count integer NOT NULL,
  variant_count integer NOT NULL,
  status text NOT NULL DEFAULT 'queued_for_render',
  job_ids uuid[] NOT NULL DEFAULT ARRAY[]::uuid[],
  UNIQUE (workspace_id, created_by, idempotency_key)
);

CREATE OR REPLACE FUNCTION auth.uid()
RETURNS uuid
LANGUAGE sql
STABLE
AS $function$
  SELECT NULLIF(current_setting('request.jwt.claim.sub', true), '')::uuid;
$function$;

CREATE OR REPLACE FUNCTION private.has_workspace_role(p_workspace_id text, p_roles text[])
RETURNS boolean
LANGUAGE sql
STABLE
AS $function$
  SELECT EXISTS (
    SELECT 1
    FROM public.workspace_members AS member
    WHERE member.workspace_id = p_workspace_id
      AND member.user_id = auth.uid()
      AND member.role = ANY(p_roles)
  );
$function$;

CREATE OR REPLACE FUNCTION public.create_hosted_shorts_job(
  p_workspace_id text,
  p_channel_id uuid,
  p_topic text,
  p_title text DEFAULT '',
  p_script text DEFAULT '',
  p_platform_ids text[] DEFAULT NULL,
  p_platform_locales jsonb DEFAULT '{}'::jsonb
)
RETURNS jsonb
LANGUAGE sql
AS $function$
  SELECT jsonb_build_object('job_id', gen_random_uuid());
$function$;

INSERT INTO public.workspace_members (workspace_id, user_id, role)
VALUES
  ('ws_approval_gate', '11111111-1111-4111-8111-111111111111', 'owner');

INSERT INTO public.workspace_trend_approvals (
  approval_id, workspace_id, topic, region, category, source_name, source_url, status
) VALUES
  ('22222222-2222-4222-8222-222222222222', 'ws_approval_gate',
   'Approved source trend', 'KR', 'Technology', 'Google Trends KR',
   'https://trends.google.com/trends/trendingsearches/daily?geo=KR', 'approved'),
  ('33333333-3333-4333-8333-333333333333', 'ws_approval_gate',
   'Pending source trend', 'KR', 'Technology', 'Naver DataLab', NULL, 'pending'),
  ('44444444-4444-4444-8444-444444444444', 'ws_other_workspace',
   'Other workspace trend', 'US', 'Technology', 'Google Trends US', NULL, 'approved');

\i supabase/migrations/20261210061127_nexus_production_batch_approved_trend_gate.sql

SET request.jwt.claim.sub = '11111111-1111-4111-8111-111111111111';

DO $test$
DECLARE
  v_jobs jsonb := '[]'::jsonb;
  v_plan jsonb;
  v_result jsonb;
  v_stored_plan jsonb;
  v_index integer;
BEGIN
  FOR v_index IN 1..15 LOOP
    v_jobs := v_jobs || jsonb_build_array(jsonb_build_object(
      'channel_id', '55555555-5555-4555-8555-555555555555',
      'topic', format('Approved-source script %s', v_index),
      'title', format('Script %s', v_index),
      'script', format('Generated script %s', v_index),
      'platform_ids', jsonb_build_array('youtube', 'tiktok'),
      'platform_locales', '{}'::jsonb
    ));
  END LOOP;

  v_plan := jsonb_build_object(
    'minimum_per_site', 5,
    'daily_target', 30,
    'original_content_count', 15,
    'adapted_variant_count', 15,
    'site_targets', jsonb_build_object('youtube', 15, 'tiktok', 15),
    'trend_approval_ids', jsonb_build_array('22222222-2222-4222-8222-222222222222')
  );

  v_result := public.create_hosted_shorts_job_batch(
    'ws_approval_gate', 'approval-gate-valid-001', v_plan, v_jobs
  );
  IF v_result ->> 'status' <> 'queued_for_render' THEN
    RAISE EXCEPTION 'approved trend batch was not created: %', v_result;
  END IF;

  SELECT plan INTO v_stored_plan
  FROM public.shorts_production_batches
  WHERE workspace_id = 'ws_approval_gate'
    AND idempotency_key = 'approval-gate-valid-001';
  IF v_stored_plan -> 'trend_sources' -> 0 ->> 'source_name' <> 'Google Trends KR'
     OR v_stored_plan -> 'trend_sources' -> 0 ->> 'topic' <> 'Approved source trend' THEN
    RAISE EXCEPTION 'canonical approved trend provenance was not persisted: %', v_stored_plan;
  END IF;

  -- Pending approvals must not authorize the SECURITY DEFINER RPC.
  v_plan := jsonb_set(
    v_plan, '{trend_approval_ids}',
    jsonb_build_array('33333333-3333-4333-8333-333333333333')
  );
  BEGIN
    PERFORM public.create_hosted_shorts_job_batch(
      'ws_approval_gate', 'approval-gate-pending-001', v_plan, v_jobs
    );
    RAISE EXCEPTION 'pending trend unexpectedly passed the RPC gate';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;

  -- An approved trend from a different workspace must not authorize this batch.
  v_plan := jsonb_set(
    v_plan, '{trend_approval_ids}',
    jsonb_build_array('44444444-4444-4444-8444-444444444444')
  );
  BEGIN
    PERFORM public.create_hosted_shorts_job_batch(
      'ws_approval_gate', 'approval-gate-cross-workspace-001', v_plan, v_jobs
    );
    RAISE EXCEPTION 'cross-workspace trend unexpectedly passed the RPC gate';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;

  -- Missing and duplicate approval IDs must fail closed.
  v_plan := v_plan - 'trend_approval_ids';
  BEGIN
    PERFORM public.create_hosted_shorts_job_batch(
      'ws_approval_gate', 'approval-gate-missing-001', v_plan, v_jobs
    );
    RAISE EXCEPTION 'missing trend approvals unexpectedly passed the RPC gate';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;

  v_plan := jsonb_set(
    v_plan, '{trend_approval_ids}',
    jsonb_build_array(
      '22222222-2222-4222-8222-222222222222',
      '22222222-2222-4222-8222-222222222222'
    )
  );
  BEGIN
    PERFORM public.create_hosted_shorts_job_batch(
      'ws_approval_gate', 'approval-gate-duplicate-001', v_plan, v_jobs
    );
    RAISE EXCEPTION 'duplicate trend approvals unexpectedly passed the RPC gate';
  EXCEPTION WHEN invalid_parameter_value THEN
    NULL;
  END;

  -- Revocation between creation and an idempotent replay must not bypass approval.
  UPDATE public.workspace_trend_approvals
  SET status = 'pending'
  WHERE approval_id = '22222222-2222-4222-8222-222222222222';
  v_plan := jsonb_set(
    v_plan, '{trend_approval_ids}',
    jsonb_build_array('22222222-2222-4222-8222-222222222222')
  );
  BEGIN
    PERFORM public.create_hosted_shorts_job_batch(
      'ws_approval_gate', 'approval-gate-valid-001', v_plan, v_jobs
    );
    RAISE EXCEPTION 'revoked trend approval unexpectedly passed idempotent replay';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;
END;
$test$;
