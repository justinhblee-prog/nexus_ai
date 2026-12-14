-- Service-only read path for authorized TikTok inbox status reconciliation.
-- No table grants are exposed to authenticated clients.

CREATE OR REPLACE FUNCTION public.get_tiktok_inbox_delivery(p_delivery_id uuid)
RETURNS TABLE (
  delivery_id uuid,
  workspace_id text,
  variant_id uuid,
  connection_id uuid,
  state text,
  publish_id text,
  provider_status text,
  failure_code text,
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
  IF p_delivery_id IS NULL THEN
    RAISE EXCEPTION 'TikTok delivery ID is required' USING ERRCODE = '22023';
  END IF;

  RETURN QUERY
  SELECT d.delivery_id, d.workspace_id, d.variant_id, d.connection_id,
         d.state, d.publish_id, d.provider_status, d.failure_code, d.updated_at
  FROM private.tiktok_inbox_deliveries AS d
  WHERE d.delivery_id = p_delivery_id;
END;
$function$;

REVOKE ALL ON FUNCTION public.get_tiktok_inbox_delivery(uuid)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.get_tiktok_inbox_delivery(uuid)
  TO service_role;
