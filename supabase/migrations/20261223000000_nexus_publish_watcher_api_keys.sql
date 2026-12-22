-- NEXUS Naver/Tistory watcher X-Api-Key support (blog manifest + publish reports)
--
-- The home-PC watcher already authenticates to the Coupang link endpoints with a
-- workspace-scoped X-Api-Key (nxk_...). The same key can now call
--   GET  /api/naver-blog/manifest
--   GET  /api/publish/report
--   POST /api/publish/report
-- without a Supabase user session. Only the SHA-256 hash of the key is stored in
-- workspace_api_keys; the public RPCs below resolve the key inside SECURITY
-- DEFINER functions scoped to one workspace, so the publishable key alone reaches
-- no table.
--
-- Scope rules:
--   * workspace_api_keys.scopes keeps its allow-list and additionally accepts
--     'publish'. New keys are issued with ['coupang','publish'].
--   * Legacy keys created before this migration only carry ['coupang']. They keep
--     working on the Coupang endpoints and are also accepted by these publish
--     watcher RPCs (same home-PC watcher account); 'publish' alone never grants
--     the Coupang link endpoints.
--   * A key only resolves while the key is not revoked and its creator is still
--     an owner/admin/editor of the workspace.
--
-- Repository-only until separately approved for live application.

ALTER TABLE public.workspace_api_keys
  DROP CONSTRAINT IF EXISTS workspace_api_keys_scopes_check;
ALTER TABLE public.workspace_api_keys
  ADD CONSTRAINT workspace_api_keys_scopes_check
  CHECK (
    cardinality(scopes) BETWEEN 1 AND 8
    AND scopes <@ ARRAY['coupang','publish']::text[]
  );

CREATE OR REPLACE FUNCTION private.resolve_workspace_api_key_context(
  p_key text,
  p_scopes text[]
)
RETURNS TABLE (workspace_id text, user_id uuid)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_hash text;
  v_workspace_id text;
  v_user_id uuid;
BEGIN
  IF p_key IS NULL OR char_length(p_key) > 100 OR p_key !~ '^nxk_[A-Za-z0-9_-]{40,}$' THEN
    RAISE EXCEPTION 'valid api key required' USING ERRCODE = '28000';
  END IF;
  IF p_scopes IS NULL OR cardinality(p_scopes) < 1 THEN
    RAISE EXCEPTION 'valid api key required' USING ERRCODE = '28000';
  END IF;
  v_hash := encode(sha256(convert_to(p_key, 'UTF8')), 'hex');
  SELECT k.workspace_id, k.created_by INTO v_workspace_id, v_user_id
  FROM public.workspace_api_keys AS k
  JOIN public.workspace_members AS wm
    ON wm.workspace_id = k.workspace_id
   AND wm.user_id = k.created_by
  WHERE k.key_hash = v_hash
    AND k.revoked_at IS NULL
    AND k.scopes && p_scopes
    AND wm.role IN ('owner','admin','editor');
  IF v_workspace_id IS NULL OR v_user_id IS NULL THEN
    RAISE EXCEPTION 'valid api key required' USING ERRCODE = '28000';
  END IF;
  UPDATE public.workspace_api_keys
     SET last_used_at = now()
   WHERE key_hash = v_hash;
  RETURN QUERY SELECT v_workspace_id, v_user_id;
END;
$function$;

REVOKE ALL ON FUNCTION private.resolve_workspace_api_key_context(text, text[]) FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION public.naver_blog_manifest_by_api_key(
  p_key text,
  p_channel text DEFAULT 'naver_blog',
  p_limit integer DEFAULT 20
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_workspace_id text;
  v_user_id uuid;
  v_channel text := lower(btrim(coalesce(p_channel, '')));
  v_limit integer := greatest(1, least(coalesce(p_limit, 20), 100));
  v_items jsonb;
BEGIN
  IF v_channel = '' THEN
    v_channel := 'naver_blog';
  END IF;
  IF v_channel !~ '^[a-z0-9][a-z0-9_-]{0,39}$' THEN
    RAISE EXCEPTION 'channel is invalid' USING ERRCODE = '22023';
  END IF;
  SELECT c.workspace_id, c.user_id INTO v_workspace_id, v_user_id
  FROM private.resolve_workspace_api_key_context(p_key, ARRAY['publish','coupang']) AS c;
  SELECT coalesce(jsonb_agg(jsonb_build_object(
      'post_id', d.post_id,
      'channel', d.channel,
      'title', d.title,
      'body_lines', d.body_lines,
      'markdown', d.markdown,
      'html', d.html,
      'images', d.images,
      'tags', d.tags,
      'status', d.status,
      'created_at', d.created_at,
      'updated_at', d.updated_at
    ) ORDER BY d.created_at ASC, d.post_id ASC), '[]'::jsonb)
  INTO v_items
  FROM (
    SELECT *
    FROM public.naver_blog_drafts
    WHERE workspace_id = v_workspace_id
      AND channel = v_channel
      AND status IN ('pending','queued','ready','draft','approved')
    ORDER BY created_at ASC, post_id ASC
    LIMIT v_limit
  ) AS d;
  RETURN jsonb_build_object('workspace_id', v_workspace_id, 'channel', v_channel, 'items', v_items);
END;
$function$;

REVOKE ALL ON FUNCTION public.naver_blog_manifest_by_api_key(text, text, integer) FROM PUBLIC, authenticated;
GRANT EXECUTE ON FUNCTION public.naver_blog_manifest_by_api_key(text, text, integer) TO anon;

CREATE OR REPLACE FUNCTION public.publish_report_create_by_api_key(
  p_key text,
  p_post_id text,
  p_channel text DEFAULT 'naver_blog',
  p_status text DEFAULT 'draft_saved',
  p_title text DEFAULT '',
  p_editor_url text DEFAULT '',
  p_saved_at timestamptz DEFAULT now(),
  p_error text DEFAULT ''
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_workspace_id text;
  v_user_id uuid;
  v_channel text := lower(btrim(coalesce(p_channel, '')));
  v_status text := lower(btrim(coalesce(p_status, '')));
  v_post_id text := btrim(coalesce(p_post_id, ''));
  v_title text := left(btrim(coalesce(p_title, '')), 300);
  v_editor_url text := btrim(coalesce(p_editor_url, ''));
  v_error text := left(btrim(coalesce(p_error, '')), 1000);
  v_saved_at timestamptz := coalesce(p_saved_at, now());
  v_report public.publish_reports%ROWTYPE;
BEGIN
  IF v_channel = '' THEN
    v_channel := 'naver_blog';
  END IF;
  IF v_channel !~ '^[a-z0-9][a-z0-9_-]{0,39}$' THEN
    RAISE EXCEPTION 'channel is invalid' USING ERRCODE = '22023';
  END IF;
  IF v_status NOT IN ('draft_saved','published','failed') THEN
    RAISE EXCEPTION 'publish report status is invalid' USING ERRCODE = '22023';
  END IF;
  IF char_length(v_post_id) NOT BETWEEN 1 AND 200 THEN
    RAISE EXCEPTION 'post_id is invalid' USING ERRCODE = '22023';
  END IF;
  IF v_editor_url <> '' AND (
      char_length(v_editor_url) > 2048
      OR v_editor_url ~ '[[:space:]]'
      OR position(chr(92) in v_editor_url) > 0
      OR v_editor_url !~ '^https?://'
  ) THEN
    RAISE EXCEPTION 'editor_url must be an http(s) URL' USING ERRCODE = '22023';
  END IF;
  IF v_saved_at > now() + interval '1 day' THEN
    RAISE EXCEPTION 'saved_at is invalid' USING ERRCODE = '22023';
  END IF;

  SELECT c.workspace_id, c.user_id INTO v_workspace_id, v_user_id
  FROM private.resolve_workspace_api_key_context(p_key, ARRAY['publish','coupang']) AS c;

  INSERT INTO public.publish_reports (
    workspace_id, user_id, post_id, channel, status, title, editor_url, saved_at, error
  ) VALUES (
    v_workspace_id, v_user_id, v_post_id, v_channel, v_status, v_title, v_editor_url, v_saved_at, v_error
  )
  RETURNING * INTO v_report;

  UPDATE public.naver_blog_drafts
     SET status = v_status, updated_at = now()
   WHERE workspace_id = v_workspace_id
     AND post_id = v_post_id
     AND channel = v_channel;

  RETURN jsonb_build_object(
    'workspace_id', v_workspace_id,
    'item', jsonb_build_object(
      'report_id', v_report.report_id,
      'post_id', v_report.post_id,
      'channel', v_report.channel,
      'status', v_report.status,
      'title', v_report.title,
      'editor_url', v_report.editor_url,
      'saved_at', v_report.saved_at,
      'error', v_report.error,
      'created_at', v_report.created_at
    )
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.publish_report_create_by_api_key(text, text, text, text, text, text, timestamptz, text) FROM PUBLIC, authenticated;
GRANT EXECUTE ON FUNCTION public.publish_report_create_by_api_key(text, text, text, text, text, text, timestamptz, text) TO anon;

CREATE OR REPLACE FUNCTION public.publish_reports_by_api_key(
  p_key text,
  p_channel text DEFAULT '',
  p_limit integer DEFAULT 50
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_workspace_id text;
  v_user_id uuid;
  v_channel text := lower(btrim(coalesce(p_channel, '')));
  v_limit integer := greatest(1, least(coalesce(p_limit, 200), 500));
  v_rows jsonb;
BEGIN
  IF v_channel <> '' AND v_channel !~ '^[a-z0-9][a-z0-9_-]{0,39}$' THEN
    RAISE EXCEPTION 'channel is invalid' USING ERRCODE = '22023';
  END IF;
  SELECT c.workspace_id, c.user_id INTO v_workspace_id, v_user_id
  FROM private.resolve_workspace_api_key_context(p_key, ARRAY['publish','coupang']) AS c;
  SELECT coalesce(jsonb_agg(jsonb_build_object(
      'report_id', r.report_id,
      'post_id', r.post_id,
      'channel', r.channel,
      'status', r.status,
      'title', r.title,
      'editor_url', r.editor_url,
      'saved_at', r.saved_at,
      'error', r.error,
      'created_at', r.created_at
    ) ORDER BY r.saved_at DESC, r.created_at DESC, r.report_id DESC), '[]'::jsonb)
  INTO v_rows
  FROM (
    SELECT *
    FROM public.publish_reports
    WHERE workspace_id = v_workspace_id
      AND (v_channel = '' OR channel = v_channel)
    ORDER BY saved_at DESC, created_at DESC, report_id DESC
    LIMIT 500
  ) AS r;
  RETURN jsonb_build_object('workspace_id', v_workspace_id, 'channel', v_channel, 'limit', v_limit, 'items', v_rows);
END;
$function$;

REVOKE ALL ON FUNCTION public.publish_reports_by_api_key(text, text, integer) FROM PUBLIC, authenticated;
GRANT EXECUTE ON FUNCTION public.publish_reports_by_api_key(text, text, integer) TO anon;
