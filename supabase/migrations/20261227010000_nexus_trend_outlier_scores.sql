-- YouTube Outlier score (views / subscriber_count) + auto-music noise guard,
-- carried end to end: collector (youtube_shorts_discovery) -> SQLite
-- trend_recommendations -> hosted trend worker -> these tables -> shared
-- trend read -> dashboard normalization / generation seeds -> trending Top 10.
-- subscriber_count / outlier_ratio are the raw score inputs (hidden or zero
-- subscriber counts stay NULL, never an invented number).
-- is_auto_music_topic marks YouTube Music auto-generated "- Topic" channels
-- and Music-category (categoryId 10) rows; outlier_eligible is the ranking
-- gate (honest ratio AND not auto-music noise) so the Outlier ranking / Top 10
-- can exclude that noise while the raw values remain on the row.
-- All columns are nullable: legacy rows and non-YouTube sources have no
-- value, and pre-migration readers/writers keep working via the
-- collection-field fallback in hosted_trend_store / hosted_trend_worker.
ALTER TABLE public.public_trend_signals
  ADD COLUMN IF NOT EXISTS subscriber_count bigint
    CHECK (subscriber_count IS NULL OR subscriber_count >= 0),
  ADD COLUMN IF NOT EXISTS outlier_ratio numeric
    CHECK (outlier_ratio IS NULL OR outlier_ratio >= 0),
  ADD COLUMN IF NOT EXISTS is_auto_music_topic boolean,
  ADD COLUMN IF NOT EXISTS outlier_eligible boolean;

ALTER TABLE public.public_trend_signal_observations
  ADD COLUMN IF NOT EXISTS subscriber_count bigint
    CHECK (subscriber_count IS NULL OR subscriber_count >= 0),
  ADD COLUMN IF NOT EXISTS outlier_ratio numeric
    CHECK (outlier_ratio IS NULL OR outlier_ratio >= 0),
  ADD COLUMN IF NOT EXISTS is_auto_music_topic boolean,
  ADD COLUMN IF NOT EXISTS outlier_eligible boolean;

-- Outlier Top 10 lookup over eligible signals only.
CREATE INDEX IF NOT EXISTS idx_public_trend_signals_outlier
  ON public.public_trend_signals (period_type, outlier_ratio DESC NULLS LAST)
  WHERE outlier_eligible IS TRUE;
