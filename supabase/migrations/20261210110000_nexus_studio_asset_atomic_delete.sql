-- Make Studio asset deletion atomic with project-reference validation.
-- The project row and job stage are locked in the same transaction so a save
-- cannot race the reference check and leave a dangling asset_id.
CREATE OR REPLACE FUNCTION public.delete_hosted_studio_asset(
  p_workspace_id text, p_job_id uuid, p_asset_id uuid
) RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_user_id uuid := auth.uid();
  v_stage text;
  v_storage_key text;
  v_document jsonb;
BEGIN
  IF v_user_id IS NULL OR NOT private.has_workspace_role(
    p_workspace_id, ARRAY['owner','admin','editor']
  ) THEN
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
    RAISE EXCEPTION 'Studio assets are locked after approval or render handoff'
      USING ERRCODE = '23503';
  END IF;

  SELECT document INTO v_document
  FROM public.shorts_job_studio_projects
  WHERE workspace_id = p_workspace_id AND job_id = p_job_id;

  IF EXISTS (
    SELECT 1
    FROM jsonb_array_elements(COALESCE(v_document->'tracks', '[]'::jsonb)) AS t(track_doc)
    CROSS JOIN LATERAL jsonb_array_elements(
      CASE WHEN jsonb_typeof(t.track_doc->'clips') = 'array'
        THEN t.track_doc->'clips' ELSE '[]'::jsonb END
    ) AS c(clip_doc)
    WHERE c.clip_doc->>'asset_id' = p_asset_id::text
  ) THEN
    RAISE EXCEPTION 'Studio media is still referenced by the project'
      USING ERRCODE = '55000';
  END IF;

  DELETE FROM public.shorts_assets
  WHERE workspace_id = p_workspace_id
    AND asset_id = p_asset_id
    AND deleted_at IS NULL
    AND left(COALESCE(storage_key, ''), length(p_workspace_id || '/' || p_job_id::text || '/'))
      = p_workspace_id || '/' || p_job_id::text || '/'
  RETURNING storage_key INTO v_storage_key;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'Studio media asset not found' USING ERRCODE = 'P0002';
  END IF;

  RETURN jsonb_build_object('deleted', true, 'storage_key', v_storage_key);
END;
$function$;

REVOKE ALL ON FUNCTION public.delete_hosted_studio_asset(text, uuid, uuid)
  FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.delete_hosted_studio_asset(text, uuid, uuid)
  TO authenticated;
