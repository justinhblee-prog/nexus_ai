-- Extend the allowlisted workspace appearance themes with Aurora.
-- Existing preference rows and the user/workspace RLS boundary are preserved.
ALTER TABLE public.workspace_preferences
  DROP CONSTRAINT IF EXISTS workspace_preferences_theme_check;

ALTER TABLE public.workspace_preferences
  ADD CONSTRAINT workspace_preferences_theme_check
  CHECK (theme IN ('black', 'charcoal', 'navy', 'light', 'aurora'));
