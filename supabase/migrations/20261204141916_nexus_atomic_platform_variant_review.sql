-- Atomic parent-job and platform-variant human review.
-- Repository-only migration; never apply to live Supabase without explicit approval.

CREATE OR REPLACE FUNCTION public.review_hosted_shorts_job(
  p_job_id uuid,
  p_decision text
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_job public.shorts_jobs%ROWTYPE;
  v_variant_count integer := 0;
  v_status text;
BEGIN
  IF auth.uid() IS NULL THEN
    RAISE EXCEPTION 'authenticated user required' USING ERRCODE = '42501';
  END IF;
  IF p_decision IS NULL OR p_decision NOT IN ('approve', 'reject') THEN
    RAISE EXCEPTION 'review decision is invalid' USING ERRCODE = '22023';
  END IF;

  SELECT * INTO v_job
  FROM public.shorts_jobs
  WHERE job_id = p_job_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RETURN jsonb_build_object('error', 'not_found');
  END IF;
  IF NOT private.has_workspace_role(v_job.workspace_id, ARRAY['owner','admin']) THEN
    RAISE EXCEPTION 'workspace owner or admin permission required' USING ERRCODE = '42501';
  END IF;
  IF v_job.stage <> 'review_pending' OR v_job.approval_status <> 'pending' THEN
    RETURN jsonb_build_object('error', 'not_reviewable');
  END IF;

  IF p_decision = 'approve' THEN
    v_status := 'approved';
    UPDATE public.shorts_jobs
       SET approval_status = 'approved',
           approved_by = auth.uid(),
           approved_at = now(),
           updated_at = now()
     WHERE job_id = p_job_id
     RETURNING * INTO v_job;
  ELSE
    v_status := 'rejected';
    UPDATE public.shorts_jobs
       SET approval_status = 'rejected',
           approved_by = NULL,
           approved_at = NULL,
           updated_at = now()
     WHERE job_id = p_job_id
     RETURNING * INTO v_job;
  END IF;

  UPDATE public.shorts_job_platform_variants
     SET status = v_status,
         updated_at = now()
   WHERE workspace_id = v_job.workspace_id
     AND job_id = p_job_id
     AND status = 'review_pending';
  GET DIAGNOSTICS v_variant_count = ROW_COUNT;

  RETURN jsonb_build_object(
    'job', to_jsonb(v_job),
    'decision', p_decision,
    'variant_count', v_variant_count,
    'variant_status_sync', 'complete'
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.review_hosted_shorts_job(uuid, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.review_hosted_shorts_job(uuid, text) TO authenticated;
