-- Persist the deterministic channel classification used by Discovery and Studio.
-- Existing rows remain explicitly Unclassified until a fresh source scan replaces them.
ALTER TABLE public.public_trend_signals
  ADD COLUMN IF NOT EXISTS matched_channel text NOT NULL DEFAULT 'Unclassified';

CREATE INDEX IF NOT EXISTS idx_public_trend_signals_channel
  ON public.public_trend_signals (period_type, matched_channel, region);
