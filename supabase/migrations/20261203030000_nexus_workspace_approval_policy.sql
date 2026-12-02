-- Workspace-scoped approval policy and delegated approval authority.
-- Apply only after explicit production migration approval.
CREATE TABLE IF NOT EXISTS public.workspace_approval_policies (
  workspace_id text PRIMARY KEY REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  trend_approval_mode text NOT NULL DEFAULT 'required'
    CHECK (trend_approval_mode IN ('required','delegated')),
  production_approval_mode text NOT NULL DEFAULT 'required'
    CHECK (production_approval_mode IN ('required','delegated')),
  publishing_approval_mode text NOT NULL DEFAULT 'required'
    CHECK (publishing_approval_mode IN ('required','delegated')),
  allow_auto_publish boolean NOT NULL DEFAULT false CHECK (allow_auto_publish = false),
  youtube_privacy_status text NOT NULL DEFAULT 'private' CHECK (youtube_privacy_status = 'private'),
  updated_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.workspace_approval_delegations (
  delegation_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  delegator_user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
  delegate_user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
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
REVOKE ALL ON public.workspace_approval_policies, public.workspace_approval_delegations FROM PUBLIC, anon;
GRANT SELECT, INSERT, UPDATE ON public.workspace_approval_policies TO authenticated;
GRANT SELECT, INSERT, UPDATE ON public.workspace_approval_delegations TO authenticated;

CREATE OR REPLACE FUNCTION private.is_workspace_member(
  p_workspace_id text,
  p_user_id uuid
)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $function$
  SELECT EXISTS (
    SELECT 1 FROM public.workspace_members AS wm
    WHERE wm.workspace_id = p_workspace_id AND wm.user_id = p_user_id
  );
$function$;
REVOKE ALL ON FUNCTION private.is_workspace_member(text,uuid) FROM PUBLIC, anon;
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
CREATE POLICY workspace_approval_delegation_admin_update
  ON public.workspace_approval_delegations FOR UPDATE TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin']))
  WITH CHECK (private.has_workspace_role(workspace_id, ARRAY['owner','admin']));

CREATE TABLE IF NOT EXISTS public.workspace_trend_approvals (
  approval_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  trend_key text NOT NULL CHECK (trend_key ~ '^[0-9a-f]{64}$'),
  topic text NOT NULL CHECK (char_length(topic) BETWEEN 1 AND 300),
  region text NOT NULL DEFAULT 'GLOBAL' CHECK (char_length(region) <= 32),
  source_name text NOT NULL DEFAULT '' CHECK (char_length(source_name) <= 200),
  source_url text NOT NULL DEFAULT '' CHECK (char_length(source_url) <= 2048),
  requested_by uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected')),
  reviewed_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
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
    AND private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor','viewer'])
  );

CREATE TABLE IF NOT EXISTS public.workspace_approval_events (
  event_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  job_id uuid,
  trend_approval_id uuid,
  actor_user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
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
BEGIN
  IF auth.uid() IS NULL THEN RETURN false; END IF;
  IF private.has_workspace_role(p_workspace_id, ARRAY['owner','admin']) THEN RETURN true; END IF;

  FOR v_scope IN
    SELECT d.scope
    FROM public.workspace_approval_delegations AS d
    WHERE d.workspace_id = p_workspace_id
      AND d.delegate_user_id = auth.uid()
      AND d.revoked_at IS NULL
      AND d.expires_at > now()
    ORDER BY d.created_at DESC
  LOOP
    v_values := ARRAY(SELECT jsonb_array_elements_text(v_scope->'countries'));
    v_value := COALESCE(p_job->>'country_code', p_job->>'region', '');
    IF cardinality(v_values) > 0 AND (v_value = '' OR NOT (v_value = ANY(v_values))) THEN CONTINUE; END IF;

    v_values := ARRAY(SELECT jsonb_array_elements_text(v_scope->'channels'));
    v_value := COALESCE(p_job->>'channel_id', '');
    IF cardinality(v_values) > 0 AND (v_value = '' OR NOT (v_value = ANY(v_values))) THEN CONTINUE; END IF;

    v_values := ARRAY(SELECT jsonb_array_elements_text(v_scope->'categories'));
    v_value := COALESCE(p_job->>'category','');
    IF cardinality(v_values) > 0 AND (v_value = '' OR NOT (v_value = ANY(v_values))) THEN CONTINUE; END IF;

    v_values := ARRAY(SELECT jsonb_array_elements_text(v_scope->'platforms'));
    IF cardinality(v_values) > 0 AND (
      jsonb_typeof(p_job->'platform_ids') IS DISTINCT FROM 'array'
      OR jsonb_array_length(COALESCE(p_job->'platform_ids','[]'::jsonb)) = 0
      OR EXISTS (
        SELECT 1
        FROM jsonb_array_elements_text(p_job->'platform_ids') AS job_platform(value)
        WHERE NOT (job_platform.value = ANY(v_values))
      )
    ) THEN CONTINUE; END IF;

    RETURN true;
  END LOOP;
  RETURN false;
END;
$function$;
REVOKE ALL ON FUNCTION private.has_workspace_approval_authority(text,jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION private.has_workspace_approval_authority(text,jsonb) TO authenticated;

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
  IF NOT private.has_workspace_role(v_approval.workspace_id, ARRAY['owner','admin'])
     AND (v_mode <> 'delegated'
       OR NOT private.has_workspace_approval_authority(
         v_approval.workspace_id,
         jsonb_build_object('region',v_approval.region,'source_name',v_approval.source_name)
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
),
  topic text NOT NULL CHECK (char_length(topic) BETWEEN 1 AND 300),
  region text NOT NULL DEFAULT 'GLOBAL' CHECK (char_length(region) <= 32),
  source_name text NOT NULL DEFAULT '' CHECK (char_length(source_name) <= 200),
  source_url text NOT NULL DEFAULT '' CHECK (char_length(source_url) <= 2048),
  requested_by uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected')),
  reviewed_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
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
    AND private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor','viewer'])
  );

CREATE TABLE IF NOT EXISTS public.workspace_approval_events (
  event_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  job_id uuid NOT NULL REFERENCES public.shorts_jobs(job_id) ON DELETE CASCADE,
  actor_user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
  decision text NOT NULL CHECK (decision IN ('approved','rejected')),
  stage text NOT NULL DEFAULT 'final_review' CHECK (stage IN ('trend_selection','production_start','final_review')),
  details jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(details) = 'object'),
  created_at timestamptz NOT NULL DEFAULT now()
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
BEGIN
  IF auth.uid() IS NULL THEN RETURN false; END IF;
  IF private.has_workspace_role(p_workspace_id, ARRAY['owner','admin']) THEN RETURN true; END IF;

  FOR v_scope IN
    SELECT d.scope
    FROM public.workspace_approval_delegations AS d
    WHERE d.workspace_id = p_workspace_id
      AND d.delegate_user_id = auth.uid()
      AND d.revoked_at IS NULL
      AND d.expires_at > now()
    ORDER BY d.created_at DESC
  LOOP
    v_values := ARRAY(SELECT jsonb_array_elements_text(v_scope->'countries'));
    v_value := COALESCE(p_job->>'country_code', p_job->>'region', '');
    IF cardinality(v_values) > 0 AND (v_value = '' OR NOT (v_value = ANY(v_values))) THEN CONTINUE; END IF;

    v_values := ARRAY(SELECT jsonb_array_elements_text(v_scope->'channels'));
    v_value := COALESCE(p_job->>'channel_id', '');
    IF cardinality(v_values) > 0 AND (v_value = '' OR NOT (v_value = ANY(v_values))) THEN CONTINUE; END IF;

    v_values := ARRAY(SELECT jsonb_array_elements_text(v_scope->'categories'));
    v_value := COALESCE(p_job->>'category','');
    IF cardinality(v_values) > 0 AND (v_value = '' OR NOT (v_value = ANY(v_values))) THEN CONTINUE; END IF;

    v_values := ARRAY(SELECT jsonb_array_elements_text(v_scope->'platforms'));
    IF cardinality(v_values) > 0 AND (
      jsonb_typeof(p_job->'platform_ids') IS DISTINCT FROM 'array'
      OR jsonb_array_length(COALESCE(p_job->'platform_ids','[]'::jsonb)) = 0
      OR EXISTS (
        SELECT 1
        FROM jsonb_array_elements_text(p_job->'platform_ids') AS job_platform(value)
        WHERE NOT (job_platform.value = ANY(v_values))
      )
    ) THEN CONTINUE; END IF;

    RETURN true;
  END LOOP;
  RETURN false;
END;
$function$;
REVOKE ALL ON FUNCTION private.has_workspace_approval_authority(text,jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION private.has_workspace_approval_authority(text,jsonb) TO authenticated;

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
 (
  event_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  job_id uuid NOT NULL REFERENCES public.shorts_jobs(job_id) ON DELETE CASCADE,
  actor_user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
  decision text NOT NULL CHECK (decision IN ('approved','rejected')),
  stage text NOT NULL DEFAULT 'final_review' CHECK (stage IN ('trend_selection','production_start','final_review')),
  details jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(details) = 'object'),
  created_at timestamptz NOT NULL DEFAULT now()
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
BEGIN
  IF auth.uid() IS NULL THEN RETURN false; END IF;
  IF private.has_workspace_role(p_workspace_id, ARRAY['owner','admin']) THEN RETURN true; END IF;

  FOR v_scope IN
    SELECT d.scope
    FROM public.workspace_approval_delegations AS d
    WHERE d.workspace_id = p_workspace_id
      AND d.delegate_user_id = auth.uid()
      AND d.revoked_at IS NULL
      AND d.expires_at > now()
    ORDER BY d.created_at DESC
  LOOP
    v_values := ARRAY(SELECT jsonb_array_elements_text(v_scope->'countries'));
    v_value := COALESCE(p_job->>'country_code', p_job->>'region', '');
    IF cardinality(v_values) > 0 AND (v_value = '' OR NOT (v_value = ANY(v_values))) THEN CONTINUE; END IF;

    v_values := ARRAY(SELECT jsonb_array_elements_text(v_scope->'channels'));
    v_value := COALESCE(p_job->>'channel_id', '');
    IF cardinality(v_values) > 0 AND (v_value = '' OR NOT (v_value = ANY(v_values))) THEN CONTINUE; END IF;

    v_values := ARRAY(SELECT jsonb_array_elements_text(v_scope->'categories'));
    v_value := COALESCE(p_job->>'category','');
    IF cardinality(v_values) > 0 AND (v_value = '' OR NOT (v_value = ANY(v_values))) THEN CONTINUE; END IF;

    v_values := ARRAY(SELECT jsonb_array_elements_text(v_scope->'platforms'));
    IF cardinality(v_values) > 0 AND (
      jsonb_typeof(p_job->'platform_ids') IS DISTINCT FROM 'array'
      OR jsonb_array_length(COALESCE(p_job->'platform_ids','[]'::jsonb)) = 0
      OR EXISTS (
        SELECT 1
        FROM jsonb_array_elements_text(p_job->'platform_ids') AS job_platform(value)
        WHERE NOT (job_platform.value = ANY(v_values))
      )
    ) THEN CONTINUE; END IF;

    RETURN true;
  END LOOP;
  RETURN false;
END;
$function$;
REVOKE ALL ON FUNCTION private.has_workspace_approval_authority(text,jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION private.has_workspace_approval_authority(text,jsonb) TO authenticated;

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
