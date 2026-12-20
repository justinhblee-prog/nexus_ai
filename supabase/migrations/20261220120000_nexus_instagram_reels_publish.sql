-- Instagram Reels publish ledger with per-post owner/admin consent.
-- Applied to live Supabase (ai_studio) on 2026-12-20 with owner approval.
-- Instagram API publishing is PUBLIC; the ledger guarantees at most one
-- media_publish attempt per delivery and quarantines ambiguous outcomes.

CREATE TABLE private.instagram_reels_deliveries (
  delivery_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  variant_id uuid NOT NULL REFERENCES public.shorts_job_platform_variants(variant_id) ON DELETE CASCADE,
  connection_id uuid NOT NULL REFERENCES public.youtube_connections(connection_id) ON DELETE CASCADE,
  idempotency_key text NOT NULL CHECK (length(idempotency_key) BETWEEN 16 AND 128),
  state text NOT NULL DEFAULT 'reserved'
    CHECK (state IN ('reserved','container_created','publishing','published','failed','outcome_unknown')),
  container_id text CHECK (container_id IS NULL OR container_id ~ '^[0-9]{1,32}$'),
  media_id text CHECK (media_id IS NULL OR media_id ~ '^[0-9]{1,32}$'),
  permalink text CHECK (permalink IS NULL OR (length(permalink) <= 300 AND permalink LIKE 'https://%instagram.com/%')),
  failure_code text CHECK (failure_code IS NULL OR length(failure_code) <= 80),
  consented_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
  consented_at timestamptz NOT NULL DEFAULT now(),
  consent_version text NOT NULL CHECK (consent_version = 'instagram-reels-v1'),
  content_sha256 text NOT NULL CHECK (length(content_sha256) = 64 AND content_sha256 !~ '[^0-9a-f]'),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (connection_id, idempotency_key),
  UNIQUE (connection_id, container_id),
  UNIQUE (connection_id, media_id)
);

-- One in-flight or published delivery per approved variant: a Reel can never be
-- published twice from the same variant, even with a new idempotency key.
CREATE UNIQUE INDEX instagram_reels_deliveries_one_live_variant_idx
  ON private.instagram_reels_deliveries(variant_id)
  WHERE state IN ('reserved','container_created','publishing','published','outcome_unknown');

CREATE INDEX instagram_reels_deliveries_workspace_idx
  ON private.instagram_reels_deliveries(workspace_id, updated_at DESC);

ALTER TABLE private.instagram_reels_deliveries ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON private.instagram_reels_deliveries FROM PUBLIC, anon, authenticated;
GRANT USAGE ON SCHEMA private TO service_role;

CREATE OR REPLACE FUNCTION public.reserve_instagram_reels_publish(
  p_variant_id uuid,
  p_idempotency_key text,
  p_consent_user_id uuid,
  p_consent_version text,
  p_content_sha256 text
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_workspace_id text;
  v_connection_id uuid;
  v_delivery private.instagram_reels_deliveries%ROWTYPE;
  v_recent integer;
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  IF p_variant_id IS NULL
     OR p_idempotency_key IS NULL
     OR length(p_idempotency_key) NOT BETWEEN 16 AND 128
     OR p_consent_user_id IS NULL
     OR p_consent_version IS DISTINCT FROM 'instagram-reels-v1'
     OR p_content_sha256 IS NULL
     OR length(p_content_sha256) <> 64
     OR p_content_sha256 ~ '[^0-9a-f]' THEN
    RAISE EXCEPTION 'Instagram consent reservation payload is invalid' USING ERRCODE = '22023';
  END IF;

  SELECT variant.workspace_id, channel.connection_id
    INTO v_workspace_id, v_connection_id
  FROM public.shorts_job_platform_variants AS variant
  JOIN public.shorts_channels AS channel
    ON channel.workspace_id = variant.workspace_id
   AND channel.channel_id = variant.target_channel_id
  JOIN public.youtube_connections AS connection
    ON connection.workspace_id = channel.workspace_id
   AND connection.connection_id = channel.connection_id
  JOIN public.shorts_jobs AS job
    ON job.workspace_id = variant.workspace_id
   AND job.job_id = variant.job_id
  WHERE variant.variant_id = p_variant_id
    AND variant.platform_id = 'instagram'
    AND variant.status = 'approved'
    AND job.approval_status = 'approved'
    AND connection.provider = 'instagram'
    AND connection.status = 'connected'
    AND connection.scopes @> ARRAY['instagram_business_content_publish']::text[];

  IF v_connection_id IS NULL THEN
    RAISE EXCEPTION 'approved Instagram variant with connected publish-authorized account required'
      USING ERRCODE = '42501';
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM public.workspace_members AS member
    WHERE member.workspace_id = v_workspace_id
      AND member.user_id = p_consent_user_id
      AND member.role IN ('owner','admin')
  ) THEN
    RAISE EXCEPTION 'workspace owner or admin consent required' USING ERRCODE = '42501';
  END IF;

  PERFORM pg_advisory_xact_lock(hashtextextended(v_connection_id::text, 0));

  SELECT * INTO v_delivery
  FROM private.instagram_reels_deliveries
  WHERE connection_id = v_connection_id AND idempotency_key = p_idempotency_key;
  IF FOUND THEN
    IF v_delivery.variant_id IS DISTINCT FROM p_variant_id
       OR v_delivery.content_sha256 IS DISTINCT FROM p_content_sha256
       OR v_delivery.consented_by IS DISTINCT FROM p_consent_user_id THEN
      RAISE EXCEPTION 'Instagram idempotency key was reused for different reviewed content'
        USING ERRCODE = '23505';
    END IF;
    RETURN jsonb_build_object('delivery_id', v_delivery.delivery_id, 'state', v_delivery.state, 'replayed', true);
  END IF;

  -- Conservative NEXUS budget below Instagram's rolling 24h publishing limit.
  SELECT count(*) INTO v_recent
  FROM private.instagram_reels_deliveries
  WHERE connection_id = v_connection_id
    AND created_at > now() - interval '1 minute';
  IF v_recent >= 3 THEN
    RAISE EXCEPTION 'Instagram publish rate budget exhausted' USING ERRCODE = 'P0001';
  END IF;
  SELECT count(*) INTO v_recent
  FROM private.instagram_reels_deliveries
  WHERE connection_id = v_connection_id
    AND state <> 'failed'
    AND created_at > now() - interval '24 hours';
  IF v_recent >= 25 THEN
    RAISE EXCEPTION 'Instagram daily publish budget exhausted' USING ERRCODE = 'P0001';
  END IF;

  INSERT INTO private.instagram_reels_deliveries (
    workspace_id, variant_id, connection_id, idempotency_key, state,
    consented_by, consented_at, consent_version, content_sha256
  ) VALUES (
    v_workspace_id, p_variant_id, v_connection_id, p_idempotency_key, 'reserved',
    p_consent_user_id, now(), p_consent_version, p_content_sha256
  ) RETURNING * INTO v_delivery;

  RETURN jsonb_build_object('delivery_id', v_delivery.delivery_id, 'state', v_delivery.state, 'replayed', false);
END;
$function$;

CREATE OR REPLACE FUNCTION public.record_instagram_reels_container(
  p_delivery_id uuid,
  p_container_id text
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  IF p_delivery_id IS NULL OR p_container_id IS NULL OR p_container_id !~ '^[0-9]{1,32}$' THEN
    RAISE EXCEPTION 'Instagram container ID is invalid' USING ERRCODE = '22023';
  END IF;
  UPDATE private.instagram_reels_deliveries
     SET container_id = p_container_id, state = 'container_created',
         failure_code = NULL, updated_at = now()
   WHERE delivery_id = p_delivery_id AND state = 'reserved';
  RETURN FOUND;
END;
$function$;

CREATE OR REPLACE FUNCTION public.mark_instagram_reels_failed(
  p_delivery_id uuid,
  p_failure_code text DEFAULT 'provider_failed'
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  -- Only pre-publish states can fail cleanly; publishing must use outcome_unknown.
  UPDATE private.instagram_reels_deliveries
     SET state = 'failed',
         failure_code = left(coalesce(nullif(p_failure_code, ''), 'provider_failed'), 80),
         updated_at = now()
   WHERE delivery_id = p_delivery_id AND state IN ('reserved','container_created');
  RETURN FOUND;
END;
$function$;

CREATE OR REPLACE FUNCTION public.begin_instagram_reels_media_publish(p_delivery_id uuid)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  -- Single-winner transition: concurrent pollers cannot both call media_publish.
  UPDATE private.instagram_reels_deliveries
     SET state = 'publishing', updated_at = now()
   WHERE delivery_id = p_delivery_id
     AND state = 'container_created'
     AND container_id IS NOT NULL;
  RETURN FOUND;
END;
$function$;

CREATE OR REPLACE FUNCTION public.record_instagram_reels_published(
  p_delivery_id uuid,
  p_media_id text,
  p_permalink text DEFAULT NULL
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  IF p_delivery_id IS NULL OR p_media_id IS NULL OR p_media_id !~ '^[0-9]{1,32}$' THEN
    RAISE EXCEPTION 'Instagram media ID is invalid' USING ERRCODE = '22023';
  END IF;
  UPDATE private.instagram_reels_deliveries
     SET state = 'published', media_id = p_media_id,
         permalink = CASE
           WHEN p_permalink IS NOT NULL AND length(p_permalink) <= 300
                AND p_permalink LIKE 'https://%instagram.com/%' THEN p_permalink
           ELSE NULL END,
         failure_code = NULL, updated_at = now()
   WHERE delivery_id = p_delivery_id AND state = 'publishing';
  RETURN FOUND;
END;
$function$;

CREATE OR REPLACE FUNCTION public.mark_instagram_reels_outcome_unknown(
  p_delivery_id uuid,
  p_failure_code text DEFAULT 'publish_outcome_unknown'
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  UPDATE private.instagram_reels_deliveries
     SET state = 'outcome_unknown',
         failure_code = left(coalesce(nullif(p_failure_code, ''), 'publish_outcome_unknown'), 80),
         updated_at = now()
   WHERE delivery_id = p_delivery_id AND state = 'publishing';
  RETURN FOUND;
END;
$function$;

CREATE OR REPLACE FUNCTION public.get_instagram_reels_delivery(p_delivery_id uuid)
RETURNS TABLE (
  delivery_id uuid,
  workspace_id text,
  variant_id uuid,
  connection_id uuid,
  state text,
  container_id text,
  media_id text,
  permalink text,
  failure_code text,
  created_at timestamptz,
  updated_at timestamptz
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  RETURN QUERY
  SELECT d.delivery_id, d.workspace_id, d.variant_id, d.connection_id, d.state,
         d.container_id, d.media_id, d.permalink, d.failure_code, d.created_at, d.updated_at
  FROM private.instagram_reels_deliveries AS d
  WHERE d.delivery_id = p_delivery_id;
END;
$function$;

CREATE OR REPLACE FUNCTION public.list_instagram_reels_deliveries(p_workspace_id text)
RETURNS TABLE (
  delivery_id uuid,
  variant_id uuid,
  state text,
  permalink text,
  failure_code text,
  created_at timestamptz,
  updated_at timestamptz
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  IF p_workspace_id IS NULL OR p_workspace_id !~ '^wsp_[0-9a-fA-F-]{36}$' THEN
    RAISE EXCEPTION 'Workspace ID is invalid' USING ERRCODE = '22023';
  END IF;
  RETURN QUERY
  SELECT d.delivery_id, d.variant_id, d.state, d.permalink, d.failure_code,
         d.created_at, d.updated_at
  FROM private.instagram_reels_deliveries AS d
  WHERE d.workspace_id = p_workspace_id
  ORDER BY d.updated_at DESC, d.delivery_id DESC
  LIMIT 100;
END;
$function$;

REVOKE ALL ON FUNCTION public.reserve_instagram_reels_publish(uuid,text,uuid,text,text),
  public.record_instagram_reels_container(uuid,text),
  public.mark_instagram_reels_failed(uuid,text),
  public.begin_instagram_reels_media_publish(uuid),
  public.record_instagram_reels_published(uuid,text,text),
  public.mark_instagram_reels_outcome_unknown(uuid,text),
  public.get_instagram_reels_delivery(uuid),
  public.list_instagram_reels_deliveries(text)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.reserve_instagram_reels_publish(uuid,text,uuid,text,text),
  public.record_instagram_reels_container(uuid,text),
  public.mark_instagram_reels_failed(uuid,text),
  public.begin_instagram_reels_media_publish(uuid),
  public.record_instagram_reels_published(uuid,text,text),
  public.mark_instagram_reels_outcome_unknown(uuid,text),
  public.get_instagram_reels_delivery(uuid),
  public.list_instagram_reels_deliveries(text)
  TO service_role;
