-- Explicitly distinguish provider observation time from NEXUS collection/record time.
-- Existing rows were timestamped at collector completion, so they must not be
-- retroactively presented as source-observed chronology.
ALTER TABLE public.public_trend_signal_observations
  ADD COLUMN IF NOT EXISTS timestamp_basis text NOT NULL
  DEFAULT 'signal_record_created_at';

UPDATE public.public_trend_signal_observations
SET timestamp_basis = 'signal_record_created_at'
WHERE timestamp_basis IS NULL
   OR timestamp_basis NOT IN ('source_observed_at', 'signal_record_created_at');

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1
    FROM pg_constraint
    WHERE conrelid = 'public.public_trend_signal_observations'::regclass
      AND conname = 'public_trend_signal_observations_timestamp_basis_check'
  ) THEN
    ALTER TABLE public.public_trend_signal_observations
      ADD CONSTRAINT public_trend_signal_observations_timestamp_basis_check
      CHECK (timestamp_basis IN ('source_observed_at', 'signal_record_created_at'));
  END IF;
END;
$$;
