-- Store user-selected dashboard widgets independently for each product theme.
-- Repository-only migration; apply to live Supabase only in an approved migration window.
ALTER TABLE public.workspace_preferences
  ADD COLUMN IF NOT EXISTS dashboard_widgets jsonb NOT NULL DEFAULT '{}'::jsonb;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'workspace_preferences_dashboard_widgets_object'
  ) THEN
    ALTER TABLE public.workspace_preferences
      ADD CONSTRAINT workspace_preferences_dashboard_widgets_object
      CHECK (jsonb_typeof(dashboard_widgets) = 'object');
  END IF;
END $$;
