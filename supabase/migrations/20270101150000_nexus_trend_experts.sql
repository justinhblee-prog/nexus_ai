-- Evidence for the data experts. Additive: one nullable column, one new function, one function refined.

ALTER TABLE public.public_trend_video_runs ADD COLUMN IF NOT EXISTS channel_id text
  CHECK (channel_id IS NULL OR channel_id ~ '^[A-Za-z0-9_-]{6,64}$');

-- Each video at four moments: first and second sighting, about a day after the second, and the latest two.
-- Times are seconds since 1970 and empty fields are left out, which keeps a full week near 2 MB.
-- The experts judge at the SECOND sighting, because one measurement cannot show whether growth speeds up.
CREATE OR REPLACE FUNCTION public.get_public_trend_expert_points(p_source text DEFAULT 'wide', p_days integer DEFAULT 14)
RETURNS jsonb
LANGUAGE sql
STABLE
SECURITY INVOKER
SET search_path = ''
AS $$
  WITH raw AS (
    SELECT r.video_id, r.run_at, r.views, r.regions, r.title, r.category_id, r.published_at, r.is_auto_music_topic AS music,
           r.subscriber_count, r.duration_seconds, r.channel_id
    FROM public.public_trend_video_runs r
    WHERE p_source = 'wide' AND r.run_at >= now() - make_interval(days => LEAST(GREATEST(p_days, 1), 30))
    UNION ALL
    SELECT o.video_id, o.run_at, max(o.views), array_agg(DISTINCT o.region), max(o.topic), max(o.category_id),
           max(o.published_at), bool_or(o.music), max(o.subscriber_count)::bigint, max(o.duration_seconds)::integer, NULL
    FROM (
      -- daily and weekly passes of one collection are minutes apart: the hour joins them into one sighting
      SELECT substring(source_url FROM 'v=([A-Za-z0-9_-]{11})') AS video_id, date_trunc('hour', observed_at) AS run_at, views, region,
             topic, category_id, published_at, COALESCE(is_auto_music_topic, false) AS music, subscriber_count, duration_seconds
      FROM public.public_trend_signal_observations
      WHERE p_source = 'chart' AND source_name LIKE 'YouTube mostPopular %' AND views IS NOT NULL AND published_at IS NOT NULL
        AND observed_at >= now() - make_interval(days => LEAST(GREATEST(p_days, 1), 30))
    ) o WHERE o.video_id IS NOT NULL GROUP BY o.video_id, o.run_at
  ), numbered AS (
    SELECT raw.*, row_number() OVER (PARTITION BY video_id ORDER BY run_at) AS place,
           row_number() OVER (PARTITION BY video_id ORDER BY run_at DESC) AS back
    FROM raw WHERE cardinality(regions) > 0
  ), base AS (
    SELECT video_id,
           max(title) FILTER (WHERE back = 1) AS title, max(category_id) FILTER (WHERE back = 1) AS category_id,
           bool_or(music) AS music, max(published_at) AS published_at, max(channel_id) AS channel_id,
           max(subscriber_count) AS subs, max(duration_seconds) AS duration,
           max(run_at) FILTER (WHERE place = 1) AS t0, max(views) FILTER (WHERE place = 1) AS v0,
           max(run_at) FILTER (WHERE place = 2) AS t1, max(views) FILTER (WHERE place = 2) AS v1,
           max(run_at) FILTER (WHERE back = 2) AS tp, max(views) FILTER (WHERE back = 2) AS vp,
           max(run_at) FILTER (WHERE back = 1) AS tl, max(views) FILTER (WHERE back = 1) AS vl,
           min(run_at) FILTER (WHERE 'KR' = ANY (regions)) AS kr_at, max(regions[1]) FILTER (WHERE place = 1) AS region, max(cardinality(regions)) AS spread
    FROM numbered GROUP BY video_id
  ), later AS (
    SELECT DISTINCT ON (b.video_id) b.video_id, r.views
    FROM base b JOIN raw r ON r.video_id = b.video_id
     AND r.run_at BETWEEN b.t1 + interval '18 hours' AND b.t1 + interval '30 hours'
    ORDER BY b.video_id, abs(extract(epoch FROM r.run_at - b.t1) - 86400)
  )
  SELECT jsonb_build_object(
    'last_run', (SELECT extract(epoch FROM max(run_at))::bigint FROM raw),
    'points', COALESCE((
      SELECT jsonb_agg(jsonb_strip_nulls(jsonb_build_object('id', b.video_id, 't', b.title, 'c', b.category_id, 'm', b.music, 'p', extract(epoch FROM b.published_at)::bigint,
        'ch', b.channel_id, 's', b.subs, 'd', b.duration, 't0', extract(epoch FROM b.t0)::bigint, 'v0', b.v0, 't1', extract(epoch FROM b.t1)::bigint, 'v1', b.v1,
        'tp', extract(epoch FROM b.tp)::bigint, 'vp', b.vp, 'tl', extract(epoch FROM b.tl)::bigint, 'vl', b.vl, 'kr', extract(epoch FROM b.kr_at)::bigint, 'r', b.region, 'n', b.spread, 'later', later.views)))
      FROM (SELECT * FROM base WHERE t1 IS NOT NULL OR tl = (SELECT max(run_at) FROM raw)
            ORDER BY tl DESC, vl DESC LIMIT 10000) b LEFT JOIN later USING (video_id)), '[]'::jsonb));
$$;

-- The day-after measurement now serves both clocks: a day after the first sighting (simulation)
-- and a day after the second one (experts).
CREATE OR REPLACE FUNCTION public.list_public_trend_videos_to_recheck(p_run_at timestamptz, p_limit integer DEFAULT 3000)
RETURNS text[]
LANGUAGE sql
STABLE
SECURITY INVOKER
SET search_path = ''
AS $$
  WITH numbered AS (
    SELECT video_id, run_at, views, row_number() OVER (PARTITION BY video_id ORDER BY run_at) AS place
    FROM public.public_trend_video_runs WHERE run_at < p_run_at
  ), seen AS (
    SELECT video_id, min(run_at) AS first_at, max(run_at) FILTER (WHERE place = 2) AS second_at,
           max(run_at) AS last_at, max(views) AS views
    FROM numbered GROUP BY video_id
  ), due AS (
    SELECT video_id FROM seen, LATERAL (VALUES (first_at), (second_at)) AS moment(at)
    WHERE moment.at BETWEEN p_run_at - interval '30 hours' AND p_run_at - interval '18 hours'
      AND last_at < moment.at + interval '18 hours'
    GROUP BY video_id, views
    ORDER BY views DESC, video_id LIMIT LEAST(GREATEST(p_limit, 0), 5000)
  )
  SELECT COALESCE(array_agg(video_id), '{}') FROM due;
$$;

REVOKE ALL ON FUNCTION public.get_public_trend_expert_points(text, integer) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.get_public_trend_expert_points(text, integer) TO authenticated, service_role;
REVOKE ALL ON FUNCTION public.list_public_trend_videos_to_recheck(timestamptz, integer) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.list_public_trend_videos_to_recheck(timestamptz, integer) TO service_role;
