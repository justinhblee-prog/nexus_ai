-- Auto-approval of the PRODUCTION START stage, gated by the workspace rule.
-- A job is auto-approved only when it was created from an already-approved trend
-- (human or rule approved) for the same topic. Final review/publishing is untouched:
-- the job's own review/publish status columns are never modified here.
-- DRAFT: apply only after explicit production migration approval, after 20261227230000.

ALTER TABLE public.workspace_auto_approval_rules
  ADD COLUMN IF NOT EXISTS auto_production_start boolean NOT NULL DEFAULT false;

CREATE OR REPLACE FUNCTION public.auto_approve_workspace_production(p_job_id uuid, p_trend_approval_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_job public.shorts_jobs%ROWTYPE;
  v_approval public.workspace_production_approvals%ROWTYPE;
  v_rule public.workspace_auto_approval_rules%ROWTYPE;
  v_trend public.workspace_trend_approvals%ROWTYPE;
  v_used integer;
BEGIN
  IF auth.uid() IS NULL THEN
    RAISE EXCEPTION 'authenticated user required' USING ERRCODE = '42501';
  END IF;
  SELECT * INTO v_job FROM public.shorts_jobs WHERE job_id = p_job_id FOR UPDATE;
  IF NOT FOUND THEN RETURN jsonb_build_object('auto',false,'reason','not_found'); END IF;
  IF v_job.created_by <> auth.uid()
     OR NOT private.has_workspace_role(v_job.workspace_id, ARRAY['owner','admin','editor']) THEN
    RAISE EXCEPTION 'only the job creator can trigger auto approval' USING ERRCODE = '42501';
  END IF;
  IF v_job.stage <> 'production_approval_pending' THEN
    RETURN jsonb_build_object('auto',false,'reason','not_pending');
  END IF;
  SELECT * INTO v_approval FROM public.workspace_production_approvals
   WHERE workspace_id = v_job.workspace_id AND job_id = v_job.job_id FOR UPDATE;
  IF NOT FOUND OR v_approval.status <> 'pending' THEN
    RETURN jsonb_build_object('auto',false,'reason','not_pending');
  END IF;
  SELECT * INTO v_rule FROM public.workspace_auto_approval_rules WHERE workspace_id = v_job.workspace_id;
  IF NOT FOUND OR NOT v_rule.enabled OR NOT v_rule.auto_production_start THEN
    RETURN jsonb_build_object('auto',false,'reason','rule_disabled');
  END IF;
  IF v_rule.updated_by IS NULL OR NOT EXISTS (
    SELECT 1 FROM public.workspace_members m
     WHERE m.workspace_id = v_job.workspace_id AND m.user_id = v_rule.updated_by AND m.role IN ('owner','admin')
  ) THEN
    RETURN jsonb_build_object('auto',false,'reason','rule_owner_inactive');
  END IF;
  SELECT * INTO v_trend FROM public.workspace_trend_approvals
   WHERE approval_id = p_trend_approval_id AND workspace_id = v_job.workspace_id AND status = 'approved';
  IF NOT FOUND THEN RETURN jsonb_build_object('auto',false,'reason','trend_not_approved'); END IF;
  IF lower(btrim(v_trend.topic)) <> lower(btrim(v_job.topic)) THEN
    RETURN jsonb_build_object('auto',false,'reason','topic_mismatch');
  END IF;
  SELECT count(*) INTO v_used FROM public.workspace_approval_events e
   WHERE e.workspace_id = v_job.workspace_id AND e.stage = 'production_start'
     AND e.details->>'auto_rule' = 'true' AND e.created_at >= now() - interval '24 hours';
  IF v_used >= v_rule.daily_cap THEN RETURN jsonb_build_object('auto',false,'reason','daily_cap_reached'); END IF;

  UPDATE public.workspace_production_approvals
     SET status = 'approved', reviewed_by = v_rule.updated_by, reviewed_at = now(), updated_at = now()
   WHERE approval_id = v_approval.approval_id RETURNING * INTO v_approval;
  UPDATE public.shorts_jobs SET stage = 'queued', updated_at = now()
   WHERE workspace_id = v_job.workspace_id AND job_id = v_job.job_id RETURNING * INTO v_job;
  INSERT INTO public.workspace_approval_events (workspace_id, job_id, actor_user_id, decision, stage, details)
  VALUES (v_job.workspace_id, v_job.job_id, v_rule.updated_by, 'approved', 'production_start',
    jsonb_build_object('auto_rule', true, 'approval_id', v_approval.approval_id, 'trend_approval_id', p_trend_approval_id,
      'requested_by', v_approval.requested_by, 'resulting_stage', v_job.stage));
  INSERT INTO public.shorts_job_events (workspace_id, job_id, actor_id, event_type, details)
  VALUES (v_job.workspace_id, v_job.job_id, v_rule.updated_by, 'production_start.approved',
    jsonb_build_object('auto_rule', true, 'approval_id', v_approval.approval_id, 'resulting_stage', v_job.stage));
  RETURN jsonb_build_object('auto',true,'approval',to_jsonb(v_approval),'job',to_jsonb(v_job));
END;
$function$;
REVOKE ALL ON FUNCTION public.auto_approve_workspace_production(uuid,uuid) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.auto_approve_workspace_production(uuid,uuid) TO authenticated;
