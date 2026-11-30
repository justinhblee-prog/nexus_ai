-- Durable per-transfer creator consent for TikTok inbox delivery.
-- The old reservation RPC is revoked so no transfer can bypass consent evidence.

ALTER TABLE private.tiktok_inbox_deliveries
  ADD COLUMN IF NOT EXISTS consented_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
  ADD COLUMN IF NOT EXISTS consented_at timestamptz,
  ADD COLUMN IF NOT EXISTS consent_version text,
  ADD COLUMN IF NOT EXISTS content_sha256 text;

DROP INDEX IF EXISTS private.tiktok_inbox_deliveries_one_active_variant_idx;
CREATE UNIQUE INDEX tiktok_inbox_deliveries_one_active_or_completed_variant_idx
  ON private.tiktok_inbox_deliveries(variant_id)
  WHERE state IN ('initializing','outcome_unknown','upload_initiated','pending','completed');

ALTER TABLE private.tiktok_inbox_deliveries
  ADD CONSTRAINT tiktok_inbox_deliveries_consent_complete_check
  CHECK (
    (consented_at IS NOT NULL AND consent_version IS NOT NULL AND content_sha256 IS NOT NULL
      AND consent_version = 'tiktok-inbox-v1'
      AND length(content_sha256) = 64 AND content_sha256 !~ '[^0-9a-f]')
    OR
    (consented_by IS NULL AND consented_at IS NULL
      AND consent_version IS NULL AND content_sha256 IS NULL)
  );

CREATE OR REPLACE FUNCTION public.reserve_tiktok_inbox_init_with_consent(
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
  v_delivery private.tiktok_inbox_deliveries%ROWTYPE;
  v_pending integer;
  v_recent integer;
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  IF p_variant_id IS NULL OR p_idempotency_key IS NULL
     OR length(p_idempotency_key) NOT BETWEEN 16 AND 128
     OR p_consent_user_id IS NULL
     OR p_consent_version IS DISTINCT FROM 'tiktok-inbox-v1'
     OR p_content_sha256 IS NULL
     OR length(p_content_sha256) <> 64
     OR p_content_sha256 ~ '[^0-9a-f]' THEN
    RAISE EXCEPTION 'TikTok consent reservation payload is invalid' USING ERRCODE = '22023';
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
    AND variant.platform_id = 'tiktok'
    AND variant.status = 'approved'
    AND job.approval_status = 'approved'
    AND connection.provider = 'tiktok'
    AND connection.status = 'connected'
    AND connection.scopes @> ARRAY['video.upload']::text[];

  IF v_connection_id IS NULL THEN
    RAISE EXCEPTION 'approved TikTok variant with connected video.upload account required'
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
  FROM private.tiktok_inbox_deliveries
  WHERE connection_id = v_connection_id AND idempotency_key = p_idempotency_key;
  IF FOUND THEN
    IF v_delivery.variant_id IS DISTINCT FROM p_variant_id
       OR v_delivery.content_sha256 IS DISTINCT FROM p_content_sha256
       OR v_delivery.consent_version IS DISTINCT FROM p_consent_version
       OR v_delivery.consented_by IS DISTINCT FROM p_consent_user_id THEN
      RAISE EXCEPTION 'TikTok idempotency key was reused for different reviewed content'
        USING ERRCODE = '23505';
    END IF;
    RETURN jsonb_build_object(
      'delivery_id', v_delivery.delivery_id,
      'state', v_delivery.state,
      'publish_id', v_delivery.publish_id,
      'replayed', true,
      'consented_by', v_delivery.consented_by,
      'consented_at', v_delivery.consented_at
    );
  END IF;

  DELETE FROM private.tiktok_inbox_api_budget_events
  WHERE connection_id = v_connection_id AND created_at < now() - interval '24 hours';

  SELECT count(*) INTO v_recent
  FROM private.tiktok_inbox_api_budget_events
  WHERE connection_id = v_connection_id
    AND event_type = 'inbox_init'
    AND created_at > now() - interval '1 minute';
  IF v_recent >= 6 THEN
    RAISE EXCEPTION 'TikTok inbox initialization rate budget exhausted'
      USING ERRCODE = 'P0001';
  END IF;

  SELECT count(*) INTO v_pending
  FROM private.tiktok_inbox_deliveries
  WHERE connection_id = v_connection_id
    AND state IN ('initializing','outcome_unknown','upload_initiated','pending')
    AND created_at > now() - interval '24 hours';
  IF v_pending >= 5 THEN
    RAISE EXCEPTION 'TikTok pending inbox share limit reached'
      USING ERRCODE = 'P0001';
  END IF;

  INSERT INTO private.tiktok_inbox_deliveries (
    workspace_id, variant_id, connection_id, idempotency_key, state,
    consented_by, consented_at, consent_version, content_sha256
  ) VALUES (
    v_workspace_id, p_variant_id, v_connection_id, p_idempotency_key, 'initializing',
    p_consent_user_id, now(), p_consent_version, p_content_sha256
  ) RETURNING * INTO v_delivery;

  INSERT INTO private.tiktok_inbox_api_budget_events(connection_id, event_type)
  VALUES (v_connection_id, 'inbox_init');

  RETURN jsonb_build_object(
    'delivery_id', v_delivery.delivery_id,
    'state', v_delivery.state,
    'publish_id', v_delivery.publish_id,
    'replayed', false,
    'consented_by', v_delivery.consented_by,
    'consented_at', v_delivery.consented_at
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.reserve_tiktok_inbox_init(uuid,text)
  FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.reserve_tiktok_inbox_init_with_consent(uuid,text,uuid,text,text)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.reserve_tiktok_inbox_init_with_consent(uuid,text,uuid,text,text)
  TO service_role;
)
    OR
    (consented_by IS NULL AND consented_at IS NULL
      AND consent_version IS NULL AND content_sha256 IS NULL)
  );

CREATE OR REPLACE FUNCTION public.reserve_tiktok_inbox_init_with_consent(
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
  v_delivery private.tiktok_inbox_deliveries%ROWTYPE;
  v_pending integer;
  v_recent integer;
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  IF p_variant_id IS NULL OR p_idempotency_key IS NULL
     OR length(p_idempotency_key) NOT BETWEEN 16 AND 128
     OR p_consent_user_id IS NULL
     OR p_consent_version <> 'tiktok-inbox-v1'
     OR p_content_sha256 !~ '^[0-9a-f]{64}$' THEN
    RAISE EXCEPTION 'TikTok consent reservation payload is invalid' USING ERRCODE = '22023';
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
    AND variant.platform_id = 'tiktok'
    AND variant.status = 'approved'
    AND job.approval_status = 'approved'
    AND connection.provider = 'tiktok'
    AND connection.status = 'connected'
    AND connection.scopes @> ARRAY['video.upload']::text[];

  IF v_connection_id IS NULL THEN
    RAISE EXCEPTION 'approved TikTok variant with connected video.upload account required'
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
  FROM private.tiktok_inbox_deliveries
  WHERE connection_id = v_connection_id AND idempotency_key = p_idempotency_key;
  IF FOUND THEN
    IF v_delivery.variant_id <> p_variant_id
       OR v_delivery.content_sha256 <> p_content_sha256
       OR v_delivery.consent_version <> p_consent_version THEN
      RAISE EXCEPTION 'TikTok idempotency key was reused for different reviewed content'
        USING ERRCODE = '23505';
    END IF;
    RETURN jsonb_build_object(
      'delivery_id', v_delivery.delivery_id,
      'state', v_delivery.state,
      'publish_id', v_delivery.publish_id,
      'replayed', true,
      'consented_by', v_delivery.consented_by,
      'consented_at', v_delivery.consented_at
    );
  END IF;

  DELETE FROM private.tiktok_inbox_api_budget_events
  WHERE connection_id = v_connection_id AND created_at < now() - interval '24 hours';

  SELECT count(*) INTO v_recent
  FROM private.tiktok_inbox_api_budget_events
  WHERE connection_id = v_connection_id
    AND event_type = 'inbox_init'
    AND created_at > now() - interval '1 minute';
  IF v_recent >= 6 THEN
    RAISE EXCEPTION 'TikTok inbox initialization rate budget exhausted'
      USING ERRCODE = 'P0001';
  END IF;

  SELECT count(*) INTO v_pending
  FROM private.tiktok_inbox_deliveries
  WHERE connection_id = v_connection_id
    AND state IN ('initializing','outcome_unknown','upload_initiated','pending')
    AND created_at > now() - interval '24 hours';
  IF v_pending >= 5 THEN
    RAISE EXCEPTION 'TikTok pending inbox share limit reached'
      USING ERRCODE = 'P0001';
  END IF;

  INSERT INTO private.tiktok_inbox_deliveries (
    workspace_id, variant_id, connection_id, idempotency_key, state,
    consented_by, consented_at, consent_version, content_sha256
  ) VALUES (
    v_workspace_id, p_variant_id, v_connection_id, p_idempotency_key, 'initializing',
    p_consent_user_id, now(), p_consent_version, p_content_sha256
  ) RETURNING * INTO v_delivery;

  INSERT INTO private.tiktok_inbox_api_budget_events(connection_id, event_type)
  VALUES (v_connection_id, 'inbox_init');

  RETURN jsonb_build_object(
    'delivery_id', v_delivery.delivery_id,
    'state', v_delivery.state,
    'publish_id', v_delivery.publish_id,
    'replayed', false,
    'consented_by', v_delivery.consented_by,
    'consented_at', v_delivery.consented_at
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.reserve_tiktok_inbox_init(uuid,text)
  FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.reserve_tiktok_inbox_init_with_consent(uuid,text,uuid,text,text)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.reserve_tiktok_inbox_init_with_consent(uuid,text,uuid,text,text)
  TO service_role;
 THEN
    RAISE EXCEPTION 'TikTok consent reservation payload is invalid' USING ERRCODE = '22023';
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
    AND variant.platform_id = 'tiktok'
    AND variant.status = 'approved'
    AND job.approval_status = 'approved'
    AND connection.provider = 'tiktok'
    AND connection.status = 'connected'
    AND connection.scopes @> ARRAY['video.upload']::text[];

  IF v_connection_id IS NULL THEN
    RAISE EXCEPTION 'approved TikTok variant with connected video.upload account required'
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
  FROM private.tiktok_inbox_deliveries
  WHERE connection_id = v_connection_id AND idempotency_key = p_idempotency_key;
  IF FOUND THEN
    IF v_delivery.variant_id <> p_variant_id
       OR v_delivery.content_sha256 <> p_content_sha256
       OR v_delivery.consent_version <> p_consent_version THEN
      RAISE EXCEPTION 'TikTok idempotency key was reused for different reviewed content'
        USING ERRCODE = '23505';
    END IF;
    RETURN jsonb_build_object(
      'delivery_id', v_delivery.delivery_id,
      'state', v_delivery.state,
      'publish_id', v_delivery.publish_id,
      'replayed', true,
      'consented_by', v_delivery.consented_by,
      'consented_at', v_delivery.consented_at
    );
  END IF;

  DELETE FROM private.tiktok_inbox_api_budget_events
  WHERE connection_id = v_connection_id AND created_at < now() - interval '24 hours';

  SELECT count(*) INTO v_recent
  FROM private.tiktok_inbox_api_budget_events
  WHERE connection_id = v_connection_id
    AND event_type = 'inbox_init'
    AND created_at > now() - interval '1 minute';
  IF v_recent >= 6 THEN
    RAISE EXCEPTION 'TikTok inbox initialization rate budget exhausted'
      USING ERRCODE = 'P0001';
  END IF;

  SELECT count(*) INTO v_pending
  FROM private.tiktok_inbox_deliveries
  WHERE connection_id = v_connection_id
    AND state IN ('initializing','outcome_unknown','upload_initiated','pending')
    AND created_at > now() - interval '24 hours';
  IF v_pending >= 5 THEN
    RAISE EXCEPTION 'TikTok pending inbox share limit reached'
      USING ERRCODE = 'P0001';
  END IF;

  INSERT INTO private.tiktok_inbox_deliveries (
    workspace_id, variant_id, connection_id, idempotency_key, state,
    consented_by, consented_at, consent_version, content_sha256
  ) VALUES (
    v_workspace_id, p_variant_id, v_connection_id, p_idempotency_key, 'initializing',
    p_consent_user_id, now(), p_consent_version, p_content_sha256
  ) RETURNING * INTO v_delivery;

  INSERT INTO private.tiktok_inbox_api_budget_events(connection_id, event_type)
  VALUES (v_connection_id, 'inbox_init');

  RETURN jsonb_build_object(
    'delivery_id', v_delivery.delivery_id,
    'state', v_delivery.state,
    'publish_id', v_delivery.publish_id,
    'replayed', false,
    'consented_by', v_delivery.consented_by,
    'consented_at', v_delivery.consented_at
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.reserve_tiktok_inbox_init(uuid,text)
  FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.reserve_tiktok_inbox_init_with_consent(uuid,text,uuid,text,text)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.reserve_tiktok_inbox_init_with_consent(uuid,text,uuid,text,text)
  TO service_role;
)
    OR
    (consented_by IS NULL AND consented_at IS NULL
      AND consent_version IS NULL AND content_sha256 IS NULL)
  );

CREATE OR REPLACE FUNCTION public.reserve_tiktok_inbox_init_with_consent(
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
  v_delivery private.tiktok_inbox_deliveries%ROWTYPE;
  v_pending integer;
  v_recent integer;
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  IF p_variant_id IS NULL OR p_idempotency_key IS NULL
     OR length(p_idempotency_key) NOT BETWEEN 16 AND 128
     OR p_consent_user_id IS NULL
     OR p_consent_version <> 'tiktok-inbox-v1'
     OR p_content_sha256 !~ '^[0-9a-f]{64}$' THEN
    RAISE EXCEPTION 'TikTok consent reservation payload is invalid' USING ERRCODE = '22023';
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
    AND variant.platform_id = 'tiktok'
    AND variant.status = 'approved'
    AND job.approval_status = 'approved'
    AND connection.provider = 'tiktok'
    AND connection.status = 'connected'
    AND connection.scopes @> ARRAY['video.upload']::text[];

  IF v_connection_id IS NULL THEN
    RAISE EXCEPTION 'approved TikTok variant with connected video.upload account required'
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
  FROM private.tiktok_inbox_deliveries
  WHERE connection_id = v_connection_id AND idempotency_key = p_idempotency_key;
  IF FOUND THEN
    IF v_delivery.variant_id <> p_variant_id
       OR v_delivery.content_sha256 <> p_content_sha256
       OR v_delivery.consent_version <> p_consent_version THEN
      RAISE EXCEPTION 'TikTok idempotency key was reused for different reviewed content'
        USING ERRCODE = '23505';
    END IF;
    RETURN jsonb_build_object(
      'delivery_id', v_delivery.delivery_id,
      'state', v_delivery.state,
      'publish_id', v_delivery.publish_id,
      'replayed', true,
      'consented_by', v_delivery.consented_by,
      'consented_at', v_delivery.consented_at
    );
  END IF;

  DELETE FROM private.tiktok_inbox_api_budget_events
  WHERE connection_id = v_connection_id AND created_at < now() - interval '24 hours';

  SELECT count(*) INTO v_recent
  FROM private.tiktok_inbox_api_budget_events
  WHERE connection_id = v_connection_id
    AND event_type = 'inbox_init'
    AND created_at > now() - interval '1 minute';
  IF v_recent >= 6 THEN
    RAISE EXCEPTION 'TikTok inbox initialization rate budget exhausted'
      USING ERRCODE = 'P0001';
  END IF;

  SELECT count(*) INTO v_pending
  FROM private.tiktok_inbox_deliveries
  WHERE connection_id = v_connection_id
    AND state IN ('initializing','outcome_unknown','upload_initiated','pending')
    AND created_at > now() - interval '24 hours';
  IF v_pending >= 5 THEN
    RAISE EXCEPTION 'TikTok pending inbox share limit reached'
      USING ERRCODE = 'P0001';
  END IF;

  INSERT INTO private.tiktok_inbox_deliveries (
    workspace_id, variant_id, connection_id, idempotency_key, state,
    consented_by, consented_at, consent_version, content_sha256
  ) VALUES (
    v_workspace_id, p_variant_id, v_connection_id, p_idempotency_key, 'initializing',
    p_consent_user_id, now(), p_consent_version, p_content_sha256
  ) RETURNING * INTO v_delivery;

  INSERT INTO private.tiktok_inbox_api_budget_events(connection_id, event_type)
  VALUES (v_connection_id, 'inbox_init');

  RETURN jsonb_build_object(
    'delivery_id', v_delivery.delivery_id,
    'state', v_delivery.state,
    'publish_id', v_delivery.publish_id,
    'replayed', false,
    'consented_by', v_delivery.consented_by,
    'consented_at', v_delivery.consented_at
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.reserve_tiktok_inbox_init(uuid,text)
  FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.reserve_tiktok_inbox_init_with_consent(uuid,text,uuid,text,text)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.reserve_tiktok_inbox_init_with_consent(uuid,text,uuid,text,text)
  TO service_role;
