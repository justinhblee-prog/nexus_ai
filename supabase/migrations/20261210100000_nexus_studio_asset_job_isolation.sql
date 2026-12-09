-- A Studio project may reference only media uploaded for its own job.
-- Workspace-only checks allowed cross-job asset references in the same workspace.
CREATE OR REPLACE FUNCTION private.enforce_studio_project_asset_job_scope()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_asset text;
  v_prefix text := NEW.workspace_id || '/' || NEW.job_id::text || '/';
BEGIN
  FOR v_asset IN
    SELECT c.clip_doc->>'asset_id'
    FROM jsonb_array_elements(COALESCE(NEW.document->'tracks', '[]'::jsonb)) AS t(track_doc)
    CROSS JOIN LATERAL jsonb_array_elements(
      CASE
        WHEN jsonb_typeof(t.track_doc->'clips') = 'array' THEN t.track_doc->'clips'
        ELSE '[]'::jsonb
      END
    ) AS c(clip_doc)
  LOOP
    IF v_asset IS NULL OR v_asset !~ '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$' THEN
      RAISE EXCEPTION 'Studio project asset id is invalid' USING ERRCODE = '22023';
    END IF;
    IF NOT EXISTS (
      SELECT 1
      FROM public.shorts_assets AS a
      WHERE a.workspace_id = NEW.workspace_id
        AND a.asset_id = v_asset::uuid
        AND a.deleted_at IS NULL
        AND left(COALESCE(a.storage_key, ''), length(v_prefix)) = v_prefix
    ) THEN
      RAISE EXCEPTION 'Studio project references an unavailable job asset'
        USING ERRCODE = '42501';
    END IF;
  END LOOP;
  RETURN NEW;
END;
$function$;

REVOKE ALL ON FUNCTION private.enforce_studio_project_asset_job_scope() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS enforce_studio_project_asset_job_scope
  ON public.shorts_job_studio_projects;
CREATE TRIGGER enforce_studio_project_asset_job_scope
BEFORE INSERT OR UPDATE OF document, workspace_id, job_id
ON public.shorts_job_studio_projects
FOR EACH ROW
EXECUTE FUNCTION private.enforce_studio_project_asset_job_scope();
