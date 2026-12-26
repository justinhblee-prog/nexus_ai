-- Renumbered from 20261226120000: that timestamp is taken on main by
-- 20261226120000_nexus_publish_reports_all_channels.sql (#282), and
-- 20261226130000 by the publish-report producers migration (#287).
-- Gathering-overhaul collection fields, carried end to end:
-- collector (velocity_score / search_track / track / format) -> SQLite
-- trend_recommendations -> hosted trend worker -> these tables -> dashboard,
-- slot allocation, generation seeds and the trending Top 10.
-- duration_seconds / published_at / views are the Top-10 supporting metrics
-- that were previously dropped at the same storage boundary.
-- All columns are nullable: legacy rows and non-video sources have no value,
-- and pre-migration readers/writers keep working via legacy-projection
-- fallback in hosted_trend_store / hosted_trend_worker.
ALTER TABLE public.public_trend_signals
  ADD COLUMN IF NOT EXISTS velocity_score numeric
    CHECK (velocity_score IS NULL OR velocity_score >= 0),
  ADD COLUMN IF NOT EXISTS search_track text
    CHECK (search_track IS NULL OR char_length(search_track) BETWEEN 1 AND 64),
  ADD COLUMN IF NOT EXISTS track text
    CHECK (track IS NULL OR char_length(track) BETWEEN 1 AND 64),
  ADD COLUMN IF NOT EXISTS format text
    CHECK (format IS NULL OR char_length(format) BETWEEN 1 AND 64),
  ADD COLUMN IF NOT EXISTS duration_seconds integer
    CHECK (duration_seconds IS NULL OR duration_seconds >= 0),
  ADD COLUMN IF NOT EXISTS published_at timestamptz,
  ADD COLUMN IF NOT EXISTS views bigint
    CHECK (views IS NULL OR views >= 0);

ALTER TABLE public.public_trend_signal_observations
  ADD COLUMN IF NOT EXISTS velocity_score numeric
    CHECK (velocity_score IS NULL OR velocity_score >= 0),
  ADD COLUMN IF NOT EXISTS search_track text
    CHECK (search_track IS NULL OR char_length(search_track) BETWEEN 1 AND 64),
  ADD COLUMN IF NOT EXISTS track text
    CHECK (track IS NULL OR char_length(track) BETWEEN 1 AND 64),
  ADD COLUMN IF NOT EXISTS format text
    CHECK (format IS NULL OR char_length(format) BETWEEN 1 AND 64),
  ADD COLUMN IF NOT EXISTS duration_seconds integer
    CHECK (duration_seconds IS NULL OR duration_seconds >= 0),
  ADD COLUMN IF NOT EXISTS published_at timestamptz,
  ADD COLUMN IF NOT EXISTS views bigint
    CHECK (views IS NULL OR views >= 0);

-- Fast-rising lookup for the Top 10 / dashboard without scanning every signal.
CREATE INDEX IF NOT EXISTS idx_public_trend_signals_velocity
  ON public.public_trend_signals (period_type, velocity_score DESC NULLS LAST)
  WHERE velocity_score IS NOT NULL;
