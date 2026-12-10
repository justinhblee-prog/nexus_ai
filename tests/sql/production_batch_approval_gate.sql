\set ON_ERROR_STOP on

CREATE ROLE authenticated NOLOGIN;
CREATE ROLE anon NOLOGIN;
CREATE SCHEMA auth;
CREATE SCHEMA private;

CREATE TABLE public.workspace_members (
  workspace_id text NOT NULL,
  user_id uuid NOT NULL,
  role text NOT NULL,
  PRIMARY KEY (workspace_id, user_id)
);

CREATE TABLE public.workspace_approval_policies (
  workspace_id text PRIMARY KEY,
  production_approval_mode text NOT NULL DEFAULT 'required',
  prevent_self_approval boolean NOT NULL DEFAULT true
);

CREATE TABLE public.workspace_trend_approvals (
  approval_id uuid PRIMARY KEY,
  workspace_id text NOT NULL,
  topic text NOT NULL,
  region text NOT NULL,
  category text NOT NULL,
  source_name text NOT NULL,
  source_url text NOT NULL,
  status text NOT NULL
);

CREATE TABLE public.shorts_jobs (
  workspace_id text NOT NULL,
  job_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_by uuid NOT NULL,
  channel_id uuid NOT NULL,
  topic text NOT NULL,
  title text NOT NULL DEFAULT '',
  script text NOT NULL DEFAULT '',
  idempotency_key text NOT NULL,
  idempotency_payload jsonb NOT NULL,
  stage text NOT NULL DEFAULT 'queued',
  studio_settings_version integer NOT NULL DEFAULT 0,
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, created_by, idempotency_key)
);

CREATE TABLE public.shorts_job_studio_settings (
  workspace_id text NOT NULL,
  job_id uuid NOT NULL,
  settings jsonb NOT NULL,
  updated_by uuid NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (workspace_id, job_id)
);

CREATE TABLE public.workspace_production_approvals (
  approval_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL,
  job_id uuid NOT NULL,
  requested_by uuid NOT NULL,
  status text NOT NULL DEFAULT 'pending',
  reviewed_by uuid,
  reviewed_at timestamptz,
  UNIQUE (workspace_id, job_id)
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
  p_idempotency_key text,
  p_channel_id uuid,
  p_topic text,
  p_title text,
  p_script text,
  p_platform_ids text[],
  p_platform_locales jsonb
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path TO ''
AS $function$
DECLARE
  v_job public.shorts_jobs%ROWTYPE;
BEGIN
  INSERT INTO public.shorts_jobs (
    workspace_id, created_by, channel_id, topic, title, script,
    idempotency_key, idempotency_payload, stage
  ) VALUES (
    p_workspace_id, auth.uid(), p_channel_id, p_topic, p_title, p_script,
    p_idempotency_key,
    jsonb_build_object(
      'channel_id', p_channel_id, 'topic', p_topic, 'title', p_title,
      'script', p_script, 'platform_ids', to_jsonb(p_platform_ids),
      'platform_locales', p_platform_locales
    ),
    'queued'
  )
  RETURNING * INTO v_job;
  RETURN to_jsonb(v_job) || jsonb_build_object('idempotent_replay', false);
END;
$function$;

CREATE OR REPLACE FUNCTION public.create_hosted_shorts_job(
  p_workspace_id text,
  p_channel_id uuid,
  p_topic text,
  p_title text,
  p_script text,
  p_platform_ids text[],
  p_platform_locales jsonb
)
RETURNS jsonb
LANGUAGE sql
SECURITY DEFINER
SET search_path TO ''
AS $function$
  SELECT public.create_hosted_shorts_job(
    p_workspace_id,
    'legacy-' || gen_random_uuid()::text,
    p_channel_id,
    p_topic,
    p_title,
    p_script,
    p_platform_ids,
    p_platform_locales
  );
$function$;

CREATE OR REPLACE FUNCTION public.save_hosted_shorts_job_studio_settings(
  p_workspace_id text,
  p_job_id uuid,
  p_settings jsonb
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path TO ''
AS $function$
DECLARE
  v_stage text;
BEGIN
  IF auth.uid() IS NULL
     OR NOT private.has_workspace_role(p_workspace_id, ARRAY['owner','admin','editor']) THEN
    RAISE EXCEPTION 'workspace editor role required' USING ERRCODE = '42501';
  END IF;
  SELECT stage INTO v_stage
  FROM public.shorts_jobs
  WHERE workspace_id = p_workspace_id AND job_id = p_job_id
  FOR UPDATE;
  IF NOT FOUND OR v_stage <> 'queued' THEN
    RAISE EXCEPTION 'Studio settings can only be saved before rendering' USING ERRCODE = '55000';
  END IF;
  INSERT INTO public.shorts_job_studio_settings (
    workspace_id, job_id, settings, updated_by, updated_at
  ) VALUES (
    p_workspace_id, p_job_id, p_settings, auth.uid(), now()
  )
  ON CONFLICT (workspace_id, job_id) DO UPDATE SET
    settings = EXCLUDED.settings,
    updated_by = EXCLUDED.updated_by,
    updated_at = now();
  UPDATE public.shorts_jobs
  SET studio_settings_version = studio_settings_version + 1,
      updated_at = now()
  WHERE workspace_id = p_workspace_id AND job_id = p_job_id;
  RETURN jsonb_build_object('saved', true, 'job_id', p_job_id);
END;
$function$;

INSERT INTO public.workspace_members (workspace_id, user_id, role)
VALUES
  ('ws_approval_gate', '11111111-1111-4111-8111-111111111111', 'editor');

INSERT INTO public.workspace_approval_policies (workspace_id, production_approval_mode)
VALUES ('ws_approval_gate', 'required');

INSERT INTO public.workspace_trend_approvals (
  approval_id, workspace_id, topic, region, category, source_name, source_url, status
) VALUES
  ('22222222-2222-4222-8222-222222222222', 'ws_approval_gate',
   'Approved source trend', 'KR', 'Technology', 'Google Trends KR',
   'https://trends.google.com/trends/trendingsearches/daily?geo=KR', 'approved'),
  ('33333333-3333-4333-8333-333333333333', 'ws_approval_gate',
   'Pending source trend', 'KR', 'Technology', 'Naver DataLab', 'https://datalab.naver.com/', 'pending'),
  ('44444444-4444-4444-8444-444444444444', 'ws_other_workspace',
   'Other workspace trend', 'US', 'Technology', 'Google Trends US', 'https://trends.google.com/', 'approved');

\i supabase/migrations/20261210061127_nexus_production_batch_approved_trend_gate.sql

SET request.jwt.claim.sub = '11111111-1111-4111-8111-111111111111';

DO $test$
DECLARE
  v_jobs jsonb := '[]'::jsonb;
  v_plan jsonb;
  v_result jsonb;
  v_stored_plan jsonb;
  v_index integer;
  v_pending_count integer;
  v_pending_job_count integer;
BEGIN
  FOR v_index IN 1..15 LOOP
    v_jobs := v_jobs || jsonb_build_array(jsonb_build_object(
      'channel_id', '55555555-5555-4555-8555-555555555555',
      'topic', format('Approved-source script %s', v_index),
      'title', format('Script %s', v_index),
      'script', format('Generated script %s', v_index),
      'platform_ids', jsonb_build_array('youtube', 'tiktok'),
      'platform_locales', '{}'::jsonb,
      'trend_approval_id', '22222222-2222-4222-8222-222222222222'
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
  IF v_result ->> 'status' <> 'queued_for_render'
     OR v_result ->> 'production_approval_status' <> 'pending' THEN
    RAISE EXCEPTION 'approved trend batch did not enter production approval: %', v_result;
  END IF;

  SELECT plan INTO v_stored_plan
  FROM public.shorts_production_batches
  WHERE workspace_id = 'ws_approval_gate'
    AND idempotency_key = 'approval-gate-valid-001';
  IF v_stored_plan -> 'trend_sources' -> 0 ->> 'source_name' <> 'Google Trends KR'
     OR v_stored_plan -> 'trend_sources' -> 0 ->> 'topic' <> 'Approved source trend' THEN
    RAISE EXCEPTION 'canonical approved trend provenance was not persisted: %', v_stored_plan;
  END IF;

  SELECT count(*)::integer INTO v_pending_count
  FROM public.workspace_production_approvals
  WHERE workspace_id = 'ws_approval_gate' AND status = 'pending';
  SELECT count(*)::integer INTO v_pending_job_count
  FROM public.shorts_jobs
  WHERE workspace_id = 'ws_approval_gate' AND stage = 'production_approval_pending';
  IF v_pending_count <> 15 OR v_pending_job_count <> 15 THEN
    RAISE EXCEPTION 'batch did not create 15 production approval holds (approvals %, jobs %)',
      v_pending_count, v_pending_job_count;
  END IF;

  IF EXISTS (
    SELECT 1 FROM public.shorts_job_studio_settings
    WHERE workspace_id = 'ws_approval_gate'
      AND settings -> 'trend_context' ->> 'trend_approval_id'
        <> '22222222-2222-4222-8222-222222222222'
  ) THEN
    RAISE EXCEPTION 'a batch job was not linked to its approved trend context';
  END IF;

  -- Idempotent replay reports a rejected final approval instead of hiding it.
  UPDATE public.workspace_production_approvals
  SET status = 'rejected'
  WHERE workspace_id = 'ws_approval_gate';
  v_result := public.create_hosted_shorts_job_batch(
    'ws_approval_gate', 'approval-gate-valid-001', v_plan, v_jobs
  );
  IF v_result ->> 'production_approval_status' <> 'rejected' THEN
    RAISE EXCEPTION 'replay did not report rejected final approval: %', v_result;
  END IF;
  UPDATE public.workspace_production_approvals
  SET status = 'pending'
  WHERE workspace_id = 'ws_approval_gate';

  -- Direct editor calls to the wrapper cannot omit first approval under required policy.
  BEGIN
    PERFORM public.create_hosted_shorts_job_with_studio_settings(
      'ws_approval_gate', 'direct-no-trend-context-001',
      '55555555-5555-4555-8555-555555555555',
      'Unapproved manual topic', '', '',
      ARRAY['youtube'], '{}'::jsonb, '{}'::jsonb
    );
    RAISE EXCEPTION 'editor direct RPC unexpectedly bypassed first trend approval';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;

  -- The low-level SECURITY DEFINER job creator is no longer executable by authenticated users.
  IF has_function_privilege(
    'authenticated',
    'public.create_hosted_shorts_job(text,text,uuid,text,text,text,text[],jsonb)'::regprocedure,
    'EXECUTE'
  ) THEN
    RAISE EXCEPTION 'authenticated role can still execute the low-level job RPC';
  END IF;

  -- Pending approvals must not authorize the SECURITY DEFINER batch RPC.
  v_plan := jsonb_set(
    v_plan, '{trend_approval_ids}',
    jsonb_build_array('33333333-3333-4333-8333-333333333333')
  );
  v_jobs := (
    SELECT jsonb_agg(jsonb_set(job, '{trend_approval_id}', '"33333333-3333-4333-8333-333333333333"'::jsonb))
    FROM jsonb_array_elements(v_jobs) AS selected(job)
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
  v_jobs := (
    SELECT jsonb_agg(jsonb_set(job, '{trend_approval_id}', '"44444444-4444-4444-8444-444444444444"'::jsonb))
    FROM jsonb_array_elements(v_jobs) AS selected(job)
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
  v_jobs := (
    SELECT jsonb_agg(jsonb_set(job, '{trend_approval_id}', '"22222222-2222-4222-8222-222222222222"'::jsonb))
    FROM jsonb_array_elements(v_jobs) AS selected(job)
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
