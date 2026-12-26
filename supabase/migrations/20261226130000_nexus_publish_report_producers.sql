-- NEXUS publish-report producers: honest statuses + server-side validation.
-- Stacked on 20261226120000 (all-channel publish_reports). Repository-only
-- until separately approved for live application; apply after that migration.
--
-- New statuses distinguish non-public outcomes from publication:
--   uploaded_private  YouTube private upload (human publishes separately)
--   inbox_delivered   TikTok creator inbox (creator posts separately)
-- A 'published' (or 'uploaded_private') record must carry its URL, and the
-- channel must be one of the six dashboard channels.

ALTER TABLE public.publish_reports
  DROP CONSTRAINT IF EXISTS publish_reports_status_check,
  DROP CONSTRAINT IF EXISTS publish_reports_channel_check,
  DROP CONSTRAINT IF EXISTS publish_reports_published_url_check;
ALTER TABLE public.publish_reports
  ADD CONSTRAINT publish_reports_status_check
    CHECK (status IN ('draft_saved','published','uploaded_private','inbox_delivered','failed')),
  -- NOT VALID: historical rows may predate the whitelist/URL rule; new and
  -- updated rows are still enforced. Validate after cleaning old rows.
  ADD CONSTRAINT publish_reports_channel_check
    CHECK (channel IN ('tistory','naver_blog','youtube','tiktok','instagram','threads')) NOT VALID,
  ADD CONSTRAINT publish_reports_published_url_check
    CHECK (status NOT IN ('published','uploaded_private') OR editor_url <> '') NOT VALID;

-- X-Api-Key create RPC: same validation, plus done Coupang links propagate
-- into the record when the caller sent none (draft id is the post id or the
-- part before ':<channel>').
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
  IF v_channel NOT IN ('tistory','naver_blog','youtube','tiktok','instagram','threads') THEN
    RAISE EXCEPTION 'channel is invalid' USING ERRCODE = '22023';
  END IF;
  IF v_status NOT IN ('draft_saved','published','uploaded_private','inbox_delivered','failed') THEN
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
  IF v_status IN ('published','uploaded_private') AND v_editor_url = '' THEN
    RAISE EXCEPTION 'url is required for published reports' USING ERRCODE = '22023';
  END IF;
  IF jsonb_typeof(v_links) <> 'array' OR jsonb_array_length(v_links) > 50 THEN
    RAISE EXCEPTION 'coupang_links is invalid' USING ERRCODE = '22023';
  END IF;
  IF v_saved_at > now() + interval '1 day' OR v_published_at > now() + interval '1 day' THEN
    RAISE EXCEPTION 'saved_at is invalid' USING ERRCODE = '22023';
  END IF;

  SELECT c.workspace_id, c.user_id INTO v_workspace_id, v_user_id
  FROM private.resolve_workspace_api_key_context(p_key, ARRAY['publish','coupang']) AS c;

  IF jsonb_array_length(v_links) = 0 THEN
    SELECT coalesce(jsonb_agg(r.short_url ORDER BY r.slot_index), '[]'::jsonb)
      INTO v_links
      FROM public.coupang_link_requests AS r
     WHERE r.workspace_id = v_workspace_id
       AND r.status = 'done'
       AND r.short_url <> ''
       AND r.draft_id IN (v_post_id, split_part(v_post_id, ':', 1));
  END IF;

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
   WHERE workspace_id = v_workspace_id AND post_id = v_post_id AND channel = v_channel
     AND v_status IN ('draft_saved','published','failed');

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
