-- Retain the PKCE verifier only until the OAuth state is consumed.
-- The RPC locks the state row, copies the verifier into a local variable,
-- then clears the stored verifier before returning the one-time value.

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
