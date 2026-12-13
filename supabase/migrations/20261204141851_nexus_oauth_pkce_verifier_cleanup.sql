-- Retain the PKCE verifier only until the OAuth state is consumed.
-- The RPC locks the state row, copies the verifier into a local variable,
-- then clears the stored verifier before returning the one-time value.

-- Opportunistically clear verifier material from expired/consumed rows whenever
-- a new OAuth state is stored. This also covers rows that expire after this
-- migration has run; the final migration UPDATE below handles legacy rows.
CREATE OR REPLACE FUNCTION public.store_youtube_oauth_state(
  p_state_hash text,
  p_user_id uuid,
  p_workspace_id text,
  p_provider text,
  p_redirect_uri text,
  p_return_uri text,
  p_code_verifier text,
  p_expires_at timestamptz
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;
  IF p_state_hash IS NULL
     OR p_state_hash !~ '^[0-9a-f]{64}
    RAISE EXCEPTION 'OAuth state payload is invalid' USING ERRCODE = '22023';
  END IF;

  UPDATE private.youtube_oauth_states
  SET code_verifier = NULL
  WHERE code_verifier IS NOT NULL
    AND (consumed_at IS NOT NULL OR expires_at <= now());

  INSERT INTO private.youtube_oauth_states (
    state_hash, user_id, workspace_id, provider, redirect_uri,
    return_uri, code_verifier, expires_at
  )
  VALUES (
    p_state_hash, p_user_id, p_workspace_id, p_provider, p_redirect_uri,
    p_return_uri, p_code_verifier, p_expires_at
  )
  ON CONFLICT (state_hash) DO NOTHING;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'OAuth state already exists' USING ERRCODE = '23505';
  END IF;
END;
$function$;

CREATE OR REPLACE FUNCTION public.consume_youtube_oauth_state(p_state_hash text)
RETURNS TABLE (
  user_id uuid,
  workspace_id text,
  provider text,
  redirect_uri text,
  return_uri text,
  code_verifier text
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_state record;
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;

  SELECT s.user_id, s.workspace_id, s.provider, s.redirect_uri,
         s.return_uri, s.code_verifier
    INTO v_state
  FROM private.youtube_oauth_states AS s
  WHERE s.state_hash = p_state_hash
    AND s.consumed_at IS NULL
    AND s.expires_at > now()
  FOR UPDATE;

  IF NOT FOUND THEN
    RETURN;
  END IF;

  UPDATE private.youtube_oauth_states AS s
  SET consumed_at = now(),
      code_verifier = NULL
  WHERE s.state_hash = p_state_hash
    AND s.consumed_at IS NULL;

  RETURN QUERY
  SELECT v_state.user_id, v_state.workspace_id, v_state.provider,
         v_state.redirect_uri, v_state.return_uri, v_state.code_verifier;
END;
$function$;

REVOKE ALL ON FUNCTION public.consume_youtube_oauth_state(text)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.consume_youtube_oauth_state(text)
  TO service_role;

-- Minimize retention for already-consumed or expired state rows created
-- before this migration. The one-time callback data is no longer needed.
UPDATE private.youtube_oauth_states
SET code_verifier = NULL
WHERE code_verifier IS NOT NULL
  AND (consumed_at IS NOT NULL OR expires_at <= now());

     OR p_user_id IS NULL
     OR p_workspace_id IS NULL OR btrim(p_workspace_id) = ''
     OR p_provider IS DISTINCT FROM 'youtube'
     OR p_redirect_uri IS NULL OR p_redirect_uri !~ '^https://'
     OR p_return_uri IS NULL OR p_return_uri !~ '^https://'
     OR p_code_verifier IS NULL OR length(p_code_verifier) NOT BETWEEN 43 AND 128
     OR p_expires_at IS NULL OR p_expires_at <= now()
     OR p_expires_at > now() + interval '10 minutes' THEN
    RAISE EXCEPTION 'OAuth state payload is invalid' USING ERRCODE = '22023';
  END IF;

  UPDATE private.youtube_oauth_states
  SET code_verifier = NULL
  WHERE code_verifier IS NOT NULL
    AND (consumed_at IS NOT NULL OR expires_at <= now());

  INSERT INTO private.youtube_oauth_states (
    state_hash, user_id, workspace_id, provider, redirect_uri,
    return_uri, code_verifier, expires_at
  )
  VALUES (
    p_state_hash, p_user_id, p_workspace_id, p_provider, p_redirect_uri,
    p_return_uri, p_code_verifier, p_expires_at
  )
  ON CONFLICT (state_hash) DO NOTHING;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'OAuth state already exists' USING ERRCODE = '23505';
  END IF;
END;
$function$;

CREATE OR REPLACE FUNCTION public.consume_youtube_oauth_state(p_state_hash text)
RETURNS TABLE (
  user_id uuid,
  workspace_id text,
  provider text,
  redirect_uri text,
  return_uri text,
  code_verifier text
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_state record;
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;

  SELECT s.user_id, s.workspace_id, s.provider, s.redirect_uri,
         s.return_uri, s.code_verifier
    INTO v_state
  FROM private.youtube_oauth_states AS s
  WHERE s.state_hash = p_state_hash
    AND s.consumed_at IS NULL
    AND s.expires_at > now()
  FOR UPDATE;

  IF NOT FOUND THEN
    RETURN;
  END IF;

  UPDATE private.youtube_oauth_states AS s
  SET consumed_at = now(),
      code_verifier = NULL
  WHERE s.state_hash = p_state_hash
    AND s.consumed_at IS NULL;

  RETURN QUERY
  SELECT v_state.user_id, v_state.workspace_id, v_state.provider,
         v_state.redirect_uri, v_state.return_uri, v_state.code_verifier;
END;
$function$;

REVOKE ALL ON FUNCTION public.consume_youtube_oauth_state(text)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.consume_youtube_oauth_state(text)
  TO service_role;

-- Minimize retention for already-consumed or expired state rows created
-- before this migration. The one-time callback data is no longer needed.
UPDATE private.youtube_oauth_states
SET code_verifier = NULL
WHERE code_verifier IS NOT NULL
  AND (consumed_at IS NOT NULL OR expires_at <= now());
