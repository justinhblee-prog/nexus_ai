-- Preserve the provider-native rank separately from the cross-feed display rank.
-- Source rank is comparable only within the same provider and market.
ALTER TABLE public.public_trend_signals
  ADD COLUMN IF NOT EXISTS source_rank integer;

DO $migration$
BEGIN
  IF NOT EXISTS (
    SELECT 1
    FROM pg_constraint
    WHERE conname = 'public_trend_signals_source_rank_positive'
      AND conrelid = 'public.public_trend_signals'::regclass
  ) THEN
    ALTER TABLE public.public_trend_signals
      ADD CONSTRAINT public_trend_signals_source_rank_positive
      CHECK (source_rank IS NULL OR source_rank > 0);
  END IF;
END;
$migration$;

CREATE INDEX IF NOT EXISTS idx_public_trend_signals_source_rank
  ON public.public_trend_signals (period_type, region, source_name, source_rank)
  WHERE source_rank IS NOT NULL;
