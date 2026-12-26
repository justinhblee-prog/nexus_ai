-- NEXUS all-channel publish records: category, coupang_links, published_at.
-- Repository-only until separately approved for live application.
-- Existing migrations/tables/RPCs are extended, not recreated.

ALTER TABLE public.publish_reports
  ADD COLUMN IF NOT EXISTS category text NOT NULL DEFAULT '',
  ADD COLUMN IF NOT EXISTS coupang_links jsonb NOT NULL DEFAULT '[]'::jsonb,
  ADD COLUMN IF NOT EXISTS published_at timestamptz;

ALTER TABLE public.publish_reports
  DROP CONSTRAINT IF EXISTS publish_reports_category_check,
  DROP CONSTRAINT IF EXISTS publish_reports_coupang_links_check;
ALTER TABLE public.publish_reports
  ADD CONSTRAINT publish_reports_category_check CHECK (char_length(category) <= 120),
  ADD CONSTRAINT publish_reports_coupang_links_check
    CHECK (jsonb_typeof(coupang_links) = 'array' AND jsonb_array_length(coupang_links) <= 50);

UPDATE public.publish_reports SET published_at = saved_at WHERE published_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_publish_reports_channel_published
  ON public.publish_reports (workspace_id, channel, published_at DESC);

-- Extend the X-Api-Key create RPC with the new fields (old 8-arg form dropped).
DROP FUNCTION IF EXISTS public.publish_report_create_by_api_key(text, text, text, text, text, text, timestamptz, text);

CREATE OR REPLACE FUNCTION public.publish_report_create_by_api_key(
  p_key text,
  p_post_id text,
  p_channel text DEFAULT 'naver_blog',
  p_status text DEFAULT 'draft_saved',
  p_title text DEFAULT '',
  p_editor_url text DEFAULT '',
  p_saved_at timestamptz DEFAULT now(),
  p_error text DEFAULT '',
  p_category text DEFAULT '',
  p_coupang_links jsonb DEFAULT '[]'::jsonb,
  p_published_at timestamptz DEFAULT NULL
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
  v_category text := left(btrim(coalesce(p_category, '')), 120);
  v_links jsonb := coalesce(p_coupang_links, '[]'::jsonb);
  v_published_at timestamptz := coalesce(p_published_at, v_saved_at);
  v_report public.publish_reports%ROWTYPE;
BEGIN
  IF v_channel = '' THEN v_channel := 'naver_blog'; END IF;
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
  IF jsonb_typeof(v_links) <> 'array' OR jsonb_array_length(v_links) > 50 THEN
    RAISE EXCEPTION 'coupang_links is invalid' USING ERRCODE = '22023';
  END IF;
  IF v_saved_at > now() + interval '1 day' OR v_published_at > now() + interval '1 day' THEN
    RAISE EXCEPTION 'saved_at is invalid' USING ERRCODE = '22023';
  END IF;

  SELECT c.workspace_id, c.user_id INTO v_workspace_id, v_user_id
  FROM private.resolve_workspace_api_key_context(p_key, ARRAY['publish','coupang']) AS c;

  INSERT INTO public.publish_reports (
    workspace_id, user_id, post_id, channel, status, title, editor_url, saved_at, error,
    category, coupang_links, published_at
  ) VALUES (
    v_workspace_id, v_user_id, v_post_id, v_channel, v_status, v_title, v_editor_url,
    v_saved_at, v_error, v_category, v_links, v_published_at
  )
  RETURNING * INTO v_report;

  UPDATE public.naver_blog_drafts
     SET status = v_status, updated_at = now()
   WHERE workspace_id = v_workspace_id AND post_id = v_post_id AND channel = v_channel;

  RETURN jsonb_build_object(
    'workspace_id', v_workspace_id,
    'item', jsonb_build_object(
      'report_id', v_report.report_id, 'post_id', v_report.post_id,
      'channel', v_report.channel, 'platform', v_report.channel,
      'status', v_report.status, 'title', v_report.title,
      'editor_url', v_report.editor_url, 'url', v_report.editor_url,
      'saved_at', v_report.saved_at, 'published_at', v_report.published_at,
      'category', v_report.category, 'coupang_links', v_report.coupang_links,
      'error', v_report.error, 'created_at', v_report.created_at
    )
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.publish_report_create_by_api_key(text, text, text, text, text, text, timestamptz, text, text, jsonb, timestamptz) FROM PUBLIC, authenticated;
GRANT EXECUTE ON FUNCTION public.publish_report_create_by_api_key(text, text, text, text, text, text, timestamptz, text, text, jsonb, timestamptz) TO anon;

-- List RPC returns the new fields too.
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
  v_channel text := lower(btrim(coalesce(p_channel, '')));
  v_limit integer := greatest(1, least(coalesce(p_limit, 200), 500));
  v_rows jsonb;
BEGIN
  IF v_channel <> '' AND v_channel !~ '^[a-z0-9][a-z0-9_-]{0,39}$' THEN
    RAISE EXCEPTION 'channel is invalid' USING ERRCODE = '22023';
  END IF;
  SELECT c.workspace_id INTO v_workspace_id
  FROM private.resolve_workspace_api_key_context(p_key, ARRAY['publish','coupang']) AS c;
  SELECT coalesce(jsonb_agg(jsonb_build_object(
      'report_id', r.report_id, 'post_id', r.post_id,
      'channel', r.channel, 'platform', r.channel,
      'status', r.status, 'title', r.title,
      'editor_url', r.editor_url, 'url', r.editor_url,
      'saved_at', r.saved_at, 'published_at', r.published_at,
      'category', r.category, 'coupang_links', r.coupang_links,
      'error', r.error, 'created_at', r.created_at
    ) ORDER BY r.saved_at DESC, r.created_at DESC, r.report_id DESC), '[]'::jsonb)
  INTO v_rows
  FROM (
    SELECT * FROM public.publish_reports
    WHERE workspace_id = v_workspace_id AND (v_channel = '' OR channel = v_channel)
    ORDER BY saved_at DESC, created_at DESC, report_id DESC LIMIT 500
  ) AS r;
  RETURN jsonb_build_object('workspace_id', v_workspace_id, 'channel', v_channel, 'limit', v_limit, 'items', v_rows);
END;
$function$;

REVOKE ALL ON FUNCTION public.publish_reports_by_api_key(text, text, integer) FROM PUBLIC, authenticated;
GRANT EXECUTE ON FUNCTION public.publish_reports_by_api_key(text, text, integer) TO anon;
