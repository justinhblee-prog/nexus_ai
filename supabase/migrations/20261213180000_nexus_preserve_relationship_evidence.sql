-- Keep evidence observations durable while an approved market relationship cites them.
-- The relationship's UUID array cannot use a conventional foreign key, so lock
-- evidence rows during relationship writes and reject deletion while referenced.

CREATE OR REPLACE FUNCTION public.validate_trend_market_relationship_evidence()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
  from_evidence_count integer;
  to_evidence_count integer;
  distinct_evidence_count integer;
  earliest_from_observed_at timestamptz;
  earliest_to_observed_at timestamptz;
BEGIN
  -- SHARE prevents concurrent DELETE or non-key UPDATE from changing evidence between
  -- validation and commit of the relationship row.
  PERFORM 1
  FROM public.public_trend_signal_observations
  WHERE observation_id = ANY(NEW.evidence_observation_ids)
  FOR SHARE;

  SELECT
    count(*) FILTER (WHERE region = NEW.from_region),
    count(*) FILTER (WHERE region = NEW.to_region),
    count(DISTINCT observation_id),
    min(observed_at) FILTER (WHERE region = NEW.from_region),
    min(observed_at) FILTER (WHERE region = NEW.to_region)
  INTO from_evidence_count, to_evidence_count, distinct_evidence_count,
    earliest_from_observed_at, earliest_to_observed_at
  FROM public.public_trend_signal_observations
  WHERE observation_id = ANY(NEW.evidence_observation_ids);

  IF distinct_evidence_count <> cardinality(NEW.evidence_observation_ids)
     OR from_evidence_count = 0 OR to_evidence_count = 0 THEN
    RAISE EXCEPTION 'relationship evidence must contain distinct persisted observations from both markets'
      USING ERRCODE = '23514';
  END IF;
  -- Directed source links must be chronologically defensible; associations remain undirected.
  IF NEW.relationship_kind = 'source_link'
     AND earliest_from_observed_at >= earliest_to_observed_at THEN
    RAISE EXCEPTION 'directed source relationships require earlier source-market evidence'
      USING ERRCODE = '23514';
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

CREATE OR REPLACE FUNCTION public.prevent_delete_of_referenced_trend_observation()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
  IF EXISTS (
    SELECT 1
    FROM public.public_trend_market_relationships AS relationship
    WHERE OLD.observation_id = ANY(relationship.evidence_observation_ids)
  ) THEN
    RAISE EXCEPTION 'observation is retained as evidence for a market relationship'
      USING ERRCODE = '23503';
  END IF;
  IF TG_OP = 'DELETE' THEN
    RETURN OLD;
  END IF;
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS prevent_delete_of_referenced_trend_observation
  ON public.public_trend_signal_observations;
CREATE TRIGGER prevent_delete_of_referenced_trend_observation
  BEFORE DELETE ON public.public_trend_signal_observations
  FOR EACH ROW EXECUTE FUNCTION public.prevent_delete_of_referenced_trend_observation();

DROP TRIGGER IF EXISTS prevent_update_of_referenced_trend_observation
  ON public.public_trend_signal_observations;
CREATE TRIGGER prevent_update_of_referenced_trend_observation
  BEFORE UPDATE OF observation_id, region, observed_at ON public.public_trend_signal_observations
  FOR EACH ROW EXECUTE FUNCTION public.prevent_delete_of_referenced_trend_observation();

REVOKE ALL ON FUNCTION public.prevent_delete_of_referenced_trend_observation() FROM PUBLIC, anon, authenticated;
