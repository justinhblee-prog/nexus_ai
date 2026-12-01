-- Append-only, source-comparable observations for real trend acceleration and history.
CREATE TABLE IF NOT EXISTS public.public_trend_signal_observations (
  observation_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  period_type text NOT NULL CHECK (period_type IN ('daily', 'weekly')),
  region text NOT NULL CHECK (region IN ('KR', 'US', 'JP', 'GB')),
  topic text NOT NULL CHECK (length(topic) BETWEEN 1 AND 500),
  source_name text NOT NULL CHECK (length(source_name) BETWEEN 1 AND 120),
  source_url text,
  source_score bigint,
  source_score_label text,
  source_rank integer CHECK (source_rank IS NULL OR source_rank > 0),
  observed_at timestamptz NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (period_type, region, source_name, topic, observed_at)
);

ALTER TABLE public.public_trend_signal_observations ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.public_trend_signal_observations FROM PUBLIC, anon;
REVOKE INSERT, UPDATE, DELETE ON TABLE public.public_trend_signal_observations FROM authenticated;
GRANT SELECT ON TABLE public.public_trend_signal_observations TO authenticated;
GRANT INSERT ON TABLE public.public_trend_signal_observations TO service_role;

CREATE POLICY public_trend_observations_authenticated_read
  ON public.public_trend_signal_observations FOR SELECT TO authenticated
  USING (true);

CREATE INDEX IF NOT EXISTS idx_public_trend_observations_lookup
  ON public.public_trend_signal_observations
  (period_type, region, source_name, topic, observed_at DESC);
