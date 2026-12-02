# NEXUS Frontend / Backend Integration Contract

Status: working contract for parallel implementation
Branch: `feat/nexus-workspace-ui-four-layouts`
Updated: 2026-11-27

## Product invariants

- Seven workspaces: Dashboard, AI Content Studio, Discovery, Review, Publishing, Analytics, Operations.
- The four navigation layouts (left sidebar, top navigation, compact icon rail, right sidebar) use the same NEXUS Editorial Dark theme and identical content hierarchy. Only the navigation dock position changes; they must not fork business logic or fabricate metrics.
- Appearance settings (palette, accent, density, typography/card treatment) are independent from the selected presentation mode.
- Human approval is mandatory before upload. Upload defaults to private. No automatic public transition.
- Missing measurements remain unavailable/null; never invent views, engagement, growth, or revenue.

## Existing frontend API calls observed in `index.html`

| Endpoint | Purpose | Current consumer |
|---|---|---|
| `GET /api/session/status` | Session/configuration state | Login gate |
| `POST /api/session/login` | Create session | Login gate |
| `POST /api/session/logout` | End session | Logout |
| `GET /api/radar/{daily|weekly}` | Discovery radar items | Discovery |
| `POST /api/create` | Enqueue a topic for a channel | Discovery / Studio |
| `GET /api/overview` | Channels and jobs overview | Dashboard / Studio |
| `GET /api/ops/metrics` | Queue, pipeline and source metrics | Operations |
| `GET /api/events?limit=N` | Recent operational events | Operations |

Existing response fields are consumed by the UI; avoid breaking them without a versioned migration.

## Required normalized data shapes

### Job
- `id`: stable identifier
- `channel_name`: channel label
- `topic`: topic/title
- `script`: nullable script text
- `video_path`: nullable generated asset path
- `status` and/or `stage`: explicit lifecycle state
- `created_at`, `updated_at`: timestamps
- `error`: nullable safe error summary

### Discovery item
- `id`, `topic`, `region`, `source_name`, `source_url`
- `matched_channel`, `rank_no`, `is_global_top10`
- Any quantitative field must be source-backed; absent data must be null.

### Overview
- `channels[]`
- `jobs[]`
- Include queue/pipeline state only when sourced from persisted backend state.

## Workspace responsibilities

- Dashboard: operational KPIs, channel performance, regional content mix, production queue.
- Discovery: source-backed trends, region filters, enqueue action.
- AI Content Studio: job creation, scripts/assets, progress and QA state.
- Review: QA result, preview, edit/re-review, explicit approve/reject.
- Publishing: approved jobs, destination/channel, publish result, privacy state.
- Analytics: source-backed performance and date/channel/region dimensions.
- Operations: queue health, retries/quarantine, source health, audit/event log.

## Parallel ownership / file coordination

- BACKEND-01: production queue, topic-to-video pipeline, job lifecycle and progress API.
- BACKEND-02: QA, review transitions, human approval, upload safety and audit trail.
- BACKEND-03: discovery/analytics/operations read models and source provenance.
- Frontend: `index.html`, presentation modes, navigation, appearance settings and API consumption.

All backend tasks must coordinate changes to `api_server.py` through this contract and avoid simultaneous conflicting edits. Backend task tickets are #2, #3, #4.

## Acceptance checks

1. A discovery item can be enqueued, generated, QA-checked, reviewed, approved, uploaded privately, and later measured where platform data exists.
2. No upload occurs before explicit human approval.
3. A retry or duplicate request cannot create duplicate active work or duplicate uploads.
4. UI shows loading, empty, partial-data, error, and stale-data states.
5. Four presentation modes show the same underlying facts; only hierarchy/layout changes.
6. Appearance customization does not change data, permissions, or workflow.
7. API and regression tests pass; no production deployment is part of this PR.


## Parallel implementation update — 2026-12-02

### Trend Intelligence read contract

- `GET /api/hosted/workspaces/{workspace_id}/trends?period=daily|weekly` remains behind the verified user JWT and workspace-membership check.
- Response includes `items[]`, `scan`, dynamic `market_summary`, `global_summary`, `country_coverage[]`, `cross_market_topics[]`, `period_type`, `available`, `ranking_basis`, `global_ranking_available`, and `growth_series_available`.
- The configured registry currently contains 46 market locales. Google News RSS and Google Trends Trending RSS are configured per market; Hacker News and BBC News remain additional feeds. This is 46 configured markets, not a claim of complete worldwide country coverage or 46 independent local publishers.
- Each market summary exposes signal/source counts, successful/failed configured-source counts, source names, growth/stale counts, top signal, best source rank, and a coverage status. Coverage states distinguish `observed`, `scanned_no_signals`, `source_failed`, and `not_observed`. A valid empty feed is a successful observation; a failed request or parse is not.
- `global_summary` reports configured markets, signal-observed markets, observed signals/sources, cross-market topic count, and a coverage note. `cross_market_topics[]` reports normalized exact-topic overlap across markets; `category_summary[]` groups observed signals by NEXUS content category and reports signal/market/source counts. Neither is a globally normalized popularity ranking.
- Summary counts are calculated from the full fetched inventory before returned `items[]` is capped. Source-local ranks and native scores are retained; no cross-platform viral score, fabricated growth, or synthetic zero-trend data is produced.
- Successful-source observations are appended to `public_trend_signal_observations` with source-native score, label, rank and observation timestamp. Growth is computed only from two observations of the same source/region/topic with the same score unit; stale/failed sources are never assigned fresh growth. The UI may render per-signal history sparklines where at least two observations exist. A globally normalized cross-platform rank remains unavailable until comparable platform signals exist.

- If the shared inventory is empty or entirely stale and NEXUS_TREND_ON_DEMAND_ENABLED=true, the authenticated trends endpoint may return a five-minute cached, read-only snapshot from the same free public RSS sources. This path performs no SQLite/Supabase writes, labels the result as on-demand public feeds, and never invents growth/history. The flag defaults false in local/compose configuration; only the integration Preview opts in.

### Creator Studio job contract

- `POST /api/hosted/workspaces/{workspace_id}/jobs` accepts existing `channel_id`, `topic`, `title`, `script`, `platform_ids`, `platform_locales`, and optional `studio_settings`.
- `studio_settings` is persisted separately in `shorts_job_studio_settings` through `save_hosted_shorts_job_studio_settings`; writes are authenticated, tenant-scoped, editor-role gated, and allowed only while the job remains queued.
- Supported fields: `voice_profile` (three Korean Edge TTS voices), `voice_rate` (-20..30), `voice_pitch` (-10..10), `caption_style` (nexus/minimal/high_contrast), `caption_language` (ko-KR), and `scene_plan[]` (up to eight prompts).
- The worker reads settings server-side and passes them to the local renderer. Edge TTS is preferred; existing free Google TTS fallback remains. Scene prompts guide per-sentence procedural visuals; caption style controls font/contrast treatment.
- Studio UI exposes title/script editor, reorderable scene sequence, voice profile/rate/pitch, caption style/language, and a signed private preview once render reaches review_pending. Human review remains mandatory.
- No voice provider or caption locale is claimed beyond the supported Korean renderer. No public upload is triggered by Studio creation.


## Ephemeral Creator Studio voice preview

- `POST /api/hosted/workspaces/{workspace_id}/voice-preview`
- Requires a valid Supabase bearer session and membership in the target workspace.
- Request JSON: `text` (1–500 characters), `voice_profile` (`ko-KR-SunHiNeural`, `ko-KR-InJoonNeural`, or `ko-KR-HyunsuMultilingualNeural`), `voice_rate` (-20 to +30), and `voice_pitch` (-10 to +10).
- Response JSON: `content_type: audio/mpeg`, `audio_base64`, and the selected `voice_profile`.
- Audio is generated with Edge TTS in a temporary serverless file, returned to the authorized browser, and deleted in a `finally` block. It is not persisted to Supabase Storage or the job record.
- This is a preview only; the final render still uses the voice and scene settings saved with the job. No paid API, public upload, or publication is triggered.
