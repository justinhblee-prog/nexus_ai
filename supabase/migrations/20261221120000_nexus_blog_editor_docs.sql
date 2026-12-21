-- NEXUS blog block editor drafts (02 제작, 블로그 의뢰 상세)
--
-- The jtrends-style block editor (frontend/nexus-blog-blocks.js) keeps one working
-- draft per blog request so it can be continued from another PC. Only the block list
-- is stored; the Tistory HTML is rebuilt (escaped) in the browser from the blocks.
-- This table never feeds a publisher: approval and publishing stay on 03 / 04.
-- Workspace-scoped with member-read / editor-write RLS.

CREATE TABLE IF NOT EXISTS public.blog_editor_docs (
  doc_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL
    REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  doc_key text NOT NULL
    CHECK (char_length(doc_key) BETWEEN 1 AND 200 AND doc_key ~ '^[A-Za-z0-9._:-]+$'),
  title text NOT NULL DEFAULT ''
    CHECK (char_length(title) <= 300),
  template text NOT NULL DEFAULT 'compare'
    CHECK (template IN ('compare','lookbook')),
  blocks jsonb NOT NULL DEFAULT '[]'::jsonb
    CHECK (
      CASE WHEN jsonb_typeof(blocks) = 'array'
        THEN jsonb_array_length(blocks) <= 120 AND pg_column_size(blocks) <= 400000
        ELSE false
      END
    ),
  updated_by uuid NOT NULL
    REFERENCES auth.users(id) ON DELETE CASCADE,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, doc_key)
);

CREATE INDEX IF NOT EXISTS idx_blog_editor_docs_recent
  ON public.blog_editor_docs (workspace_id, updated_at DESC);

ALTER TABLE public.blog_editor_docs ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.blog_editor_docs FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.blog_editor_docs TO authenticated;

DROP POLICY IF EXISTS blog_editor_docs_member_read ON public.blog_editor_docs;
CREATE POLICY blog_editor_docs_member_read
  ON public.blog_editor_docs FOR SELECT TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor','viewer']));

DROP POLICY IF EXISTS blog_editor_docs_editor_insert ON public.blog_editor_docs;
CREATE POLICY blog_editor_docs_editor_insert
  ON public.blog_editor_docs FOR INSERT TO authenticated
  WITH CHECK (
    updated_by = (SELECT auth.uid())
    AND private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor'])
  );

DROP POLICY IF EXISTS blog_editor_docs_editor_update ON public.blog_editor_docs;
CREATE POLICY blog_editor_docs_editor_update
  ON public.blog_editor_docs FOR UPDATE TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor']))
  WITH CHECK (
    updated_by = (SELECT auth.uid())
    AND private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor'])
  );

DROP POLICY IF EXISTS blog_editor_docs_editor_delete ON public.blog_editor_docs;
CREATE POLICY blog_editor_docs_editor_delete
  ON public.blog_editor_docs FOR DELETE TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor']));
