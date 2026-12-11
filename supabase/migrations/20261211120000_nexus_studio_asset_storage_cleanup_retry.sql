-- Durable retry journal for private Studio media deletion.
-- Asset detachment and queue insertion commit together; Storage deletion happens
-- after commit and can be safely resumed by repeating the same DELETE request.
CREATE TABLE IF NOT EXISTS private.studio_asset_storage_cleanup (
  cleanup_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL,
  job_id uuid NOT NULL,
  asset_id uuid NOT NULL,
  storage_key text NOT NULL,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','completed')),
  attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
  last_error_code text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  completed_at timestamptz,
  CONSTRAINT studio_asset_storage_cleanup_identity UNIQUE (workspace_id, job_id, asset_id),
  CONSTRAINT studio_asset_storage_cleanup_key_scope CHECK (
    left(storage_key, length(workspace_id || '/' || job_id::text || '/')) =
      workspace_id || '/' || job_id::text || '/'
  )
);
ALTER TABLE private.studio_asset_storage_cleanup ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON private.studio_asset_storage_cleanup FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION public.delete_hosted_studio_asset(
  p_workspace_id text, p_job_id uuid, p_asset_id uuid
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $function$
DECLARE
  v_user_id uuid := auth.uid();
  v_stage text;
  v_storage_key text;
  v_cleanup_id uuid;
  v_cleanup_status text;
  v_document jsonb;
BEGIN
  IF v_user_id IS NULL OR NOT private.has_workspace_role(
    p_workspace_id, ARRAY['owner','admin','editor']
  ) THEN
    RAISE EXCEPTION 'Workspace editor role required' USING ERRCODE = '42501';
  END IF;

  -- A previous request may have detached the row but failed to remove the
  -- Storage object. Return the durable journal entry so the caller can retry.
  SELECT cleanup_id, storage_key, status
    INTO v_cleanup_id, v_storage_key, v_cleanup_status
  FROM private.studio_asset_storage_cleanup
  WHERE workspace_id = p_workspace_id AND job_id = p_job_id AND asset_id = p_asset_id;
  IF FOUND THEN
    RETURN jsonb_build_object(
      'deleted', true, 'cleanup_id', v_cleanup_id,
      'storage_key', v_storage_key, 'cleanup_status', v_cleanup_status
    );
  END IF;

  SELECT stage INTO v_stage
  FROM public.shorts_jobs
  WHERE workspace_id = p_workspace_id AND job_id = p_job_id
  FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Workspace job not found' USING ERRCODE = 'P0002';
  END IF;

  -- Recheck after acquiring the job lock. Concurrent DELETE requests may both
  -- have missed the first lookup; the lock makes the second lookup serialize.
  SELECT cleanup_id, storage_key, status
    INTO v_cleanup_id, v_storage_key, v_cleanup_status
  FROM private.studio_asset_storage_cleanup
  WHERE workspace_id = p_workspace_id AND job_id = p_job_id AND asset_id = p_asset_id;
  IF FOUND THEN
    RETURN jsonb_build_object(
      'deleted', true, 'cleanup_id', v_cleanup_id,
      'storage_key', v_storage_key, 'cleanup_status', v_cleanup_status
    );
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
      USING ERRCODE = '23503';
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

  INSERT INTO private.studio_asset_storage_cleanup (
    workspace_id, job_id, asset_id, storage_key
  ) VALUES (p_workspace_id, p_job_id, p_asset_id, v_storage_key)
  RETURNING cleanup_id INTO v_cleanup_id;

  RETURN jsonb_build_object(
    'deleted', true, 'cleanup_id', v_cleanup_id,
    'storage_key', v_storage_key, 'cleanup_status', 'pending'
  );
END;
$function$;

CREATE OR REPLACE FUNCTION public.finish_hosted_studio_asset_cleanup(
  p_cleanup_id uuid, p_success boolean, p_error_code text DEFAULT NULL
) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $function$
DECLARE
  v_workspace_id text;
BEGIN
  SELECT workspace_id INTO v_workspace_id
  FROM private.studio_asset_storage_cleanup
  WHERE cleanup_id = p_cleanup_id
  FOR UPDATE;
  IF NOT FOUND THEN
    RETURN false;
  END IF;
  IF NOT private.has_workspace_role(v_workspace_id, ARRAY['owner','admin','editor']) THEN
    RAISE EXCEPTION 'Workspace editor role required' USING ERRCODE = '42501';
  END IF;
  IF p_success IS TRUE THEN
    UPDATE private.studio_asset_storage_cleanup
    SET status = 'completed', attempts = attempts + 1,
        last_error_code = NULL, completed_at = now(), updated_at = now()
    WHERE cleanup_id = p_cleanup_id;
  ELSE
    UPDATE private.studio_asset_storage_cleanup
    SET status = 'pending', attempts = attempts + 1,
        last_error_code = CASE
          WHEN p_error_code ~ '^[a-z0-9_]{1,64}$' THEN p_error_code
          ELSE 'storage_delete_failed'
        END,
        updated_at = now()
    WHERE cleanup_id = p_cleanup_id AND status <> 'completed';
  END IF;
  RETURN true;
END;
$function$;

REVOKE ALL ON FUNCTION public.delete_hosted_studio_asset(text, uuid, uuid) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.finish_hosted_studio_asset_cleanup(uuid, boolean, text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.delete_hosted_studio_asset(text, uuid, uuid) TO authenticated;
GRANT EXECUTE ON FUNCTION public.finish_hosted_studio_asset_cleanup(uuid, boolean, text) TO service_role;
