-- NEXUS lip-sync orders: human REJECTION of a finished video (approval-system basics: a reviewer can
-- send an order back with a reason so it can be corrected and re-ordered).
-- ADDITIVE ONLY: one new RPC. No table, column, constraint, policy or existing function changes.
-- A rejected order keeps status 'rejected' + order_state 'done'; its files stay in storage; the reason
-- is stored in the existing order_error column. lipsync_approved_by_api_key only lists status 'approved',
-- so a rejected order can never be picked up for publishing. API keys cannot call this RPC.
-- NOT applied to the live project without a separately approved migration window.

CREATE OR REPLACE FUNCTION public.lipsync_order_reject(p_workspace_id text, p_request_id uuid, p_reason text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $function$
DECLARE
  v_row public.production_requests%ROWTYPE;
  v_reason text := btrim(coalesce(p_reason, ''));
BEGIN
  IF auth.uid() IS NULL THEN
    RAISE EXCEPTION 'sign in required' USING ERRCODE = '28000';
  END IF;
  IF v_reason = '' OR char_length(v_reason) > 500 THEN
    RAISE EXCEPTION 'reason required (1-500 characters)' USING ERRCODE = '22023';
  END IF;
  UPDATE public.production_requests
     SET status = 'rejected', order_error = v_reason, updated_at = now()
   WHERE request_id = p_request_id AND workspace_id = p_workspace_id AND kind = 'lipsync_video'
     AND status = 'review' AND order_state = 'done'
  RETURNING * INTO v_row;
  IF v_row.request_id IS NULL THEN
    RAISE EXCEPTION 'order is not ready for review' USING ERRCODE = '55000';
  END IF;
  RETURN jsonb_build_object('request_id', v_row.request_id, 'status', v_row.status, 'reason', v_row.order_error);
END;
$function$;

REVOKE ALL ON FUNCTION public.lipsync_order_reject(text, uuid, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.lipsync_order_reject(text, uuid, text) TO authenticated;
