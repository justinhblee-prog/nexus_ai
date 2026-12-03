-- Versioned, workspace-scoped Studio project documents. The current pointer and
-- immutable revision history are separate from compact legacy settings JSON.
CREATE TABLE IF NOT EXISTS public.shorts_job_studio_projects (
  workspace_id text NOT NULL,
  job_id uuid NOT NULL,
  project_id text NOT NULL,
  revision integer NOT NULL CHECK (revision >= 1),
  document jsonb NOT NULL CHECK (jsonb_typeof(document) = 'object'),
  updated_by uuid NOT NULL REFERENCES auth.users(id),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (workspace_id, job_id),
  FOREIGN KEY (workspace_id, job_id)
    REFERENCES public.shorts_jobs(workspace_id, job_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS public.shorts_job_studio_project_revisions (
  workspace_id text NOT NULL,
  job_id uuid NOT NULL,
  revision integer NOT NULL CHECK (revision >= 1),
  document jsonb NOT NULL CHECK (jsonb_typeof(document) = 'object'),
  created_by uuid NOT NULL REFERENCES auth.users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (workspace_id, job_id, revision),
  FOREIGN KEY (workspace_id, job_id)
    REFERENCES public.shorts_jobs(workspace_id, job_id) ON DELETE CASCADE
);

ALTER TABLE public.shorts_job_studio_projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shorts_job_studio_project_revisions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.shorts_job_studio_projects,
  public.shorts_job_studio_project_revisions FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE
  ON public.shorts_job_studio_projects TO service_role;
GRANT SELECT, INSERT
  ON public.shorts_job_studio_project_revisions TO service_role;

CREATE OR REPLACE FUNCTION public.load_hosted_studio_project(
  p_workspace_id text,
  p_job_id uuid
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_document jsonb;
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

  SELECT document INTO v_document
  FROM public.shorts_job_studio_projects
  WHERE workspace_id = p_workspace_id AND job_id = p_job_id;

  RETURN COALESCE(v_document, 'null'::jsonb);
END;
$function$;

CREATE OR REPLACE FUNCTION public.save_hosted_studio_project(
  p_workspace_id text,
  p_job_id uuid,
  p_expected_revision integer,
  p_document jsonb
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_user_id uuid := auth.uid();
  v_current integer := 0;
  v_next integer;
  v_project_id text;
  v_existing_project_id text;
  v_document jsonb;
  v_stage text;
  v_asset text;
BEGIN
  IF v_user_id IS NULL OR NOT private.has_workspace_role(
    p_workspace_id, ARRAY['owner','admin','editor']
  ) THEN
    RAISE EXCEPTION 'Workspace editor role required' USING ERRCODE = '42501';
  END IF;

  IF p_expected_revision IS NULL OR p_expected_revision < 0
     OR jsonb_typeof(p_document) <> 'object'
     OR pg_column_size(p_document) > 2097152 THEN
    RAISE EXCEPTION 'Studio project payload is invalid' USING ERRCODE = '22023';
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

  SELECT revision, project_id
  INTO v_current, v_existing_project_id
  FROM public.shorts_job_studio_projects
  WHERE workspace_id = p_workspace_id AND job_id = p_job_id
  FOR UPDATE;

  v_current := COALESCE(v_current, 0);
  IF v_current <> p_expected_revision THEN
    RAISE EXCEPTION 'Studio project revision conflict' USING ERRCODE = '40001';
  END IF;

  v_project_id := p_document->>'project_id';
  IF v_project_id IS NULL OR length(v_project_id) < 1 OR length(v_project_id) > 160 THEN
    RAISE EXCEPTION 'Studio project id is invalid' USING ERRCODE = '22023';
  END IF;

  IF v_current > 0 AND v_existing_project_id IS DISTINCT FROM v_project_id THEN
    RAISE EXCEPTION 'Studio project identity cannot change' USING ERRCODE = '22023';
  END IF;

  v_next := v_current + 1;
  v_document := jsonb_set(p_document, '{revision}', to_jsonb(v_next), true);

  -- Every media clip must reference an active asset owned by this workspace.
  FOR v_asset IN
    SELECT c.clip_doc->>'asset_id'
    FROM jsonb_array_elements(COALESCE(v_document->'tracks', '[]'::jsonb)) AS t(track_doc)
    CROSS JOIN LATERAL jsonb_array_elements(
      COALESCE(t.track_doc->'clips', '[]'::jsonb)
    ) AS c(clip_doc)
  LOOP
    IF v_asset IS NULL
       OR v_asset !~ '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}
  END LOOP;

  INSERT INTO public.shorts_job_studio_project_revisions (
    workspace_id, job_id, revision, document, created_by
  ) VALUES (
    p_workspace_id, p_job_id, v_next, v_document, v_user_id
  );

  INSERT INTO public.shorts_job_studio_projects (
    workspace_id, job_id, project_id, revision, document, updated_by, updated_at
  ) VALUES (
    p_workspace_id, p_job_id, v_project_id, v_next, v_document, v_user_id, now()
  )
  ON CONFLICT (workspace_id, job_id) DO UPDATE SET
    revision = EXCLUDED.revision,
    document = EXCLUDED.document,
    updated_by = EXCLUDED.updated_by,
    updated_at = now();

  RETURN jsonb_build_object(
    'saved', true, 'revision', v_next, 'project', v_document
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.load_hosted_studio_project(text, uuid)
  FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.save_hosted_studio_project(text, uuid, integer, jsonb)
  FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.load_hosted_studio_project(text, uuid),
  public.save_hosted_studio_project(text, uuid, integer, jsonb)
  TO authenticated;
 THEN
      RAISE EXCEPTION 'Studio project asset id is invalid' USING ERRCODE = '22023';
    END IF;
    IF NOT EXISTS (
      SELECT 1
      FROM public.shorts_assets
      WHERE workspace_id = p_workspace_id
        AND asset_id = v_asset::uuid
        AND deleted_at IS NULL
    ) THEN
      RAISE EXCEPTION 'Studio project references an unavailable workspace asset'
        USING ERRCODE = '42501';
    END IF;
  END LOOP;

  INSERT INTO public.shorts_job_studio_project_revisions (
    workspace_id, job_id, revision, document, created_by
  ) VALUES (
    p_workspace_id, p_job_id, v_next, v_document, v_user_id
  );

  INSERT INTO public.shorts_job_studio_projects (
    workspace_id, job_id, project_id, revision, document, updated_by, updated_at
  ) VALUES (
    p_workspace_id, p_job_id, v_project_id, v_next, v_document, v_user_id, now()
  )
  ON CONFLICT (workspace_id, job_id) DO UPDATE SET
    revision = EXCLUDED.revision,
    document = EXCLUDED.document,
    updated_by = EXCLUDED.updated_by,
    updated_at = now();

  RETURN jsonb_build_object(
    'saved', true, 'revision', v_next, 'project', v_document
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.load_hosted_studio_project(text, uuid)
  FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.save_hosted_studio_project(text, uuid, integer, jsonb)
  FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.load_hosted_studio_project(text, uuid),
  public.save_hosted_studio_project(text, uuid, integer, jsonb)
  TO authenticated;
