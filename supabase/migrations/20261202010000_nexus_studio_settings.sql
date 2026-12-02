-- Persist per-job creator studio settings without exposing service credentials.
ALTER TABLE public.shorts_jobs
  ADD COLUMN IF NOT EXISTS studio_settings_version integer NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS public.shorts_job_studio_settings (
  workspace_id text NOT NULL,
  job_id uuid NOT NULL,
  settings jsonb NOT NULL DEFAULT '{}'::jsonb,
  updated_by uuid NOT NULL REFERENCES auth.users(id),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (workspace_id, job_id),
  FOREIGN KEY (workspace_id, job_id)
    REFERENCES public.shorts_jobs(workspace_id, job_id) ON DELETE CASCADE,
  CHECK (jsonb_typeof(settings) = 'object')
);

ALTER TABLE public.shorts_job_studio_settings ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.shorts_job_studio_settings FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.shorts_job_studio_settings TO service_role;

CREATE OR REPLACE FUNCTION public.save_hosted_shorts_job_studio_settings(
  p_workspace_id text,
  p_job_id uuid,
  p_settings jsonb
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_user_id uuid := (SELECT auth.uid());
  v_stage text;
BEGIN
  IF v_user_id IS NULL THEN
    RAISE EXCEPTION 'Authentication required' USING ERRCODE = '42501';
  END IF;
  IF jsonb_typeof(p_settings) <> 'object' OR pg_column_size(p_settings) > 16384 THEN
    RAISE EXCEPTION 'Studio settings payload is invalid' USING ERRCODE = '22023';
  END IF;
  IF NOT (SELECT private.has_workspace_role(
    p_workspace_id, ARRAY['owner','admin','editor']
  )) THEN
    RAISE EXCEPTION 'Workspace editor role required' USING ERRCODE = '42501';
  END IF;

  SELECT stage INTO v_stage
  FROM public.shorts_jobs
  WHERE workspace_id = p_workspace_id AND job_id = p_job_id
  FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Workspace job not found' USING ERRCODE = 'P0002';
  END IF;
  IF v_stage <> 'queued' THEN
    RAISE EXCEPTION 'Studio settings can only be changed before rendering starts' USING ERRCODE = '55000';
  END IF;

  INSERT INTO public.shorts_job_studio_settings (
    workspace_id, job_id, settings, updated_by, updated_at
  ) VALUES (
    p_workspace_id, p_job_id, p_settings, v_user_id, now()
  )
  ON CONFLICT (workspace_id, job_id) DO UPDATE SET
    settings = EXCLUDED.settings,
    updated_by = EXCLUDED.updated_by,
    updated_at = now();

  UPDATE public.shorts_jobs
  SET studio_settings_version = studio_settings_version + 1,
      updated_at = now()
  WHERE workspace_id = p_workspace_id AND job_id = p_job_id;

  RETURN jsonb_build_object('saved', true, 'job_id', p_job_id);
END;
$function$;

REVOKE ALL ON FUNCTION public.save_hosted_shorts_job_studio_settings(text, uuid, jsonb)
  FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.save_hosted_shorts_job_studio_settings(text, uuid, jsonb)
  TO authenticated;
