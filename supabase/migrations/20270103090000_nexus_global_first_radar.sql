-- Global-first radar: topics already spreading in 3+ overseas markets while the home market (KR) has no observation yet.
-- Reads stored daily observations only. Additive: no existing table, row, policy or function is changed.

-- The radar scans the recent observation window (up to 14 days) by observed_at; the daily period filter is fixed.
CREATE INDEX IF NOT EXISTS idx_public_trend_observations_daily_observed_at
  ON public.public_trend_signal_observations (observed_at DESC)
  WHERE period_type = 'daily';

-- Returns keyword clusters from the public observation history.
-- A cluster = every daily observation in the window whose title contains the same distinctive Latin keyword.
--   * keyword: 4-40 ASCII alphanumerics, not purely numeric, not a generic word in the stopword array below
--   * market_count = distinct 2-letter country codes outside the home market (KR)
--   * home_region_rows = observations in the home market (KR) for the same keyword
-- A cluster qualifies only when market_count >= p_min_markets, home_region_rows = 0,
-- the keyword appears in at most 40 distinct titles (generic words excluded), and at least one view count was measured.
-- Items are ordered by highest measured views, then market count, then fewer distinct titles, then keyword.
-- Auto-music sources ('- Topic' channels / Music category, is_auto_music_topic = true):
--   * a cluster whose every observation is auto-music is excluded unless p_include_auto_music is true;
--   * a mixed cluster that also has non-music observations stays, flagged is_auto_music_topic = true (contains auto-music rows)
--     and auto_music_only = false, so the UI can mark it clearly.
-- Only one cluster is kept per representative (highest-view) title, so the same video is not repeated under several keywords.
CREATE OR REPLACE FUNCTION public.get_global_first_topics(
  p_days integer DEFAULT 14,
  p_min_markets integer DEFAULT 3,
  p_limit integer DEFAULT 20,
  p_include_auto_music boolean DEFAULT false,
  p_home_region text DEFAULT 'KR'
)
RETURNS jsonb
LANGUAGE sql
STABLE
SECURITY INVOKER
SET search_path = ''
AS $$
  WITH params AS (
    SELECT LEAST(GREATEST(COALESCE(p_days, 14), 1), 14) AS days,
           LEAST(GREATEST(COALESCE(p_min_markets, 3), 2), 20) AS min_markets,
           LEAST(GREATEST(COALESCE(p_limit, 20), 1), 50) AS lim,
           COALESCE(p_include_auto_music, false) AS include_auto_music,
           CASE WHEN COALESCE(p_home_region, '') ~ '^[A-Za-z]{2}$' THEN upper(p_home_region) ELSE 'KR' END AS home_region
  ),
  stopwords(tok) AS (
    SELECT unnest(ARRAY[
    '1080p','2024','2025','2026','2027','2028','2029','720p','about','above','actually','africa',
    'african','after','again','against','album','almost','already','also','although','always','amazing','america',
    'american','android','anniversary','annonce','another','anything','april','arabic','aren','around','asia','asian',
    'asked','asking','asks','audio','august','australia','australian','awesome','babies','baby','back','bande',
    'bangla','beautiful','because','before','behind','being','below','bengali','best','better','between','birthday',
    'both','brazil','brazilian','breaking','british','call','called','calls','came','canada','canadian','challenge',
    'china','chinese','christmas','city','clap','clip','clips','color','colour','come','comedy','comes',
    'coming','cool','could','couldn','countdown','country','cover','crates','crazy','cute','daily','dance',
    'dances','days','december','deutsch','didn','disney','does','doesn','doing','done','down','download',
    'dubai','dubbed','during','each','edit','either','else','england','english','enough','entertainment','epic',
    'episode','episodes','espanol','europe','european','even','event','ever','every','everything','exclusive','expect',
    'explore','explorepage','family','farm','feat','february','feel','feels','felt','filipino','film','final',
    'first','foryou','france','free','french','from','full','funny','gameplay','gave','german','germany',
    'gets','getting','gift','gifts','girl','give','gives','global','glow','goes','going','gone',
    'gonna','good','gotta','great','guys','happy','have','having','headlines','high','highlights','hindi',
    'hits','home','hour','hours','house','incredible','india','indonesia','insane','inside','instagram','instead',
    'instrumental','international','interview','into','iphone','italian','italy','itna','january','japan','japanese','july',
    'june','just','kannada','karaoke','keep','keeps','kept','kids','king','know','knowing','knows',
    'korea','korean','language','last','latest','latino','left','lets','life','like','little','live',
    'london','long','look','lookin','looking','looks','lost','love','lover','lyric','lyrical','lyrics',
    'made','make','makes','making','malayalam','many','march','mashup','match','matches','maybe','mega',
    'mein','merry','mexican','mexico','minivlog','minute','minutes','month','more','morning','most','move',
    'movie','movies','much','music','must','national','need','needed','needs','neither','netflix','never',
    'news','next','night','nightcore','nobody','nothing','november','october','official','officially','officiel','often',
    'online','only','open','original','other','others','outside','over','paris','park','part','pass',
    'people','performance','portuguese','practice','premiere','pretty','prime','probably','prod','punjabi','puts','putting',
    'quite','rather','reaction','reactions','real','really','reels','reelsinstagram','reelsvideo','release','remix','reverb',
    'right','road','room','routine','russia','russian','said','same','sang','santa','says','scene',
    'scenes','school','score','scorecard','season','second','seeing','seen','sees','september','series','short',
    'shorts','shortsfeed','should','shouldn','show','showed','shows','since','single','slowed','small','soldiers',
    'someone','something','sometimes','song','songs','spain','spanish','sped','sports','state','status','step',
    'still','stories','story','stream','streaming','street','student','students','subbed','subs','subscribe','such',
    'summer','super','tagalog','take','takes','taking','tamil','teaser','tell','tells','telugu','that',
    'their','them','there','these','they','thing','things','think','third','this','those','though',
    'thought','through','tidak','tiktok','time','times','title','today','tokyo','told','tomorrow','tonight',
    'took','town','trailer','trailers','trend','trending','tried','turkish','ultimate','ultra','uncut','under',
    'unless','until','update','urdu','used','version','very','video','videos','viral','viralshorts','viralvideo',
    'vlog','vostfr','wait','waiting','wanna','want','wanted','wants','wasn','watch','watched','watching',
    'ways','weather','wedding','week','weekend','weeks','went','were','what','whatsapp','when','where',
    'whether','which','while','whole','will','winter','with','without','world','would','wouldn','xbox',
    'year','years','yesterday','young','your','youtube','youtubeshorts','ytshorts'
  ]::text[])
  ),
  base AS (
    SELECT btrim(o.topic) AS topic,
           lower(regexp_replace(btrim(o.topic), '\s+', ' ', 'g')) AS nt,
           upper(btrim(o.region)) AS region,
           o.views,
           o.velocity_score,
           o.observed_at,
           o.source_name,
           o.source_url,
           COALESCE(o.is_auto_music_topic, false) AS am
    FROM public.public_trend_signal_observations o
    CROSS JOIN params p
    WHERE o.period_type = 'daily'
      AND o.observed_at >= now() - make_interval(days => p.days)
      AND o.observed_at <= now()
      AND upper(btrim(o.region)) ~ '^[A-Z]{2}$'
      AND char_length(btrim(o.topic)) BETWEEN 1 AND 500
  ),
  tokens AS (
    SELECT b.topic, b.nt, b.region, b.views, b.velocity_score, b.observed_at,
           b.source_name, b.source_url, b.am, t.tok
    FROM base b
    CROSS JOIN LATERAL regexp_split_to_table(lower(b.topic), '[^a-z0-9]+') AS t(tok)
    WHERE char_length(t.tok) BETWEEN 4 AND 40
      AND t.tok !~ '^[0-9]+$'
      AND NOT EXISTS (SELECT 1 FROM stopwords s WHERE s.tok = t.tok)
  ),
  token_stats AS (
    SELECT t.tok,
           count(DISTINCT t.nt) AS topic_count,
           count(DISTINCT t.region) FILTER (WHERE t.region <> p.home_region) AS market_count,
           count(*) FILTER (WHERE t.region = p.home_region) AS home_region_rows,
           max(t.views) AS max_views,
           max(t.velocity_score) AS max_velocity,
           min(t.observed_at) AS first_observed_at,
           max(t.observed_at) AS last_observed_at,
           count(*) AS observation_count,
           array_agg(DISTINCT t.region ORDER BY t.region) FILTER (WHERE t.region <> p.home_region) AS regions,
           bool_or(t.am) AS is_auto_music_topic,
           bool_and(t.am) AS auto_music_only
    FROM tokens t
    CROSS JOIN params p
    GROUP BY t.tok
  ),
  qualified AS (
    SELECT s.*
    FROM token_stats s
    CROSS JOIN params p
    WHERE s.market_count >= p.min_markets
      AND s.home_region_rows = 0
      AND s.topic_count <= 40
      AND s.max_views IS NOT NULL
      AND (p.include_auto_music OR NOT s.auto_music_only)
  ),
  representative AS (
    SELECT DISTINCT ON (t.tok)
           t.tok, t.topic AS representative_topic, t.region AS representative_region,
           t.source_name, t.source_url
    FROM tokens t
    JOIN qualified q ON q.tok = t.tok
    ORDER BY t.tok, t.views DESC NULLS LAST, t.observed_at DESC, t.region ASC
  ),
  clustered AS (
    SELECT q.*, r.representative_topic, r.representative_region, r.source_name, r.source_url
    FROM qualified q
    JOIN representative r USING (tok)
  ),
  dedup AS (
    SELECT DISTINCT ON (lower(regexp_replace(c.representative_topic, '\s+', ' ', 'g')))
           c.*
    FROM clustered c
    ORDER BY lower(regexp_replace(c.representative_topic, '\s+', ' ', 'g')),
             c.max_views DESC, c.market_count DESC, c.topic_count ASC, c.tok ASC
  ),
  limited AS (
    SELECT d.*
    FROM dedup d
    CROSS JOIN params p
    ORDER BY d.max_views DESC, d.market_count DESC, d.topic_count ASC, d.tok ASC
    LIMIT (SELECT lim FROM params)
  )
  SELECT jsonb_build_object(
    'available', true,
    'generated_at', now(),
    'window_days', (SELECT days FROM params),
    'min_markets', (SELECT min_markets FROM params),
    'home_region', (SELECT home_region FROM params),
    'include_auto_music', (SELECT include_auto_music FROM params),
    'items', COALESCE((
      SELECT jsonb_agg(jsonb_build_object(
        'keyword', l.tok,
        'topic', l.representative_topic,
        'region', l.representative_region,
        'regions', to_jsonb(l.regions),
        'market_count', l.market_count,
        'max_views', l.max_views,
        'max_velocity', l.max_velocity,
        'first_observed_at', l.first_observed_at,
        'last_observed_at', l.last_observed_at,
        'observation_count', l.observation_count,
        'topic_count', l.topic_count,
        'is_auto_music_topic', l.is_auto_music_topic,
        'auto_music_only', l.auto_music_only,
        'source_name', l.source_name,
        'source_url', l.source_url
      ) ORDER BY l.max_views DESC, l.market_count DESC, l.topic_count ASC, l.tok ASC)
      FROM limited l
    ), '[]'::jsonb),
    'total_qualifying', (SELECT count(*) FROM dedup)
  );
$$;

REVOKE ALL ON FUNCTION public.get_global_first_topics(integer, integer, integer, boolean, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.get_global_first_topics(integer, integer, integer, boolean, text) TO authenticated, service_role;
