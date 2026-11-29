-- NEXUS: durable per-platform derivative inventory and atomic job targeting.
-- This migration is repository-only until separately approved for live application.

CREATE TABLE public.shorts_job_platform_variants (
  variant_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL,
  job_id uuid NOT NULL,
  platform_id text NOT NULL CHECK (platform_id IN ('youtube', 'tiktok', 'instagram', 'facebook', 'linkedin')),
  target_channel_id uuid NOT NULL,
  locale text CHECK (locale IS NULL OR length(btrim(locale)) BETWEEN 2 AND 32),
  status text NOT NULL DEFAULT 'queued'
    CHECK (status IN ('queued', 'rendering', 'review_pending', 'failed', 'approved', 'rejected')),
  asset_id uuid REFERENCES public.shorts_assets(asset_id) ON DELETE SET NULL,
  storage_key text,
  metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
  failure_code text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, job_id, platform_id),
  FOREIGN KEY (workspace_id, job_id)
    REFERENCES public.shorts_jobs(workspace_id, job_id) ON DELETE CASCADE,
  FOREIGN KEY (workspace_id, target_channel_id)
    REFERENCES public.shorts_channels(workspace_id, channel_id) ON DELETE RESTRICT,
  CHECK (
    (status = 'review_pending' AND asset_id IS NOT NULL AND storage_key IS NOT NULL)
    OR status <> 'review_pending'
  )
);

CREATE INDEX shorts_job_platform_variants_job_idx
  ON public.shorts_job_platform_variants(workspace_id, job_id, status);

ALTER TABLE public.shorts_job_platform_variants ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.shorts_job_platform_variants FROM PUBLIC, anon, authenticated;
GRANT SELECT ON public.shorts_job_platform_variants TO authenticated;

CREATE POLICY shorts_job_platform_variants_member_read
  ON public.shorts_job_platform_variants FOR SELECT TO authenticated
  USING ((SELECT private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor','viewer'])));

DROP FUNCTION IF EXISTS public.create_hosted_shorts_job(text, uuid, text, text, text, text[]);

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
DECLARE
  v_source_platform text;
  v_platform_ids text[];
  v_platform text;
  v_target_channel_id uuid;
  v_matches integer;
  v_job public.shorts_jobs%ROWTYPE;
BEGIN
  IF auth.uid() IS NULL
     OR NOT private.has_workspace_role(p_workspace_id, ARRAY['owner','admin','editor']) THEN
    RAISE EXCEPTION 'workspace editor role required' USING ERRCODE = '42501';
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
     OR cardinality(v_platform_ids) <> (SELECT count(DISTINCT selected.platform_id) FROM unnest(v_platform_ids) AS selected(platform_id))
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

  INSERT INTO public.shorts_jobs (
    workspace_id, channel_id, created_by, topic, title, script
  ) VALUES (
    p_workspace_id, p_channel_id, auth.uid(), btrim(p_topic),
    left(coalesce(p_title, ''), 200), left(coalesce(p_script, ''), 12000)
  )
  RETURNING * INTO v_job;

  FOREACH v_platform IN ARRAY v_platform_ids LOOP
    IF v_platform = v_source_platform THEN
      -- The user explicitly selected this source channel, even if the workspace
      -- has several accounts on the same platform.
      v_target_channel_id := p_channel_id;
    ELSE
      SELECT count(*), (array_agg(c.channel_id))[1] INTO v_matches, v_target_channel_id
      FROM public.shorts_channels AS c
      WHERE c.workspace_id = p_workspace_id
        AND c.platform = v_platform
        AND c.is_active = true;

      IF v_matches <> 1 THEN
        RAISE EXCEPTION 'exactly one active connected channel is required for platform %', v_platform
          USING ERRCODE = '22023';
      END IF;
    END IF;

    INSERT INTO public.shorts_job_platform_variants (
      workspace_id, job_id, platform_id, target_channel_id, locale
    ) VALUES (
      p_workspace_id, v_job.job_id, v_platform, v_target_channel_id,
      p_platform_locales ->> v_platform
    );
  END LOOP;

  RETURN to_jsonb(v_job);
END;
$function$;

REVOKE ALL ON FUNCTION public.create_hosted_shorts_job(text, uuid, text, text, text, text[], jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job(text, uuid, text, text, text, text[], jsonb) TO authenticated;

     ) THEN
    RAISE EXCEPTION 'platform locale selection is invalid' USING ERRCODE = '22023';
  END IF;

  INSERT INTO public.shorts_jobs (
    workspace_id, channel_id, created_by, topic, title, script
  ) VALUES (
    p_workspace_id, p_channel_id, auth.uid(), btrim(p_topic),
    left(coalesce(p_title, ''), 200), left(coalesce(p_script, ''), 12000)
  )
  RETURNING * INTO v_job;

  FOREACH v_platform IN ARRAY v_platform_ids LOOP
    IF v_platform = v_source_platform THEN
      -- The user explicitly selected this source channel, even if the workspace
      -- has several accounts on the same platform.
      v_target_channel_id := p_channel_id;
    ELSE
      SELECT count(*), (array_agg(c.channel_id))[1] INTO v_matches, v_target_channel_id
      FROM public.shorts_channels AS c
      WHERE c.workspace_id = p_workspace_id
        AND c.platform = v_platform
        AND c.is_active = true;

      IF v_matches <> 1 THEN
        RAISE EXCEPTION 'exactly one active connected channel is required for platform %', v_platform
          USING ERRCODE = '22023';
      END IF;
    END IF;

    INSERT INTO public.shorts_job_platform_variants (
      workspace_id, job_id, platform_id, target_channel_id, locale
    ) VALUES (
      p_workspace_id, v_job.job_id, v_platform, v_target_channel_id,
      p_platform_locales ->> v_platform
    );
  END LOOP;

  RETURN to_jsonb(v_job);
END;
$function$;

REVOKE ALL ON FUNCTION public.create_hosted_shorts_job(text, uuid, text, text, text, text[], jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job(text, uuid, text, text, text, text[], jsonb) TO authenticated;
