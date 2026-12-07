-- Workspace-authorized Studio revision navigation and restore.
-- Restores always append a new immutable revision; history rows are never rewritten.

CREATE OR REPLACE FUNCTION public.list_hosted_studio_project_revisions(
  p_workspace_id text, p_job_id uuid, p_limit integer DEFAULT 100
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $function$
DECLARE
  v_revisions jsonb;
BEGIN
  IF auth.uid() IS NULL OR NOT private.has_workspace_role(
    p_workspace_id, ARRAY['owner','admin','editor','viewer']
  ) THEN
    RAISE EXCEPTION 'Workspace membership required' USING ERRCODE = '42501';
  END IF;
  IF NOT EXISTS (
    SELECT 1 FROM public.shorts_jobs
    WHERE workspace_id = p_workspace_id AND job_id = p_job_id
  ) THEN
    RAISE EXCEPTION 'Workspace job not found' USING ERRCODE = 'P0002';
  END IF;

  SELECT COALESCE(
    jsonb_agg(
      jsonb_build_object('revision', revision, 'created_at', created_at)
      ORDER BY revision ASC
    ),
    '[]'::jsonb
  )
  INTO v_revisions
  FROM (
    SELECT revision, created_at
    FROM public.shorts_job_studio_project_revisions
    WHERE workspace_id = p_workspace_id AND job_id = p_job_id
    ORDER BY revision DESC
    LIMIT LEAST(GREATEST(COALESCE(p_limit, 100), 1), 100)
  ) AS recent_revisions;

  RETURN v_revisions;
END;
$function$;

CREATE OR REPLACE FUNCTION public.restore_hosted_studio_project_revision(
  p_workspace_id text,
  p_job_id uuid,
  p_expected_revision integer,
  p_target_revision integer
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $function$
DECLARE
  v_stage text;
  v_current integer;
  v_document jsonb;
BEGIN
  IF auth.uid() IS NULL OR NOT private.has_workspace_role(
    p_workspace_id, ARRAY['owner','admin','editor']
  ) THEN
    RAISE EXCEPTION 'Workspace editor role required' USING ERRCODE = '42501';
  END IF;
  IF p_expected_revision IS NULL OR p_expected_revision < 1
     OR p_target_revision IS NULL OR p_target_revision < 1
     OR p_target_revision >= p_expected_revision THEN
    RAISE EXCEPTION 'Studio revision restore target is invalid' USING ERRCODE = '22023';
  END IF;

  SELECT stage INTO v_stage
  FROM public.shorts_jobs
  WHERE workspace_id = p_workspace_id AND job_id = p_job_id
  FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Workspace job not found' USING ERRCODE = 'P0002';
  END IF;
  IF v_stage <> 'queued' THEN
    RAISE EXCEPTION 'Studio project is locked after approval or render handoff' USING ERRCODE = '55000';
  END IF;

  SELECT revision INTO v_current
  FROM public.shorts_job_studio_projects
  WHERE workspace_id = p_workspace_id AND job_id = p_job_id
  FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Studio project not found' USING ERRCODE = 'P0002';
  END IF;
  IF v_current <> p_expected_revision THEN
    RAISE EXCEPTION 'Studio project revision conflict' USING ERRCODE = '40001';
  END IF;

  SELECT document INTO v_document
  FROM public.shorts_job_studio_project_revisions
  WHERE workspace_id = p_workspace_id
    AND job_id = p_job_id
    AND revision = p_target_revision;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Studio project revision not found' USING ERRCODE = 'P0002';
  END IF;

  -- Reuse the canonical validator, asset ownership checks, job lock and append-only
  -- revision writer. The selected historical document becomes a new revision.
  RETURN public.save_hosted_studio_project(
    p_workspace_id, p_job_id, p_expected_revision, v_document
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.list_hosted_studio_project_revisions(text, uuid, integer) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.restore_hosted_studio_project_revision(text, uuid, integer, integer) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.list_hosted_studio_project_revisions(text, uuid, integer),
  public.restore_hosted_studio_project_revision(text, uuid, integer, integer) TO authenticated;
