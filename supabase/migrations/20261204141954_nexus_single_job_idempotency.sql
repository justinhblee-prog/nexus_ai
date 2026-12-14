-- Make single hosted job creation safe to retry after an uncertain HTTP response.
-- The request key is scoped to the creating user and workspace; payload equality
-- distinguishes a genuine retry from accidental key reuse for different content.

ALTER TABLE public.shorts_jobs
  ADD COLUMN IF NOT EXISTS idempotency_key text,
  ADD COLUMN IF NOT EXISTS idempotency_payload jsonb;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'shorts_jobs_idempotency_key_format'
      AND conrelid = 'public.shorts_jobs'::regclass
  ) THEN
    ALTER TABLE public.shorts_jobs
      ADD CONSTRAINT shorts_jobs_idempotency_key_format
      CHECK (
        idempotency_key IS NULL
        OR (
          length(idempotency_key) BETWEEN 16 AND 128
          AND idempotency_key ~ '^[A-Za-z0-9._:-]+$'
          AND idempotency_payload IS NOT NULL
          AND jsonb_typeof(idempotency_payload) = 'object'
        )
      );
  END IF;
END $$;

CREATE UNIQUE INDEX IF NOT EXISTS shorts_jobs_user_idempotency_key_uidx
  ON public.shorts_jobs (workspace_id, created_by, idempotency_key)
  WHERE idempotency_key IS NOT NULL;

DROP FUNCTION IF EXISTS public.create_hosted_shorts_job(text, uuid, text, text, text, text[], jsonb);

CREATE OR REPLACE FUNCTION public.create_hosted_shorts_job(
  p_workspace_id text,
  p_idempotency_key text,
  p_channel_id uuid,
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
  v_source_platform text;
  v_platform_ids text[];
  v_platform text;
  v_target_channel_id uuid;
  v_matches integer;
  v_job public.shorts_jobs%ROWTYPE;
  v_request_payload jsonb;
  v_output_role text;
BEGIN
  IF auth.uid() IS NULL
     OR NOT private.has_workspace_role(p_workspace_id, ARRAY['owner','admin','editor']) THEN
    RAISE EXCEPTION 'workspace editor role required' USING ERRCODE = '42501';
  END IF;
  IF p_idempotency_key IS NULL
     OR length(p_idempotency_key) NOT BETWEEN 16 AND 128
     OR p_idempotency_key !~ '^[A-Za-z0-9._:-]+$' THEN
    RAISE EXCEPTION 'job idempotency key is invalid' USING ERRCODE = '22023';
  END IF;
  IF p_topic IS NULL OR length(btrim(p_topic)) NOT BETWEEN 1 AND 300 THEN
    RAISE EXCEPTION 'topic is invalid' USING ERRCODE = '22023';
  END IF;

  SELECT c.platform INTO v_source_platform
  FROM public.shorts_channels AS c
  WHERE c.workspace_id = p_workspace_id
    AND c.channel_id = p_channel_id
    AND c.is_active = true;

  IF v_source_platform IS NULL THEN
    RAISE EXCEPTION 'active source channel not found' USING ERRCODE = '22023';
  END IF;

  v_platform_ids := COALESCE(
    NULLIF(array_remove(p_platform_ids, ''), ARRAY[]::text[]),
    ARRAY[v_source_platform]
  );
  IF cardinality(v_platform_ids) > 5
     OR cardinality(v_platform_ids) <> (
       SELECT count(DISTINCT selected.platform_id)
       FROM unnest(v_platform_ids) AS selected(platform_id)
     )
     OR EXISTS (
       SELECT 1 FROM unnest(v_platform_ids) AS selected(platform_id)
       WHERE selected.platform_id NOT IN ('youtube','tiktok','instagram','facebook','linkedin')
     ) THEN
    RAISE EXCEPTION 'platform selection is invalid' USING ERRCODE = '22023';
  END IF;

  IF p_platform_locales IS NULL THEN
    p_platform_locales := '{}'::jsonb;
  END IF;
  IF jsonb_typeof(p_platform_locales) <> 'object'
     OR EXISTS (
       SELECT 1
       FROM jsonb_each_text(p_platform_locales) AS selected(platform_id, locale_code)
       WHERE selected.locale_code IS NULL
          OR NOT (selected.platform_id = ANY(v_platform_ids))
          OR length(btrim(selected.locale_code)) NOT BETWEEN 2 AND 32
          OR btrim(selected.locale_code) !~ '^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$'
     ) THEN
    RAISE EXCEPTION 'platform locale selection is invalid' USING ERRCODE = '22023';
  END IF;

  v_request_payload := jsonb_build_object(
    'channel_id', p_channel_id,
    'topic', btrim(p_topic),
    'title', left(coalesce(p_title, ''), 200),
    'script', left(coalesce(p_script, ''), 12000),
    'platform_ids', to_jsonb(v_platform_ids),
    'platform_locales', p_platform_locales
  );

  INSERT INTO public.shorts_jobs (
    workspace_id, channel_id, created_by, topic, title, script,
    idempotency_key, idempotency_payload
  ) VALUES (
    p_workspace_id, p_channel_id, auth.uid(), btrim(p_topic),
    left(coalesce(p_title, ''), 200), left(coalesce(p_script, ''), 12000),
    p_idempotency_key, v_request_payload
  )
  ON CONFLICT (workspace_id, created_by, idempotency_key)
    WHERE idempotency_key IS NOT NULL
  DO NOTHING
  RETURNING * INTO v_job;

  IF NOT FOUND THEN
    SELECT * INTO v_job
    FROM public.shorts_jobs
    WHERE workspace_id = p_workspace_id
      AND created_by = auth.uid()
      AND idempotency_key = p_idempotency_key
    FOR UPDATE;

    IF NOT FOUND THEN
      RAISE EXCEPTION 'job idempotency result could not be reconciled' USING ERRCODE = '40001';
    END IF;
    IF v_job.idempotency_payload IS DISTINCT FROM v_request_payload THEN
      RETURN jsonb_build_object('error', 'idempotency_conflict');
    END IF;
    RETURN to_jsonb(v_job) || jsonb_build_object('idempotent_replay', true);
  END IF;

  FOREACH v_platform IN ARRAY v_platform_ids LOOP
    IF v_platform = v_source_platform THEN
      v_target_channel_id := p_channel_id;
    ELSE
      SELECT count(*), (array_agg(c.channel_id))[1]
        INTO v_matches, v_target_channel_id
      FROM public.shorts_channels AS c
      WHERE c.workspace_id = p_workspace_id
        AND c.platform = v_platform
        AND c.is_active = true;

      IF v_matches <> 1 THEN
        RAISE EXCEPTION 'exactly one active connected channel is required for platform %', v_platform
          USING ERRCODE = '22023';
      END IF;
    END IF;

    v_output_role := CASE
      WHEN v_platform = v_platform_ids[1] THEN 'original'
      ELSE 'adaptation'
    END;

    INSERT INTO public.shorts_job_platform_variants (
      workspace_id, job_id, platform_id, target_channel_id, locale, metadata
    ) VALUES (
      p_workspace_id, v_job.job_id, v_platform, v_target_channel_id,
      p_platform_locales ->> v_platform,
      jsonb_build_object(
        'output_role', v_output_role,
        'canonical_platform_id', v_platform_ids[1],
        'source_channel_platform_id', v_source_platform,
        'requires_creative_adaptation', v_output_role = 'adaptation'
      )
    );
  END LOOP;

  RETURN to_jsonb(v_job) || jsonb_build_object('idempotent_replay', false);
END;
$function$;

-- Keep the existing atomic production-batch RPC compatible. It owns its
-- own idempotency key and calls this wrapper only for a newly-created batch.
CREATE OR REPLACE FUNCTION public.create_hosted_shorts_job(
  p_workspace_id text,
  p_channel_id uuid,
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
BEGIN
  RETURN public.create_hosted_shorts_job(
    p_workspace_id,
    'batch-child-' || gen_random_uuid()::text,
    p_channel_id,
    p_topic,
    p_title,
    p_script,
    p_platform_ids,
    p_platform_locales
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.create_hosted_shorts_job(text,uuid,text,text,text,text[],jsonb)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job(text,uuid,text,text,text,text[],jsonb)
  TO service_role;

REVOKE ALL ON FUNCTION public.create_hosted_shorts_job(text,text,uuid,text,text,text,text[],jsonb)
  FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job(text,text,uuid,text,text,text,text[],jsonb)
  TO authenticated;
