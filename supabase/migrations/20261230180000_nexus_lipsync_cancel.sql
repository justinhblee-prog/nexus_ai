-- NEXUS lip-sync orders: CANCEL an order that has not finished yet (status 'queued' or 'running').
-- ADDITIVE ONLY: one new RPC. No table, column, constraint, policy or existing function changes.
-- A cancelled order reuses the existing failed path: order_state 'failed', status 'rejected', and the reason
-- starts with the marker 'CANCELLED:' so the UI can show it as cancelled. The home PC agent can no longer
-- claim it (claim needs 'queued'), and a late upload/result is refused (they need 'running'), so a cancelled
-- order can never reach review, approval or publishing. API keys cannot call this RPC.
-- NOT applied to the live project without a separately approved migration window.

CREATE OR REPLACE FUNCTION public.lipsync_order_cancel(p_workspace_id text, p_request_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $function$
DECLARE
  v_row public.production_requests%ROWTYPE;
BEGIN
  IF auth.uid() IS NULL THEN
    RAISE EXCEPTION 'sign in required' USING ERRCODE = '28000';
  END IF;
  UPDATE public.production_requests
     SET order_state = 'failed', status = 'rejected',
         order_error = 'CANCELLED: cancelled by a person before it finished', updated_at = now()
   WHERE request_id = p_request_id AND workspace_id = p_workspace_id AND kind = 'lipsync_video'
     AND order_state IN ('queued','running')
  RETURNING * INTO v_row;
  IF v_row.request_id IS NULL THEN
    RAISE EXCEPTION 'order is not cancellable' USING ERRCODE = '55000';
  END IF;
  RETURN jsonb_build_object('request_id', v_row.request_id, 'status', v_row.status, 'order_state', v_row.order_state);
END;
$function$;

REVOKE ALL ON FUNCTION public.lipsync_order_cancel(text, uuid) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.lipsync_order_cancel(text, uuid) TO authenticated;
