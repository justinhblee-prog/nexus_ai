# NEXUS Discovery and Analytics API Contract

## Discovery radar

### GET /api/radar/{period}

Returns cached discovery records only. A read request never triggers external feed scans.

- `period`: `daily` or `weekly`
- `items[]`: source-attributed topic records
  - `region`, `source_name`, `source_url`
  - `source_rank`: position within that source's own feed
  - `source_score` and `source_score_label`: present only when the source provides a native score (currently Hacker News points)
  - `est_views`, `avg_cat_views`, `growth_pct`, `viral_score`: null until a comparable verified source exists
  - `source_status`, `source_error`, `source_is_stale`: status from the latest scan for the requested period
- `scan`: last scan timestamp, status, item count, and per-source result summary (inline credentials in source errors are redacted with `[REDACTED]`, matching `/api/ops/metrics` and persisted scan status)
- `data_status`: `not_scanned`, `fresh`, `partial`, or `stale`
- `global_ranking_available`: false until cross-source metrics are comparable

### POST /api/radar/scan/{period}

Explicitly starts a scan and returns the actual fetched item count and source-level scan result. Partial source failures are reported as `partial`; a total failure is reported as `failed`. The last successful rows for failed feeds are retained and marked stale rather than silently deleted.

### Automatic production selection

Automatic production selects fresh, successful source rows using source-local order and a balanced region rotation. It does not combine Hacker News points with RSS order or fabricate a global viral ranking.

## Interest-first Shorts discovery

Discovery candidates use these audience-interest categories: Entertainment, Animals & Nature,
Food & Cooking, Beauty & Fashion, Technology & AI, Travel & Lifestyle, Sports & Gaming,
Knowledge & Discovery, People & Culture, and Products & Shopping. Crime, violent incidents,
and disaster headlines are marked as public-interest signals and excluded from ordinary
Shorts production queueing. Unknown topics remain reviewable rather than being guessed.

The optional YouTube adapter reads the regional `mostPopular` chart from YouTube Data API v3.
As documented by YouTube, this chart currently covers trending music, movies, and gaming;
it is not a general-interest or Shorts-specific chart. It therefore supplements discovery
for those verticals and does not satisfy broad audience-interest coverage on its own.
It retains videos up to 180 seconds and records provider-returned views, likes, comments,
duration, publish time, average views per hour since publication, and engagement rate.
Average views per hour is not measured growth velocity. The API does not certify that these
videos are YouTube Shorts, so they remain `short_form_candidate_format_unverified` and are
not eligible for automatic Shorts recommendations. Actual verified Shorts-format evidence
is required to open that gate. Retention and share counts remain unknown when unavailable.

The adapter is disabled by default. Enabling requires both
`NEXUS_YOUTUBE_SHORTS_DISCOVERY_ENABLED=true` and a server-side
`NEXUS_YOUTUBE_DATA_API_KEY`. Requests are read-only, on-demand, restricted to a configured
market allowlist, and capped at 20 markets per scan (default 10). No video rows are persisted.
Review API quota and YouTube API Services terms before enabling it.

## Analytics

### GET /api/analytics/summary

Returns local production and publishing facts:

- Job totals and counts by stage/channel
- Confirmed private uploads, uploads in progress, privacy-unverified uploads
- Daily/weekly discovery scan state and source health

YouTube Analytics now uses per-channel OAuth tokens and returns actual provider metrics when the required read-only scopes are granted.

- Required scopes: `https://www.googleapis.com/auth/yt-analytics.readonly` and `https://www.googleapis.com/auth/youtube.readonly`. Upload permission remains separate as `youtube.upload`.
- Old upload-only tokens return `status=scope_required`; the Streamlit review/publishing UI offers a channel-specific re-consent flow.
- `platform_metrics.status`: `connected`, `partial`, `scope_required`, `not_connected`, or `error`.
- Actual fields: current `subscriber_count`, `views_28d`, `watch_minutes_28d`, `average_view_duration_seconds`, `engagement_rate`, `subscribers_gained_28d`, `subscribers_lost_28d`, provider period, source, and update time.
- Engagement rate is calculated from provider-returned likes, comments, and shares divided by provider-returned views. When views are zero (or any required input is unreported), engagement rate and average view duration are `null`, not `0`.
- Missing provider columns/rows, hidden subscriber counts, and metrics reported by only some connected channels are returned as `null` (never coerced to `0`); a total is reported only when every connected channel reported that metric.
- `GET /api/analytics/summary?refresh=true` bypasses the 15-minute in-memory cache.
- Revenue remains null with `revenue_status=monetary_scope_not_requested`. The monetary scope is not requested automatically; revenue must not be estimated.
- Channels without a valid read-only token remain null and are listed with per-channel status. Partial connection never silently presents missing channels as zero.


## Operations

### GET /api/ops/metrics

Returns queue/scheduler/pipeline counts, source health, last daily/weekly radar scan, oldest pending queue timestamp, and recent audit-event activity.

No endpoint estimates views, growth, revenue, or cross-source popularity without provider evidence.


## Ordinary Shorts queue topic policy

The interest taxonomy is applied again at the durable queue boundary, not only in discovery presentation. Topics classified as `public_interest` (including crime, violence, disasters, and other excluded public-interest headlines) are rejected before any queue write through the generic enqueue helper, the single-topic API, and bulk queue API. Bulk submissions validate every topic before inserting any item, so a rejected line cannot leave a partially queued batch. The legacy `topics.txt` importer skips excluded rows, queues eligible rows, and records the number filtered in its audit event. This is an ordinary Shorts production-queue policy; it does not assert that the source topic is false or unimportant.
