-- Persist per-theme dashboard widget sizing separately from widget visibility/order.
-- Repository-only migration; apply to live Supabase only in an approved migration window.
ALTER TABLE public.workspace_preferences
  ADD COLUMN IF NOT EXISTS dashboard_widget_sizes jsonb NOT NULL DEFAULT '{}'::jsonb;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'workspace_preferences_dashboard_widget_sizes_object'
  ) THEN
    ALTER TABLE public.workspace_preferences
      ADD CONSTRAINT workspace_preferences_dashboard_widget_sizes_object
      CHECK (jsonb_typeof(dashboard_widget_sizes) = 'object');
  END IF;
END $$;
