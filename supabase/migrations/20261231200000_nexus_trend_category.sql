-- YouTube video category (snippet.categoryId) carried from the collector to
-- the shared trend tables so the map can show which field a video belongs to.
-- Nullable: earlier rows and non-YouTube sources have no value, and writers
-- keep working before this is applied (the worker retries without the column).
ALTER TABLE public.public_trend_signals
  ADD COLUMN IF NOT EXISTS category_id text
    CHECK (category_id IS NULL OR category_id ~ '^[0-9]{1,4}$');

ALTER TABLE public.public_trend_signal_observations
  ADD COLUMN IF NOT EXISTS category_id text
    CHECK (category_id IS NULL OR category_id ~ '^[0-9]{1,4}$');
