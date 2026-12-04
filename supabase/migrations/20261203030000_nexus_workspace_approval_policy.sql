-- Workspace-scoped approval policy and delegated approval authority.
-- Apply only after explicit production migration approval.
DROP POLICY IF EXISTS workspace_members_read_member ON public.workspace_members;
CREATE POLICY workspace_members_read_member
  ON public.workspace_members FOR SELECT TO authenticated
  USING (
    user_id = (SELECT auth.uid())
    OR private.has_workspace_role(workspace_id, ARRAY['owner','admin'])
  );

CREATE TABLE IF NOT EXISTS public.workspace_approval_policies (
  workspace_id text PRIMARY KEY REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  trend_approval_mode text NOT NULL DEFAULT 'required'
    CHECK (trend_approval_mode IN ('required','delegated')),
  production_approval_mode text NOT NULL DEFAULT 'required'
    CHECK (production_approval_mode IN ('required','delegated')),
  publishing_approval_mode text NOT NULL DEFAULT 'required'
    CHECK (publishing_approval_mode IN ('required','delegated')),
  prevent_self_approval boolean NOT NULL DEFAULT true,
  allow_auto_publish boolean NOT NULL DEFAULT false CHECK (allow_auto_publish = false),
  youtube_privacy_status text NOT NULL DEFAULT 'private' CHECK (youtube_privacy_status = 'private'),
  updated_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.workspace_approval_delegations (
  delegation_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  delegator_user_id uuid NOT NULL,
  delegate_user_id uuid NOT NULL,
  scope jsonb NOT NULL DEFAULT '{"countries":[],"platforms":[],"channels":[],"categories":[]}'::jsonb
    CHECK (jsonb_typeof(scope) = 'object' AND scope ?& ARRAY['countries','platforms','channels','categories'] AND jsonb_typeof(scope->'countries') = 'array' AND jsonb_typeof(scope->'platforms') = 'array' AND jsonb_typeof(scope->'channels') = 'array' AND jsonb_typeof(scope->'categories') = 'array'),
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  note text NOT NULL DEFAULT '' CHECK (char_length(note) <= 500),
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (delegator_user_id <> delegate_user_id)
);
CREATE INDEX IF NOT EXISTS idx_workspace_approval_delegations_active
  ON public.workspace_approval_delegations(workspace_id, delegate_user_id, expires_at)
  WHERE revoked_at IS NULL;

ALTER TABLE public.workspace_approval_policies ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_approval_delegations ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.workspace_approval_policies, public.workspace_approval_delegations FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON public.workspace_approval_policies TO authenticated;
GRANT SELECT, INSERT ON public.workspace_approval_delegations TO authenticated;

CREATE OR REPLACE FUNCTION private.is_workspace_member(
  p_workspace_id text,
  p_user_id uuid
)
RETURNS boolean
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $function$
BEGIN
  IF NOT private.has_workspace_role(p_workspace_id, ARRAY['owner','admin']) THEN
    RETURN false;
  END IF;
  RETURN EXISTS (
    SELECT 1 FROM public.workspace_members AS wm
    WHERE wm.workspace_id = p_workspace_id AND wm.user_id = p_user_id
  );
END;
$function$;
REVOKE ALL ON FUNCTION private.is_workspace_member(text,uuid) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION private.is_workspace_member(text,uuid) TO authenticated;

DROP POLICY IF EXISTS workspace_approval_policy_member_read ON public.workspace_approval_policies;
CREATE POLICY workspace_approval_policy_member_read
  ON public.workspace_approval_policies FOR SELECT TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor','viewer']));
DROP POLICY IF EXISTS workspace_approval_policy_admin_insert ON public.workspace_approval_policies;
CREATE POLICY workspace_approval_policy_admin_insert
  ON public.workspace_approval_policies FOR INSERT TO authenticated
  WITH CHECK (updated_by = auth.uid() AND private.has_workspace_role(workspace_id, ARRAY['owner','admin']));
DROP POLICY IF EXISTS workspace_approval_policy_admin_update ON public.workspace_approval_policies;
CREATE POLICY workspace_approval_policy_admin_update
  ON public.workspace_approval_policies FOR UPDATE TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin']))
  WITH CHECK (updated_by = auth.uid() AND private.has_workspace_role(workspace_id, ARRAY['owner','admin']));

DROP POLICY IF EXISTS workspace_approval_delegation_member_read ON public.workspace_approval_delegations;
CREATE POLICY workspace_approval_delegation_member_read
  ON public.workspace_approval_delegations FOR SELECT TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor','viewer']));
DROP POLICY IF EXISTS workspace_approval_delegation_admin_insert ON public.workspace_approval_delegations;
CREATE POLICY workspace_approval_delegation_admin_insert
  ON public.workspace_approval_delegations FOR INSERT TO authenticated
  WITH CHECK (
    delegator_user_id = auth.uid()
    AND private.has_workspace_role(workspace_id, ARRAY['owner','admin'])
    AND private.is_workspace_member(workspace_id, delegate_user_id)
  );
DROP POLICY IF EXISTS workspace_approval_delegation_admin_update ON public.workspace_approval_delegations;

CREATE OR REPLACE FUNCTION public.revoke_workspace_approval_delegation(p_delegation_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_delegation public.workspace_approval_delegations%ROWTYPE;
BEGIN
  IF auth.uid() IS NULL THEN
    RAISE EXCEPTION 'authenticated user required' USING ERRCODE = '42501';
  END IF;
  SELECT * INTO v_delegation
  FROM public.workspace_approval_delegations
  WHERE delegation_id = p_delegation_id
  FOR UPDATE;
  IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
  IF NOT private.has_workspace_role(v_delegation.workspace_id, ARRAY['owner','admin']) THEN
    RAISE EXCEPTION 'workspace owner or admin required' USING ERRCODE = '42501';
  END IF;
  IF v_delegation.revoked_at IS NOT NULL THEN
    RETURN jsonb_build_object('error','already_revoked');
  END IF;
  UPDATE public.workspace_approval_delegations
     SET revoked_at = now()
   WHERE delegation_id = p_delegation_id
   RETURNING * INTO v_delegation;
  RETURN jsonb_build_object('delegation',to_jsonb(v_delegation));
END;
$function$;
REVOKE ALL ON FUNCTION public.revoke_workspace_approval_delegation(uuid) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.revoke_workspace_approval_delegation(uuid) TO authenticated;

CREATE TABLE IF NOT EXISTS public.workspace_trend_approvals (
  approval_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  trend_key text NOT NULL CHECK (trend_key ~ '^[0-9a-f]{64}$'),
  topic text NOT NULL CHECK (char_length(topic) BETWEEN 1 AND 300),
  region text NOT NULL DEFAULT 'GLOBAL' CHECK (char_length(region) <= 32),
  category text NOT NULL DEFAULT '' CHECK (char_length(category) <= 128),
  source_name text NOT NULL DEFAULT '' CHECK (char_length(source_name) <= 200),
  source_url text NOT NULL DEFAULT '' CHECK (char_length(source_url) <= 2048 AND (source_url = '' OR source_url ~ '^https://')),
  requested_by uuid NOT NULL,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected')),
  reviewed_by uuid,
  reviewed_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_workspace_trend_approvals_active_unique
  ON public.workspace_trend_approvals(workspace_id, trend_key)
  WHERE status IN ('pending','approved');
CREATE INDEX IF NOT EXISTS idx_workspace_trend_approvals_pending
  ON public.workspace_trend_approvals(workspace_id, created_at DESC)
  WHERE status = 'pending';
ALTER TABLE public.workspace_trend_approvals ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.workspace_trend_approvals FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT ON public.workspace_trend_approvals TO authenticated;
DROP POLICY IF EXISTS workspace_trend_approvals_member_read ON public.workspace_trend_approvals;
CREATE POLICY workspace_trend_approvals_member_read
  ON public.workspace_trend_approvals FOR SELECT TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor','viewer']));
DROP POLICY IF EXISTS workspace_trend_approvals_member_insert ON public.workspace_trend_approvals;
CREATE POLICY workspace_trend_approvals_member_insert
  ON public.workspace_trend_approvals FOR INSERT TO authenticated
  WITH CHECK (
    requested_by = auth.uid()
    AND status = 'pending'
    AND reviewed_by IS NULL
    AND reviewed_at IS NULL
    AND private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor'])
  );

CREATE TABLE IF NOT EXISTS public.workspace_approval_events (
  event_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  job_id uuid,
  trend_approval_id uuid,
  actor_user_id uuid NOT NULL,
  decision text NOT NULL CHECK (decision IN ('approved','rejected')),
  stage text NOT NULL DEFAULT 'final_review' CHECK (stage IN ('trend_selection','production_start','final_review')),
  details jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(details) = 'object'),
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((job_id IS NOT NULL) <> (trend_approval_id IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS idx_workspace_approval_events_recent
  ON public.workspace_approval_events(workspace_id, created_at DESC);
ALTER TABLE public.workspace_approval_events ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.workspace_approval_events FROM PUBLIC, anon, authenticated;
GRANT SELECT ON public.workspace_approval_events TO authenticated;
DROP POLICY IF EXISTS workspace_approval_events_member_read ON public.workspace_approval_events;
CREATE POLICY workspace_approval_events_member_read
  ON public.workspace_approval_events FOR SELECT TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor','viewer']));

CREATE OR REPLACE FUNCTION private.has_workspace_approval_authority(
  p_workspace_id text,
  p_job jsonb
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_scope jsonb;
  v_values text[];
  v_value text;
  v_job_id uuid;
  v_job_platforms text[];
  v_job_channels text[];
BEGIN
  IF auth.uid() IS NULL THEN RETURN false; END IF;
  IF NOT EXISTS (
    SELECT 1 FROM public.workspace_members AS wm
    WHERE wm.workspace_id = p_workspace_id AND wm.user_id = auth.uid()
  ) THEN RETURN false; END IF;
  IF private.has_workspace_role(p_workspace_id, ARRAY['owner','admin']) THEN RETURN true; END IF;
  v_job_id := NULLIF(p_job->>'job_id','')::uuid;

  FOR v_scope IN
    SELECT d.scope
    FROM public.workspace_approval_delegations AS d
    WHERE d.workspace_id = p_workspace_id
      AND d.delegate_user_id = auth.uid()
      AND d.revoked_at IS NULL
      AND d.expires_at > now()
      AND EXISTS (
        SELECT 1
        FROM public.workspace_members AS delegator_membership
        WHERE delegator_membership.workspace_id = d.workspace_id
          AND delegator_membership.user_id = d.delegator_user_id
          AND delegator_membership.role IN ('owner','admin')
      )
    ORDER BY d.created_at DESC
  LOOP
    v_values := ARRAY(SELECT jsonb_array_elements_text(v_scope->'countries'));
    v_value := upper(COALESCE(p_job->>'country_code', p_job->>'region', ''));
    IF v_value = '' AND v_job_id IS NOT NULL THEN
      SELECT COALESCE(s.settings->'trend_context'->>'region','') INTO v_value
      FROM public.shorts_job_studio_settings AS s
      WHERE s.workspace_id = p_workspace_id AND s.job_id = v_job_id;
      v_value := COALESCE(v_value, '');
    END IF;
    IF cardinality(v_values) > 0 AND (v_value = '' OR NOT (v_value = ANY(v_values))) THEN CONTINUE; END IF;

    -- Trend-selection authority is scoped by country/category only. Platform
    -- and channel constraints apply to production and final-review decisions.
    IF COALESCE(p_job->>'approval_stage','') <> 'trend_selection' THEN
      v_values := ARRAY(SELECT lower(value) FROM jsonb_array_elements_text(v_scope->'channels') AS channel_scope(value));
      IF v_job_id IS NOT NULL THEN
        SELECT COALESCE(array_agg(DISTINCT lower(COALESCE(v.target_channel_id::text,''))), ARRAY[]::text[]) INTO v_job_channels
        FROM public.shorts_job_platform_variants AS v
        WHERE v.workspace_id = p_workspace_id AND v.job_id = v_job_id;
        IF cardinality(COALESCE(v_job_channels, ARRAY[]::text[])) = 0 THEN
          v_job_channels := ARRAY[lower(COALESCE(p_job->>'channel_id',''))];
        END IF;
      ELSE
        v_job_channels := ARRAY[COALESCE(p_job->>'channel_id','')];
      END IF;
      IF cardinality(v_values) > 0 AND (
        cardinality(COALESCE(v_job_channels, ARRAY[]::text[])) = 0
        OR EXISTS (SELECT 1 FROM unnest(v_job_channels) AS channel(value) WHERE channel.value = '' OR NOT (channel.value = ANY(v_values)))
      ) THEN CONTINUE; END IF;
    END IF;

    v_values := ARRAY(SELECT lower(value) FROM jsonb_array_elements_text(v_scope->'categories') AS category_scope(value));
    v_value := lower(COALESCE(p_job->>'category',''));
    IF v_value = '' AND v_job_id IS NOT NULL THEN
      SELECT lower(COALESCE(s.settings->'trend_context'->>'category','')) INTO v_value
      FROM public.shorts_job_studio_settings AS s
      WHERE s.workspace_id = p_workspace_id AND s.job_id = v_job_id;
      v_value := COALESCE(v_value, '');
    END IF;
    IF cardinality(v_values) > 0 AND (v_value = '' OR NOT (v_value = ANY(v_values))) THEN CONTINUE; END IF;

    IF COALESCE(p_job->>'approval_stage','') <> 'trend_selection' THEN
      v_values := ARRAY(SELECT lower(value) FROM jsonb_array_elements_text(v_scope->'platforms') AS platform_scope(value));
      IF v_job_id IS NOT NULL THEN
        SELECT COALESCE(array_agg(DISTINCT lower(v.platform_id)), ARRAY[]::text[]) INTO v_job_platforms
        FROM public.shorts_job_platform_variants AS v
        WHERE v.workspace_id = p_workspace_id AND v.job_id = v_job_id;
      ELSE
        v_job_platforms := ARRAY(SELECT lower(value) FROM jsonb_array_elements_text(COALESCE(p_job->'platform_ids','[]'::jsonb)) AS platform_scope(value));
      END IF;
      IF cardinality(v_values) > 0 AND (
        cardinality(COALESCE(v_job_platforms, ARRAY[]::text[])) = 0
        OR EXISTS (SELECT 1 FROM unnest(v_job_platforms) AS platform(value) WHERE NOT (platform.value = ANY(v_values)))
      ) THEN CONTINUE; END IF;
    END IF;

    RETURN true;
  END LOOP;
  RETURN false;
END;
$function$;
REVOKE ALL ON FUNCTION private.has_workspace_approval_authority(text,jsonb) FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION public.review_workspace_trend_approval(
  p_approval_id uuid,
  p_decision text
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_approval public.workspace_trend_approvals%ROWTYPE;
  v_mode text := 'required';
BEGIN
  IF auth.uid() IS NULL THEN
    RAISE EXCEPTION 'authenticated user required' USING ERRCODE = '42501';
  END IF;
  IF p_decision IS NULL OR p_decision NOT IN ('approve','reject') THEN
    RAISE EXCEPTION 'review decision is invalid' USING ERRCODE = '22023';
  END IF;
  SELECT * INTO v_approval
  FROM public.workspace_trend_approvals
  WHERE approval_id = p_approval_id
  FOR UPDATE;
  IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
  SELECT COALESCE((SELECT trend_approval_mode FROM public.workspace_approval_policies
    WHERE workspace_id = v_approval.workspace_id),'required') INTO v_mode;
  IF COALESCE((SELECT prevent_self_approval FROM public.workspace_approval_policies WHERE workspace_id = v_approval.workspace_id), true)
     AND v_approval.requested_by = auth.uid() THEN
    RAISE EXCEPTION 'requester cannot approve their own trend request' USING ERRCODE = '42501';
  END IF;
  IF NOT private.has_workspace_role(v_approval.workspace_id, ARRAY['owner','admin'])
     AND (v_mode <> 'delegated'
       OR NOT private.has_workspace_approval_authority(
         v_approval.workspace_id,
         jsonb_build_object('approval_stage','trend_selection','region',v_approval.region,'category',v_approval.category,'source_name',v_approval.source_name)
       )) THEN
    RAISE EXCEPTION 'workspace owner, admin, or scoped delegated trend approver required'
      USING ERRCODE = '42501';
  END IF;
  IF v_approval.status <> 'pending' THEN
    RETURN jsonb_build_object('error','not_reviewable');
  END IF;
  UPDATE public.workspace_trend_approvals
     SET status = CASE WHEN p_decision='approve' THEN 'approved' ELSE 'rejected' END,
         reviewed_by = auth.uid(), reviewed_at = now(), updated_at = now()
   WHERE approval_id = p_approval_id
   RETURNING * INTO v_approval;
  INSERT INTO public.workspace_approval_events (
    workspace_id, trend_approval_id, actor_user_id, decision, stage, details
  ) VALUES (
    v_approval.workspace_id, p_approval_id, auth.uid(), v_approval.status,
    'trend_selection', jsonb_build_object('trend_key',v_approval.trend_key,'topic',v_approval.topic,'region',v_approval.region)
  );
  RETURN jsonb_build_object('approval',to_jsonb(v_approval));
END;
$function$;
REVOKE ALL ON FUNCTION public.review_workspace_trend_approval(uuid,text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.review_workspace_trend_approval(uuid,text) TO authenticated;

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
  v_mode text := 'required';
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
  IF NOT FOUND THEN RETURN jsonb_build_object('error', 'not_found'); END IF;

  SELECT COALESCE((SELECT publishing_approval_mode
    FROM public.workspace_approval_policies
    WHERE workspace_id = v_job.workspace_id), 'required') INTO v_mode;
  IF COALESCE((SELECT prevent_self_approval FROM public.workspace_approval_policies WHERE workspace_id = v_job.workspace_id), true)
     AND v_job.created_by = auth.uid() THEN
    RAISE EXCEPTION 'creator cannot approve their own job' USING ERRCODE = '42501';
  END IF;
  IF NOT private.has_workspace_role(v_job.workspace_id, ARRAY['owner','admin'])
     AND (v_mode <> 'delegated'
       OR NOT private.has_workspace_approval_authority(v_job.workspace_id, to_jsonb(v_job))) THEN
    RAISE EXCEPTION 'workspace owner, admin, or scoped delegated approver required'
      USING ERRCODE = '42501';
  END IF;
  IF v_job.stage <> 'review_pending' OR v_job.approval_status <> 'pending' THEN
    RETURN jsonb_build_object('error', 'not_reviewable');
  END IF;

  IF p_decision = 'approve' THEN
    v_status := 'approved';
    UPDATE public.shorts_jobs
       SET approval_status = 'approved', approved_by = auth.uid(),
           approved_at = now(), updated_at = now()
     WHERE job_id = p_job_id RETURNING * INTO v_job;
  ELSE
    v_status := 'rejected';
    UPDATE public.shorts_jobs
       SET approval_status = 'rejected', approved_by = NULL,
           approved_at = NULL, updated_at = now()
     WHERE job_id = p_job_id RETURNING * INTO v_job;
  END IF;

  INSERT INTO public.workspace_approval_events (
    workspace_id, job_id, actor_user_id, decision, stage, details
  ) VALUES (
    v_job.workspace_id, p_job_id, auth.uid(), v_status, 'final_review',
    jsonb_build_object('approval_status', v_job.approval_status)
  );

  UPDATE public.shorts_job_platform_variants
     SET status = v_status, updated_at = now()
   WHERE workspace_id = v_job.workspace_id
     AND job_id = p_job_id AND status = 'review_pending';
  GET DIAGNOSTICS v_variant_count = ROW_COUNT;

  RETURN jsonb_build_object(
    'job', to_jsonb(v_job), 'decision', p_decision,
    'variant_count', v_variant_count, 'variant_status_sync', 'complete'
  );
END;
$function$;
REVOKE ALL ON FUNCTION public.review_hosted_shorts_job(uuid, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.review_hosted_shorts_job(uuid, text) TO authenticated;
