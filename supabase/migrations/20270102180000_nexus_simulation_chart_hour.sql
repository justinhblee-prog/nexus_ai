-- Growth curve for the simulation: the same function, with two more values at the end of each point.
--   [10] subscribers of the channel
--   [11] every measurement of the first 30 hours as [hours, views, hours, views, ...]
-- Nothing stored is changed, and a screen that reads only the first ten values keeps working.

-- 2027-01-02: simulation 'chart' source counted each mostPopular video twice per collection.
-- Measured 2027-01-02: YouTube mostPopular current signals were stored once per daily and
-- once per weekly pass (IN 32 + 32 = 64, KR 26 + 26 = 52, ...), and the same daily/weekly
-- pair wrote observations about 2 minutes apart.  get_public_trend_expert_points already
-- merges them with date_trunc('hour', observed_at); get_public_trend_simulation grouped by
-- the raw observed_at, so every chart video got a phantom second "run" in its growth curve.
-- This replaces the function with the same hour grouping.  Nothing stored is changed.

CREATE OR REPLACE FUNCTION public.get_public_trend_simulation(p_source text DEFAULT 'wide', p_days integer DEFAULT 14)
RETURNS jsonb
LANGUAGE sql
STABLE
SECURITY INVOKER
SET search_path = ''
AS $$
  WITH raw AS (
    SELECT r.video_id, r.run_at, r.views, r.regions, r.title, r.category_id, r.published_at, r.is_auto_music_topic AS music,
           r.subscriber_count::bigint AS subs
    FROM public.public_trend_video_runs r
    WHERE p_source = 'wide' AND r.run_at >= now() - make_interval(days => LEAST(GREATEST(p_days, 1), 30))
    UNION ALL
    SELECT o.video_id, o.run_at, max(o.views), array_agg(DISTINCT o.region), max(o.topic), max(o.category_id),
           max(o.published_at), bool_or(o.music), max(o.subscriber_count)::bigint
    FROM (
      -- 2027-01-02: daily and weekly passes of one collection sat 2 minutes apart and
      -- counted as two separate sightings (the same video, same views).  Group them by
      -- the hour exactly like get_public_trend_expert_points already does.
      SELECT substring(source_url FROM 'v=([A-Za-z0-9_-]{11})') AS video_id, date_trunc('hour', observed_at) AS run_at, views, region, topic,
             category_id, published_at, COALESCE(is_auto_music_topic, false) AS music, subscriber_count
      FROM public.public_trend_signal_observations
      WHERE p_source = 'chart' AND source_name LIKE 'YouTube mostPopular %' AND views IS NOT NULL AND published_at IS NOT NULL
        AND observed_at >= now() - make_interval(days => LEAST(GREATEST(p_days, 1), 30))
    ) o WHERE o.video_id IS NOT NULL GROUP BY o.video_id, o.run_at
  ), bounds AS (
    SELECT min(run_at) AS first_run, max(run_at) AS last_run FROM raw
  ), found AS (
    SELECT DISTINCT ON (video_id) * FROM raw WHERE cardinality(regions) > 0 ORDER BY video_id, run_at
  ), picked AS (
    SELECT found.* FROM found
    WHERE found.published_at >= found.run_at - interval '7 days' AND found.published_at <= found.run_at
    ORDER BY found.run_at DESC, found.views DESC LIMIT 15000
  ), after AS (
    SELECT p.video_id, r.views, extract(epoch FROM r.run_at - p.run_at) / 3600 AS hours
    FROM picked p JOIN raw r ON r.video_id = p.video_id AND r.run_at > p.run_at AND r.run_at <= p.run_at + interval '30 hours'
  ), later AS (
    SELECT DISTINCT ON (video_id) video_id, views, hours FROM after WHERE hours >= 18 ORDER BY video_id, abs(hours - 24)
  ), curve AS (
    SELECT a.video_id, jsonb_agg(v.value ORDER BY a.hours, v.place) AS steps
    FROM after a, LATERAL (VALUES (1, round(a.hours::numeric, 1)), (2, a.views::numeric)) AS v(place, value)
    GROUP BY a.video_id
  )
  SELECT jsonb_build_object(
    'first_run', bounds.first_run, 'last_run', bounds.last_run,
    'points', COALESCE((
      SELECT jsonb_agg(jsonb_build_array(p.video_id, p.title, p.category_id, p.music, p.published_at, p.run_at, p.views,
                                         p.regions, later.views, round(later.hours::numeric, 1), p.subs, curve.steps))
      FROM picked p LEFT JOIN later USING (video_id) LEFT JOIN curve USING (video_id)), '[]'::jsonb))
  FROM bounds;
$$;

REVOKE ALL ON FUNCTION public.get_public_trend_simulation(text, integer) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.get_public_trend_simulation(text, integer) TO authenticated, service_role;
