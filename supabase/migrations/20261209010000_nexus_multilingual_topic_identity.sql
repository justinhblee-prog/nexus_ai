-- Optional, evidence-backed multilingual topic identity.
-- Null metadata is the default; no translation or semantic match is inferred.
ALTER TABLE public.public_trend_signals
  ADD COLUMN IF NOT EXISTS canonical_topic_id text,
  ADD COLUMN IF NOT EXISTS canonical_topic_label text,
  ADD COLUMN IF NOT EXISTS canonical_topic_language text,
  ADD COLUMN IF NOT EXISTS canonical_topic_match_method text,
  ADD COLUMN IF NOT EXISTS canonical_topic_evidence text,
  ADD COLUMN IF NOT EXISTS canonical_topic_evidence_url text;

ALTER TABLE public.public_trend_signal_observations
  ADD COLUMN IF NOT EXISTS canonical_topic_id text,
  ADD COLUMN IF NOT EXISTS canonical_topic_label text,
  ADD COLUMN IF NOT EXISTS canonical_topic_language text,
  ADD COLUMN IF NOT EXISTS canonical_topic_match_method text,
  ADD COLUMN IF NOT EXISTS canonical_topic_evidence text,
  ADD COLUMN IF NOT EXISTS canonical_topic_evidence_url text;

ALTER TABLE public.public_trend_signals
  ADD CONSTRAINT public_trend_signals_canonical_identity_check CHECK (
    (canonical_topic_id IS NULL AND canonical_topic_label IS NULL
      AND canonical_topic_language IS NULL AND canonical_topic_match_method IS NULL
      AND canonical_topic_evidence IS NULL AND canonical_topic_evidence_url IS NULL)
    OR
    (canonical_topic_id IS NOT NULL AND canonical_topic_label IS NOT NULL
      AND canonical_topic_language IS NOT NULL AND canonical_topic_match_method IS NOT NULL
      AND canonical_topic_id ~ '^[a-z0-9][a-z0-9._:-]{0,127}
      AND length(btrim(coalesce(canonical_topic_evidence, ''))) <= 1000
      AND (canonical_topic_evidence_url IS NULL OR canonical_topic_evidence_url ~ '^https://')
      AND (length(btrim(coalesce(canonical_topic_evidence, ''))) > 0
        OR (canonical_topic_evidence_url IS NOT NULL AND canonical_topic_evidence_url ~ '^https://')))
  );

ALTER TABLE public.public_trend_signal_observations
  ADD CONSTRAINT public_trend_observations_canonical_identity_check CHECK (
    (canonical_topic_id IS NULL AND canonical_topic_label IS NULL
      AND canonical_topic_language IS NULL AND canonical_topic_match_method IS NULL
      AND canonical_topic_evidence IS NULL AND canonical_topic_evidence_url IS NULL)
    OR
    (canonical_topic_id ~ '^[a-z0-9][a-z0-9._:-]{0,127}$'
      AND length(btrim(canonical_topic_label)) BETWEEN 1 AND 240
      AND canonical_topic_language ~ '^[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*$'
      AND canonical_topic_match_method IN ('curated_alias_registry', 'human_verified', 'provider_entity_id')
      AND (length(btrim(coalesce(canonical_topic_evidence, ''))) > 0
        OR canonical_topic_evidence_url ~ '^https://'))
  );

CREATE INDEX IF NOT EXISTS idx_public_trend_signals_canonical_identity
  ON public.public_trend_signals (period_type, canonical_topic_id, region)
  WHERE canonical_topic_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_public_trend_observations_canonical_identity
  ON public.public_trend_signal_observations (period_type, canonical_topic_id, region)
  WHERE canonical_topic_id IS NOT NULL;

      AND length(btrim(canonical_topic_label)) BETWEEN 1 AND 240
      AND canonical_topic_language ~ '^[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*
      AND (length(btrim(coalesce(canonical_topic_evidence, ''))) > 0
        OR canonical_topic_evidence_url ~ '^https://'))
  );

ALTER TABLE public.public_trend_signal_observations
  ADD CONSTRAINT public_trend_observations_canonical_identity_check CHECK (
    (canonical_topic_id IS NULL AND canonical_topic_label IS NULL
      AND canonical_topic_language IS NULL AND canonical_topic_match_method IS NULL
      AND canonical_topic_evidence IS NULL AND canonical_topic_evidence_url IS NULL)
    OR
    (canonical_topic_id ~ '^[a-z0-9][a-z0-9._:-]{0,127}$'
      AND length(btrim(canonical_topic_label)) BETWEEN 1 AND 240
      AND canonical_topic_language ~ '^[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*$'
      AND canonical_topic_match_method IN ('curated_alias_registry', 'human_verified', 'provider_entity_id')
      AND (length(btrim(coalesce(canonical_topic_evidence, ''))) > 0
        OR canonical_topic_evidence_url ~ '^https://'))
  );

CREATE INDEX IF NOT EXISTS idx_public_trend_signals_canonical_identity
  ON public.public_trend_signals (period_type, canonical_topic_id, region)
  WHERE canonical_topic_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_public_trend_observations_canonical_identity
  ON public.public_trend_signal_observations (period_type, canonical_topic_id, region)
  WHERE canonical_topic_id IS NOT NULL;

      AND canonical_topic_match_method IN ('curated_alias_registry', 'human_verified', 'provider_entity_id')
      AND (length(btrim(coalesce(canonical_topic_evidence, ''))) > 0
        OR canonical_topic_evidence_url ~ '^https://'))
  );

ALTER TABLE public.public_trend_signal_observations
  ADD CONSTRAINT public_trend_observations_canonical_identity_check CHECK (
    (canonical_topic_id IS NULL AND canonical_topic_label IS NULL
      AND canonical_topic_language IS NULL AND canonical_topic_match_method IS NULL
      AND canonical_topic_evidence IS NULL AND canonical_topic_evidence_url IS NULL)
    OR
    (canonical_topic_id ~ '^[a-z0-9][a-z0-9._:-]{0,127}$'
      AND length(btrim(canonical_topic_label)) BETWEEN 1 AND 240
      AND canonical_topic_language ~ '^[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*$'
      AND canonical_topic_match_method IN ('curated_alias_registry', 'human_verified', 'provider_entity_id')
      AND (length(btrim(coalesce(canonical_topic_evidence, ''))) > 0
        OR canonical_topic_evidence_url ~ '^https://'))
  );

CREATE INDEX IF NOT EXISTS idx_public_trend_signals_canonical_identity
  ON public.public_trend_signals (period_type, canonical_topic_id, region)
  WHERE canonical_topic_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_public_trend_observations_canonical_identity
  ON public.public_trend_signal_observations (period_type, canonical_topic_id, region)
  WHERE canonical_topic_id IS NOT NULL;
