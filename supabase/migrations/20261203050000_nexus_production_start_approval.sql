-- Separate production-start approval from trend selection and final publishing review.
-- Jobs awaiting this decision are deliberately excluded from the worker's queued-stage claim query.
ALTER TABLE public.shorts_jobs DROP CONSTRAINT IF EXISTS shorts_jobs_stage_check;
ALTER TABLE public.shorts_jobs ADD CONSTRAINT shorts_jobs_stage_check
  CHECK (stage IN ('queued','production_approval_pending','drafting','rendering','quality_review','review_pending','approved','uploading','published','failed','cancelled'));

CREATE TABLE IF NOT EXISTS public.workspace_production_approvals (
  approval_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  job_id uuid NOT NULL,
  requested_by uuid NOT NULL,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected')),
  reviewed_by uuid,
  reviewed_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, job_id),
  FOREIGN KEY (workspace_id, job_id)
    REFERENCES public.shorts_jobs(workspace_id, job_id) ON DELETE CASCADE,
  CHECK ((status = 'pending' AND reviewed_by IS NULL AND reviewed_at IS NULL)
      OR (status <> 'pending' AND reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS idx_workspace_production_approvals_pending
  ON public.workspace_production_approvals(workspace_id, created_at DESC)
  WHERE status = 'pending';
ALTER TABLE public.workspace_production_approvals ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.workspace_production_approvals FROM PUBLIC, anon, authenticated;
GRANT SELECT ON public.workspace_production_approvals TO authenticated;
DROP POLICY IF EXISTS workspace_production_approvals_member_read ON public.workspace_production_approvals;
CREATE POLICY workspace_production_approvals_member_read
  ON public.workspace_production_approvals FOR SELECT TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor','viewer']));

-- Extend the existing atomic create+Studio-settings RPC. Non-admin jobs enter a
-- dedicated stage before commit, so workers cannot race the approval decision.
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
SET search_path = ''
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
    -- Lock the job before inspecting its approval row. Retries and reviewers
    -- use this same lock order so a concurrent replay cannot observe stale state.
    SELECT stage INTO v_job_stage FROM public.shorts_jobs
    WHERE workspace_id = p_workspace_id AND job_id = v_job_id FOR UPDATE;
    SELECT status INTO v_approval_status
    FROM public.workspace_production_approvals
    WHERE workspace_id = p_workspace_id AND job_id = v_job_id;
    v_approval_found := FOUND;
    -- Idempotent retries can reference a job created before this gate was installed.
    -- If that job is still queued, move it behind approval rather than letting replay bypass policy.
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
REVOKE ALL ON FUNCTION public.create_hosted_shorts_job_with_studio_settings(
  text,text,uuid,text,text,text,text[],jsonb,jsonb
) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job_with_studio_settings(
  text,text,uuid,text,text,text,text[],jsonb,jsonb
) TO authenticated;

CREATE OR REPLACE FUNCTION public.review_workspace_production_approval(
  p_approval_id uuid,
  p_decision text
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_approval public.workspace_production_approvals%ROWTYPE;
  v_job public.shorts_jobs%ROWTYPE;
  v_workspace_id text;
  v_job_id uuid;
  v_mode text := 'required';
  v_decision_status text;
BEGIN
  IF auth.uid() IS NULL THEN
    RAISE EXCEPTION 'authenticated user required' USING ERRCODE = '42501';
  END IF;
  IF p_decision IS NULL OR p_decision NOT IN ('approve','reject') THEN
    RAISE EXCEPTION 'review decision is invalid' USING ERRCODE = '22023';
  END IF;
  -- Read identifiers without locking the approval row, then lock job first.
  -- Creation/replay takes the job lock before touching the approval row as well.
  SELECT workspace_id, job_id INTO v_workspace_id, v_job_id
  FROM public.workspace_production_approvals
  WHERE approval_id = p_approval_id;
  IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
  SELECT * INTO v_job FROM public.shorts_jobs
  WHERE workspace_id = v_workspace_id AND job_id = v_job_id FOR UPDATE;
  IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
  SELECT * INTO v_approval FROM public.workspace_production_approvals
  WHERE approval_id = p_approval_id
    AND workspace_id = v_workspace_id AND job_id = v_job_id FOR UPDATE;
  IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
  IF COALESCE((SELECT prevent_self_approval FROM public.workspace_approval_policies
    WHERE workspace_id = v_job.workspace_id),true)
    AND v_approval.requested_by = auth.uid() THEN
    RAISE EXCEPTION 'requester cannot approve their own production start' USING ERRCODE = '42501';
  END IF;
  SELECT COALESCE((SELECT production_approval_mode FROM public.workspace_approval_policies
    WHERE workspace_id = v_job.workspace_id),'required') INTO v_mode;
  IF NOT private.has_workspace_role(v_job.workspace_id, ARRAY['owner','admin'])
     AND (v_mode <> 'delegated' OR NOT private.has_workspace_approval_authority(
       v_job.workspace_id, to_jsonb(v_job) || jsonb_build_object('approval_stage','production_start')
     )) THEN
    RAISE EXCEPTION 'workspace owner, admin, or scoped delegated production approver required'
      USING ERRCODE = '42501';
  END IF;
  IF v_approval.status <> 'pending' OR v_job.stage <> 'production_approval_pending' THEN
    RETURN jsonb_build_object('error','not_reviewable');
  END IF;
  v_decision_status := CASE WHEN p_decision='approve' THEN 'approved' ELSE 'rejected' END;
  UPDATE public.workspace_production_approvals
  SET status=v_decision_status, reviewed_by=auth.uid(), reviewed_at=now(), updated_at=now()
  WHERE approval_id=p_approval_id RETURNING * INTO v_approval;
  UPDATE public.shorts_jobs SET stage=CASE WHEN p_decision='approve' THEN 'queued' ELSE 'cancelled' END,
    updated_at=now()
  WHERE workspace_id=v_job.workspace_id AND job_id=v_job.job_id RETURNING * INTO v_job;
  INSERT INTO public.workspace_approval_events(workspace_id,job_id,actor_user_id,decision,stage,details)
  VALUES (v_job.workspace_id,v_job.job_id,auth.uid(),v_decision_status,'production_start',
    jsonb_build_object('approval_id',p_approval_id,'requested_by',v_approval.requested_by,'resulting_stage',v_job.stage));
  INSERT INTO public.shorts_job_events(workspace_id,job_id,actor_id,event_type,details)
  VALUES (v_job.workspace_id,v_job.job_id,auth.uid(),'production_start.'||v_decision_status,
    jsonb_build_object('approval_id',p_approval_id,'resulting_stage',v_job.stage));
  RETURN jsonb_build_object('approval',to_jsonb(v_approval),'job',to_jsonb(v_job));
END;
$function$;
REVOKE ALL ON FUNCTION public.review_workspace_production_approval(uuid,text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.review_workspace_production_approval(uuid,text) TO authenticated;
