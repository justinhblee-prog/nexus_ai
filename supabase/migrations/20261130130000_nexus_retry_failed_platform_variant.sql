-- NEXUS: owner/editor-triggered recovery for one failed platform derivative.
-- Repository-only migration; do not apply to live Supabase without explicit approval.

CREATE OR REPLACE FUNCTION public.retry_failed_shorts_job_platform_variant(
  p_workspace_id text,
  p_job_id uuid,
  p_variant_id uuid
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_variant public.shorts_job_platform_variants%ROWTYPE;
  v_job public.shorts_jobs%ROWTYPE;
BEGIN
  IF auth.uid() IS NULL
     OR NOT private.has_workspace_role(p_workspace_id, ARRAY['owner','admin','editor']) THEN
    RAISE EXCEPTION 'workspace editor role required' USING ERRCODE = '42501';
  END IF;
  IF p_workspace_id IS NULL OR p_workspace_id !~ '^wsp_[0-9a-fA-F-]{36}$'
     OR p_job_id IS NULL OR p_variant_id IS NULL THEN
    RAISE EXCEPTION 'platform variant retry request is invalid' USING ERRCODE = '22023';
  END IF;

  SELECT variant.* INTO v_variant
  FROM public.shorts_job_platform_variants AS variant
  WHERE variant.workspace_id = p_workspace_id
    AND variant.job_id = p_job_id
    AND variant.variant_id = p_variant_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RETURN jsonb_build_object('error', 'not_found');
  END IF;

  SELECT job.* INTO v_job
  FROM public.shorts_jobs AS job
  WHERE job.workspace_id = p_workspace_id
    AND job.job_id = p_job_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RETURN jsonb_build_object('error', 'not_found');
  END IF;

  -- Retry only a failed derivative whose parent is still awaiting human review.
  -- Approved/rejected jobs and already-retryable/active states are never reopened.
  IF v_variant.status <> 'failed'
     OR v_job.stage <> 'review_pending'
     OR v_job.approval_status <> 'pending' THEN
    RETURN jsonb_build_object('error', 'not_retryable');
  END IF;

  -- A previous worker attempt may have exhausted its automatic retry budget.
  -- An explicit workspace editor action starts a fresh bounded worker attempt window.
  UPDATE private.shorts_worker_leases
     SET attempts = 0, lease_until = now(), last_error = NULL, updated_at = now()
   WHERE workspace_id = p_workspace_id AND job_id = p_job_id;

  UPDATE public.shorts_job_platform_variants
     SET status = 'queued', failure_code = NULL, updated_at = now()
   WHERE workspace_id = p_workspace_id
     AND job_id = p_job_id
     AND variant_id = p_variant_id
     AND status = 'failed';

  UPDATE public.shorts_jobs
     SET stage = 'queued', updated_at = now()
   WHERE workspace_id = p_workspace_id
     AND job_id = p_job_id
     AND stage = 'review_pending'
     AND approval_status = 'pending';

  INSERT INTO public.shorts_job_events(workspace_id, job_id, event_type, details)
  VALUES (
    p_workspace_id,
    p_job_id,
    'platform_variant.retry_requested',
    jsonb_build_object('variant_id', p_variant_id, 'platform_id', v_variant.platform_id)
  );

  RETURN jsonb_build_object(
    'job_id', p_job_id,
    'variant_id', p_variant_id,
    'platform_id', v_variant.platform_id,
    'status', 'queued',
    'parent_status', 'queued'
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.retry_failed_shorts_job_platform_variant(text, uuid, uuid)
  FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.retry_failed_shorts_job_platform_variant(text, uuid, uuid)
  TO authenticated;
