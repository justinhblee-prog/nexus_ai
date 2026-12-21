-- NEXUS Coupang Partners link queue + external watcher API keys (X-Api-Key)
--
-- The JTRENDS block editor queues {{LINK_n}} purchase-button search keywords in
-- coupang_link_requests. The home-PC Coupang bot reads pending keywords from
--   GET  /api/coupang-targets?status=pending
-- and reports each issued link.coupang.com short_url to
--   POST /api/coupang-links
-- The report fills the matching CTA slot of blog_editor_docs and replaces the
-- {{LINK_n}} placeholder in naver_blog_drafts (body_lines / markdown / html).
--
-- External watchers and assistants authenticate with a workspace-scoped API key
-- (X-Api-Key: nxk_...). Only its SHA-256 hash is stored in workspace_api_keys;
-- the two public RPCs below resolve the key inside SECURITY DEFINER functions
-- scoped to one workspace, so the publishable key alone reaches no table.
--
-- Repository-only until separately approved for live application.

ALTER TABLE public.naver_blog_drafts
  ADD COLUMN IF NOT EXISTS html text NOT NULL DEFAULT '';

CREATE TABLE IF NOT EXISTS public.coupang_link_requests (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL
    REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  user_id uuid NOT NULL
    REFERENCES auth.users(id) ON DELETE CASCADE,
  draft_id text NOT NULL
    CHECK (char_length(draft_id) BETWEEN 1 AND 200 AND draft_id ~ '^[A-Za-z0-9._:-]+$'),
  slot_index integer NOT NULL CHECK (slot_index BETWEEN 1 AND 50),
  keyword text NOT NULL
    CHECK (char_length(btrim(keyword)) BETWEEN 1 AND 120),
  product_name text NOT NULL DEFAULT ''
    CHECK (char_length(product_name) <= 200),
  short_url text NOT NULL DEFAULT ''
    CHECK (
      short_url = ''
      OR (
        char_length(short_url) <= 500
        AND position(chr(92) in short_url) = 0
        AND short_url ~ '^https://link\.coupang\.com/'
      )
    ),
  status text NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending','done','failed')),
  error text NOT NULL DEFAULT ''
    CHECK (char_length(error) <= 1000),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, draft_id, slot_index)
);

CREATE INDEX IF NOT EXISTS idx_coupang_link_requests_status
  ON public.coupang_link_requests (workspace_id, status, created_at);
CREATE INDEX IF NOT EXISTS idx_coupang_link_requests_draft
  ON public.coupang_link_requests (workspace_id, draft_id, slot_index);

ALTER TABLE public.coupang_link_requests ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.coupang_link_requests FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.coupang_link_requests TO authenticated;

DROP POLICY IF EXISTS coupang_link_requests_member_read ON public.coupang_link_requests;
CREATE POLICY coupang_link_requests_member_read
  ON public.coupang_link_requests FOR SELECT TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor','viewer']));

DROP POLICY IF EXISTS coupang_link_requests_editor_insert ON public.coupang_link_requests;
CREATE POLICY coupang_link_requests_editor_insert
  ON public.coupang_link_requests FOR INSERT TO authenticated
  WITH CHECK (
    user_id = (SELECT auth.uid())
    AND private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor'])
  );

DROP POLICY IF EXISTS coupang_link_requests_editor_update ON public.coupang_link_requests;
CREATE POLICY coupang_link_requests_editor_update
  ON public.coupang_link_requests FOR UPDATE TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor']))
  WITH CHECK (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor']));

DROP POLICY IF EXISTS coupang_link_requests_editor_delete ON public.coupang_link_requests;
CREATE POLICY coupang_link_requests_editor_delete
  ON public.coupang_link_requests FOR DELETE TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor']));

CREATE TABLE IF NOT EXISTS public.workspace_api_keys (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL
    REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  name text NOT NULL
    CHECK (char_length(btrim(name)) BETWEEN 1 AND 60),
  key_prefix text NOT NULL
    CHECK (char_length(key_prefix) BETWEEN 8 AND 16),
  key_hash text NOT NULL UNIQUE
    CHECK (key_hash ~ '^[0-9a-f]{64}$'),
  scopes text[] NOT NULL DEFAULT ARRAY['coupang']::text[]
    CHECK (cardinality(scopes) BETWEEN 1 AND 8 AND scopes <@ ARRAY['coupang']::text[]),
  created_by uuid NOT NULL
    REFERENCES auth.users(id) ON DELETE CASCADE,
  created_at timestamptz NOT NULL DEFAULT now(),
  last_used_at timestamptz,
  revoked_at timestamptz
);

CREATE INDEX IF NOT EXISTS idx_workspace_api_keys_workspace
  ON public.workspace_api_keys (workspace_id, created_at DESC);

ALTER TABLE public.workspace_api_keys ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.workspace_api_keys FROM PUBLIC, anon, authenticated;
GRANT SELECT (id, workspace_id, name, key_prefix, scopes, created_by, created_at, last_used_at, revoked_at)
  ON TABLE public.workspace_api_keys TO authenticated;
GRANT INSERT (workspace_id, name, key_prefix, key_hash, scopes, created_by)
  ON TABLE public.workspace_api_keys TO authenticated;
GRANT UPDATE (revoked_at)
  ON TABLE public.workspace_api_keys TO authenticated;

DROP POLICY IF EXISTS workspace_api_keys_admin_read ON public.workspace_api_keys;
CREATE POLICY workspace_api_keys_admin_read
  ON public.workspace_api_keys FOR SELECT TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin']));

DROP POLICY IF EXISTS workspace_api_keys_admin_insert ON public.workspace_api_keys;
CREATE POLICY workspace_api_keys_admin_insert
  ON public.workspace_api_keys FOR INSERT TO authenticated
  WITH CHECK (
    created_by = (SELECT auth.uid())
    AND private.has_workspace_role(workspace_id, ARRAY['owner','admin'])
  );

DROP POLICY IF EXISTS workspace_api_keys_admin_update ON public.workspace_api_keys;
CREATE POLICY workspace_api_keys_admin_update
  ON public.workspace_api_keys FOR UPDATE TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin']))
  WITH CHECK (private.has_workspace_role(workspace_id, ARRAY['owner','admin']));

CREATE OR REPLACE FUNCTION private.resolve_workspace_api_key(
  p_key text,
  p_scope text
)
RETURNS text
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_hash text;
  v_workspace_id text;
BEGIN
  IF p_key IS NULL OR char_length(p_key) > 100 OR p_key !~ '^nxk_[A-Za-z0-9_-]{40,}$' THEN
    RAISE EXCEPTION 'valid api key required' USING ERRCODE = '28000';
  END IF;
  v_hash := encode(sha256(convert_to(p_key, 'UTF8')), 'hex');
  SELECT k.workspace_id INTO v_workspace_id
  FROM public.workspace_api_keys AS k
  JOIN public.workspace_members AS wm
    ON wm.workspace_id = k.workspace_id
   AND wm.user_id = k.created_by
  WHERE k.key_hash = v_hash
    AND k.revoked_at IS NULL
    AND p_scope = ANY (k.scopes)
    AND wm.role IN ('owner','admin','editor');
  IF v_workspace_id IS NULL THEN
    RAISE EXCEPTION 'valid api key required' USING ERRCODE = '28000';
  END IF;
  UPDATE public.workspace_api_keys
     SET last_used_at = now()
   WHERE key_hash = v_hash;
  RETURN v_workspace_id;
END;
$function$;

REVOKE ALL ON FUNCTION private.resolve_workspace_api_key(text, text) FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION public.coupang_targets_by_api_key(
  p_key text,
  p_status text DEFAULT 'pending',
  p_limit integer DEFAULT 20
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_workspace_id text;
  v_status text := lower(coalesce(p_status, 'pending'));
  v_limit integer := greatest(1, least(coalesce(p_limit, 20), 100));
  v_items jsonb;
BEGIN
  IF v_status NOT IN ('pending','done','failed') THEN
    RAISE EXCEPTION 'coupang link status is invalid' USING ERRCODE = '22023';
  END IF;
  v_workspace_id := private.resolve_workspace_api_key(p_key, 'coupang');
  SELECT coalesce(jsonb_agg(jsonb_build_object(
      'id', r.id,
      'draft_id', r.draft_id,
      'slot_index', r.slot_index,
      'keyword', r.keyword,
      'product_name', r.product_name,
      'short_url', r.short_url,
      'status', r.status,
      'error', r.error,
      'created_at', r.created_at,
      'updated_at', r.updated_at
    ) ORDER BY r.created_at ASC, r.slot_index ASC), '[]'::jsonb)
  INTO v_items
  FROM (
    SELECT *
    FROM public.coupang_link_requests
    WHERE workspace_id = v_workspace_id AND status = v_status
    ORDER BY created_at ASC, slot_index ASC
    LIMIT v_limit
  ) AS r;
  RETURN jsonb_build_object('workspace_id', v_workspace_id, 'status', v_status, 'items', v_items);
END;
$function$;

REVOKE ALL ON FUNCTION public.coupang_targets_by_api_key(text, text, integer) FROM PUBLIC, authenticated;
GRANT EXECUTE ON FUNCTION public.coupang_targets_by_api_key(text, text, integer) TO anon;

CREATE OR REPLACE FUNCTION public.coupang_link_report_by_api_key(
  p_key text,
  p_short_url text,
  p_status text,
  p_id uuid DEFAULT NULL,
  p_draft_id text DEFAULT NULL,
  p_slot_index integer DEFAULT NULL,
  p_error text DEFAULT ''
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_workspace_id text;
  v_status text := lower(coalesce(p_status, 'done'));
  v_url text := btrim(coalesce(p_short_url, ''));
  v_error text := left(btrim(coalesce(p_error, '')), 1000);
  v_request public.coupang_link_requests%ROWTYPE;
  v_editor_count integer := 0;
  v_draft_count integer := 0;
  v_slot integer;
  v_draft_id text;
  v_pattern text;
  v_doc record;
  v_draft record;
  v_blocks jsonb;
  v_body jsonb;
  v_markdown text;
  v_html text;
BEGIN
  IF v_status NOT IN ('pending','done','failed') THEN
    RAISE EXCEPTION 'coupang link status is invalid' USING ERRCODE = '22023';
  END IF;
  IF v_status = 'done' AND v_url = '' THEN
    RAISE EXCEPTION 'short_url is required when status is done' USING ERRCODE = '22023';
  END IF;
  IF v_url <> '' AND (
      char_length(v_url) > 500
      OR position(chr(92) in v_url) > 0
      OR v_url ~ '[[:space:]]'
      OR v_url !~ '^https://link\.coupang\.com/'
  ) THEN
    RAISE EXCEPTION 'short_url must be a link.coupang.com URL' USING ERRCODE = '22023';
  END IF;

  v_workspace_id := private.resolve_workspace_api_key(p_key, 'coupang');

  IF p_id IS NOT NULL THEN
    SELECT * INTO v_request
    FROM public.coupang_link_requests
    WHERE workspace_id = v_workspace_id AND id = p_id
    FOR UPDATE;
  ELSIF p_draft_id IS NOT NULL AND p_draft_id <> '' AND p_slot_index IS NOT NULL THEN
    SELECT * INTO v_request
    FROM public.coupang_link_requests
    WHERE workspace_id = v_workspace_id
      AND draft_id = p_draft_id
      AND slot_index = p_slot_index
    FOR UPDATE;
  ELSE
    RAISE EXCEPTION 'id or draft_id and slot_index are required' USING ERRCODE = '22023';
  END IF;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'coupang link request not found' USING ERRCODE = 'P0002';
  END IF;

  UPDATE public.coupang_link_requests
     SET short_url = v_url,
         status = v_status,
         error = v_error,
         updated_at = now()
   WHERE id = v_request.id;

  v_slot := v_request.slot_index;
  v_draft_id := v_request.draft_id;

  IF v_status = 'done' AND v_url <> '' THEN
    FOR v_doc IN
      SELECT doc_key, blocks
      FROM public.blog_editor_docs
      WHERE workspace_id = v_workspace_id AND doc_key = v_draft_id
      FOR UPDATE
    LOOP
      IF jsonb_typeof(v_doc.blocks) = 'array' THEN
        SELECT coalesce(jsonb_agg(
          CASE
            WHEN jsonb_typeof(entry.blk) = 'object'
             AND entry.blk->>'type' = 'cta'
             AND regexp_replace(coalesce(entry.blk->>'slot', ''), '^\s*(LINK_)?', '', 'i') = v_slot::text
            THEN jsonb_set(entry.blk, '{url}', to_jsonb(v_url), true)
            ELSE entry.blk
          END
        ), '[]'::jsonb)
        INTO v_blocks
        FROM jsonb_array_elements(v_doc.blocks) AS entry(blk);

        IF v_blocks IS DISTINCT FROM v_doc.blocks THEN
          UPDATE public.blog_editor_docs
             SET blocks = v_blocks,
                 updated_by = v_request.user_id,
                 updated_at = now()
           WHERE workspace_id = v_workspace_id AND doc_key = v_doc.doc_key;
          v_editor_count := v_editor_count + 1;
        END IF;
      END IF;
    END LOOP;

    v_pattern := '\{\{\s*LINK_' || v_slot::text || '\s*\}\}';
    FOR v_draft IN
      SELECT post_id, body_lines, markdown, html
      FROM public.naver_blog_drafts
      WHERE workspace_id = v_workspace_id
        AND post_id IN (v_draft_id, v_draft_id || ':naver_blog', v_draft_id || ':tistory')
      FOR UPDATE
    LOOP
      IF jsonb_typeof(v_draft.body_lines) = 'array' THEN
        SELECT coalesce(jsonb_agg(to_jsonb(regexp_replace(entry.line, v_pattern, v_url, 'g'))), '[]'::jsonb)
        INTO v_body
        FROM jsonb_array_elements_text(v_draft.body_lines) AS entry(line);
      ELSE
        v_body := '[]'::jsonb;
      END IF;
      v_markdown := regexp_replace(coalesce(v_draft.markdown, ''), v_pattern, v_url, 'g');
      v_html := regexp_replace(coalesce(v_draft.html, ''), v_pattern, v_url, 'g');
      IF v_body IS DISTINCT FROM v_draft.body_lines
         OR v_markdown IS DISTINCT FROM coalesce(v_draft.markdown, '')
         OR v_html IS DISTINCT FROM coalesce(v_draft.html, '') THEN
        UPDATE public.naver_blog_drafts
           SET body_lines = v_body,
               markdown = v_markdown,
               html = v_html,
               updated_at = now()
         WHERE workspace_id = v_workspace_id AND post_id = v_draft.post_id;
        v_draft_count := v_draft_count + 1;
      END IF;
    END LOOP;
  END IF;

  RETURN jsonb_build_object(
    'workspace_id', v_workspace_id,
    'item', jsonb_build_object(
      'id', v_request.id,
      'draft_id', v_request.draft_id,
      'slot_index', v_request.slot_index,
      'keyword', v_request.keyword,
      'product_name', v_request.product_name,
      'short_url', v_url,
      'status', v_status,
      'error', v_error,
      'created_at', v_request.created_at,
      'updated_at', now()
    ),
    'applied', jsonb_build_object('editor_docs', v_editor_count, 'publish_drafts', v_draft_count)
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.coupang_link_report_by_api_key(text, text, text, uuid, text, integer, text) FROM PUBLIC, authenticated;
GRANT EXECUTE ON FUNCTION public.coupang_link_report_by_api_key(text, text, text, uuid, text, integer, text) TO anon;
