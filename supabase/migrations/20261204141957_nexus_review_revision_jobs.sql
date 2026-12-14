-- NEXUS: revise rejected hosted jobs as a new render/QA cycle.
-- The rejected record remains immutable; the revision is a new job with an
-- auditable parent link. Revisions re-enter the normal worker and QA pipeline.
ALTER TABLE public.shorts_jobs
  ADD COLUMN IF NOT EXISTS revision_of_job_id uuid;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'shorts_jobs_revision_parent_fk'
      AND conrelid = 'public.shorts_jobs'::regclass
  ) THEN
    ALTER TABLE public.shorts_jobs
      ADD CONSTRAINT shorts_jobs_revision_parent_fk
      FOREIGN KEY (revision_of_job_id)
      REFERENCES public.shorts_jobs(job_id)
      ON DELETE SET NULL;
  END IF;
END $$;

CREATE INDEX IF NOT EXISTS shorts_jobs_revision_parent_idx
  ON public.shorts_jobs(workspace_id, revision_of_job_id)
  WHERE revision_of_job_id IS NOT NULL;

CREATE OR REPLACE FUNCTION public.create_hosted_shorts_job_revision(
  p_workspace_id text,
  p_parent_job_id uuid,
  p_idempotency_key text,
  p_topic text,
  p_title text DEFAULT '',
  p_script text DEFAULT '',
  p_platform_ids text[] DEFAULT NULL,
  p_platform_locales jsonb DEFAULT '{}'::jsonb
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_parent public.shorts_jobs%ROWTYPE;
  v_child public.shorts_jobs%ROWTYPE;
  v_result jsonb;
  v_platform_ids text[];
  v_platform_locales jsonb;
  v_replay boolean := false;
BEGIN
  IF auth.uid() IS NULL
     OR NOT private.has_workspace_role(p_workspace_id, ARRAY['owner','admin','editor']) THEN
    RAISE EXCEPTION 'workspace editor role required' USING ERRCODE = '42501';
  END IF;

  SELECT * INTO v_parent
  FROM public.shorts_jobs
  WHERE workspace_id = p_workspace_id
    AND job_id = p_parent_job_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RETURN jsonb_build_object('error', 'not_found');
  END IF;
  IF v_parent.stage <> 'cancelled' OR v_parent.approval_status <> 'rejected' THEN
    RETURN jsonb_build_object('error', 'not_revisable');
  END IF;

  v_platform_ids := p_platform_ids;
  v_platform_locales := COALESCE(p_platform_locales, '{}'::jsonb);
  IF v_platform_ids IS NULL OR cardinality(v_platform_ids) = 0 THEN
    SELECT
      array_agg(variant.platform_id ORDER BY variant.created_at, variant.variant_id),
      COALESCE(
        jsonb_object_agg(variant.platform_id, variant.locale)
          FILTER (WHERE variant.locale IS NOT NULL),
        '{}'::jsonb
      )
    INTO v_platform_ids, v_platform_locales
    FROM public.shorts_job_platform_variants AS variant
    WHERE variant.workspace_id = p_workspace_id
      AND variant.job_id = p_parent_job_id;
  END IF;
  IF v_platform_ids IS NULL OR cardinality(v_platform_ids) = 0 THEN
    v_platform_ids := NULL; -- Existing create RPC falls back to the source channel.
  END IF;

  v_result := public.create_hosted_shorts_job(
    p_workspace_id,
    p_idempotency_key,
    v_parent.channel_id,
    p_topic,
    COALESCE(p_title, ''),
    COALESCE(p_script, ''),
    v_platform_ids,
    v_platform_locales
  );

  IF v_result ? 'error' THEN
    RETURN v_result;
  END IF;
  v_replay := COALESCE((v_result ->> 'idempotent_replay')::boolean, false);

  SELECT * INTO v_child
  FROM public.shorts_jobs
  WHERE workspace_id = p_workspace_id
    AND job_id = (v_result ->> 'job_id')::uuid
  FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'revision job could not be loaded' USING ERRCODE = '40001';
  END IF;
  IF v_replay AND v_child.revision_of_job_id IS NULL THEN
    -- Never adopt an unrelated normal job that happens to reuse the same
    -- workspace/user idempotency key and request payload.
    RETURN jsonb_build_object('error', 'revision_idempotency_conflict');
  END IF;
  IF v_child.revision_of_job_id IS NOT NULL
     AND v_child.revision_of_job_id <> p_parent_job_id THEN
    RETURN jsonb_build_object('error', 'revision_idempotency_conflict');
  END IF;

  IF v_child.revision_of_job_id IS NULL THEN
    UPDATE public.shorts_jobs
       SET revision_of_job_id = p_parent_job_id
     WHERE workspace_id = p_workspace_id
       AND job_id = v_child.job_id
     RETURNING * INTO v_child;

    INSERT INTO public.shorts_job_events (
      workspace_id, job_id, actor_id, event_type, details
    ) VALUES (
      p_workspace_id, v_child.job_id, auth.uid(), 'review.revision_created',
      jsonb_build_object('parent_job_id', p_parent_job_id, 'requeues_render_and_qa', true)
    );
  END IF;

  RETURN jsonb_build_object(
    'job', to_jsonb(v_child),
    'revision_of_job_id', p_parent_job_id,
    'idempotent_replay', v_replay
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.create_hosted_shorts_job_revision(text,uuid,text,text,text,text,text[],jsonb)
  FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job_revision(text,uuid,text,text,text,text,text[],jsonb)
  TO authenticated;
