-- Versioned, workspace-scoped Studio project documents.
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
  p_workspace_id text, p_job_id uuid
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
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
  p_workspace_id text, p_job_id uuid, p_expected_revision integer, p_document jsonb
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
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
  v_width integer;
  v_height integer;
  v_fps_num integer;
  v_fps_den integer;
  v_duration integer;
  v_clip_count integer;
  v_cue_count integer;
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

  IF p_document->>'schema_version' IS DISTINCT FROM '1'
     OR jsonb_typeof(p_document->'profile') IS DISTINCT FROM 'object'
     OR jsonb_typeof(p_document->'tracks') IS DISTINCT FROM 'array' THEN
    RAISE EXCEPTION 'Studio project schema is invalid' USING ERRCODE = '22023';
  END IF;
  IF jsonb_array_length(p_document->'tracks') > 12 THEN
    RAISE EXCEPTION 'Studio project has too many tracks' USING ERRCODE = '22023';
  END IF;
  IF COALESCE(p_document->'profile'->>'width', '') !~ '^[0-9]{1,5}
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

  SELECT revision, project_id INTO v_current, v_existing_project_id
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

  FOR v_asset IN
    SELECT c.clip_doc->>'asset_id'
    FROM jsonb_array_elements(COALESCE(v_document->'tracks', '[]'::jsonb)) AS t(track_doc)
    CROSS JOIN LATERAL jsonb_array_elements(
      COALESCE(t.track_doc->'clips', '[]'::jsonb)
    ) AS c(clip_doc)
  LOOP
    IF v_asset IS NULL THEN
      RAISE EXCEPTION 'Studio project asset id is invalid' USING ERRCODE = '22023';
    END IF;
    IF v_asset !~ '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$' THEN
      RAISE EXCEPTION 'Studio project asset id is invalid' USING ERRCODE = '22023';
    END IF;
    IF NOT EXISTS (
      SELECT 1 FROM public.shorts_assets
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
  ) VALUES (p_workspace_id, p_job_id, v_next, v_document, v_user_id);

  INSERT INTO public.shorts_job_studio_projects (
    workspace_id, job_id, project_id, revision, document, updated_by, updated_at
  ) VALUES (p_workspace_id, p_job_id, v_project_id, v_next, v_document, v_user_id, now())
  ON CONFLICT (workspace_id, job_id) DO UPDATE SET
    revision = EXCLUDED.revision,
    document = EXCLUDED.document,
    updated_by = EXCLUDED.updated_by,
    updated_at = now();

  RETURN jsonb_build_object('saved', true, 'revision', v_next, 'project', v_document);
END;
$function$;

REVOKE ALL ON FUNCTION public.load_hosted_studio_project(text, uuid) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.save_hosted_studio_project(text, uuid, integer, jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.load_hosted_studio_project(text, uuid),
  public.save_hosted_studio_project(text, uuid, integer, jsonb) TO authenticated;

     OR COALESCE(p_document->'profile'->>'height', '') !~ '^[0-9]{1,5}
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

  SELECT revision, project_id INTO v_current, v_existing_project_id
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

  FOR v_asset IN
    SELECT c.clip_doc->>'asset_id'
    FROM jsonb_array_elements(COALESCE(v_document->'tracks', '[]'::jsonb)) AS t(track_doc)
    CROSS JOIN LATERAL jsonb_array_elements(
      COALESCE(t.track_doc->'clips', '[]'::jsonb)
    ) AS c(clip_doc)
  LOOP
    IF v_asset IS NULL THEN
      RAISE EXCEPTION 'Studio project asset id is invalid' USING ERRCODE = '22023';
    END IF;
    IF v_asset !~ '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$' THEN
      RAISE EXCEPTION 'Studio project asset id is invalid' USING ERRCODE = '22023';
    END IF;
    IF NOT EXISTS (
      SELECT 1 FROM public.shorts_assets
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
  ) VALUES (p_workspace_id, p_job_id, v_next, v_document, v_user_id);

  INSERT INTO public.shorts_job_studio_projects (
    workspace_id, job_id, project_id, revision, document, updated_by, updated_at
  ) VALUES (p_workspace_id, p_job_id, v_project_id, v_next, v_document, v_user_id, now())
  ON CONFLICT (workspace_id, job_id) DO UPDATE SET
    revision = EXCLUDED.revision,
    document = EXCLUDED.document,
    updated_by = EXCLUDED.updated_by,
    updated_at = now();

  RETURN jsonb_build_object('saved', true, 'revision', v_next, 'project', v_document);
END;
$function$;

REVOKE ALL ON FUNCTION public.load_hosted_studio_project(text, uuid) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.save_hosted_studio_project(text, uuid, integer, jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.load_hosted_studio_project(text, uuid),
  public.save_hosted_studio_project(text, uuid, integer, jsonb) TO authenticated;

     OR COALESCE(p_document->'profile'->>'fps_num', '') !~ '^[0-9]{1,3}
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

  SELECT revision, project_id INTO v_current, v_existing_project_id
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

  FOR v_asset IN
    SELECT c.clip_doc->>'asset_id'
    FROM jsonb_array_elements(COALESCE(v_document->'tracks', '[]'::jsonb)) AS t(track_doc)
    CROSS JOIN LATERAL jsonb_array_elements(
      COALESCE(t.track_doc->'clips', '[]'::jsonb)
    ) AS c(clip_doc)
  LOOP
    IF v_asset IS NULL THEN
      RAISE EXCEPTION 'Studio project asset id is invalid' USING ERRCODE = '22023';
    END IF;
    IF v_asset !~ '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$' THEN
      RAISE EXCEPTION 'Studio project asset id is invalid' USING ERRCODE = '22023';
    END IF;
    IF NOT EXISTS (
      SELECT 1 FROM public.shorts_assets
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
  ) VALUES (p_workspace_id, p_job_id, v_next, v_document, v_user_id);

  INSERT INTO public.shorts_job_studio_projects (
    workspace_id, job_id, project_id, revision, document, updated_by, updated_at
  ) VALUES (p_workspace_id, p_job_id, v_project_id, v_next, v_document, v_user_id, now())
  ON CONFLICT (workspace_id, job_id) DO UPDATE SET
    revision = EXCLUDED.revision,
    document = EXCLUDED.document,
    updated_by = EXCLUDED.updated_by,
    updated_at = now();

  RETURN jsonb_build_object('saved', true, 'revision', v_next, 'project', v_document);
END;
$function$;

REVOKE ALL ON FUNCTION public.load_hosted_studio_project(text, uuid) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.save_hosted_studio_project(text, uuid, integer, jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.load_hosted_studio_project(text, uuid),
  public.save_hosted_studio_project(text, uuid, integer, jsonb) TO authenticated;

     OR COALESCE(p_document->'profile'->>'fps_den', '') !~ '^[0-9]{1,4}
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

  SELECT revision, project_id INTO v_current, v_existing_project_id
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

  FOR v_asset IN
    SELECT c.clip_doc->>'asset_id'
    FROM jsonb_array_elements(COALESCE(v_document->'tracks', '[]'::jsonb)) AS t(track_doc)
    CROSS JOIN LATERAL jsonb_array_elements(
      COALESCE(t.track_doc->'clips', '[]'::jsonb)
    ) AS c(clip_doc)
  LOOP
    IF v_asset IS NULL THEN
      RAISE EXCEPTION 'Studio project asset id is invalid' USING ERRCODE = '22023';
    END IF;
    IF v_asset !~ '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$' THEN
      RAISE EXCEPTION 'Studio project asset id is invalid' USING ERRCODE = '22023';
    END IF;
    IF NOT EXISTS (
      SELECT 1 FROM public.shorts_assets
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
  ) VALUES (p_workspace_id, p_job_id, v_next, v_document, v_user_id);

  INSERT INTO public.shorts_job_studio_projects (
    workspace_id, job_id, project_id, revision, document, updated_by, updated_at
  ) VALUES (p_workspace_id, p_job_id, v_project_id, v_next, v_document, v_user_id, now())
  ON CONFLICT (workspace_id, job_id) DO UPDATE SET
    revision = EXCLUDED.revision,
    document = EXCLUDED.document,
    updated_by = EXCLUDED.updated_by,
    updated_at = now();

  RETURN jsonb_build_object('saved', true, 'revision', v_next, 'project', v_document);
END;
$function$;

REVOKE ALL ON FUNCTION public.load_hosted_studio_project(text, uuid) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.save_hosted_studio_project(text, uuid, integer, jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.load_hosted_studio_project(text, uuid),
  public.save_hosted_studio_project(text, uuid, integer, jsonb) TO authenticated;

     OR COALESCE(p_document->>'duration_ms', '') !~ '^[0-9]{1,6}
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

  SELECT revision, project_id INTO v_current, v_existing_project_id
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

  FOR v_asset IN
    SELECT c.clip_doc->>'asset_id'
    FROM jsonb_array_elements(COALESCE(v_document->'tracks', '[]'::jsonb)) AS t(track_doc)
    CROSS JOIN LATERAL jsonb_array_elements(
      COALESCE(t.track_doc->'clips', '[]'::jsonb)
    ) AS c(clip_doc)
  LOOP
    IF v_asset IS NULL THEN
      RAISE EXCEPTION 'Studio project asset id is invalid' USING ERRCODE = '22023';
    END IF;
    IF v_asset !~ '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$' THEN
      RAISE EXCEPTION 'Studio project asset id is invalid' USING ERRCODE = '22023';
    END IF;
    IF NOT EXISTS (
      SELECT 1 FROM public.shorts_assets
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
  ) VALUES (p_workspace_id, p_job_id, v_next, v_document, v_user_id);

  INSERT INTO public.shorts_job_studio_projects (
    workspace_id, job_id, project_id, revision, document, updated_by, updated_at
  ) VALUES (p_workspace_id, p_job_id, v_project_id, v_next, v_document, v_user_id, now())
  ON CONFLICT (workspace_id, job_id) DO UPDATE SET
    revision = EXCLUDED.revision,
    document = EXCLUDED.document,
    updated_by = EXCLUDED.updated_by,
    updated_at = now();

  RETURN jsonb_build_object('saved', true, 'revision', v_next, 'project', v_document);
END;
$function$;

REVOKE ALL ON FUNCTION public.load_hosted_studio_project(text, uuid) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.save_hosted_studio_project(text, uuid, integer, jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.load_hosted_studio_project(text, uuid),
  public.save_hosted_studio_project(text, uuid, integer, jsonb) TO authenticated;
 THEN
    RAISE EXCEPTION 'Studio project profile values are invalid' USING ERRCODE = '22023';
  END IF;
  v_width := (p_document->'profile'->>'width')::integer;
  v_height := (p_document->'profile'->>'height')::integer;
  v_fps_num := (p_document->'profile'->>'fps_num')::integer;
  v_fps_den := (p_document->'profile'->>'fps_den')::integer;
  v_duration := (p_document->>'duration_ms')::integer;
  IF v_width < 1 OR v_width > 7680 OR v_height < 1 OR v_height > 4320
     OR v_fps_num < 1 OR v_fps_den < 1
     OR v_duration < 0 OR v_duration > 600000 THEN
    RAISE EXCEPTION 'Studio project profile exceeds supported limits' USING ERRCODE = '22023';
  END IF;
  IF v_fps_num::numeric / v_fps_den > 120 THEN
    RAISE EXCEPTION 'Studio project frame rate exceeds supported limits' USING ERRCODE = '22023';
  END IF;
  SELECT COALESCE(sum(jsonb_array_length(COALESCE(t.track_doc->'clips', '[]'::jsonb))), 0)
  INTO v_clip_count
  FROM jsonb_array_elements(p_document->'tracks') AS t(track_doc)
  WHERE t.track_doc->>'kind' <> 'caption';
  SELECT COALESCE(sum(jsonb_array_length(COALESCE(t.track_doc->'cues', '[]'::jsonb))), 0)
  INTO v_cue_count
  FROM jsonb_array_elements(p_document->'tracks') AS t(track_doc)
  WHERE t.track_doc->>'kind' = 'caption';
  IF v_clip_count > 128 OR v_cue_count > 3000 THEN
    RAISE EXCEPTION 'Studio project exceeds timeline complexity limits' USING ERRCODE = '22023';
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

  SELECT revision, project_id INTO v_current, v_existing_project_id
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

  FOR v_asset IN
    SELECT c.clip_doc->>'asset_id'
    FROM jsonb_array_elements(COALESCE(v_document->'tracks', '[]'::jsonb)) AS t(track_doc)
    CROSS JOIN LATERAL jsonb_array_elements(
      COALESCE(t.track_doc->'clips', '[]'::jsonb)
    ) AS c(clip_doc)
  LOOP
    IF v_asset IS NULL THEN
      RAISE EXCEPTION 'Studio project asset id is invalid' USING ERRCODE = '22023';
    END IF;
    IF v_asset !~ '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$' THEN
      RAISE EXCEPTION 'Studio project asset id is invalid' USING ERRCODE = '22023';
    END IF;
    IF NOT EXISTS (
      SELECT 1 FROM public.shorts_assets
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
  ) VALUES (p_workspace_id, p_job_id, v_next, v_document, v_user_id);

  INSERT INTO public.shorts_job_studio_projects (
    workspace_id, job_id, project_id, revision, document, updated_by, updated_at
  ) VALUES (p_workspace_id, p_job_id, v_project_id, v_next, v_document, v_user_id, now())
  ON CONFLICT (workspace_id, job_id) DO UPDATE SET
    revision = EXCLUDED.revision,
    document = EXCLUDED.document,
    updated_by = EXCLUDED.updated_by,
    updated_at = now();

  RETURN jsonb_build_object('saved', true, 'revision', v_next, 'project', v_document);
END;
$function$;

REVOKE ALL ON FUNCTION public.load_hosted_studio_project(text, uuid) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.save_hosted_studio_project(text, uuid, integer, jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.load_hosted_studio_project(text, uuid),
  public.save_hosted_studio_project(text, uuid, integer, jsonb) TO authenticated;
