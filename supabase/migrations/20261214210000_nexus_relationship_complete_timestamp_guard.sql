-- A directed relationship must have a comparable timestamp on every evidence row.
-- COUNT(DISTINCT ...) ignores NULL, so also require complete basis and timestamp coverage.
CREATE OR REPLACE FUNCTION public.validate_trend_market_relationship_evidence()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
  from_evidence_count integer;
  to_evidence_count integer;
  distinct_evidence_count integer;
  evidence_timestamp_basis_count integer;
  evidence_timestamp_basis_present_count integer;
  evidence_observed_at_present_count integer;
  evidence_timestamp_basis text;
  earliest_from_observed_at timestamptz;
  earliest_to_observed_at timestamptz;
BEGIN
  PERFORM 1
  FROM public.public_trend_signal_observations
  WHERE observation_id = ANY(NEW.evidence_observation_ids)
  FOR SHARE;

  SELECT
    count(*) FILTER (WHERE region = NEW.from_region),
    count(*) FILTER (WHERE region = NEW.to_region),
    count(DISTINCT observation_id),
    count(DISTINCT timestamp_basis),
    count(timestamp_basis),
    count(observed_at),
    min(timestamp_basis),
    min(observed_at) FILTER (WHERE region = NEW.from_region),
    min(observed_at) FILTER (WHERE region = NEW.to_region)
  INTO from_evidence_count, to_evidence_count, distinct_evidence_count,
    evidence_timestamp_basis_count, evidence_timestamp_basis_present_count,
    evidence_observed_at_present_count, evidence_timestamp_basis,
    earliest_from_observed_at, earliest_to_observed_at
  FROM public.public_trend_signal_observations
  WHERE observation_id = ANY(NEW.evidence_observation_ids);

  IF distinct_evidence_count <> cardinality(NEW.evidence_observation_ids)
     OR from_evidence_count = 0 OR to_evidence_count = 0 THEN
    RAISE EXCEPTION 'relationship evidence must contain distinct persisted observations from both markets'
      USING ERRCODE = '23514';
  END IF;

  IF NEW.relationship_kind = 'source_link' THEN
    -- Reject NULL/missing basis or observed_at values as well as mixed clocks.
    IF evidence_timestamp_basis_present_count <> cardinality(NEW.evidence_observation_ids)
       OR evidence_observed_at_present_count <> cardinality(NEW.evidence_observation_ids)
       OR evidence_timestamp_basis_count <> 1
       OR evidence_timestamp_basis NOT IN ('source_observed_at', 'signal_record_created_at') THEN
      RAISE EXCEPTION 'directed source relationships require complete evidence timestamps with one comparable basis'
        USING ERRCODE = '23514';
    END IF;
    IF earliest_from_observed_at IS NULL OR earliest_to_observed_at IS NULL
       OR earliest_from_observed_at >= earliest_to_observed_at THEN
      RAISE EXCEPTION 'directed source relationships require earlier source-market evidence'
        USING ERRCODE = '23514';
    END IF;
  END IF;

  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS validate_trend_market_relationship_evidence
  ON public.public_trend_market_relationships;
CREATE TRIGGER validate_trend_market_relationship_evidence
  BEFORE INSERT OR UPDATE OF from_region, to_region, relationship_kind, evidence_observation_ids
  ON public.public_trend_market_relationships
  FOR EACH ROW EXECUTE FUNCTION public.validate_trend_market_relationship_evidence();

REVOKE ALL ON FUNCTION public.validate_trend_market_relationship_evidence() FROM PUBLIC, anon, authenticated;
