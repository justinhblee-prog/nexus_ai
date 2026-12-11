-- Recovered from the NEXUS Aurora theme feature branch and aligned to the
-- already-applied live migration version 20261204142025.
-- Live read-only verification confirms this exact allowlist is present.
ALTER TABLE public.workspace_preferences
  DROP CONSTRAINT IF EXISTS workspace_preferences_theme_check;

ALTER TABLE public.workspace_preferences
  ADD CONSTRAINT workspace_preferences_theme_check
  CHECK (theme IN ('black', 'charcoal', 'navy', 'light', 'aurora'));
