-- NEXUS Naver/Tistory blog drafts + publish registration status (issue #7886)
--
-- GET  /api/naver-blog/manifest reads publish-ready drafts from naver_blog_drafts.
-- POST /api/publish/report stores watcher/Tistory registration callbacks in publish_reports.
-- Both tables are workspace-scoped with member-read / editor-write RLS.

CREATE TABLE IF NOT EXISTS public.naver_blog_drafts (
  draft_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL
    REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  user_id uuid NOT NULL
    REFERENCES auth.users(id) ON DELETE CASCADE,
  post_id text NOT NULL
    CHECK (char_length(post_id) BETWEEN 1 AND 200 AND post_id ~ '^[A-Za-z0-9._:-]+$'),
  channel text NOT NULL DEFAULT 'naver_blog'
    CHECK (char_length(channel) BETWEEN 1 AND 40 AND channel ~ '^[a-z0-9][a-z0-9_-]*$'),
  title text NOT NULL
    CHECK (char_length(btrim(title)) BETWEEN 1 AND 300),
  body_lines jsonb NOT NULL DEFAULT '[]'::jsonb
    CHECK (jsonb_typeof(body_lines) = 'array'),
  markdown text NOT NULL DEFAULT ''
    CHECK (char_length(markdown) <= 200000),
  images jsonb NOT NULL DEFAULT '[]'::jsonb
    CHECK (jsonb_typeof(images) = 'array'),
  tags jsonb NOT NULL DEFAULT '[]'::jsonb
    CHECK (jsonb_typeof(tags) = 'array'),
  status text NOT NULL DEFAULT 'pending'
    CHECK (status IN (
      'pending','queued','ready','draft','approved',
      'draft_saved','published','failed','cancelled'
    )),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, post_id)
);

CREATE INDEX IF NOT EXISTS idx_naver_blog_drafts_pending
  ON public.naver_blog_drafts (workspace_id, channel, status, created_at);

CREATE TABLE IF NOT EXISTS public.publish_reports (
  report_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL
    REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  user_id uuid NOT NULL
    REFERENCES auth.users(id) ON DELETE CASCADE,
  post_id text NOT NULL
    CHECK (char_length(post_id) BETWEEN 1 AND 200),
  channel text NOT NULL DEFAULT 'naver_blog'
    CHECK (char_length(channel) BETWEEN 1 AND 40 AND channel ~ '^[a-z0-9][a-z0-9_-]*$'),
  status text NOT NULL
    CHECK (status IN ('draft_saved','published','failed')),
  title text NOT NULL DEFAULT ''
    CHECK (char_length(title) <= 300),
  editor_url text NOT NULL DEFAULT ''
    CHECK (char_length(editor_url) <= 2048 AND (editor_url = '' OR editor_url ~ '^https?://')),
  saved_at timestamptz NOT NULL DEFAULT now(),
  error text NOT NULL DEFAULT ''
    CHECK (char_length(error) <= 1000),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_publish_reports_recent
  ON public.publish_reports (workspace_id, saved_at DESC, report_id DESC);
CREATE INDEX IF NOT EXISTS idx_publish_reports_post_channel
  ON public.publish_reports (workspace_id, post_id, channel, saved_at DESC);

ALTER TABLE public.naver_blog_drafts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.publish_reports ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.naver_blog_drafts, public.publish_reports FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.naver_blog_drafts TO authenticated;
GRANT SELECT, INSERT ON TABLE public.publish_reports TO authenticated;

DROP POLICY IF EXISTS naver_blog_drafts_member_read ON public.naver_blog_drafts;
CREATE POLICY naver_blog_drafts_member_read
  ON public.naver_blog_drafts FOR SELECT TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor','viewer']));

DROP POLICY IF EXISTS naver_blog_drafts_editor_insert ON public.naver_blog_drafts;
CREATE POLICY naver_blog_drafts_editor_insert
  ON public.naver_blog_drafts FOR INSERT TO authenticated
  WITH CHECK (
    user_id = (SELECT auth.uid())
    AND private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor'])
  );

DROP POLICY IF EXISTS naver_blog_drafts_editor_update ON public.naver_blog_drafts;
CREATE POLICY naver_blog_drafts_editor_update
  ON public.naver_blog_drafts FOR UPDATE TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor']))
  WITH CHECK (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor']));

DROP POLICY IF EXISTS naver_blog_drafts_editor_delete ON public.naver_blog_drafts;
CREATE POLICY naver_blog_drafts_editor_delete
  ON public.naver_blog_drafts FOR DELETE TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor']));

DROP POLICY IF EXISTS publish_reports_member_read ON public.publish_reports;
CREATE POLICY publish_reports_member_read
  ON public.publish_reports FOR SELECT TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor','viewer']));

DROP POLICY IF EXISTS publish_reports_editor_insert ON public.publish_reports;
CREATE POLICY publish_reports_editor_insert
  ON public.publish_reports FOR INSERT TO authenticated
  WITH CHECK (
    user_id = (SELECT auth.uid())
    AND private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor'])
  );
