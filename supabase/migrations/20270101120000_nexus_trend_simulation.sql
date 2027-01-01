-- Simulation: "if this rule had picked videos the moment we first saw them, how did they do a day later?"
-- Reads stored history only. No existing row is changed.

-- A video that left every chart is measured once more about a day after it was found. Such a row
-- has no country. Without it only survivors would be counted and every rule would look too good.
ALTER TABLE public.public_trend_video_runs DROP CONSTRAINT IF EXISTS public_trend_video_runs_regions_check;
ALTER TABLE public.public_trend_video_runs ADD CONSTRAINT public_trend_video_runs_regions_check
  CHECK (cardinality(regions) BETWEEN 0 AND 100);

-- Videos found 18-30 hours before p_run_at that have no measurement in that part of the day after.
CREATE OR REPLACE FUNCTION public.list_public_trend_videos_to_recheck(p_run_at timestamptz, p_limit integer DEFAULT 3000)
RETURNS text[]
LANGUAGE sql
STABLE
SECURITY INVOKER
SET search_path = ''
AS $$
  WITH seen AS (
    SELECT video_id, min(run_at) AS first_at, max(run_at) AS last_at,
           max(views) AS views
    FROM public.public_trend_video_runs WHERE run_at < p_run_at GROUP BY video_id
  ), due AS (
    SELECT video_id FROM seen
    WHERE first_at BETWEEN p_run_at - interval '30 hours' AND p_run_at - interval '18 hours'
      AND last_at < first_at + interval '18 hours'
    ORDER BY views DESC, video_id LIMIT LEAST(GREATEST(p_limit, 0), 5000)
  )
  SELECT COALESCE(array_agg(video_id), '{}') FROM due;
$$;

-- One point per video: the run that first saw it, and the measurement closest to 24 hours later (18-30).
-- p_source 'wide' = category charts of 46 countries, 'chart' = the older mostPopular chart of 14 countries.
CREATE OR REPLACE FUNCTION public.get_public_trend_simulation(p_source text DEFAULT 'wide', p_days integer DEFAULT 14)
RETURNS jsonb
LANGUAGE sql
STABLE
SECURITY INVOKER
SET search_path = ''
AS $$
  WITH raw AS (
    SELECT r.video_id, r.run_at, r.views, r.regions, r.title, r.category_id, r.published_at, r.is_auto_music_topic AS music
    FROM public.public_trend_video_runs r
    WHERE p_source = 'wide' AND r.run_at >= now() - make_interval(days => LEAST(GREATEST(p_days, 1), 30))
    UNION ALL
    SELECT o.video_id, o.run_at, max(o.views), array_agg(DISTINCT o.region), max(o.topic), max(o.category_id),
           max(o.published_at), bool_or(o.music)
    FROM (
      SELECT substring(source_url FROM 'v=([A-Za-z0-9_-]{11})') AS video_id, observed_at AS run_at, views, region, topic,
             category_id, published_at, COALESCE(is_auto_music_topic, false) AS music
      FROM public.public_trend_signal_observations
      WHERE p_source = 'chart' AND source_name LIKE 'YouTube mostPopular %' AND views IS NOT NULL AND published_at IS NOT NULL
        AND observed_at >= now() - make_interval(days => LEAST(GREATEST(p_days, 1), 30))
    ) o WHERE o.video_id IS NOT NULL GROUP BY o.video_id, o.run_at
  ), bounds AS (
    SELECT min(run_at) AS first_run, max(run_at) AS last_run FROM raw
  ), found AS (
    SELECT DISTINCT ON (video_id) * FROM raw WHERE cardinality(regions) > 0 ORDER BY video_id, run_at
  ), later AS (
    SELECT DISTINCT ON (f.video_id) f.video_id, r.views, extract(epoch FROM r.run_at - f.run_at) / 3600 AS hours
    FROM found f JOIN raw r ON r.video_id = f.video_id
     AND r.run_at BETWEEN f.run_at + interval '18 hours' AND f.run_at + interval '30 hours'
    ORDER BY f.video_id, abs(extract(epoch FROM r.run_at - f.run_at) - 86400)
  )
  SELECT jsonb_build_object(
    'first_run', bounds.first_run, 'last_run', bounds.last_run,
    'points', COALESCE((
      SELECT jsonb_agg(jsonb_build_array(f.video_id, f.title, f.category_id, f.music, f.published_at, f.run_at, f.views,
                                         f.regions, later.views, round(later.hours::numeric, 1)))
      FROM (SELECT found.* FROM found
            WHERE found.published_at >= found.run_at - interval '7 days' AND found.published_at <= found.run_at
            ORDER BY found.run_at DESC, found.views DESC LIMIT 15000) f
      LEFT JOIN later USING (video_id)), '[]'::jsonb))
  FROM bounds;
$$;

REVOKE ALL ON FUNCTION public.list_public_trend_videos_to_recheck(timestamptz, integer) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.list_public_trend_videos_to_recheck(timestamptz, integer) TO service_role;
REVOKE ALL ON FUNCTION public.get_public_trend_simulation(text, integer) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.get_public_trend_simulation(text, integer) TO authenticated, service_role;
