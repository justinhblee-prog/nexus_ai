-- Explicit, source-backed cross-market relationships for the Global Intelligence map.
-- This table is intentionally separate from exact-title overlap and observation chronology.
CREATE TABLE IF NOT EXISTS public.public_trend_market_relationships (
  relationship_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  from_region text NOT NULL CHECK (from_region IN ('KR','US','JP','GB','CA','AU','DE','FR','ES','IT','BR','MX','IN','ID','SG','MY','TH','PH','VN','TR','NL','SE','NO','DK','FI','PL','CH','AT','BE','AR','CL','CO','ZA','NG','EG','AE','SA','NZ','IE','PT','IL','HK','TW','PK','BD','KE')),
  to_region text NOT NULL CHECK (to_region IN ('KR','US','JP','GB','CA','AU','DE','FR','ES','IT','BR','MX','IN','ID','SG','MY','TH','PH','VN','TR','NL','SE','NO','DK','FI','PL','CH','AT','BE','AR','CL','CO','ZA','NG','EG','AE','SA','NZ','IE','PT','IL','HK','TW','PK','BD','KE')),
  relationship_kind text NOT NULL CHECK (relationship_kind IN ('source_link','documented_association')),
  relationship_status text NOT NULL DEFAULT 'observed_relationship' CHECK (relationship_status = 'observed_relationship'),
  evidence_observation_ids uuid[] NOT NULL CHECK (cardinality(evidence_observation_ids) BETWEEN 2 AND 20),
  evidence_url text NOT NULL CHECK (evidence_url ~ '^https://([A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)(\.([A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?))*(?::[0-9]{1,5})?([/?#][^[:space:]]*)?$'),
  CHECK (evidence_url !~ '^https://[^/]*@'),
  reviewed_by text NOT NULL CHECK (length(btrim(reviewed_by)) >= 3),
  review_note text NOT NULL CHECK (length(btrim(review_note)) >= 20),
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (from_region <> to_region),
  UNIQUE (from_region, to_region, relationship_kind, evidence_url)
);

CREATE OR REPLACE FUNCTION public.validate_trend_market_relationship_evidence()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
  from_evidence_count integer;
  to_evidence_count integer;
  distinct_evidence_count integer;
BEGIN
  SELECT
    count(*) FILTER (WHERE region = NEW.from_region),
    count(*) FILTER (WHERE region = NEW.to_region),
    count(DISTINCT observation_id)
  INTO from_evidence_count, to_evidence_count, distinct_evidence_count
  FROM public.public_trend_signal_observations
  WHERE observation_id = ANY(NEW.evidence_observation_ids);

  IF distinct_evidence_count <> cardinality(NEW.evidence_observation_ids)
     OR from_evidence_count = 0 OR to_evidence_count = 0 THEN
    RAISE EXCEPTION 'relationship evidence must contain distinct persisted observations from both markets'
      USING ERRCODE = '23514';
  END IF;
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS validate_trend_market_relationship_evidence
  ON public.public_trend_market_relationships;
CREATE TRIGGER validate_trend_market_relationship_evidence
  BEFORE INSERT OR UPDATE OF from_region, to_region, evidence_observation_ids
  ON public.public_trend_market_relationships
  FOR EACH ROW EXECUTE FUNCTION public.validate_trend_market_relationship_evidence();

ALTER TABLE public.public_trend_market_relationships ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.public_trend_market_relationships FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.public_trend_market_relationships TO authenticated;
GRANT INSERT, UPDATE, DELETE ON TABLE public.public_trend_market_relationships TO service_role;
CREATE POLICY public_trend_market_relationships_authenticated_read
  ON public.public_trend_market_relationships FOR SELECT TO authenticated
  USING (true);
REVOKE ALL ON FUNCTION public.validate_trend_market_relationship_evidence() FROM PUBLIC, anon, authenticated;
),
  CHECK (evidence_url !~ '^https://[^/]*@'),
  reviewed_by text NOT NULL CHECK (length(btrim(reviewed_by)) >= 3),
  review_note text NOT NULL CHECK (length(btrim(review_note)) >= 20),
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (from_region <> to_region),
  UNIQUE (from_region, to_region, relationship_kind, evidence_url)
);

CREATE OR REPLACE FUNCTION public.validate_trend_market_relationship_evidence()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
  from_evidence_count integer;
  to_evidence_count integer;
  distinct_evidence_count integer;
BEGIN
  SELECT
    count(*) FILTER (WHERE region = NEW.from_region),
    count(*) FILTER (WHERE region = NEW.to_region),
    count(DISTINCT observation_id)
  INTO from_evidence_count, to_evidence_count, distinct_evidence_count
  FROM public.public_trend_signal_observations
  WHERE observation_id = ANY(NEW.evidence_observation_ids);

  IF distinct_evidence_count <> cardinality(NEW.evidence_observation_ids)
     OR from_evidence_count = 0 OR to_evidence_count = 0 THEN
    RAISE EXCEPTION 'relationship evidence must contain distinct persisted observations from both markets'
      USING ERRCODE = '23514';
  END IF;
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS validate_trend_market_relationship_evidence
  ON public.public_trend_market_relationships;
CREATE TRIGGER validate_trend_market_relationship_evidence
  BEFORE INSERT OR UPDATE OF from_region, to_region, evidence_observation_ids
  ON public.public_trend_market_relationships
  FOR EACH ROW EXECUTE FUNCTION public.validate_trend_market_relationship_evidence();

ALTER TABLE public.public_trend_market_relationships ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.public_trend_market_relationships FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.public_trend_market_relationships TO authenticated;
GRANT INSERT, UPDATE, DELETE ON TABLE public.public_trend_market_relationships TO service_role;
CREATE POLICY public_trend_market_relationships_authenticated_read
  ON public.public_trend_market_relationships FOR SELECT TO authenticated
  USING (true);
REVOKE ALL ON FUNCTION public.validate_trend_market_relationship_evidence() FROM PUBLIC, anon, authenticated;
