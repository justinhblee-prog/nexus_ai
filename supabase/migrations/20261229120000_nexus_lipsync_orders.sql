-- NEXUS lip-sync video orders (kind = 'lipsync_video') on the unified production_requests table.
--
-- Flow: a workspace editor creates an order -> the home-PC AI STUDIO agent polls with its
-- workspace X-Api-Key (nxk_...), claims one order, makes the video + subtitle pair, uploads both
-- files and reports the result -> the order moves to status 'review' -> a person approves it
-- (status 'approved', normal bearer session only) -> the assistant (Pickle) lists approved orders
-- with its own X-Api-Key, publishes, and reports back (status 'published').
--
-- ADDITIVE ONLY: widens one CHECK, adds nullable columns, adds RPCs. No row, policy or grant of an
-- existing object is removed. Auto publish stays blocked elsewhere (allow_auto_publish = false);
-- nothing here publishes anything. Requires 20261228130000_nexus_production_requests.sql.
-- DRAFT: repository-only until a production migration window is approved separately.

ALTER TABLE public.production_requests DROP CONSTRAINT IF EXISTS production_requests_kind_check;
ALTER TABLE public.production_requests
  ADD CONSTRAINT production_requests_kind_check CHECK (kind IN ('shorts','blog','lipsync_video'));

ALTER TABLE public.production_requests
  ADD COLUMN IF NOT EXISTS order_spec jsonb,
  ADD COLUMN IF NOT EXISTS order_state text,
  ADD COLUMN IF NOT EXISTS order_expires_at timestamptz,
  ADD COLUMN IF NOT EXISTS order_claimed_at timestamptz,
  ADD COLUMN IF NOT EXISTS order_error text,
  ADD COLUMN IF NOT EXISTS result_files jsonb,
  ADD COLUMN IF NOT EXISTS approved_at timestamptz,
  ADD COLUMN IF NOT EXISTS approved_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
  ADD COLUMN IF NOT EXISTS publish_url text,
  ADD COLUMN IF NOT EXISTS publish_privacy text,
  ADD COLUMN IF NOT EXISTS published_at timestamptz;

ALTER TABLE public.production_requests
  ADD CONSTRAINT production_requests_order_state_check
  CHECK (order_state IS NULL OR order_state IN ('queued','running','done','failed','expired')) NOT VALID;
ALTER TABLE public.production_requests VALIDATE CONSTRAINT production_requests_order_state_check;

ALTER TABLE public.production_requests
  ADD CONSTRAINT production_requests_lipsync_fields_check
  CHECK (kind <> 'lipsync_video' OR (order_spec IS NOT NULL AND order_state IS NOT NULL AND order_expires_at IS NOT NULL)) NOT VALID;
ALTER TABLE public.production_requests VALIDATE CONSTRAINT production_requests_lipsync_fields_check;

ALTER TABLE public.production_requests
  ADD CONSTRAINT production_requests_publish_privacy_check
  CHECK (publish_privacy IS NULL OR publish_privacy IN ('private','unlisted','public')) NOT VALID;
ALTER TABLE public.production_requests VALIDATE CONSTRAINT production_requests_publish_privacy_check;

CREATE INDEX IF NOT EXISTS production_requests_lipsync_queue_idx
  ON public.production_requests (workspace_id, order_state, created_at)
  WHERE kind = 'lipsync_video' AND order_state IN ('queued','running');

-- ---------------------------------------------------------------------------------------------
-- Home-PC agent RPCs (X-Api-Key). The key is resolved inside SECURITY DEFINER functions scoped to
-- one workspace, exactly like the Naver/Coupang watcher RPCs, so the publishable key alone reaches
-- no table.
-- ---------------------------------------------------------------------------------------------

CREATE OR REPLACE FUNCTION public.lipsync_orders_by_api_key(p_key text, p_limit integer DEFAULT 5)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_workspace_id text;
  v_limit integer := greatest(1, least(coalesce(p_limit, 5), 20));
  v_items jsonb;
BEGIN
  SELECT c.workspace_id INTO v_workspace_id
  FROM private.resolve_workspace_api_key_context(p_key, ARRAY['publish','coupang']) AS c;

  -- Orders nobody picked up in time (PC off) or whose claim went stale are closed, not kept forever.
  UPDATE public.production_requests
     SET order_state = 'expired', status = 'rejected',
         order_error = 'expired before the PC finished it', updated_at = now()
   WHERE workspace_id = v_workspace_id AND kind = 'lipsync_video'
     AND order_state IN ('queued','running') AND order_expires_at < now();

  SELECT coalesce(jsonb_agg(jsonb_build_object(
      'request_id', q.request_id, 'title', q.title, 'order_spec', q.order_spec,
      'order_expires_at', q.order_expires_at, 'created_at', q.created_at
    ) ORDER BY q.created_at ASC), '[]'::jsonb)
  INTO v_items
  FROM (
    SELECT request_id, title, order_spec, order_expires_at, created_at
      FROM public.production_requests
     WHERE workspace_id = v_workspace_id AND kind = 'lipsync_video'
       AND order_state = 'queued' AND order_expires_at >= now()
     ORDER BY created_at ASC
     LIMIT v_limit
  ) AS q;
  RETURN jsonb_build_object('workspace_id', v_workspace_id, 'items', v_items);
END;
$function$;

REVOKE ALL ON FUNCTION public.lipsync_orders_by_api_key(text, integer) FROM PUBLIC, authenticated;
GRANT EXECUTE ON FUNCTION public.lipsync_orders_by_api_key(text, integer) TO anon;

CREATE OR REPLACE FUNCTION public.lipsync_order_claim_by_api_key(p_key text, p_request_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_workspace_id text;
  v_row public.production_requests%ROWTYPE;
BEGIN
  SELECT c.workspace_id INTO v_workspace_id
  FROM private.resolve_workspace_api_key_context(p_key, ARRAY['publish','coupang']) AS c;

  UPDATE public.production_requests
     SET order_state = 'running', status = 'producing', order_claimed_at = now(),
         order_error = NULL, updated_at = now()
   WHERE request_id = p_request_id AND workspace_id = v_workspace_id AND kind = 'lipsync_video'
     AND order_state = 'queued' AND order_expires_at >= now()
  RETURNING * INTO v_row;
  IF v_row.request_id IS NULL THEN
    RAISE EXCEPTION 'order is not claimable' USING ERRCODE = '55000';
  END IF;
  RETURN jsonb_build_object('workspace_id', v_workspace_id, 'item', jsonb_build_object(
    'request_id', v_row.request_id, 'title', v_row.title, 'order_spec', v_row.order_spec,
    'order_expires_at', v_row.order_expires_at));
END;
$function$;

REVOKE ALL ON FUNCTION public.lipsync_order_claim_by_api_key(text, uuid) FROM PUBLIC, authenticated;
GRANT EXECUTE ON FUNCTION public.lipsync_order_claim_by_api_key(text, uuid) TO anon;

-- Which storage key the PC may upload to for a running order (the API server does the upload).
CREATE OR REPLACE FUNCTION public.lipsync_upload_target_by_api_key(p_key text, p_request_id uuid, p_role text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_workspace_id text;
  v_role text := lower(btrim(coalesce(p_role, '')));
  v_state text;
BEGIN
  IF v_role NOT IN ('mp4','srt') THEN
    RAISE EXCEPTION 'role is invalid' USING ERRCODE = '22023';
  END IF;
  SELECT c.workspace_id INTO v_workspace_id
  FROM private.resolve_workspace_api_key_context(p_key, ARRAY['publish','coupang']) AS c;
  SELECT order_state INTO v_state FROM public.production_requests
   WHERE request_id = p_request_id AND workspace_id = v_workspace_id AND kind = 'lipsync_video';
  IF v_state IS DISTINCT FROM 'running' THEN
    RAISE EXCEPTION 'order is not running' USING ERRCODE = '55000';
  END IF;
  RETURN jsonb_build_object('workspace_id', v_workspace_id, 'storage_key',
    v_workspace_id || '/lipsync/' || p_request_id::text || '/' ||
    (CASE WHEN v_role = 'mp4' THEN 'video.mp4' ELSE 'subtitles.srt' END));
END;
$function$;

REVOKE ALL ON FUNCTION public.lipsync_upload_target_by_api_key(text, uuid, text) FROM PUBLIC, authenticated;
GRANT EXECUTE ON FUNCTION public.lipsync_upload_target_by_api_key(text, uuid, text) TO anon;

-- Done only when BOTH files of the pair were uploaded and are described; otherwise the order stays running.
CREATE OR REPLACE FUNCTION public.lipsync_order_result_by_api_key(p_key text, p_request_id uuid, p_files jsonb)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_workspace_id text;
  v_prefix text;
  v_role text;
  v_name text;
  v_file jsonb;
  v_row public.production_requests%ROWTYPE;
BEGIN
  SELECT c.workspace_id INTO v_workspace_id
  FROM private.resolve_workspace_api_key_context(p_key, ARRAY['publish','coupang']) AS c;
  v_prefix := v_workspace_id || '/lipsync/' || p_request_id::text || '/';
  IF p_files IS NULL OR jsonb_typeof(p_files) <> 'object' THEN
    RAISE EXCEPTION 'files are required' USING ERRCODE = '22023';
  END IF;
  FOREACH v_role IN ARRAY ARRAY['mp4','srt'] LOOP
    v_file := p_files -> v_role;
    v_name := CASE WHEN v_role = 'mp4' THEN 'video.mp4' ELSE 'subtitles.srt' END;
    IF v_file IS NULL OR jsonb_typeof(v_file) <> 'object'
       OR coalesce(v_file ->> 'path', '') <> v_prefix || v_name
       OR coalesce((v_file ->> 'bytes')::bigint, 0) <= 0
       OR coalesce(v_file ->> 'sha256', '') !~ '^[0-9a-f]{64}$' THEN
      RAISE EXCEPTION 'both mp4 and srt must be uploaded and described' USING ERRCODE = '22023';
    END IF;
  END LOOP;
  UPDATE public.production_requests
     SET order_state = 'done', status = 'review', result_files = p_files,
         order_error = NULL, updated_at = now()
   WHERE request_id = p_request_id AND workspace_id = v_workspace_id AND kind = 'lipsync_video'
     AND order_state = 'running'
  RETURNING * INTO v_row;
  IF v_row.request_id IS NULL THEN
    RAISE EXCEPTION 'order is not running' USING ERRCODE = '55000';
  END IF;
  RETURN jsonb_build_object('workspace_id', v_workspace_id, 'item', jsonb_build_object(
    'request_id', v_row.request_id, 'status', v_row.status, 'order_state', v_row.order_state));
END;
$function$;

REVOKE ALL ON FUNCTION public.lipsync_order_result_by_api_key(text, uuid, jsonb) FROM PUBLIC, authenticated;
GRANT EXECUTE ON FUNCTION public.lipsync_order_result_by_api_key(text, uuid, jsonb) TO anon;

CREATE OR REPLACE FUNCTION public.lipsync_order_fail_by_api_key(p_key text, p_request_id uuid, p_error text DEFAULT '')
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_workspace_id text;
  v_row public.production_requests%ROWTYPE;
BEGIN
  SELECT c.workspace_id INTO v_workspace_id
  FROM private.resolve_workspace_api_key_context(p_key, ARRAY['publish','coupang']) AS c;
  UPDATE public.production_requests
     SET order_state = 'failed', status = 'rejected',
         order_error = left(btrim(coalesce(p_error, '')), 1000), updated_at = now()
   WHERE request_id = p_request_id AND workspace_id = v_workspace_id AND kind = 'lipsync_video'
     AND order_state IN ('queued','running')
  RETURNING * INTO v_row;
  IF v_row.request_id IS NULL THEN
    RAISE EXCEPTION 'order is not open' USING ERRCODE = '55000';
  END IF;
  RETURN jsonb_build_object('workspace_id', v_workspace_id, 'item', jsonb_build_object(
    'request_id', v_row.request_id, 'status', v_row.status, 'order_state', v_row.order_state));
END;
$function$;

REVOKE ALL ON FUNCTION public.lipsync_order_fail_by_api_key(text, uuid, text) FROM PUBLIC, authenticated;
GRANT EXECUTE ON FUNCTION public.lipsync_order_fail_by_api_key(text, uuid, text) TO anon;

-- ---------------------------------------------------------------------------------------------
-- Assistant (Pickle) RPCs: only orders a PERSON already approved. Nothing here can approve.
-- ---------------------------------------------------------------------------------------------

CREATE OR REPLACE FUNCTION public.lipsync_approved_by_api_key(p_key text, p_limit integer DEFAULT 5)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_workspace_id text;
  v_limit integer := greatest(1, least(coalesce(p_limit, 5), 20));
  v_items jsonb;
BEGIN
  SELECT c.workspace_id INTO v_workspace_id
  FROM private.resolve_workspace_api_key_context(p_key, ARRAY['publish','coupang']) AS c;
  SELECT coalesce(jsonb_agg(jsonb_build_object(
      'request_id', q.request_id, 'title', q.title, 'order_spec', q.order_spec,
      'result_files', q.result_files, 'approved_at', q.approved_at
    ) ORDER BY q.approved_at ASC), '[]'::jsonb)
  INTO v_items
  FROM (
    SELECT request_id, title, order_spec, result_files, approved_at
      FROM public.production_requests
     WHERE workspace_id = v_workspace_id AND kind = 'lipsync_video'
       AND status = 'approved' AND order_state = 'done' AND approved_at IS NOT NULL
     ORDER BY approved_at ASC
     LIMIT v_limit
  ) AS q;
  RETURN jsonb_build_object('workspace_id', v_workspace_id, 'items', v_items);
END;
$function$;

REVOKE ALL ON FUNCTION public.lipsync_approved_by_api_key(text, integer) FROM PUBLIC, authenticated;
GRANT EXECUTE ON FUNCTION public.lipsync_approved_by_api_key(text, integer) TO anon;

CREATE OR REPLACE FUNCTION public.lipsync_mark_published_by_api_key(
  p_key text, p_request_id uuid, p_url text, p_privacy text DEFAULT 'public'
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_workspace_id text;
  v_url text := btrim(coalesce(p_url, ''));
  v_privacy text := lower(btrim(coalesce(p_privacy, '')));
  v_row public.production_requests%ROWTYPE;
BEGIN
  IF v_privacy NOT IN ('private','unlisted','public') THEN
    RAISE EXCEPTION 'privacy is invalid' USING ERRCODE = '22023';
  END IF;
  IF char_length(v_url) > 2048 OR v_url ~ '[[:space:]]' OR v_url !~ '^https://' THEN
    RAISE EXCEPTION 'url must be an https URL' USING ERRCODE = '22023';
  END IF;
  SELECT c.workspace_id INTO v_workspace_id
  FROM private.resolve_workspace_api_key_context(p_key, ARRAY['publish','coupang']) AS c;
  UPDATE public.production_requests
     SET status = 'published', publish_url = v_url, publish_privacy = v_privacy,
         published_at = now(), updated_at = now()
   WHERE request_id = p_request_id AND workspace_id = v_workspace_id AND kind = 'lipsync_video'
     AND status = 'approved' AND approved_at IS NOT NULL
  RETURNING * INTO v_row;
  IF v_row.request_id IS NULL THEN
    RAISE EXCEPTION 'only an approved order can be marked published' USING ERRCODE = '55000';
  END IF;
  RETURN jsonb_build_object('workspace_id', v_workspace_id, 'item', jsonb_build_object(
    'request_id', v_row.request_id, 'status', v_row.status, 'publish_url', v_row.publish_url,
    'publish_privacy', v_row.publish_privacy));
END;
$function$;

REVOKE ALL ON FUNCTION public.lipsync_mark_published_by_api_key(text, uuid, text, text) FROM PUBLIC, authenticated;
GRANT EXECUTE ON FUNCTION public.lipsync_mark_published_by_api_key(text, uuid, text, text) TO anon;

-- ---------------------------------------------------------------------------------------------
-- Final approval: a signed-in editor (bearer session) only. The API keys above cannot call this.
-- The row policy production_requests_editor_update already limits UPDATE to owner/admin/editor;
-- this function adds the state rule (only a finished order in review can be approved).
-- ---------------------------------------------------------------------------------------------

CREATE OR REPLACE FUNCTION public.lipsync_order_approve(p_workspace_id text, p_request_id uuid)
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
     SET status = 'approved', approved_at = now(), approved_by = auth.uid(), updated_at = now()
   WHERE request_id = p_request_id AND workspace_id = p_workspace_id AND kind = 'lipsync_video'
     AND status = 'review' AND order_state = 'done'
  RETURNING * INTO v_row;
  IF v_row.request_id IS NULL THEN
    RAISE EXCEPTION 'order is not ready for approval' USING ERRCODE = '55000';
  END IF;
  RETURN jsonb_build_object('request_id', v_row.request_id, 'status', v_row.status, 'approved_at', v_row.approved_at);
END;
$function$;

REVOKE ALL ON FUNCTION public.lipsync_order_approve(text, uuid) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.lipsync_order_approve(text, uuid) TO authenticated;
