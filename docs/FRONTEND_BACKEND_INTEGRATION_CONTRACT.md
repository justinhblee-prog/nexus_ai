# NEXUS Frontend / Backend Integration Contract

Status: working contract for parallel implementation
Branch: `feat/nexus-workspace-ui-four-layouts`
Updated: 2026-11-27

## Product invariants

- Seven workspaces: Dashboard, AI Content Studio, Discovery, Review, Publishing, Analytics, Operations.
- The four dashboard presentation modes (Intelligence, Creator, Global Analytics, Executive Intelligence) are views over the same data and capabilities. They must not fork business logic or fabricate metrics.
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
- Response includes `items[]`, `scan`, `market_summary.KR|US|JP|GB`, `period_type`, `available`, `ranking_basis`, `global_ranking_available`, and `growth_series_available`.
- Each market summary exposes `signal_count`, `source_count`, `sources[]`, `growth_signal_count`, `stale_signal_count`, `top_signal`, and `best_source_rank`. Summary counts are calculated from the full fetched inventory before the returned `items[]` list is capped; they are not truncated by the UI page size. These are counts and source-local rankings, not a cross-platform viral score.
- Google News RSS and Google Trends Trending RSS are collected per KR/US/JP/GB, with Hacker News and BBC News retained. Google Trends `approx_traffic` is preserved as its native approximate traffic count; Hacker News points remain separately labeled.
- Successful-source observations are appended to `public_trend_signal_observations` with source-native score, label, rank and observation timestamp. Growth is computed only from two observations of the same source/region/topic with the same score unit; stale/failed sources are never assigned fresh growth. The UI may render per-signal history sparklines where at least two observations exist. A globally normalized cross-platform rank remains unavailable until comparable platform signals exist.

- If the shared inventory is empty or entirely stale and NEXUS_TREND_ON_DEMAND_ENABLED=true, the authenticated trends endpoint may return a five-minute cached, read-only snapshot from the same free public RSS sources. This path performs no SQLite/Supabase writes, labels the result as on-demand public feeds, and never invents growth/history. The flag defaults false in local/compose configuration; only the integration Preview opts in.

### Creator Studio job contract

- `POST /api/hosted/workspaces/{workspace_id}/jobs` accepts existing `channel_id`, `topic`, `title`, `script`, `platform_ids`, `platform_locales`, and optional `studio_settings`.
- `studio_settings` is persisted separately in `shorts_job_studio_settings` through `save_hosted_shorts_job_studio_settings`; writes are authenticated, tenant-scoped, editor-role gated, and allowed only while the job remains queued.
- Supported fields: `voice_profile` (any Korean-capable voice in `voice_profiles.VOICE_CATALOG`: 5 female, 6 male), `voice_rate` (-20..30), `voice_pitch` (-10..10), `caption_style` (nexus/minimal/high_contrast), `caption_language` (ko-KR), and `scene_plan[]` (up to eight prompts).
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

## Verified per-market trend fallback — 2026-12-02

- The authenticated trends endpoint evaluates freshness independently for every configured market in `country_coverage[]` (currently 46 market locales). A healthy shared inventory in one market must not suppress fallback for another configured market with no fresh shared signals. This registry is broad market coverage, not a claim of complete coverage of every country.
- When `NEXUS_TREND_ON_DEMAND_ENABLED=true`, the endpoint may fill only missing/stale markets from the read-only public-feed snapshot. Fresh shared records remain authoritative and are not replaced or duplicated by fallback records.
- Each item identifies provenance: `shared_public_signals` or `on_demand_public_feeds`. The response exposes `fallback_regions`, mixed scope when applicable, fallback scan metadata, and updated market summaries for markets actually filled.
- If the flag is false or no fallback records are available, the existing shared result is returned unchanged. The flag remains off by default; this behavior does not activate workers or write trend rows to Supabase.
- Regression coverage: `test_trend_endpoint_fills_only_missing_markets_from_on_demand_public_feeds` preserves a stored KR signal, avoids a duplicate KR fallback, and fills configured markets that lack fresh shared signals from the snapshot.

## Follow-up correction — source-local deduplication and visible fallback capacity (2026-12-02)

- Shared trend deduplication is scoped to `(region, source_name, normalized_topic)`. The same topic observed by Google News and Google Trends in one market remains two distinct source-local signals; only repeats from the same source/market are collapsed.
- Fallback eligibility uses the full per-market `market_summary` counts (`signal_count > stale_signal_count` means that market has fresh shared inventory), not only the first 100 display rows. A healthy market whose rows fall outside the visible page is not incorrectly treated as missing.
- The 100-row response budget reserves space for up to 25 on-demand signals per missing market, ranked by source-local rank, so healthy-market rows cannot crowd all fallback rows out of the visible response. Provenance remains explicit.
- Regression coverage: same-topic cross-source retention; full-market summary freshness despite page truncation; and fallback visibility with a full stored page.

## Freshness contract refinement — confirmed successful source observations

- Market summaries expose `fresh_signal_count`, counting only signals whose source is explicitly marked successful in the latest scan. Unknown source health is not silently treated as fresh.
- The authenticated fallback decision uses this field (with legacy `signal_count - stale_signal_count` compatibility for older response fixtures). A market with records outside the visible page is still recognized as fresh when its market summary reports successful observations.

- On-demand snapshots also expose `fresh_signal_count`; because each included item comes from a successfully fetched public source, the count equals that market's snapshot `signal_count`. The field is therefore consistent between shared and fallback market summaries.


## Global market registry and freshness contract — 2026-12-02

- The current public-feed registry configures 46 market locales with country-local Google News RSS and Google Trends Trending RSS feeds, plus Hacker News and BBC News. This is not complete worldwide country coverage; the UI must label the configured count and observed count separately.
- `country_coverage[]` is the authoritative full configured-market inventory. When on-demand fallback is enabled, the API checks every configured region rather than a hard-coded four-market subset, and only fills markets without fresh shared signals.
- `fresh_signal_count` counts only shared signals whose source status is confirmed successful in the latest scan. On-demand snapshot summaries set it to the count of items fetched successfully for that market. Unknown or failed source health is not considered fresh.
- The country coverage list is expanded by default. Markets with no successful observation are explicitly shown as not observed; a successful empty scan is distinct from a source failure. Neither state means that a country has no trends.
- Global time series count persisted observations and observed markets/sources. They are volume measures, not a cross-platform popularity score. Global ranking remains unavailable until comparable native metrics exist.


## Discovery provenance handoff into Creator Studio — 2026-12-02

- The Discovery `Studio에서 제작` action transfers the selected topic together with region, source name, HTTPS source URL, native source score/label, source-local rank, and observation timestamp.
- Studio displays this as a distinct `DISCOVERY SOURCE CONTEXT` brief. The user can explicitly detach the source context without changing the topic or script.
- On job creation, the optional context is included in `studio_settings.trend_context` and persisted with the job's existing `shorts_job_studio_settings` JSON record. No additional table or migration is required.
- The API accepts only configured market region codes (plus the explicit `GLOBAL` legacy scope), HTTPS source URLs, numeric source scores, positive integer ranks, and bounded metadata. Unknown fields and invalid URLs/regions fail with 422 before the atomic create RPC.
- Context is provenance metadata, not a script prompt or popularity score. It is retained with the job for auditability; the renderer continues to consume only voice, scene, and caption settings.
- Saved topic-queue items restore their stored region/source metadata when opened in Studio. Manual topics without provenance remain untagged.

## Coupang Partners link queue, watcher API keys and JTRENDS publish queue — 2026-12-21

- `coupang_link_requests` stores one row per `(workspace_id, draft_id, slot_index)` with `keyword`, `product_name`, `short_url`, `status` (`pending` / `done` / `failed`) and `error`. The block editor's "쿠팡 링크 대기열 등록" (and the 03 approval preview editor) queues each `{{LINK_n}}` CTA's search keyword through `POST /api/hosted/workspaces/{workspace_id}/coupang-link-requests` (editor+); `GET` returns the current status per slot for polling.
- `GET /api/coupang-targets?status=pending&limit=20` returns pending keywords (`link_variable: "LINK_n"`) for the home-PC Coupang bot. `POST /api/coupang-links` accepts `{id}` or `{draft_id, slot_index}` plus `short_url` and `status` (`done` requires an `https://link.coupang.com/...` URL). A `done` report fills the matching CTA block URL in `blog_editor_docs` and replaces `{{LINK_n}}` (including `{{ LINK_n }}`) in the linked `naver_blog_drafts` `body_lines`, `markdown` and `html`, then reports `applied: {editor_docs, publish_drafts}`.
- Both watcher endpoints accept either a verified Supabase bearer token (existing hosted watcher flow) or a workspace-scoped `X-Api-Key: nxk_...` header. Keys are issued once under Settings > 외부 워처 · 비서 API 키 (`GET/POST /api/hosted/workspaces/{workspace_id}/api-keys`, `POST .../api-keys/{id}/revoke`, owner/admin only); only the SHA-256 hash and `nxk_xxxxxxxx` prefix are stored. `X-Api-Key` requests reach only the two `SECURITY DEFINER` RPCs (`coupang_targets_by_api_key`, `coupang_link_report_by_api_key`) and no workspace table, and the key is rejected once its creator is no longer an owner/admin/editor. Local single-user mode uses `NEXUS_WATCHER_API_KEY` for the same header.
- The block editor shows live JTRENDS spec badges: images 2+ (gate), 2,000–2,800 characters (advisory), Coupang Partners disclosure (gate), and a `{{LINK_n}}` or https CTA (gate). Only a post passing all gates can be sent to the Naver publish queue (`네이버 발행 큐로 보내기`) or Tistory queue (`티스토리 발행 대기열 등록`), which store the post in `naver_blog_drafts` as `status: "pending"` with `post_id: "<draft_id>:<channel>"`, `body_lines`, `images`, and `html`; human approval stays on 03 review/04 publish.
- `naver_blog_drafts.html` is added by migration `20261221130000_nexus_coupang_link_requests.sql`; manifest rows now include `html` and `unresolved_links` (remaining `{{LINK_n}}` placeholders in link order) so the Naver/Tistory watcher only receives posts whose Coupang links have been issued.
