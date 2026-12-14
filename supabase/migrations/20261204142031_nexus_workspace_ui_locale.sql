-- Add a per-user UI locale to the existing workspace preferences row.
-- Keep this additive so existing appearance settings and rows remain unchanged.

ALTER TABLE public.workspace_preferences
  ADD COLUMN IF NOT EXISTS locale text NOT NULL DEFAULT 'ko';

ALTER TABLE public.workspace_preferences
  DROP CONSTRAINT IF EXISTS workspace_preferences_locale_check;

ALTER TABLE public.workspace_preferences
  ADD CONSTRAINT workspace_preferences_locale_check
  CHECK (locale IN ('ko', 'en', 'ja'));
