BEGIN;

CREATE OR REPLACE FUNCTION public.create_hosted_shorts_job_batch(
  p_workspace_id text,
  p_idempotency_key text,
  p_plan jsonb,
  p_jobs jsonb
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path TO ''
AS $function$
DECLARE
  v_batch public.shorts_production_batches%ROWTYPE;
  v_item jsonb;
  v_job jsonb;
  v_job_id uuid;
  v_job_ids uuid[] := ARRAY[]::uuid[];
  v_variant_count integer := 0;
  v_job_count integer := 0;
  v_site_targets jsonb;
  v_fingerprint text;
  v_minimum_per_site integer := 0;
  v_site_count integer := 0;
  v_trend_approval_ids uuid[] := ARRAY[]::uuid[];
  v_approved_count integer := 0;
  v_trend_sources jsonb := '[]'::jsonb;
BEGIN
  IF auth.uid() IS NULL
     OR NOT private.has_workspace_role(p_workspace_id, ARRAY['owner','admin','editor']) THEN
    RAISE EXCEPTION 'workspace editor role required' USING ERRCODE = '42501';
  END IF;
  IF p_idempotency_key IS NULL
     OR length(p_idempotency_key) NOT BETWEEN 8 AND 128
     OR p_idempotency_key !~ '^[A-Za-z0-9._:-]+$' THEN
    RAISE EXCEPTION 'batch idempotency key is invalid' USING ERRCODE = '22023';
  END IF;
  IF p_jobs IS NULL OR jsonb_typeof(p_jobs) IS DISTINCT FROM 'array' THEN
    RAISE EXCEPTION 'batch jobs must be an array' USING ERRCODE = '22023';
  END IF;
  IF jsonb_array_length(p_jobs) NOT BETWEEN 1 AND 100 THEN
    RAISE EXCEPTION 'batch jobs must contain 1 to 100 items' USING ERRCODE = '22023';
  END IF;
  IF p_plan IS NULL
     OR jsonb_typeof(p_plan) IS DISTINCT FROM 'object'
     OR jsonb_typeof(p_plan -> 'site_targets') IS DISTINCT FROM 'object' THEN
    RAISE EXCEPTION 'production plan is invalid' USING ERRCODE = '22023';
  END IF;

  -- Enforce the first trend-approval gate inside the SECURITY DEFINER RPC itself.
  -- API validation alone is insufficient because authenticated users can call this RPC directly.
  IF jsonb_typeof(p_plan -> 'trend_approval_ids') IS DISTINCT FROM 'array' THEN
    RAISE EXCEPTION 'production batch requires first-approved trend sources' USING ERRCODE = '42501';
  END IF;
  IF jsonb_array_length(p_plan -> 'trend_approval_ids') NOT BETWEEN 1 AND 60 THEN
    RAISE EXCEPTION 'production batch requires 1 to 60 approved trend sources' USING ERRCODE = '22023';
  END IF;
  IF EXISTS (
    SELECT 1
    FROM jsonb_array_elements(p_plan -> 'trend_approval_ids') AS selected(value)
    WHERE jsonb_typeof(selected.value) IS DISTINCT FROM 'string'
  ) THEN
    RAISE EXCEPTION 'trend approval IDs must be UUID strings' USING ERRCODE = '22023';
  END IF;

  SELECT array_agg(selected.value::uuid ORDER BY selected.value::uuid)
    INTO v_trend_approval_ids
    FROM jsonb_array_elements_text(p_plan -> 'trend_approval_ids') AS selected(value);

  IF cardinality(v_trend_approval_ids) <> (
    SELECT count(DISTINCT selected.value::uuid)::integer
    FROM jsonb_array_elements_text(p_plan -> 'trend_approval_ids') AS selected(value)
  ) THEN
    RAISE EXCEPTION 'trend approval IDs must be unique' USING ERRCODE = '22023';
  END IF;

  -- Lock matching approval rows so a concurrent reviewer cannot revoke approval
  -- between validation and the atomic batch insert.
  PERFORM approval.approval_id
  FROM public.workspace_trend_approvals AS approval
  WHERE approval.workspace_id = p_workspace_id
    AND approval.approval_id = ANY(v_trend_approval_ids)
    AND approval.status = 'approved'
  ORDER BY approval.approval_id
  FOR SHARE;
  GET DIAGNOSTICS v_approved_count = ROW_COUNT;

  IF v_approved_count <> cardinality(v_trend_approval_ids) THEN
    RAISE EXCEPTION 'every production batch trend must be approved in this workspace'
      USING ERRCODE = '42501';
  END IF;

  -- Store canonical approval provenance from the database, never caller-supplied labels.
  SELECT COALESCE(
    jsonb_agg(
      jsonb_build_object(
        'approval_id', approval.approval_id,
        'topic', approval.topic,
        'region', COALESCE(approval.region, 'GLOBAL'),
        'category', COALESCE(approval.category, ''),
        'source_name', COALESCE(approval.source_name, ''),
        'source_url', approval.source_url
      )
      ORDER BY approval.approval_id
    ),
    '[]'::jsonb
  )
  INTO v_trend_sources
  FROM public.workspace_trend_approvals AS approval
  WHERE approval.workspace_id = p_workspace_id
    AND approval.approval_id = ANY(v_trend_approval_ids)
    AND approval.status = 'approved';

  p_plan := p_plan || jsonb_build_object('trend_sources', v_trend_sources);

  IF EXISTS (
    SELECT 1
    FROM jsonb_array_elements(p_jobs) AS entry(value)
    WHERE jsonb_typeof(entry.value) IS DISTINCT FROM 'object'
       OR jsonb_typeof(entry.value -> 'platform_ids') IS DISTINCT FROM 'array'
  ) THEN
    RAISE EXCEPTION 'each batch job must contain a platform_ids array' USING ERRCODE = '22023';
  END IF;
  IF EXISTS (
    SELECT 1
    FROM jsonb_array_elements(p_jobs) AS entry(value)
    WHERE jsonb_array_length(entry.value -> 'platform_ids') NOT BETWEEN 1 AND 5
  ) THEN
    RAISE EXCEPTION 'each batch job must target 1 to 5 platforms' USING ERRCODE = '22023';
  END IF;

  v_job_count := jsonb_array_length(p_jobs);
  SELECT COALESCE(sum(jsonb_array_length(entry.value -> 'platform_ids')), 0)::integer
    INTO v_variant_count
    FROM jsonb_array_elements(p_jobs) AS entry(value);
  SELECT COALESCE(jsonb_object_agg(platform_id, output_count), '{}'::jsonb)
    INTO v_site_targets
    FROM (
      SELECT target.platform_id, count(*)::integer AS output_count
      FROM jsonb_array_elements(p_jobs) AS entry(value)
      CROSS JOIN LATERAL jsonb_array_elements_text(entry.value -> 'platform_ids') AS target(platform_id)
      GROUP BY target.platform_id
    ) AS totals;

  v_minimum_per_site := COALESCE((p_plan ->> 'minimum_per_site')::integer, 0);
  SELECT count(*)::integer INTO v_site_count FROM jsonb_object_keys(v_site_targets);
  IF v_minimum_per_site NOT BETWEEN 5 AND 100
     OR v_variant_count < GREATEST(30, v_site_count * v_minimum_per_site)
     OR EXISTS (
       SELECT 1
       FROM jsonb_each_text(v_site_targets) AS site(site_id, output_count)
       WHERE site.output_count::integer < v_minimum_per_site
     ) THEN
    RAISE EXCEPTION 'batch does not satisfy the daily 30-output and per-platform minimum floor'
      USING ERRCODE = '22023';
  END IF;

  IF COALESCE((p_plan ->> 'daily_target')::integer, -1) <> v_variant_count
     OR COALESCE((p_plan ->> 'original_content_count')::integer, -1) <> v_job_count
     OR COALESCE((p_plan ->> 'adapted_variant_count')::integer, -1) <> v_variant_count - v_job_count
     OR p_plan -> 'site_targets' IS DISTINCT FROM v_site_targets THEN
    RAISE EXCEPTION 'batch items do not match the declared production plan' USING ERRCODE = '22023';
  END IF;

  v_fingerprint := pg_catalog.md5(p_jobs::text || '|' || p_plan::text);
  INSERT INTO public.shorts_production_batches (
    workspace_id, created_by, idempotency_key, request_fingerprint,
    plan, job_count, variant_count
  ) VALUES (
    p_workspace_id, auth.uid(), p_idempotency_key, v_fingerprint,
    p_plan, v_job_count, v_variant_count
  )
  ON CONFLICT (workspace_id, created_by, idempotency_key) DO NOTHING;

  SELECT * INTO v_batch
  FROM public.shorts_production_batches
  WHERE workspace_id = p_workspace_id
    AND created_by = auth.uid()
    AND idempotency_key = p_idempotency_key
  FOR UPDATE;

  IF v_batch.request_fingerprint IS DISTINCT FROM v_fingerprint THEN
    RETURN jsonb_build_object('error', 'idempotency_conflict');
  END IF;
  IF cardinality(v_batch.job_ids) > 0 THEN
    RETURN jsonb_build_object(
      'batch_id', v_batch.batch_id,
      'job_ids', to_jsonb(v_batch.job_ids),
      'job_count', v_batch.job_count,
      'variant_count', v_batch.variant_count,
      'status', v_batch.status,
      'idempotent_replay', true
    );
  END IF;

  FOR v_item IN SELECT value FROM jsonb_array_elements(p_jobs)
  LOOP
    v_job := public.create_hosted_shorts_job(
      p_workspace_id,
      (v_item ->> 'channel_id')::uuid,
      v_item ->> 'topic',
      COALESCE(v_item ->> 'title', ''),
      COALESCE(v_item ->> 'script', ''),
      ARRAY(SELECT jsonb_array_elements_text(v_item -> 'platform_ids')),
      COALESCE(v_item -> 'platform_locales', '{}'::jsonb)
    );
    v_job_id := (v_job ->> 'job_id')::uuid;
    v_job_ids := pg_catalog.array_append(v_job_ids, v_job_id);
  END LOOP;

  UPDATE public.shorts_production_batches
     SET job_ids = v_job_ids
   WHERE batch_id = v_batch.batch_id
     AND workspace_id = p_workspace_id;

  RETURN jsonb_build_object(
    'batch_id', v_batch.batch_id,
    'job_ids', to_jsonb(v_job_ids),
    'job_count', v_job_count,
    'variant_count', v_variant_count,
    'status', 'queued_for_render',
    'idempotent_replay', false
  );
END;
$function$;

COMMIT;
