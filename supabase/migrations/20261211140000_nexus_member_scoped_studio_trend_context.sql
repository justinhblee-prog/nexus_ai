-- Read only the minimal trend context needed to evaluate delegated production review.
-- The underlying settings table remains inaccessible to authenticated table reads.
CREATE OR REPLACE FUNCTION public.read_hosted_shorts_job_trend_context(
  p_workspace_id text,
  p_job_ids uuid[]
) RETURNS TABLE(job_id uuid, trend_context jsonb)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_user_id uuid := (SELECT auth.uid());
BEGIN
  IF v_user_id IS NULL OR NOT private.has_workspace_role(
    p_workspace_id, ARRAY['owner','admin','editor']
  ) THEN
    RAISE EXCEPTION 'Workspace editor role required' USING ERRCODE = '42501';
  END IF;

  IF p_workspace_id IS NULL
     OR p_job_ids IS NULL
     OR cardinality(p_job_ids) > 100 THEN
    RAISE EXCEPTION 'Studio trend context request is invalid' USING ERRCODE = '22023';
  END IF;

  RETURN QUERY
  SELECT
    settings.job_id,
    COALESCE(settings.settings -> 'trend_context', '{}'::jsonb)
  FROM public.shorts_job_studio_settings AS settings
  JOIN public.shorts_jobs AS jobs
    ON jobs.workspace_id = settings.workspace_id
   AND jobs.job_id = settings.job_id
  WHERE settings.workspace_id = p_workspace_id
    AND settings.job_id = ANY(p_job_ids)
  ORDER BY settings.job_id;
END;
$function$;

REVOKE ALL ON FUNCTION public.read_hosted_shorts_job_trend_context(text, uuid[])
  FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.read_hosted_shorts_job_trend_context(text, uuid[])
  TO authenticated;
