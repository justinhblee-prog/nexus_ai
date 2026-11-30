-- Workspace-scoped service-only listing for the creator-inbox delivery history.
-- The browser never receives publish_id or direct access to the private ledger.

CREATE OR REPLACE FUNCTION public.list_tiktok_inbox_deliveries(p_workspace_id text)
RETURNS TABLE (
  delivery_id uuid,
  variant_id uuid,
  state text,
  provider_status text,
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
  SELECT d.delivery_id, d.variant_id, d.state, d.provider_status,
         d.failure_code, d.created_at, d.updated_at
  FROM private.tiktok_inbox_deliveries AS d
  WHERE d.workspace_id = p_workspace_id
  ORDER BY d.updated_at DESC, d.delivery_id DESC
  LIMIT 100;
END;
$function$;

REVOKE ALL ON FUNCTION public.list_tiktok_inbox_deliveries(text)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.list_tiktok_inbox_deliveries(text)
  TO service_role;
