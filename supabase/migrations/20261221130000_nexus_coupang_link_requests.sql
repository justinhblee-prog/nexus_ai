-- NEXUS Coupang Partners link auto-fill + JTRENDS blog export (02 제작 / 03 승인)
--
-- coupang_link_requests: one row per (draft, {{LINK_n}} slot) with the product search
-- keyword. The home-PC Coupang bot reads pending rows (GET /api/coupang-targets) and
-- returns the issued link.coupang.com short URL (POST /api/coupang-links); the API then
-- fills {{LINK_n}} in the linked blog editor draft and publish-queue drafts.
-- naver_blog_drafts.html: the inline-styled JTRENDS HTML for Tistory's HTML mode.
-- Workspace-scoped with member-read / editor-write RLS.

CREATE TABLE IF NOT EXISTS public.coupang_link_requests (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL
    REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  user_id uuid NOT NULL
    REFERENCES auth.users(id) ON DELETE CASCADE,
  draft_id text NOT NULL
    CHECK (char_length(draft_id) BETWEEN 1 AND 200 AND draft_id ~ '^[A-Za-z0-9._:-]+$'),
  slot_index integer NOT NULL
    CHECK (slot_index BETWEEN 1 AND 50),
  keyword text NOT NULL
    CHECK (char_length(btrim(keyword)) BETWEEN 1 AND 120),
  product_name text NOT NULL DEFAULT ''
    CHECK (char_length(product_name) <= 200),
  short_url text NOT NULL DEFAULT ''
    CHECK (short_url = '' OR (char_length(short_url) <= 2048 AND short_url ~ '^https://link\.coupang\.com/')),
  status text NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending','done','failed')),
  error text NOT NULL DEFAULT ''
    CHECK (char_length(error) <= 500),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, draft_id, slot_index)
);

CREATE INDEX IF NOT EXISTS idx_coupang_link_requests_status
  ON public.coupang_link_requests (workspace_id, status, created_at);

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

ALTER TABLE public.naver_blog_drafts
  ADD COLUMN IF NOT EXISTS html text NOT NULL DEFAULT ''
    CHECK (char_length(html) <= 300000);

-- ---------------------------------------------------------------------------
-- Workspace API keys for external watchers / assistants (X-Api-Key).
-- Owners/admins issue a key in Settings; only its SHA-256 hash is stored and the
-- plain key is shown once. The hosted API has no service-role key, so a keyed
-- request reaches the data only through the two SECURITY DEFINER functions below,
-- which resolve the key to exactly one workspace and only touch Coupang link rows
-- and the {{LINK_n}} slots of that workspace's drafts. A key stops working when it
-- is revoked or when the member who issued it is no longer owner/admin/editor.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.workspace_api_keys (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL
    REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  name text NOT NULL
    CHECK (char_length(btrim(name)) BETWEEN 1 AND 60),
  key_prefix text NOT NULL
    CHECK (key_prefix ~ '^nxk_[A-Za-z0-9_-]{4,12}$'),
  key_hash text NOT NULL UNIQUE
    CHECK (key_hash ~ '^[0-9a-f]{64}$'),
  scopes text[] NOT NULL DEFAULT ARRAY['coupang']::text[]
    CHECK (scopes <@ ARRAY['coupang']::text[] AND cardinality(scopes) >= 1),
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
-- key_hash is never readable through the API.
GRANT SELECT (id, workspace_id, name, key_prefix, scopes, created_by, created_at, last_used_at, revoked_at)
  ON TABLE public.workspace_api_keys TO authenticated;
GRANT INSERT (workspace_id, name, key_prefix, key_hash, scopes, created_by)
  ON TABLE public.workspace_api_keys TO authenticated;
GRANT UPDATE (revoked_at) ON TABLE public.workspace_api_keys TO authenticated;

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

DROP POLICY IF EXISTS workspace_api_keys_admin_revoke ON public.workspace_api_keys;
CREATE POLICY workspace_api_keys_admin_revoke
  ON public.workspace_api_keys FOR UPDATE TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin']))
  WITH CHECK (private.has_workspace_role(workspace_id, ARRAY['owner','admin']));

CREATE OR REPLACE FUNCTION private.resolve_workspace_api_key(p_key text, p_scope text)
RETURNS TABLE (workspace_id text, created_by uuid)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_id uuid;
BEGIN
  IF p_key IS NULL OR p_key !~ '^nxk_[A-Za-z0-9_-]{20,100}$' THEN
    RAISE EXCEPTION 'invalid api key' USING ERRCODE = '28000';
  END IF;
  SELECT k.id, k.workspace_id, k.created_by INTO v_id, workspace_id, created_by
  FROM public.workspace_api_keys AS k
  JOIN public.workspace_members AS wm
    ON wm.workspace_id = k.workspace_id AND wm.user_id = k.created_by
   AND wm.role IN ('owner','admin','editor')
  WHERE k.key_hash = encode(sha256(convert_to(p_key, 'UTF8')), 'hex')
    AND k.revoked_at IS NULL
    AND p_scope = ANY (k.scopes)
  LIMIT 1;
  IF v_id IS NULL THEN
    RAISE EXCEPTION 'invalid api key' USING ERRCODE = '28000';
  END IF;
  UPDATE public.workspace_api_keys SET last_used_at = now()
   WHERE id = v_id AND (last_used_at IS NULL OR last_used_at < now() - interval '1 minute');
  RETURN NEXT;
END;
$function$;

REVOKE ALL ON FUNCTION private.resolve_workspace_api_key(text, text) FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION public.coupang_targets_by_api_key(p_key text, p_status text DEFAULT 'pending', p_limit integer DEFAULT 50)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_ws text;
  v_items jsonb;
BEGIN
  SELECT r.workspace_id INTO v_ws FROM private.resolve_workspace_api_key(p_key, 'coupang') AS r;
  IF p_status NOT IN ('pending','done','failed','all') THEN
    RAISE EXCEPTION 'status must be pending, done, failed or all' USING ERRCODE = '22023';
  END IF;
  IF p_limit IS NULL OR p_limit < 1 OR p_limit > 100 THEN
    RAISE EXCEPTION 'limit must be between 1 and 100' USING ERRCODE = '22023';
  END IF;
  SELECT coalesce(jsonb_agg(to_jsonb(t) ORDER BY t.created_at, t.slot_index), '[]'::jsonb) INTO v_items
  FROM (
    SELECT c.id, c.draft_id, c.slot_index, c.keyword, c.product_name, c.short_url, c.status, c.error, c.created_at, c.updated_at
    FROM public.coupang_link_requests AS c
    WHERE c.workspace_id = v_ws AND (p_status = 'all' OR c.status = p_status)
    ORDER BY c.created_at, c.slot_index
    LIMIT p_limit
  ) AS t;
  RETURN jsonb_build_object('workspace_id', v_ws, 'items', v_items);
END;
$function$;

CREATE OR REPLACE FUNCTION public.coupang_link_report_by_api_key(
  p_key text,
  p_id uuid,
  p_draft_id text,
  p_slot_index integer,
  p_status text,
  p_short_url text DEFAULT '',
  p_product_name text DEFAULT '',
  p_error text DEFAULT ''
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_ws text;
  v_owner uuid;
  v_row public.coupang_link_requests;
  v_url text := '';
  v_pat text;
  v_docs integer := 0;
  v_drafts integer := 0;
BEGIN
  SELECT r.workspace_id, r.created_by INTO v_ws, v_owner FROM private.resolve_workspace_api_key(p_key, 'coupang') AS r;
  IF p_status NOT IN ('done','failed') THEN
    RAISE EXCEPTION 'status must be done or failed' USING ERRCODE = '22023';
  END IF;
  IF p_status = 'done' THEN
    v_url := btrim(coalesce(p_short_url, ''));
    IF char_length(v_url) > 2048 OR v_url !~ '^https://link\.coupang\.com/[A-Za-z0-9/_?=&.%-]+$' THEN
      RAISE EXCEPTION 'short_url must be a https://link.coupang.com/ link' USING ERRCODE = '22023';
    END IF;
  END IF;
  UPDATE public.coupang_link_requests AS c
     SET short_url = v_url,
         status = p_status,
         error = CASE WHEN p_status = 'failed' THEN left(btrim(coalesce(p_error, '')), 500) ELSE '' END,
         product_name = CASE WHEN btrim(coalesce(p_product_name, '')) <> '' THEN left(btrim(p_product_name), 200) ELSE c.product_name END,
         updated_at = now()
   WHERE c.workspace_id = v_ws
     AND ((p_id IS NOT NULL AND c.id = p_id)
          OR (p_id IS NULL AND c.draft_id = p_draft_id AND c.slot_index = p_slot_index))
  RETURNING c.* INTO v_row;
  IF v_row.id IS NULL THEN
    RAISE EXCEPTION 'Coupang link request not found' USING ERRCODE = 'P0002';
  END IF;
  IF p_status = 'done' THEN
    UPDATE public.blog_editor_docs AS d
       SET blocks = (
             SELECT jsonb_agg(
                      CASE WHEN e->>'type' = 'cta' AND btrim(coalesce(e->>'slot', '')) = v_row.slot_index::text
                           THEN jsonb_set(e, '{url}', to_jsonb(v_url)) ELSE e END
                      ORDER BY o)
             FROM jsonb_array_elements(d.blocks) WITH ORDINALITY AS x(e, o)),
           updated_by = v_owner,
           updated_at = now()
     WHERE d.workspace_id = v_ws
       AND d.doc_key = v_row.draft_id
       AND EXISTS (
             SELECT 1 FROM jsonb_array_elements(d.blocks) AS y(e)
             WHERE y.e->>'type' = 'cta' AND btrim(coalesce(y.e->>'slot', '')) = v_row.slot_index::text);
    GET DIAGNOSTICS v_docs = ROW_COUNT;
    v_pat := '\{\{\s*LINK_' || v_row.slot_index::text || '\s*\}\}';
    UPDATE public.naver_blog_drafts AS n
       SET markdown = regexp_replace(n.markdown, v_pat, v_url, 'g'),
           html = regexp_replace(n.html, v_pat, v_url, 'g'),
           body_lines = (
             SELECT coalesce(jsonb_agg(
                      CASE WHEN jsonb_typeof(l) = 'string'
                           THEN to_jsonb(regexp_replace(l #>> '{}', v_pat, v_url, 'g')) ELSE l END
                      ORDER BY o), '[]'::jsonb)
             FROM jsonb_array_elements(n.body_lines) WITH ORDINALITY AS z(l, o)),
           updated_at = now()
     WHERE n.workspace_id = v_ws
       AND n.post_id IN (v_row.draft_id, v_row.draft_id || ':naver_blog', v_row.draft_id || ':tistory')
       AND (n.markdown ~ v_pat OR n.html ~ v_pat OR n.body_lines::text ~ v_pat);
    GET DIAGNOSTICS v_drafts = ROW_COUNT;
  END IF;
  RETURN jsonb_build_object(
    'workspace_id', v_ws,
    'item', jsonb_build_object(
      'id', v_row.id, 'draft_id', v_row.draft_id, 'slot_index', v_row.slot_index,
      'keyword', v_row.keyword, 'product_name', v_row.product_name, 'short_url', v_row.short_url,
      'status', v_row.status, 'error', v_row.error, 'created_at', v_row.created_at, 'updated_at', v_row.updated_at),
    'applied', jsonb_build_object('editor_docs', v_docs, 'publish_drafts', v_drafts));
END;
$function$;

REVOKE ALL ON FUNCTION public.coupang_targets_by_api_key(text, text, integer) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.coupang_link_report_by_api_key(text, uuid, text, integer, text, text, text, text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.coupang_targets_by_api_key(text, text, integer) TO anon, authenticated;
GRANT EXECUTE ON FUNCTION public.coupang_link_report_by_api_key(text, uuid, text, integer, text, text, text, text) TO anon, authenticated;
