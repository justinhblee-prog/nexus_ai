-- Persist one of the four accepted data-backed dashboard presentations per user/workspace.
-- This is separate from `layout` (navigation placement) and `theme` (appearance).

ALTER TABLE public.workspace_preferences
  ADD COLUMN IF NOT EXISTS presentation_mode text NOT NULL DEFAULT 'intelligence';

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1
    FROM pg_constraint
    WHERE conname = 'workspace_preferences_presentation_mode_check'
      AND conrelid = 'public.workspace_preferences'::regclass
  ) THEN
    ALTER TABLE public.workspace_preferences
      ADD CONSTRAINT workspace_preferences_presentation_mode_check
      CHECK (presentation_mode IN ('intelligence', 'creator', 'global', 'executive'));
  END IF;
END;
$$;
