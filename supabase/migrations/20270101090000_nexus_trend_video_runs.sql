-- Wide discovery storage: one row per video per collection run, with the countries as a list.
-- (public_trend_signal_observations repeats the same video once per country and per source.)
-- Additive only: no existing table, row or function is changed.
-- Kept for at most 7 days by default; YouTube allows 30 days for this kind of data.

CREATE TABLE IF NOT EXISTS public.public_trend_video_scans (
  run_at timestamptz PRIMARY KEY,
  -- countries whose charts were really read in this run: absence elsewhere is unknown, not "not on the chart"
  regions text[] NOT NULL CHECK (cardinality(regions) BETWEEN 1 AND 100),
  video_count integer NOT NULL DEFAULT 0 CHECK (video_count >= 0),
  funnel jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(funnel) = 'object')
);

CREATE TABLE IF NOT EXISTS public.public_trend_video_runs (
  run_at timestamptz NOT NULL REFERENCES public.public_trend_video_scans (run_at) ON DELETE CASCADE,
  video_id text NOT NULL CHECK (video_id ~ '^[A-Za-z0-9_-]{11}$'),
  published_at timestamptz NOT NULL,
  views bigint NOT NULL CHECK (views >= 0),
  subscriber_count bigint CHECK (subscriber_count >= 0),
  duration_seconds integer CHECK (duration_seconds > 0),
  is_auto_music_topic boolean NOT NULL DEFAULT false,
  category_id text CHECK (category_id ~ '^[0-9]{1,4}$'),
  title text NOT NULL CHECK (char_length(title) BETWEEN 1 AND 240),
  regions text[] NOT NULL CHECK (cardinality(regions) BETWEEN 1 AND 100),
  PRIMARY KEY (run_at, video_id)
);

ALTER TABLE public.public_trend_video_scans ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.public_trend_video_runs ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.public_trend_video_scans, public.public_trend_video_runs FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.public_trend_video_scans, public.public_trend_video_runs TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.public_trend_video_scans, public.public_trend_video_runs TO service_role;

DROP POLICY IF EXISTS public_trend_video_scans_authenticated_read ON public.public_trend_video_scans;
CREATE POLICY public_trend_video_scans_authenticated_read
  ON public.public_trend_video_scans FOR SELECT TO authenticated USING (true);
DROP POLICY IF EXISTS public_trend_video_runs_authenticated_read ON public.public_trend_video_runs;
CREATE POLICY public_trend_video_runs_authenticated_read
  ON public.public_trend_video_runs FOR SELECT TO authenticated USING (true);

-- What the flow map needs, in one answer: videos uploaded in the last p_range_hours or new on a
-- chart in that time. Limited per category so that one big category cannot push the others out.
CREATE OR REPLACE FUNCTION public.get_public_trend_video_map(
  p_window_hours integer DEFAULT 60, p_range_hours integer DEFAULT 48, p_per_category integer DEFAULT 150)
RETURNS jsonb
LANGUAGE sql
STABLE
SECURITY INVOKER
SET search_path = ''
AS $$
  WITH scans AS (
    SELECT run_at, regions FROM public.public_trend_video_scans
    WHERE run_at >= now() - make_interval(hours => LEAST(GREATEST(p_window_hours, 1), 168))
  ), bounds AS (
    SELECT min(run_at) AS first_run, now() - make_interval(hours => LEAST(GREATEST(p_range_hours, 1), 168)) AS since FROM scans
  ), seen AS (
    SELECT r.video_id, min(r.run_at) AS first_at, max(r.run_at) AS last_at, max(r.published_at) AS published_at,
           max(cardinality(r.regions)) > 1 OR count(DISTINCT r.regions[1]) > 1 AS shared
    FROM public.public_trend_video_runs r
    WHERE r.run_at >= (SELECT first_run FROM bounds)
    GROUP BY r.video_id
  ), ranked AS (
    SELECT l.*, seen.shared,
           row_number() OVER (PARTITION BY l.category_id, seen.shared
             ORDER BY l.views / GREATEST(extract(epoch FROM seen.last_at - l.published_at) / 3600, 1) DESC, l.video_id) AS place
    FROM seen CROSS JOIN bounds
    JOIN public.public_trend_video_runs l ON l.run_at = seen.last_at AND l.video_id = seen.video_id
    WHERE seen.published_at >= bounds.since OR (seen.first_at > bounds.first_run AND seen.first_at >= bounds.since)
  ), chosen AS (
    SELECT * FROM ranked WHERE place <= LEAST(GREATEST(p_per_category, 1), 500)
  ), history AS (
    SELECT r.video_id, jsonb_agg(jsonb_build_array(r.run_at, r.views, r.regions) ORDER BY r.run_at) AS runs
    FROM public.public_trend_video_runs r
    WHERE r.run_at >= (SELECT first_run FROM bounds) AND r.video_id IN (SELECT video_id FROM chosen)
    GROUP BY r.video_id
  )
  SELECT jsonb_build_object(
    'scans', COALESCE((SELECT jsonb_agg(jsonb_build_array(run_at, regions) ORDER BY run_at) FROM scans), '[]'::jsonb),
    'videos', COALESCE((
      SELECT jsonb_agg(jsonb_build_object(
        'id', chosen.video_id, 'title', chosen.title, 'category_id', chosen.category_id,
        'published_at', chosen.published_at, 'subscribers', chosen.subscriber_count,
        'duration', chosen.duration_seconds, 'auto_music', chosen.is_auto_music_topic, 'runs', history.runs))
      FROM chosen JOIN history USING (video_id)), '[]'::jsonb));
$$;

CREATE OR REPLACE FUNCTION public.purge_public_trend_video_runs(p_days integer DEFAULT 7)
RETURNS integer
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $$
DECLARE removed integer;
BEGIN
  IF p_days IS NULL OR p_days NOT BETWEEN 3 AND 30 THEN
    RAISE EXCEPTION 'p_days must be between 3 and 30' USING ERRCODE = '22023';
  END IF;
  DELETE FROM public.public_trend_video_scans WHERE run_at < now() - make_interval(days => p_days);
  GET DIAGNOSTICS removed = ROW_COUNT;
  RETURN removed;
END;
$$;

REVOKE ALL ON FUNCTION public.get_public_trend_video_map(integer, integer, integer) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.get_public_trend_video_map(integer, integer, integer) TO authenticated, service_role;
REVOKE ALL ON FUNCTION public.purge_public_trend_video_runs(integer) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.purge_public_trend_video_runs(integer) TO service_role;
