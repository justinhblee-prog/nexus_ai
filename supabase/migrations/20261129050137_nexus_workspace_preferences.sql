-- Persist per-user, per-workspace studio appearance preferences.
-- Values are non-sensitive presentation settings; access remains scoped by the caller's JWT and membership.

CREATE TABLE IF NOT EXISTS public.workspace_preferences (
  preference_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  layout text NOT NULL DEFAULT 'intelligence'
    CHECK (layout IN ('intelligence', 'creator', 'global', 'operations')),
  theme text NOT NULL DEFAULT 'navy'
    CHECK (theme IN ('black', 'charcoal', 'navy', 'light')),
  accent text NOT NULL DEFAULT '#4d8dff'
    CHECK (accent ~ '^#[0-9A-Fa-f]{6}$'),
  card text NOT NULL DEFAULT 'rounded'
    CHECK (card IN ('flat', 'rounded', 'glass')),
  density text NOT NULL DEFAULT 'comfortable'
    CHECK (density IN ('comfortable', 'compact')),
  font text NOT NULL DEFAULT 'pretendard'
    CHECK (font IN ('pretendard', 'malgun', 'system')),
  chart text NOT NULL DEFAULT 'expanded'
    CHECK (chart IN ('expanded', 'compact')),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_workspace_preferences_user
  ON public.workspace_preferences (user_id, workspace_id);

ALTER TABLE public.workspace_preferences ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.workspace_preferences FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON TABLE public.workspace_preferences TO authenticated;

CREATE POLICY workspace_preferences_read_own
  ON public.workspace_preferences FOR SELECT TO authenticated
  USING (
    user_id = (SELECT auth.uid())
    AND (SELECT private.has_workspace_role(
      workspace_id, ARRAY['owner','admin','editor','viewer']
    ))
  );

CREATE POLICY workspace_preferences_insert_own
  ON public.workspace_preferences FOR INSERT TO authenticated
  WITH CHECK (
    user_id = (SELECT auth.uid())
    AND (SELECT private.has_workspace_role(
      workspace_id, ARRAY['owner','admin','editor','viewer']
    ))
  );

CREATE POLICY workspace_preferences_update_own
  ON public.workspace_preferences FOR UPDATE TO authenticated
  USING (
    user_id = (SELECT auth.uid())
    AND (SELECT private.has_workspace_role(
      workspace_id, ARRAY['owner','admin','editor','viewer']
    ))
  )
  WITH CHECK (
    user_id = (SELECT auth.uid())
    AND (SELECT private.has_workspace_role(
      workspace_id, ARRAY['owner','admin','editor','viewer']
    ))
  );
