-- Videos sampled BEFORE they are on any chart, and what became of them.
-- The chart tables hold only videos that already rose; these hold the ones that might, including all that never do.
-- Additive only: no existing table, row or function is changed. Kept 7 days like the chart runs.

CREATE TABLE IF NOT EXISTS public.public_trend_candidate_scans (
  run_at timestamptz PRIMARY KEY,
  search_calls integer NOT NULL DEFAULT 0 CHECK (search_calls >= 0),
  channels_read integer NOT NULL DEFAULT 0 CHECK (channels_read >= 0),
  found integer NOT NULL DEFAULT 0 CHECK (found >= 0),
  measured integer NOT NULL DEFAULT 0 CHECK (measured >= 0),
  funnel jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(funnel) = 'object')
);
CREATE TABLE IF NOT EXISTS public.public_trend_candidates (
  video_id text PRIMARY KEY CHECK (video_id ~ '^[A-Za-z0-9_-]{11}$'),
  found_at timestamptz NOT NULL,
  source text NOT NULL CHECK (source IN ('new_upload', 'channel_watch')),
  region text CHECK (region ~ '^[A-Z]{2}$'),
  title text NOT NULL CHECK (char_length(title) BETWEEN 1 AND 240),
  category_id text CHECK (category_id ~ '^[0-9]{1,4}$'),
  channel_id text CHECK (channel_id ~ '^[A-Za-z0-9_-]{6,64}$'),
  published_at timestamptz NOT NULL,
  duration_seconds integer CHECK (duration_seconds > 0),
  subscriber_count bigint CHECK (subscriber_count >= 0),
  -- a normal video of the same channel: median views of its earlier uploads. NULL = too few to say
  channel_median bigint CHECK (channel_median >= 0),
  views bigint NOT NULL CHECK (views >= 0)
);
CREATE INDEX IF NOT EXISTS public_trend_candidates_found_idx ON public.public_trend_candidates (found_at);
CREATE TABLE IF NOT EXISTS public.public_trend_candidate_views (
  video_id text NOT NULL REFERENCES public.public_trend_candidates (video_id) ON DELETE CASCADE,
  run_at timestamptz NOT NULL,
  views bigint NOT NULL CHECK (views >= 0),
  PRIMARY KEY (video_id, run_at)
);
CREATE TABLE IF NOT EXISTS public.public_trend_watched_channels (
  channel_id text PRIMARY KEY CHECK (channel_id ~ '^[A-Za-z0-9_-]{6,64}$'),
  checked_at timestamptz NOT NULL
);

ALTER TABLE public.public_trend_candidate_scans ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.public_trend_candidates ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.public_trend_candidate_views ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.public_trend_watched_channels ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.public_trend_candidate_scans, public.public_trend_candidates, public.public_trend_candidate_views,
  public.public_trend_watched_channels FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.public_trend_candidate_scans, public.public_trend_candidates, public.public_trend_candidate_views TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.public_trend_candidate_scans, public.public_trend_candidates,
  public.public_trend_candidate_views, public.public_trend_watched_channels TO service_role;
DROP POLICY IF EXISTS public_trend_candidate_scans_read ON public.public_trend_candidate_scans;
CREATE POLICY public_trend_candidate_scans_read ON public.public_trend_candidate_scans FOR SELECT TO authenticated USING (true);
DROP POLICY IF EXISTS public_trend_candidates_read ON public.public_trend_candidates;
CREATE POLICY public_trend_candidates_read ON public.public_trend_candidates FOR SELECT TO authenticated USING (true);
DROP POLICY IF EXISTS public_trend_candidate_views_read ON public.public_trend_candidate_views;
CREATE POLICY public_trend_candidate_views_read ON public.public_trend_candidate_views FOR SELECT TO authenticated USING (true);

-- What the next run may do. The day limits are kept here, so extra or repeated runs cannot use up the free quota:
-- 80 of the 100 free searches and 1,800 channel reads in any 24 hours.
CREATE OR REPLACE FUNCTION public.plan_public_trend_candidates(p_run_at timestamptz, p_searches integer DEFAULT 12, p_channels integer DEFAULT 300)
RETURNS jsonb
LANGUAGE sql
STABLE
SECURITY INVOKER
SET search_path = ''
AS $$
  WITH used AS (
    SELECT COALESCE(sum(search_calls) FILTER (WHERE run_at > p_run_at - interval '24 hours'), 0)::integer AS searches,
           COALESCE(sum(channels_read) FILTER (WHERE run_at > p_run_at - interval '24 hours'), 0)::integer AS channels,
           COALESCE(sum(search_calls), 0)::integer AS rotation
    FROM public.public_trend_candidate_scans
  ), small AS (
    SELECT r.channel_id, max(w.checked_at) AS checked_at
    FROM public.public_trend_video_runs r LEFT JOIN public.public_trend_watched_channels w USING (channel_id)
    WHERE r.channel_id IS NOT NULL AND r.subscriber_count < 100000
    GROUP BY r.channel_id
  ), turn AS (
    SELECT channel_id FROM small WHERE checked_at IS NULL OR checked_at < p_run_at - interval '20 hours'
    ORDER BY checked_at NULLS FIRST, channel_id
    LIMIT (SELECT GREATEST(0, LEAST(p_channels, 1800 - used.channels)) FROM used)
  )
  SELECT jsonb_build_object(
    'searches', GREATEST(0, LEAST(p_searches, 80 - used.searches)), 'rotation', used.rotation,
    'channels', COALESCE((SELECT jsonb_agg(channel_id) FROM turn), '[]'::jsonb),
    'measure', COALESCE((SELECT jsonb_agg(video_id) FROM (
      SELECT video_id FROM public.public_trend_candidates
      WHERE found_at BETWEEN p_run_at - interval '30 hours' AND p_run_at - interval '30 minutes'
      ORDER BY found_at LIMIT 12000) due), '[]'::jsonb))
  FROM used;
$$;

-- One run in one piece: all of it is stored or none. A video that was on a chart already is not a candidate.
CREATE OR REPLACE FUNCTION public.save_public_trend_candidates(
  p_run_at timestamptz, p_scan jsonb, p_candidates jsonb, p_views jsonb, p_channels jsonb)
RETURNS integer
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $$
DECLARE
  added integer;
  seen integer;
BEGIN
  INSERT INTO public.public_trend_candidates AS c
    (video_id, found_at, source, region, title, category_id, channel_id, published_at, duration_seconds, subscriber_count, channel_median, views)
  SELECT x.video_id, p_run_at, x.source, x.region, x.title, x.category_id, x.channel_id, x.published_at, x.duration_seconds,
         x.subscriber_count, x.channel_median, x.views
  FROM jsonb_to_recordset(p_candidates) AS x(video_id text, source text, region text, title text, category_id text, channel_id text,
       published_at timestamptz, duration_seconds integer, subscriber_count bigint, channel_median bigint, views bigint)
  WHERE NOT EXISTS (SELECT 1 FROM public.public_trend_video_runs r WHERE r.video_id = x.video_id)
  ON CONFLICT (video_id) DO NOTHING;
  GET DIAGNOSTICS added = ROW_COUNT;
  INSERT INTO public.public_trend_candidate_views (video_id, run_at, views)
  SELECT c.video_id, p_run_at, v.value::text::bigint
  FROM jsonb_each(p_views) AS v JOIN public.public_trend_candidates c ON c.video_id = v.key
  WHERE c.found_at < p_run_at
  ON CONFLICT (video_id, run_at) DO NOTHING;
  GET DIAGNOSTICS seen = ROW_COUNT;
  INSERT INTO public.public_trend_watched_channels (channel_id, checked_at)
  SELECT value, p_run_at FROM jsonb_array_elements_text(p_channels)
  ON CONFLICT (channel_id) DO UPDATE SET checked_at = EXCLUDED.checked_at;
  INSERT INTO public.public_trend_candidate_scans (run_at, search_calls, channels_read, found, measured, funnel)
  VALUES (p_run_at, COALESCE((p_scan->>'search_calls')::integer, 0), jsonb_array_length(p_channels), added, seen, p_scan)
  ON CONFLICT (run_at) DO NOTHING;
  DELETE FROM public.public_trend_candidates WHERE found_at < p_run_at - interval '7 days';
  DELETE FROM public.public_trend_candidate_scans WHERE run_at < p_run_at - interval '7 days';
  DELETE FROM public.public_trend_watched_channels WHERE checked_at < p_run_at - interval '8 days';
  RETURN added;
END;
$$;

-- The same point layout as get_public_trend_simulation, plus
--   [12] hours until the video was first seen on a chart (null = not seen), [13] channel median, [14] source
CREATE OR REPLACE FUNCTION public.get_public_trend_candidates(p_days integer DEFAULT 7)
RETURNS jsonb
LANGUAGE sql
STABLE
SECURITY INVOKER
SET search_path = ''
AS $$
  WITH picked AS (
    SELECT * FROM public.public_trend_candidates
    WHERE found_at >= now() - make_interval(days => LEAST(GREATEST(p_days, 1), 7))
    ORDER BY found_at DESC, video_id LIMIT 12000
  ), steps AS (
    SELECT v.video_id, v.views, extract(epoch FROM v.run_at - p.found_at) / 3600 AS hours
    FROM picked p JOIN public.public_trend_candidate_views v ON v.video_id = p.video_id AND v.run_at <= p.found_at + interval '30 hours'
  ), later AS (
    SELECT DISTINCT ON (video_id) video_id, views, hours FROM steps WHERE hours >= 18 ORDER BY video_id, abs(hours - 24)
  ), curve AS (
    SELECT s.video_id, jsonb_agg(x.value ORDER BY s.hours, x.place) AS path
    FROM steps s, LATERAL (VALUES (1, round(s.hours::numeric, 1)), (2, s.views::numeric)) AS x(place, value) GROUP BY s.video_id
  ), chart AS (
    SELECT r.video_id, min(r.run_at) AS at FROM public.public_trend_video_runs r JOIN picked p USING (video_id)
    WHERE cardinality(r.regions) > 0 AND r.run_at > p.found_at GROUP BY r.video_id
  )
  SELECT jsonb_build_object(
    'first_run', (SELECT min(run_at) FROM public.public_trend_candidate_scans),
    'last_run', (SELECT max(run_at) FROM public.public_trend_video_scans),
    'points', COALESCE((
      SELECT jsonb_agg(jsonb_build_array(p.video_id, left(p.title, 90), p.category_id, false, p.published_at, p.found_at, p.views,
               CASE WHEN p.region IS NULL THEN '[]'::jsonb ELSE jsonb_build_array(p.region) END, later.views, round(later.hours::numeric, 1),
               p.subscriber_count, curve.path, round((extract(epoch FROM chart.at - p.found_at) / 3600)::numeric, 1), p.channel_median, p.source))
      FROM picked p LEFT JOIN later USING (video_id) LEFT JOIN curve USING (video_id) LEFT JOIN chart USING (video_id)), '[]'::jsonb));
$$;

REVOKE ALL ON FUNCTION public.plan_public_trend_candidates(timestamptz, integer, integer) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.save_public_trend_candidates(timestamptz, jsonb, jsonb, jsonb, jsonb) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.get_public_trend_candidates(integer) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.plan_public_trend_candidates(timestamptz, integer, integer) TO service_role;
GRANT EXECUTE ON FUNCTION public.save_public_trend_candidates(timestamptz, jsonb, jsonb, jsonb, jsonb) TO service_role;
GRANT EXECUTE ON FUNCTION public.get_public_trend_candidates(integer) TO authenticated, service_role;
