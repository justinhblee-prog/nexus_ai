-- TikTok creator-inbox delivery ledger and atomic provider rate budgets.
-- Repository-only until separately approved for live application. Direct Post is not implemented.

CREATE TABLE private.tiktok_inbox_deliveries (
  delivery_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  variant_id uuid NOT NULL REFERENCES public.shorts_job_platform_variants(variant_id) ON DELETE CASCADE,
  connection_id uuid NOT NULL REFERENCES public.youtube_connections(connection_id) ON DELETE CASCADE,
  idempotency_key text NOT NULL CHECK (length(idempotency_key) BETWEEN 16 AND 128),
  state text NOT NULL DEFAULT 'initializing'
    CHECK (state IN ('initializing','outcome_unknown','upload_initiated','pending','completed','failed')),
  publish_id text,
  provider_status text,
  failure_code text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (connection_id, idempotency_key),
  UNIQUE (connection_id, publish_id),
  CHECK (publish_id IS NULL OR length(publish_id) BETWEEN 1 AND 64)
);

CREATE INDEX tiktok_inbox_deliveries_pending_idx
  ON private.tiktok_inbox_deliveries(connection_id, created_at)
  WHERE state IN ('initializing','outcome_unknown','upload_initiated','pending');

CREATE UNIQUE INDEX tiktok_inbox_deliveries_one_active_variant_idx
  ON private.tiktok_inbox_deliveries(variant_id)
  WHERE state IN ('initializing','outcome_unknown','upload_initiated','pending');

CREATE TABLE private.tiktok_inbox_api_budget_events (
  event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  connection_id uuid NOT NULL REFERENCES public.youtube_connections(connection_id) ON DELETE CASCADE,
  event_type text NOT NULL CHECK (event_type IN ('inbox_init','status_fetch')),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX tiktok_inbox_api_budget_window_idx
  ON private.tiktok_inbox_api_budget_events(connection_id, event_type, created_at DESC);

REVOKE ALL ON private.tiktok_inbox_deliveries, private.tiktok_inbox_api_budget_events
  FROM PUBLIC, anon, authenticated;
GRANT USAGE ON SCHEMA private TO service_role;

CREATE OR REPLACE FUNCTION public.reserve_tiktok_inbox_init(
  p_variant_id uuid,
  p_idempotency_key text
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
     OR p_idempotency_key !~ '^[A-Za-z0-9._:-]{16,128}$' THEN
    RAISE EXCEPTION 'TikTok inbox reservation payload is invalid' USING ERRCODE = '22023';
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

  PERFORM pg_advisory_xact_lock(hashtextextended(v_connection_id::text, 0));

  SELECT * INTO v_delivery
  FROM private.tiktok_inbox_deliveries
  WHERE connection_id = v_connection_id AND idempotency_key = p_idempotency_key;
  IF FOUND THEN
    IF v_delivery.variant_id <> p_variant_id THEN
      RAISE EXCEPTION 'TikTok idempotency key was reused for another variant'
        USING ERRCODE = '23505';
    END IF;
    RETURN jsonb_build_object('delivery_id', v_delivery.delivery_id, 'state', v_delivery.state, 'replayed', true);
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
    workspace_id, variant_id, connection_id, idempotency_key, state
  ) VALUES (
    v_workspace_id, p_variant_id, v_connection_id, p_idempotency_key, 'initializing'
  ) RETURNING * INTO v_delivery;

  INSERT INTO private.tiktok_inbox_api_budget_events(connection_id, event_type)
  VALUES (v_connection_id, 'inbox_init');

  RETURN jsonb_build_object('delivery_id', v_delivery.delivery_id, 'state', v_delivery.state, 'replayed', false);
END;
$function$;

CREATE OR REPLACE FUNCTION public.record_tiktok_inbox_init_result(
  p_delivery_id uuid,
  p_publish_id text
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
  IF p_delivery_id IS NULL OR p_publish_id IS NULL OR length(btrim(p_publish_id)) NOT BETWEEN 1 AND 64 THEN
    RAISE EXCEPTION 'TikTok publish_id is invalid' USING ERRCODE = '22023';
  END IF;
  UPDATE private.tiktok_inbox_deliveries
     SET publish_id = btrim(p_publish_id), state = 'upload_initiated',
         updated_at = now(), failure_code = NULL
   WHERE delivery_id = p_delivery_id AND state = 'initializing';
  RETURN FOUND;
END;
$function$;

CREATE OR REPLACE FUNCTION public.mark_tiktok_inbox_init_unknown(
  p_delivery_id uuid,
  p_failure_code text DEFAULT 'transport_outcome_unknown'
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
  UPDATE private.tiktok_inbox_deliveries
     SET state = 'outcome_unknown',
         failure_code = left(coalesce(nullif(p_failure_code, ''), 'transport_outcome_unknown'), 80),
         updated_at = now()
   WHERE delivery_id = p_delivery_id AND state = 'initializing';
  RETURN FOUND;
END;
$function$;

CREATE OR REPLACE FUNCTION public.reserve_tiktok_inbox_status_poll(p_delivery_id uuid)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_connection_id uuid;
  v_recent integer;
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  SELECT connection_id INTO v_connection_id
  FROM private.tiktok_inbox_deliveries
  WHERE delivery_id = p_delivery_id AND publish_id IS NOT NULL
    AND state IN ('upload_initiated','pending');
  IF v_connection_id IS NULL THEN
    RETURN false;
  END IF;

  PERFORM pg_advisory_xact_lock(hashtextextended(v_connection_id::text, 0));
  DELETE FROM private.tiktok_inbox_api_budget_events
  WHERE connection_id = v_connection_id AND created_at < now() - interval '24 hours';

  SELECT count(*) INTO v_recent
  FROM private.tiktok_inbox_api_budget_events
  WHERE connection_id = v_connection_id
    AND event_type = 'status_fetch'
    AND created_at > now() - interval '1 minute';
  IF v_recent >= 30 THEN
    RETURN false;
  END IF;
  INSERT INTO private.tiktok_inbox_api_budget_events(connection_id, event_type)
  VALUES (v_connection_id, 'status_fetch');
  RETURN true;
END;
$function$;

CREATE OR REPLACE FUNCTION public.record_tiktok_inbox_status(
  p_delivery_id uuid,
  p_provider_status text,
  p_failure_code text DEFAULT NULL
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_state text;
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  IF p_provider_status NOT IN ('PROCESSING_UPLOAD','SEND_TO_USER_INBOX','PUBLISH_COMPLETE','FAILED') THEN
    RAISE EXCEPTION 'TikTok inbox status is invalid' USING ERRCODE = '22023';
  END IF;
  v_state := CASE
    WHEN p_provider_status = 'PUBLISH_COMPLETE' THEN 'completed'
    WHEN p_provider_status = 'FAILED' THEN 'failed'
    ELSE 'pending'
  END;
  UPDATE private.tiktok_inbox_deliveries
     SET state = v_state,
         provider_status = p_provider_status,
         failure_code = CASE WHEN v_state = 'failed' THEN left(coalesce(p_failure_code, 'provider_failed'), 80) ELSE NULL END,
         updated_at = now()
   WHERE delivery_id = p_delivery_id
     AND state IN ('upload_initiated','pending');
  RETURN FOUND;
END;
$function$;

REVOKE ALL ON FUNCTION public.reserve_tiktok_inbox_init(uuid,text),
  public.record_tiktok_inbox_init_result(uuid,text),
  public.mark_tiktok_inbox_init_unknown(uuid,text),
  public.reserve_tiktok_inbox_status_poll(uuid),
  public.record_tiktok_inbox_status(uuid,text,text)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.reserve_tiktok_inbox_init(uuid,text),
  public.record_tiktok_inbox_init_result(uuid,text),
  public.mark_tiktok_inbox_init_unknown(uuid,text),
  public.reserve_tiktok_inbox_status_poll(uuid),
  public.record_tiktok_inbox_status(uuid,text,text)
  TO service_role;
 THEN
    RAISE EXCEPTION 'TikTok inbox reservation payload is invalid' USING ERRCODE = '22023';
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

  PERFORM pg_advisory_xact_lock(hashtextextended(v_connection_id::text, 0));

  SELECT * INTO v_delivery
  FROM private.tiktok_inbox_deliveries
  WHERE connection_id = v_connection_id AND idempotency_key = p_idempotency_key;
  IF FOUND THEN
    IF v_delivery.variant_id <> p_variant_id THEN
      RAISE EXCEPTION 'TikTok idempotency key was reused for another variant'
        USING ERRCODE = '23505';
    END IF;
    RETURN jsonb_build_object('delivery_id', v_delivery.delivery_id, 'state', v_delivery.state, 'replayed', true);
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
    workspace_id, variant_id, connection_id, idempotency_key, state
  ) VALUES (
    v_workspace_id, p_variant_id, v_connection_id, p_idempotency_key, 'initializing'
  ) RETURNING * INTO v_delivery;

  INSERT INTO private.tiktok_inbox_api_budget_events(connection_id, event_type)
  VALUES (v_connection_id, 'inbox_init');

  RETURN jsonb_build_object('delivery_id', v_delivery.delivery_id, 'state', v_delivery.state, 'replayed', false);
END;
$function$;

CREATE OR REPLACE FUNCTION public.record_tiktok_inbox_init_result(
  p_delivery_id uuid,
  p_publish_id text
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
  IF p_delivery_id IS NULL OR p_publish_id IS NULL OR length(btrim(p_publish_id)) NOT BETWEEN 1 AND 64 THEN
    RAISE EXCEPTION 'TikTok publish_id is invalid' USING ERRCODE = '22023';
  END IF;
  UPDATE private.tiktok_inbox_deliveries
     SET publish_id = btrim(p_publish_id), state = 'upload_initiated',
         updated_at = now(), failure_code = NULL
   WHERE delivery_id = p_delivery_id AND state = 'initializing';
  RETURN FOUND;
END;
$function$;

CREATE OR REPLACE FUNCTION public.mark_tiktok_inbox_init_unknown(
  p_delivery_id uuid,
  p_failure_code text DEFAULT 'transport_outcome_unknown'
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
  UPDATE private.tiktok_inbox_deliveries
     SET state = 'outcome_unknown',
         failure_code = left(coalesce(nullif(p_failure_code, ''), 'transport_outcome_unknown'), 80),
         updated_at = now()
   WHERE delivery_id = p_delivery_id AND state = 'initializing';
  RETURN FOUND;
END;
$function$;

CREATE OR REPLACE FUNCTION public.reserve_tiktok_inbox_status_poll(p_delivery_id uuid)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_connection_id uuid;
  v_recent integer;
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  SELECT connection_id INTO v_connection_id
  FROM private.tiktok_inbox_deliveries
  WHERE delivery_id = p_delivery_id AND publish_id IS NOT NULL
    AND state IN ('upload_initiated','pending');
  IF v_connection_id IS NULL THEN
    RETURN false;
  END IF;

  PERFORM pg_advisory_xact_lock(hashtextextended(v_connection_id::text, 0));
  DELETE FROM private.tiktok_inbox_api_budget_events
  WHERE connection_id = v_connection_id AND created_at < now() - interval '24 hours';

  SELECT count(*) INTO v_recent
  FROM private.tiktok_inbox_api_budget_events
  WHERE connection_id = v_connection_id
    AND event_type = 'status_fetch'
    AND created_at > now() - interval '1 minute';
  IF v_recent >= 30 THEN
    RETURN false;
  END IF;
  INSERT INTO private.tiktok_inbox_api_budget_events(connection_id, event_type)
  VALUES (v_connection_id, 'status_fetch');
  RETURN true;
END;
$function$;

CREATE OR REPLACE FUNCTION public.record_tiktok_inbox_status(
  p_delivery_id uuid,
  p_provider_status text,
  p_failure_code text DEFAULT NULL
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_state text;
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  IF p_provider_status NOT IN ('PROCESSING_UPLOAD','SEND_TO_USER_INBOX','PUBLISH_COMPLETE','FAILED') THEN
    RAISE EXCEPTION 'TikTok inbox status is invalid' USING ERRCODE = '22023';
  END IF;
  v_state := CASE
    WHEN p_provider_status = 'PUBLISH_COMPLETE' THEN 'completed'
    WHEN p_provider_status = 'FAILED' THEN 'failed'
    ELSE 'pending'
  END;
  UPDATE private.tiktok_inbox_deliveries
     SET state = v_state,
         provider_status = p_provider_status,
         failure_code = CASE WHEN v_state = 'failed' THEN left(coalesce(p_failure_code, 'provider_failed'), 80) ELSE NULL END,
         updated_at = now()
   WHERE delivery_id = p_delivery_id
     AND state IN ('upload_initiated','pending');
  RETURN FOUND;
END;
$function$;

REVOKE ALL ON FUNCTION public.reserve_tiktok_inbox_init(uuid,text),
  public.record_tiktok_inbox_init_result(uuid,text),
  public.mark_tiktok_inbox_init_unknown(uuid,text),
  public.reserve_tiktok_inbox_status_poll(uuid),
  public.record_tiktok_inbox_status(uuid,text,text)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.reserve_tiktok_inbox_init(uuid,text),
  public.record_tiktok_inbox_init_result(uuid,text),
  public.mark_tiktok_inbox_init_unknown(uuid,text),
  public.reserve_tiktok_inbox_status_poll(uuid),
  public.record_tiktok_inbox_status(uuid,text,text)
  TO service_role;
 THEN
    RAISE EXCEPTION 'TikTok inbox reservation payload is invalid' USING ERRCODE = '22023';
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

  PERFORM pg_advisory_xact_lock(hashtextextended(v_connection_id::text, 0));

  SELECT * INTO v_delivery
  FROM private.tiktok_inbox_deliveries
  WHERE connection_id = v_connection_id AND idempotency_key = p_idempotency_key;
  IF FOUND THEN
    IF v_delivery.variant_id <> p_variant_id THEN
      RAISE EXCEPTION 'TikTok idempotency key was reused for another variant'
        USING ERRCODE = '23505';
    END IF;
    RETURN jsonb_build_object('delivery_id', v_delivery.delivery_id, 'state', v_delivery.state, 'replayed', true);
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
    workspace_id, variant_id, connection_id, idempotency_key, state
  ) VALUES (
    v_workspace_id, p_variant_id, v_connection_id, p_idempotency_key, 'initializing'
  ) RETURNING * INTO v_delivery;

  INSERT INTO private.tiktok_inbox_api_budget_events(connection_id, event_type)
  VALUES (v_connection_id, 'inbox_init');

  RETURN jsonb_build_object('delivery_id', v_delivery.delivery_id, 'state', v_delivery.state, 'replayed', false);
END;
$function$;

CREATE OR REPLACE FUNCTION public.record_tiktok_inbox_init_result(
  p_delivery_id uuid,
  p_publish_id text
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
  IF p_delivery_id IS NULL OR p_publish_id IS NULL OR length(btrim(p_publish_id)) NOT BETWEEN 1 AND 64 THEN
    RAISE EXCEPTION 'TikTok publish_id is invalid' USING ERRCODE = '22023';
  END IF;
  UPDATE private.tiktok_inbox_deliveries
     SET publish_id = btrim(p_publish_id), state = 'upload_initiated',
         updated_at = now(), failure_code = NULL
   WHERE delivery_id = p_delivery_id AND state = 'initializing';
  RETURN FOUND;
END;
$function$;

CREATE OR REPLACE FUNCTION public.mark_tiktok_inbox_init_unknown(
  p_delivery_id uuid,
  p_failure_code text DEFAULT 'transport_outcome_unknown'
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
  UPDATE private.tiktok_inbox_deliveries
     SET state = 'outcome_unknown',
         failure_code = left(coalesce(nullif(p_failure_code, ''), 'transport_outcome_unknown'), 80),
         updated_at = now()
   WHERE delivery_id = p_delivery_id AND state = 'initializing';
  RETURN FOUND;
END;
$function$;

CREATE OR REPLACE FUNCTION public.reserve_tiktok_inbox_status_poll(p_delivery_id uuid)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_connection_id uuid;
  v_recent integer;
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  SELECT connection_id INTO v_connection_id
  FROM private.tiktok_inbox_deliveries
  WHERE delivery_id = p_delivery_id AND publish_id IS NOT NULL
    AND state IN ('upload_initiated','pending');
  IF v_connection_id IS NULL THEN
    RETURN false;
  END IF;

  PERFORM pg_advisory_xact_lock(hashtextextended(v_connection_id::text, 0));
  DELETE FROM private.tiktok_inbox_api_budget_events
  WHERE connection_id = v_connection_id AND created_at < now() - interval '24 hours';

  SELECT count(*) INTO v_recent
  FROM private.tiktok_inbox_api_budget_events
  WHERE connection_id = v_connection_id
    AND event_type = 'status_fetch'
    AND created_at > now() - interval '1 minute';
  IF v_recent >= 30 THEN
    RETURN false;
  END IF;
  INSERT INTO private.tiktok_inbox_api_budget_events(connection_id, event_type)
  VALUES (v_connection_id, 'status_fetch');
  RETURN true;
END;
$function$;

CREATE OR REPLACE FUNCTION public.record_tiktok_inbox_status(
  p_delivery_id uuid,
  p_provider_status text,
  p_failure_code text DEFAULT NULL
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_state text;
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  IF p_provider_status NOT IN ('PROCESSING_UPLOAD','SEND_TO_USER_INBOX','PUBLISH_COMPLETE','FAILED') THEN
    RAISE EXCEPTION 'TikTok inbox status is invalid' USING ERRCODE = '22023';
  END IF;
  v_state := CASE
    WHEN p_provider_status = 'PUBLISH_COMPLETE' THEN 'completed'
    WHEN p_provider_status = 'FAILED' THEN 'failed'
    ELSE 'pending'
  END;
  UPDATE private.tiktok_inbox_deliveries
     SET state = v_state,
         provider_status = p_provider_status,
         failure_code = CASE WHEN v_state = 'failed' THEN left(coalesce(p_failure_code, 'provider_failed'), 80) ELSE NULL END,
         updated_at = now()
   WHERE delivery_id = p_delivery_id
     AND state IN ('upload_initiated','pending');
  RETURN FOUND;
END;
$function$;

REVOKE ALL ON FUNCTION public.reserve_tiktok_inbox_init(uuid,text),
  public.record_tiktok_inbox_init_result(uuid,text),
  public.mark_tiktok_inbox_init_unknown(uuid,text),
  public.reserve_tiktok_inbox_status_poll(uuid),
  public.record_tiktok_inbox_status(uuid,text,text)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.reserve_tiktok_inbox_init(uuid,text),
  public.record_tiktok_inbox_init_result(uuid,text),
  public.mark_tiktok_inbox_init_unknown(uuid,text),
  public.reserve_tiktok_inbox_status_poll(uuid),
  public.record_tiktok_inbox_status(uuid,text,text)
  TO service_role;
 THEN
    RAISE EXCEPTION 'TikTok inbox reservation payload is invalid' USING ERRCODE = '22023';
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

  PERFORM pg_advisory_xact_lock(hashtextextended(v_connection_id::text, 0));

  SELECT * INTO v_delivery
  FROM private.tiktok_inbox_deliveries
  WHERE connection_id = v_connection_id AND idempotency_key = p_idempotency_key;
  IF FOUND THEN
    IF v_delivery.variant_id <> p_variant_id THEN
      RAISE EXCEPTION 'TikTok idempotency key was reused for another variant'
        USING ERRCODE = '23505';
    END IF;
    RETURN jsonb_build_object('delivery_id', v_delivery.delivery_id, 'state', v_delivery.state, 'replayed', true);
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
    workspace_id, variant_id, connection_id, idempotency_key, state
  ) VALUES (
    v_workspace_id, p_variant_id, v_connection_id, p_idempotency_key, 'initializing'
  ) RETURNING * INTO v_delivery;

  INSERT INTO private.tiktok_inbox_api_budget_events(connection_id, event_type)
  VALUES (v_connection_id, 'inbox_init');

  RETURN jsonb_build_object('delivery_id', v_delivery.delivery_id, 'state', v_delivery.state, 'replayed', false);
END;
$function$;

CREATE OR REPLACE FUNCTION public.record_tiktok_inbox_init_result(
  p_delivery_id uuid,
  p_publish_id text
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
  IF p_delivery_id IS NULL OR p_publish_id IS NULL OR length(btrim(p_publish_id)) NOT BETWEEN 1 AND 64 THEN
    RAISE EXCEPTION 'TikTok publish_id is invalid' USING ERRCODE = '22023';
  END IF;
  UPDATE private.tiktok_inbox_deliveries
     SET publish_id = btrim(p_publish_id), state = 'upload_initiated',
         updated_at = now(), failure_code = NULL
   WHERE delivery_id = p_delivery_id AND state = 'initializing';
  RETURN FOUND;
END;
$function$;

CREATE OR REPLACE FUNCTION public.mark_tiktok_inbox_init_unknown(
  p_delivery_id uuid,
  p_failure_code text DEFAULT 'transport_outcome_unknown'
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
  UPDATE private.tiktok_inbox_deliveries
     SET state = 'outcome_unknown',
         failure_code = left(coalesce(nullif(p_failure_code, ''), 'transport_outcome_unknown'), 80),
         updated_at = now()
   WHERE delivery_id = p_delivery_id AND state = 'initializing';
  RETURN FOUND;
END;
$function$;

CREATE OR REPLACE FUNCTION public.reserve_tiktok_inbox_status_poll(p_delivery_id uuid)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_connection_id uuid;
  v_recent integer;
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  SELECT connection_id INTO v_connection_id
  FROM private.tiktok_inbox_deliveries
  WHERE delivery_id = p_delivery_id AND publish_id IS NOT NULL
    AND state IN ('upload_initiated','pending');
  IF v_connection_id IS NULL THEN
    RETURN false;
  END IF;

  PERFORM pg_advisory_xact_lock(hashtextextended(v_connection_id::text, 0));
  DELETE FROM private.tiktok_inbox_api_budget_events
  WHERE connection_id = v_connection_id AND created_at < now() - interval '24 hours';

  SELECT count(*) INTO v_recent
  FROM private.tiktok_inbox_api_budget_events
  WHERE connection_id = v_connection_id
    AND event_type = 'status_fetch'
    AND created_at > now() - interval '1 minute';
  IF v_recent >= 30 THEN
    RETURN false;
  END IF;
  INSERT INTO private.tiktok_inbox_api_budget_events(connection_id, event_type)
  VALUES (v_connection_id, 'status_fetch');
  RETURN true;
END;
$function$;

CREATE OR REPLACE FUNCTION public.record_tiktok_inbox_status(
  p_delivery_id uuid,
  p_provider_status text,
  p_failure_code text DEFAULT NULL
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_state text;
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  IF p_provider_status NOT IN ('PROCESSING_UPLOAD','SEND_TO_USER_INBOX','PUBLISH_COMPLETE','FAILED') THEN
    RAISE EXCEPTION 'TikTok inbox status is invalid' USING ERRCODE = '22023';
  END IF;
  v_state := CASE
    WHEN p_provider_status = 'PUBLISH_COMPLETE' THEN 'completed'
    WHEN p_provider_status = 'FAILED' THEN 'failed'
    ELSE 'pending'
  END;
  UPDATE private.tiktok_inbox_deliveries
     SET state = v_state,
         provider_status = p_provider_status,
         failure_code = CASE WHEN v_state = 'failed' THEN left(coalesce(p_failure_code, 'provider_failed'), 80) ELSE NULL END,
         updated_at = now()
   WHERE delivery_id = p_delivery_id
     AND state IN ('upload_initiated','pending');
  RETURN FOUND;
END;
$function$;

REVOKE ALL ON FUNCTION public.reserve_tiktok_inbox_init(uuid,text),
  public.record_tiktok_inbox_init_result(uuid,text),
  public.mark_tiktok_inbox_init_unknown(uuid,text),
  public.reserve_tiktok_inbox_status_poll(uuid),
  public.record_tiktok_inbox_status(uuid,text,text)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.reserve_tiktok_inbox_init(uuid,text),
  public.record_tiktok_inbox_init_result(uuid,text),
  public.mark_tiktok_inbox_init_unknown(uuid,text),
  public.reserve_tiktok_inbox_status_poll(uuid),
  public.record_tiktok_inbox_status(uuid,text,text)
  TO service_role;
