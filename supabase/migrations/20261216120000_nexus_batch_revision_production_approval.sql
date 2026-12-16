-- Require production-start approval on every externally reachable job creation path.
--
-- The single-job RPC (create_hosted_shorts_job_with_studio_settings) already moves a
-- non-owner/admin job to production_approval_pending before commit, but the atomic
-- production-batch and review-revision RPCs call the low-level creator directly and
-- therefore let an editor's job enter 'queued' without any approval record.
--
-- This migration:
--   1. adds one shared gate helper used by every wrapper (same lock order as the
--      approval reviewer: job row first, approval row second),
--   2. redefines the batch and revision RPCs so each created job passes that gate,
--   3. revokes the low-level creator from API roles so it cannot be called directly
--      through PostgREST as a bypass (SECURITY DEFINER wrappers keep working).
--
-- Repository-only until separately approved for live application.

CREATE OR REPLACE FUNCTION private.ensure_production_start_approval(
  p_workspace_id text,
  p_job_id uuid
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_role text;
  v_stage text;
  v_approval_status text;
  v_approval_found boolean := false;
BEGIN
  IF (SELECT auth.uid()) IS NULL THEN
    RAISE EXCEPTION 'authenticated user required' USING ERRCODE = '42501';
  END IF;
  SELECT role INTO v_role
  FROM public.workspace_members
  WHERE workspace_id = p_workspace_id AND user_id = (SELECT auth.uid());
  IF v_role IS NULL THEN
    RAISE EXCEPTION 'workspace membership required' USING ERRCODE = '42501';
  END IF;

  -- Lock the job before inspecting its approval row. Creation/replay and the
  -- reviewer use this same order so a concurrent replay cannot read stale state.
  SELECT stage INTO v_stage
  FROM public.shorts_jobs
  WHERE workspace_id = p_workspace_id AND job_id = p_job_id
  FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'shorts job is missing from the workspace' USING ERRCODE = '23503';
  END IF;

  IF v_role IN ('owner','admin') THEN
    RETURN jsonb_build_object(
      'stage', v_stage,
      'production_approval_status', 'not_required',
      'production_approval_required', false
    );
  END IF;

  SELECT status INTO v_approval_status
  FROM public.workspace_production_approvals
  WHERE workspace_id = p_workspace_id AND job_id = p_job_id;
  v_approval_found := FOUND;

  IF NOT v_approval_found AND v_stage = 'queued' THEN
    -- The job was created inside this transaction, so no worker can have claimed it yet.
    UPDATE public.shorts_jobs
    SET stage = 'production_approval_pending', updated_at = now()
    WHERE workspace_id = p_workspace_id AND job_id = p_job_id AND stage = 'queued';
    IF NOT FOUND THEN
      RAISE EXCEPTION 'shorts job left the queued stage before approval was requested'
        USING ERRCODE = '40001';
    END IF;
    INSERT INTO public.workspace_production_approvals(workspace_id, job_id, requested_by)
    VALUES (p_workspace_id, p_job_id, (SELECT auth.uid()));
    v_approval_status := 'pending';
    v_stage := 'production_approval_pending';
  ELSIF NOT v_approval_found AND v_stage = 'production_approval_pending' THEN
    RAISE EXCEPTION 'production approval record is missing' USING ERRCODE = '23514';
  ELSIF NOT v_approval_found THEN
    v_approval_status := 'not_required_existing';
  END IF;

  RETURN jsonb_build_object(
    'stage', v_stage,
    'production_approval_status', v_approval_status,
    'production_approval_required', v_stage = 'production_approval_pending'
  );
END;
$function$;

REVOKE ALL ON FUNCTION private.ensure_production_start_approval(text, uuid)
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
SET search_path = ''
AS $function$
DECLARE
  v_batch public.shorts_production_batches%ROWTYPE;
  v_item jsonb;
  v_job jsonb;
  v_gate jsonb;
  v_job_id uuid;
  v_job_ids uuid[] := ARRAY[]::uuid[];
  v_variant_count integer := 0;
  v_job_count integer := 0;
  v_site_targets jsonb;
  v_fingerprint text;
  v_minimum_per_site integer := 0;
  v_site_count integer := 0;
  v_approval_required integer := 0;
  v_execution_status text := 'queued_for_render';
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
    -- Replay keeps the approvals created by the first call and reports the same policy state.
    SELECT count(*)::integer INTO v_approval_required
    FROM public.shorts_jobs
    WHERE workspace_id = p_workspace_id
      AND job_id = ANY (v_batch.job_ids)
      AND stage = 'production_approval_pending';
    RETURN jsonb_build_object(
      'batch_id', v_batch.batch_id,
      'job_ids', to_jsonb(v_batch.job_ids),
      'job_count', v_batch.job_count,
      'variant_count', v_batch.variant_count,
      'status', v_batch.status,
      'jobs_requiring_approval', v_approval_required,
      'execution_status', CASE WHEN v_approval_required > 0
        THEN 'production_approval_pending' ELSE 'queued_for_render' END,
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
    -- An editor's job must wait for a separate production-start decision.
    v_gate := private.ensure_production_start_approval(p_workspace_id, v_job_id);
    IF COALESCE((v_gate ->> 'production_approval_required')::boolean, false) THEN
      v_approval_required := v_approval_required + 1;
    END IF;
  END LOOP;

  UPDATE public.shorts_production_batches
     SET job_ids = v_job_ids
   WHERE batch_id = v_batch.batch_id
     AND workspace_id = p_workspace_id;

  IF v_approval_required > 0 THEN
    v_execution_status := 'production_approval_pending';
  END IF;

  -- The stored/returned batch status stays inside the table's enum; the approval
  -- state is carried by execution_status so the API can report it honestly.
  RETURN jsonb_build_object(
    'batch_id', v_batch.batch_id,
    'job_ids', to_jsonb(v_job_ids),
    'job_count', v_job_count,
    'variant_count', v_variant_count,
    'status', 'queued_for_render',
    'jobs_requiring_approval', v_approval_required,
    'execution_status', v_execution_status,
    'idempotent_replay', false
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.create_hosted_shorts_job_batch(text, text, jsonb, jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job_batch(text, text, jsonb, jsonb) TO authenticated;

CREATE OR REPLACE FUNCTION public.create_hosted_shorts_job_revision(
  p_workspace_id text,
  p_parent_job_id uuid,
  p_idempotency_key text,
  p_topic text,
  p_title text DEFAULT '',
  p_script text DEFAULT '',
  p_platform_ids text[] DEFAULT NULL,
  p_platform_locales jsonb DEFAULT '{}'::jsonb
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_parent public.shorts_jobs%ROWTYPE;
  v_child public.shorts_jobs%ROWTYPE;
  v_result jsonb;
  v_gate jsonb;
  v_platform_ids text[];
  v_platform_locales jsonb;
  v_replay boolean := false;
BEGIN
  IF auth.uid() IS NULL
     OR NOT private.has_workspace_role(p_workspace_id, ARRAY['owner','admin','editor']) THEN
    RAISE EXCEPTION 'workspace editor role required' USING ERRCODE = '42501';
  END IF;

  SELECT * INTO v_parent
  FROM public.shorts_jobs
  WHERE workspace_id = p_workspace_id
    AND job_id = p_parent_job_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RETURN jsonb_build_object('error', 'not_found');
  END IF;
  IF v_parent.stage <> 'cancelled' OR v_parent.approval_status <> 'rejected' THEN
    RETURN jsonb_build_object('error', 'not_revisable');
  END IF;

  v_platform_ids := p_platform_ids;
  v_platform_locales := COALESCE(p_platform_locales, '{}'::jsonb);
  IF v_platform_ids IS NULL OR cardinality(v_platform_ids) = 0 THEN
    SELECT
      array_agg(variant.platform_id ORDER BY variant.created_at, variant.variant_id),
      COALESCE(
        jsonb_object_agg(variant.platform_id, variant.locale)
          FILTER (WHERE variant.locale IS NOT NULL),
        '{}'::jsonb
      )
    INTO v_platform_ids, v_platform_locales
    FROM public.shorts_job_platform_variants AS variant
    WHERE variant.workspace_id = p_workspace_id
      AND variant.job_id = p_parent_job_id;
  END IF;
  IF v_platform_ids IS NULL OR cardinality(v_platform_ids) = 0 THEN
    v_platform_ids := NULL; -- Existing create RPC falls back to the source channel.
  END IF;

  v_result := public.create_hosted_shorts_job(
    p_workspace_id,
    p_idempotency_key,
    v_parent.channel_id,
    p_topic,
    COALESCE(p_title, ''),
    COALESCE(p_script, ''),
    v_platform_ids,
    v_platform_locales
  );

  IF v_result ? 'error' THEN
    RETURN v_result;
  END IF;
  v_replay := COALESCE((v_result ->> 'idempotent_replay')::boolean, false);

  SELECT * INTO v_child
  FROM public.shorts_jobs
  WHERE workspace_id = p_workspace_id
    AND job_id = (v_result ->> 'job_id')::uuid
  FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'revision job could not be loaded' USING ERRCODE = '40001';
  END IF;
  IF v_replay AND v_child.revision_of_job_id IS NULL THEN
    -- Never adopt an unrelated normal job that happens to reuse the same
    -- workspace/user idempotency key and request payload.
    RETURN jsonb_build_object('error', 'revision_idempotency_conflict');
  END IF;
  IF v_child.revision_of_job_id IS NOT NULL
     AND v_child.revision_of_job_id <> p_parent_job_id THEN
    RETURN jsonb_build_object('error', 'revision_idempotency_conflict');
  END IF;

  IF v_child.revision_of_job_id IS NULL THEN
    UPDATE public.shorts_jobs
       SET revision_of_job_id = p_parent_job_id
     WHERE workspace_id = p_workspace_id
       AND job_id = v_child.job_id
     RETURNING * INTO v_child;

    INSERT INTO public.shorts_job_events (
      workspace_id, job_id, actor_id, event_type, details
    ) VALUES (
      p_workspace_id, v_child.job_id, auth.uid(), 'review.revision_created',
      jsonb_build_object('parent_job_id', p_parent_job_id, 'requeues_render_and_qa', true)
    );
  END IF;

  -- A revised job is a new render and needs the same production-start decision.
  v_gate := private.ensure_production_start_approval(p_workspace_id, v_child.job_id);
  SELECT * INTO v_child
  FROM public.shorts_jobs
  WHERE workspace_id = p_workspace_id AND job_id = v_child.job_id;

  RETURN jsonb_build_object(
    'job', to_jsonb(v_child) || v_gate,
    'revision_of_job_id', p_parent_job_id,
    'idempotent_replay', v_replay
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.create_hosted_shorts_job_revision(text,uuid,text,text,text,text,text[],jsonb)
  FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job_revision(text,uuid,text,text,text,text,text[],jsonb)
  TO authenticated;

-- The low-level creator must not be reachable by API clients: every external
-- path now goes through a wrapper that enforces production-start approval.
REVOKE ALL ON FUNCTION public.create_hosted_shorts_job(text,text,uuid,text,text,text,text[],jsonb)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job(text,text,uuid,text,text,text,text[],jsonb)
  TO service_role;
