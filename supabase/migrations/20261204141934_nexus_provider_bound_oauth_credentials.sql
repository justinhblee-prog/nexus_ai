-- Provider-bound OAuth token encryption metadata.
-- Existing rows default to the historical AAD context (youtube) so credentials
-- created before provider binding remain decryptable until they are rotated.
ALTER TABLE private.youtube_oauth_credentials
  ADD COLUMN IF NOT EXISTS encryption_provider text NOT NULL DEFAULT 'youtube'
  CHECK (encryption_provider IN ('youtube','tiktok','instagram','facebook','linkedin'));

CREATE OR REPLACE FUNCTION public.upsert_social_oauth_credential(
  p_connection_id uuid,
  p_workspace_id text,
  p_provider text,
  p_encrypted_refresh_token bytea,
  p_encryption_key_version text,
  p_scopes text[],
  p_token_expires_at timestamptz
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
  IF p_provider NOT IN ('youtube','tiktok','instagram','facebook','linkedin')
     OR octet_length(p_encrypted_refresh_token) < 28
     OR p_encryption_key_version !~ '^[A-Za-z0-9_-]{1,32}$' THEN
    RAISE EXCEPTION 'Provider OAuth credential payload is invalid' USING ERRCODE = '22023';
  END IF;
  IF NOT EXISTS (
    SELECT 1 FROM public.youtube_connections AS connection
    WHERE connection.connection_id = p_connection_id
      AND connection.workspace_id = p_workspace_id
      AND connection.provider = p_provider
  ) THEN
    RAISE EXCEPTION 'OAuth credential provider does not match its connection'
      USING ERRCODE = '42501';
  END IF;

  INSERT INTO private.youtube_oauth_credentials (
    connection_id, workspace_id, encrypted_refresh_token,
    encryption_key_version, scopes, token_expires_at, encryption_provider
  )
  VALUES (
    p_connection_id, p_workspace_id, p_encrypted_refresh_token,
    p_encryption_key_version, COALESCE(p_scopes, '{}'::text[]),
    p_token_expires_at, p_provider
  )
  ON CONFLICT (connection_id) DO UPDATE SET
    workspace_id = EXCLUDED.workspace_id,
    encrypted_refresh_token = EXCLUDED.encrypted_refresh_token,
    encryption_key_version = EXCLUDED.encryption_key_version,
    scopes = EXCLUDED.scopes,
    token_expires_at = EXCLUDED.token_expires_at,
    encryption_provider = EXCLUDED.encryption_provider,
    updated_at = now();
END;
$function$;

CREATE OR REPLACE FUNCTION public.get_social_oauth_credential(p_connection_id uuid)
RETURNS TABLE (
  workspace_id text,
  encrypted_refresh_token bytea,
  encryption_key_version text,
  scopes text[],
  token_expires_at timestamptz,
  encryption_provider text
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
  SELECT c.workspace_id, c.encrypted_refresh_token, c.encryption_key_version,
         c.scopes, c.token_expires_at, c.encryption_provider
  FROM private.youtube_oauth_credentials AS c
  WHERE c.connection_id = p_connection_id;
END;
$function$;

REVOKE ALL ON FUNCTION public.upsert_social_oauth_credential(uuid,text,text,bytea,text,text[],timestamptz),
  public.get_social_oauth_credential(uuid)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.upsert_social_oauth_credential(uuid,text,text,bytea,text,text[],timestamptz),
  public.get_social_oauth_credential(uuid)
  TO service_role;
