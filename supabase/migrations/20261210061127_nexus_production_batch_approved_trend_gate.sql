BEGIN;

CREATE OR REPLACE FUNCTION public.create_hosted_shorts_job_with_studio_settings(
  p_workspace_id text,
  p_idempotency_key text,
  p_channel_id uuid,
  p_topic text,
  p_title text,
  p_script text,
  p_platform_ids text[],
  p_platform_locales jsonb,
  p_studio_settings jsonb
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path TO ''
AS $function$
DECLARE
  v_job jsonb;
  v_job_id uuid;
  v_existing_settings jsonb;
  v_replay boolean;
  v_role text;
  v_approval_status text;
  v_job_stage text;
  v_approval_found boolean := false;
  v_production_mode text;
  v_trend_approval_id uuid;
  v_trend_context jsonb;
BEGIN
  IF (SELECT auth.uid()) IS NULL
     OR NOT (SELECT private.has_workspace_role(p_workspace_id, ARRAY['owner','admin','editor'])) THEN
    RAISE EXCEPTION 'workspace editor role required' USING ERRCODE = '42501';
  END IF;
  IF jsonb_typeof(p_studio_settings) <> 'object'
     OR pg_column_size(p_studio_settings) > 16384 THEN
    RAISE EXCEPTION 'Studio settings payload is invalid' USING ERRCODE = '22023';
  END IF;

  SELECT role INTO v_role FROM public.workspace_members
  WHERE workspace_id = p_workspace_id AND user_id = auth.uid();

  -- The API validates the full trend context; repeat the approval identity check
  -- here because authenticated callers can invoke this SECURITY DEFINER RPC directly.
  IF p_studio_settings ? 'trend_context' THEN
    IF jsonb_typeof(p_studio_settings -> 'trend_context') IS DISTINCT FROM 'object' THEN
      RAISE EXCEPTION 'trend context must be an object' USING ERRCODE = '42501';
    END IF;
    BEGIN
      v_trend_approval_id := NULLIF(
        p_studio_settings -> 'trend_context' ->> 'trend_approval_id', ''
      )::uuid;
    EXCEPTION WHEN invalid_text_representation THEN
      RAISE EXCEPTION 'trend approval ID is invalid' USING ERRCODE = '42501';
    END;
    IF v_trend_approval_id IS NULL THEN
      RAISE EXCEPTION 'first-approved trend context is required' USING ERRCODE = '42501';
    END IF;
    SELECT jsonb_build_object(
      'trend_approval_id', approval.approval_id,
      'region', approval.region,
      'category', approval.category,
      'source_name', approval.source_name,
      'source_url', approval.source_url
    )
    INTO v_trend_context
    FROM public.workspace_trend_approvals AS approval
    WHERE approval.workspace_id = p_workspace_id
      AND approval.approval_id = v_trend_approval_id
      AND approval.status = 'approved'
    FOR SHARE;
    IF NOT FOUND THEN
      RAISE EXCEPTION 'trend approval is not approved in this workspace' USING ERRCODE = '42501';
    END IF;
    p_studio_settings := p_studio_settings || jsonb_build_object('trend_context', v_trend_context);
  ELSIF v_role NOT IN ('owner','admin') THEN
    SELECT production_approval_mode INTO v_production_mode
    FROM public.workspace_approval_policies
    WHERE workspace_id = p_workspace_id;
    IF COALESCE(v_production_mode, 'required') = 'required' THEN
      RAISE EXCEPTION 'first-approved trend context is required for editor job creation'
        USING ERRCODE = '42501';
    END IF;
  END IF;

  v_job := public.create_hosted_shorts_job(
    p_workspace_id, p_idempotency_key, p_channel_id, p_topic,
    p_title, p_script, p_platform_ids, p_platform_locales
  );
  IF v_job ->> 'error' = 'idempotency_conflict' THEN RETURN v_job; END IF;
  v_job_id := (v_job ->> 'job_id')::uuid;
  v_replay := COALESCE((v_job ->> 'idempotent_replay')::boolean, false);

  IF v_replay THEN
    SELECT settings INTO v_existing_settings
    FROM public.shorts_job_studio_settings
    WHERE workspace_id = p_workspace_id AND job_id = v_job_id;
    IF v_existing_settings IS DISTINCT FROM p_studio_settings THEN
      RETURN jsonb_build_object('error', 'idempotency_conflict');
    END IF;
  ELSE
    PERFORM public.save_hosted_shorts_job_studio_settings(
      p_workspace_id, v_job_id, p_studio_settings
    );
  END IF;

  IF v_role NOT IN ('owner','admin') THEN
    SELECT stage INTO v_job_stage FROM public.shorts_jobs
    WHERE workspace_id = p_workspace_id AND job_id = v_job_id FOR UPDATE;
    SELECT status INTO v_approval_status
    FROM public.workspace_production_approvals
    WHERE workspace_id = p_workspace_id AND job_id = v_job_id;
    v_approval_found := FOUND;
    IF NOT v_approval_found AND v_job_stage = 'queued' THEN
      UPDATE public.shorts_jobs SET stage = 'production_approval_pending', updated_at = now()
      WHERE workspace_id = p_workspace_id AND job_id = v_job_id AND stage = 'queued';
      INSERT INTO public.workspace_production_approvals(workspace_id,job_id,requested_by)
      VALUES (p_workspace_id,v_job_id,auth.uid());
      v_approval_status := 'pending';
      v_job_stage := 'production_approval_pending';
    ELSIF NOT v_approval_found AND v_job_stage = 'production_approval_pending' THEN
      RAISE EXCEPTION 'production approval record is missing' USING ERRCODE = '23514';
    ELSIF NOT v_approval_found THEN
      v_approval_status := 'not_required_existing';
    END IF;
    v_job := v_job || jsonb_build_object(
      'stage',COALESCE(v_job_stage,'production_approval_pending'),
      'production_approval_status',COALESCE(v_approval_status,'not_required_existing')
    );
  ELSE
    v_job := v_job || jsonb_build_object('production_approval_status','not_required');
  END IF;

  RETURN v_job || jsonb_build_object('studio_settings_saved', true);
END;
$function$;

REVOKE EXECUTE ON FUNCTION public.create_hosted_shorts_job(text,text,uuid,text,text,text,text[],jsonb)
  FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.create_hosted_shorts_job(text,uuid,text,text,text,text[],jsonb)
  FROM PUBLIC, anon, authenticated;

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
  v_job_trend_approval_id uuid;
  v_studio_settings jsonb;
  v_job_idempotency_key text;
  v_pending_approval_count integer := 0;
  v_approved_approval_count integer := 0;
  v_rejected_approval_count integer := 0;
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
       OR jsonb_typeof(entry.value -> 'trend_approval_id') IS DISTINCT FROM 'string'
  ) THEN
    RAISE EXCEPTION 'each batch job must contain platform_ids and a trend_approval_id' USING ERRCODE = '22023';
  END IF;
  IF EXISTS (
    SELECT 1
    FROM jsonb_array_elements(p_jobs) AS entry(value)
    WHERE (entry.value ->> 'trend_approval_id')::uuid <> ALL(v_trend_approval_ids)
  ) THEN
    RAISE EXCEPTION 'each batch job must reference one of the approved batch trend sources'
      USING ERRCODE = '42501';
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
    SELECT
      count(*) FILTER (WHERE approval.status = 'pending')::integer,
      count(*) FILTER (WHERE approval.status = 'approved')::integer,
      count(*) FILTER (WHERE approval.status = 'rejected')::integer
    INTO v_pending_approval_count, v_approved_approval_count, v_rejected_approval_count
    FROM public.workspace_production_approvals AS approval
    WHERE approval.workspace_id = p_workspace_id
      AND approval.job_id = ANY(v_batch.job_ids);
    RETURN jsonb_build_object(
      'batch_id', v_batch.batch_id,
      'job_ids', to_jsonb(v_batch.job_ids),
      'job_count', v_batch.job_count,
      'variant_count', v_batch.variant_count,
      'status', v_batch.status,
      'production_approval_status', CASE
        WHEN v_pending_approval_count > 0 THEN 'pending'
        WHEN v_rejected_approval_count > 0 THEN 'rejected'
        WHEN v_approved_approval_count > 0 THEN 'approved'
        ELSE 'not_required'
      END,
      'idempotent_replay', true
    );
  END IF;

  FOR v_item IN SELECT value FROM jsonb_array_elements(p_jobs)
  LOOP
    v_job_trend_approval_id := (v_item ->> 'trend_approval_id')::uuid;
    SELECT jsonb_build_object(
      'trend_context', jsonb_build_object(
        'trend_approval_id', approval.approval_id,
        'region', approval.region,
        'category', approval.category,
        'source_name', approval.source_name,
        'source_url', approval.source_url
      )
    )
    INTO v_studio_settings
    FROM public.workspace_trend_approvals AS approval
    WHERE approval.workspace_id = p_workspace_id
      AND approval.approval_id = v_job_trend_approval_id
      AND approval.status = 'approved';
    IF NOT FOUND THEN
      RAISE EXCEPTION 'batch job trend approval is no longer valid' USING ERRCODE = '42501';
    END IF;

    v_job_idempotency_key := 'batch-' || pg_catalog.md5(
      p_workspace_id || '|' || p_idempotency_key || '|' || v_item::text
    );
    v_job := public.create_hosted_shorts_job_with_studio_settings(
      p_workspace_id,
      v_job_idempotency_key,
      (v_item ->> 'channel_id')::uuid,
      v_item ->> 'topic',
      COALESCE(v_item ->> 'title', ''),
      COALESCE(v_item ->> 'script', ''),
      ARRAY(SELECT jsonb_array_elements_text(v_item -> 'platform_ids')),
      COALESCE(v_item -> 'platform_locales', '{}'::jsonb),
      v_studio_settings
    );
    IF v_job ->> 'error' = 'idempotency_conflict' THEN
      RAISE EXCEPTION 'batch job idempotency conflict' USING ERRCODE = '23505';
    END IF;
    IF v_job ->> 'studio_settings_saved' IS DISTINCT FROM 'true' THEN
      RAISE EXCEPTION 'batch job trend provenance could not be persisted' USING ERRCODE = '23514';
    END IF;
    v_job_id := (v_job ->> 'job_id')::uuid;
    IF v_job ->> 'production_approval_status' = 'pending' THEN
      v_pending_approval_count := v_pending_approval_count + 1;
    ELSIF v_job ->> 'production_approval_status' = 'approved' THEN
      v_approved_approval_count := v_approved_approval_count + 1;
    END IF;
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
    'production_approval_status', CASE
      WHEN v_pending_approval_count > 0 THEN 'pending'
      WHEN v_approved_approval_count > 0 THEN 'approved'
      ELSE 'not_required'
    END,
    'idempotent_replay', false
  );
END;
$function$;

COMMIT;
