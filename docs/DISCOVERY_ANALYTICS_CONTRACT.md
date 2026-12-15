# NEXUS Discovery and Analytics API Contract

## Discovery radar

### GET /api/radar/{period}

Returns cached discovery records only. A read request never triggers external feed scans.

- `period`: `daily` or `weekly`
- `items[]`: source-attributed topic records
  - `region`, `source_name`, `source_url`
  - `source_rank`: position within that source's own feed
  - `source_score` and `source_score_label`: present only when the source provides a native metric (Hacker News points or YouTube public view counts when the optional adapter is enabled)
  - `views`, `likes`, `comments`, `duration_seconds`, `views_per_hour_since_publish`, and `engagement_rate`: present only when returned by the optional YouTube adapter\n  - `est_views`, `avg_cat_views`, `growth_pct`, `viral_score`: null until a comparable verified source exists
  - `source_status`, `source_error`, `source_is_stale`: status from the latest scan for the requested period
- `scan`: last scan timestamp, status, item count, and per-source result summary
- `data_status`: `not_scanned`, `fresh`, `partial`, or `stale`
- `global_ranking_available`: false until cross-source metrics are comparable

### POST /api/radar/scan/{period}

Explicitly starts a scan and returns the actual fetched item count and source-level scan result. Partial source failures are reported as `partial`; a total failure is reported as `failed`. The last successful rows for failed feeds are retained and marked stale rather than silently deleted.

### Automatic production selection

Automatic production selects fresh, successful source rows using source-local order and a balanced region rotation. It does not combine Hacker News points with RSS order or fabricate a global viral ranking.

## Shorts-interest classification

Discovery records are classified into the NEXUS interest-first categories:
Entertainment, Animals & Nature, Food & Cooking, Beauty & Fashion, Technology & AI,
Travel & Lifestyle, Sports & Gaming, Knowledge & Discovery, People & Culture, and
Products & Shopping. Public-interest breaking events (including violent crime and
disasters) are retained as source signals but marked `excluded_public_interest`
and are not eligible for ordinary Shorts recommendations. Unknown topics are marked
`review_required`; the classifier does not guess.

Normalized trend rows expose `content_category`, `content_category_label`,
`shorts_recommendation_status`, `shorts_recommendation_eligible`,
`shorts_recommendation_reason`, and `video_performance_evidence`.
A search, RSS, or news trend is only a discovery candidate, never proof of Shorts
viewership. It remains `candidate_requires_video_evidence` and ineligible until
actual video-performance evidence is attached. The optional YouTube adapter can
collect public view, like, comment, duration, and publish-time data from each
configured market’s `mostPopular` chart. It filters to videos no longer than 180
seconds and reports views per hour since publication as an age-normalized average,
not measured growth velocity. The chart does not identify whether a video was
published as a YouTube Short; these rows are therefore marked
`short_form_candidate_format_unverified` and remain ineligible for automatic
Shorts recommendations. Only a separate verified Shorts-format signal plus actual
video metrics can open the recommendation gate. Missing retention, shares, and
other unavailable metrics remain unknown; they are never inferred from views.

The YouTube adapter is disabled by default and requires both
`NEXUS_YOUTUBE_SHORTS_DISCOVERY_ENABLED=true` and a server-only
`NEXUS_YOUTUBE_DATA_API_KEY`. It is read-only, on-demand, bounded to a configurable
market list and at most 20 markets per snapshot (default 10), and does not persist
video rows or enable scheduled collection. The configured API key must have YouTube
Data API v3 access; provider quota and terms must be reviewed before enabling it. Local automated queueing now skips public-interest incident topics and unclassified headlines; recognizable interest-category candidates may enter the existing approval-gated workflow, but their Shorts popularity is not asserted.

Current baseline public discovery sources remain Google News RSS, Google Trends
RSS, BBC News, and Hacker News. The optional adapter adds real public video
performance observations but does not yet establish a globally complete Shorts
ranking, audience retention, share counts, or verified Shorts-only inventory.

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
- Engagement rate is calculated from provider-returned likes, comments, and shares divided by provider-returned views.
- `GET /api/analytics/summary?refresh=true` bypasses the 15-minute in-memory cache.
- Revenue remains null with `revenue_status=monetary_scope_not_requested`. The monetary scope is not requested automatically; revenue must not be estimated.
- Channels without a valid read-only token remain null and are listed with per-channel status. Partial connection never silently presents missing channels as zero.


## Operations

### GET /api/ops/metrics

Returns queue/scheduler/pipeline counts, source health, last daily/weekly radar scan, oldest pending queue timestamp, and recent audit-event activity.

No endpoint estimates views, growth, revenue, or cross-source popularity without provider evidence.
