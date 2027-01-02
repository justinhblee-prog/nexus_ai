-- Rising candidates stayed at zero: make the save path unable to lose a whole run.
--
-- 1) public_trend_video_runs had no index starting with video_id or channel_id, so the
--    candidate plan (small-channel aggregation), the save anti-join against chart
--    history, and the candidates chart lookup all scanned a week of chart runs.
-- 2) save_public_trend_candidates inserted every row it was given; one row violating a
--    CHECK rolled back candidates, views, watched channels and the scan row together,
--    so the day limits never advanced and the same failure repeated every run.
--    Rows that cannot satisfy the table checks are now filtered out in the function.
-- 3) get_public_trend_candidates reported last_run from the wide chart scans instead of
--    the candidate scans, so the screen could not tell whether candidates ever ran.
-- Additive/replace only: no existing row is changed.

CREATE INDEX IF NOT EXISTS public_trend_video_runs_video_idx
  ON public.public_trend_video_runs (video_id);
CREATE INDEX IF NOT EXISTS public_trend_video_runs_channel_idx
  ON public.public_trend_video_runs (channel_id)
  WHERE channel_id IS NOT NULL AND subscriber_count < 100000;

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
  WHERE x.video_id ~ '^[A-Za-z0-9_-]{11}$'
    AND x.source IN ('new_upload', 'channel_watch')
    AND (x.region IS NULL OR x.region ~ '^[A-Z]{2}$')
    AND char_length(x.title) BETWEEN 1 AND 240
    AND (x.category_id IS NULL OR x.category_id ~ '^[0-9]{1,4}$')
    AND (x.channel_id IS NULL OR x.channel_id ~ '^[A-Za-z0-9_-]{6,64}$')
    AND x.published_at IS NOT NULL
    AND (x.duration_seconds IS NULL OR x.duration_seconds > 0)
    AND (x.subscriber_count IS NULL OR x.subscriber_count >= 0)
    AND (x.channel_median IS NULL OR x.channel_median >= 0)
    AND x.views >= 0
    AND NOT EXISTS (SELECT 1 FROM public.public_trend_video_runs r WHERE r.video_id = x.video_id)
  ON CONFLICT (video_id) DO NOTHING;
  GET DIAGNOSTICS added = ROW_COUNT;
  INSERT INTO public.public_trend_candidate_views (video_id, run_at, views)
  SELECT c.video_id, p_run_at, v.value::text::bigint
  FROM jsonb_each(p_views) AS v JOIN public.public_trend_candidates c ON c.video_id = v.key
  WHERE c.found_at < p_run_at AND v.value::text ~ '^[0-9]+$'
  ON CONFLICT (video_id, run_at) DO NOTHING;
  GET DIAGNOSTICS seen = ROW_COUNT;
  INSERT INTO public.public_trend_watched_channels (channel_id, checked_at)
  SELECT value, p_run_at FROM jsonb_array_elements_text(p_channels)
  WHERE value ~ '^[A-Za-z0-9_-]{6,64}$'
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
    'last_run', (SELECT max(run_at) FROM public.public_trend_candidate_scans),
    'points', COALESCE((
      SELECT jsonb_agg(jsonb_build_array(p.video_id, left(p.title, 90), p.category_id, false, p.published_at, p.found_at, p.views,
               CASE WHEN p.region IS NULL THEN '[]'::jsonb ELSE jsonb_build_array(p.region) END, later.views, round(later.hours::numeric, 1),
               p.subscriber_count, curve.path, round((extract(epoch FROM chart.at - p.found_at) / 3600)::numeric, 1), p.channel_median, p.source))
      FROM picked p LEFT JOIN later USING (video_id) LEFT JOIN curve USING (video_id) LEFT JOIN chart USING (video_id)), '[]'::jsonb));
$$;

REVOKE ALL ON FUNCTION public.save_public_trend_candidates(timestamptz, jsonb, jsonb, jsonb, jsonb) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.save_public_trend_candidates(timestamptz, jsonb, jsonb, jsonb, jsonb) TO service_role;
REVOKE ALL ON FUNCTION public.get_public_trend_candidates(integer) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.get_public_trend_candidates(integer) TO authenticated, service_role;
