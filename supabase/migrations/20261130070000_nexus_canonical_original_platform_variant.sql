-- NEXUS: mark the first target platform as the canonical original output.
-- Subsequent platform targets must be creatively adapted by the local render worker.
-- Repository-only migration; do not apply to live Supabase without explicit approval.

-- Backfill existing queued variants: prefer the source-channel platform as original;
-- if it is not among the selected targets, choose one deterministic canonical target.
WITH ranked_variants AS (
  SELECT
    v.variant_id,
    v.workspace_id,
    v.job_id,
    v.platform_id,
    c.platform AS source_channel_platform_id,
    row_number() OVER (
      PARTITION BY v.workspace_id, v.job_id
      ORDER BY (v.platform_id = c.platform) DESC, v.created_at ASC, v.platform_id ASC
    ) AS output_rank,
    first_value(v.platform_id) OVER (
      PARTITION BY v.workspace_id, v.job_id
      ORDER BY (v.platform_id = c.platform) DESC, v.created_at ASC, v.platform_id ASC
    ) AS canonical_platform_id
  FROM public.shorts_job_platform_variants AS v
  JOIN public.shorts_jobs AS j
    ON j.workspace_id = v.workspace_id AND j.job_id = v.job_id
  JOIN public.shorts_channels AS c
    ON c.workspace_id = j.workspace_id AND c.channel_id = j.channel_id
)
UPDATE public.shorts_job_platform_variants AS v
SET metadata = COALESCE(v.metadata, '{}'::jsonb) || jsonb_build_object(
  'output_role', CASE WHEN ranked.output_rank = 1 THEN 'original' ELSE 'adaptation' END,
  'canonical_platform_id', ranked.canonical_platform_id,
  'source_channel_platform_id', ranked.source_channel_platform_id,
  'requires_creative_adaptation', ranked.output_rank <> 1
)
FROM ranked_variants AS ranked
WHERE ranked.variant_id = v.variant_id;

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
  v_output_role text;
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

  RETURN to_jsonb(v_job);
END;
$function$;

REVOKE ALL ON FUNCTION public.create_hosted_shorts_job(text, uuid, text, text, text, text[], jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job(text, uuid, text, text, text, text[], jsonb) TO authenticated;
