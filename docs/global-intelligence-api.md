# Global Intelligence API and collection

## Read endpoint

`GET /api/hosted/workspaces/{workspace_id}/intelligence?limit=100&region=KR` (the `region` filter is optional; it accepts only configured market codes)

The endpoint requires an authenticated hosted session and verifies workspace membership before reading the shared public trend store. The default response size is 100 signals; callers may request 1–500 signals.

## Optional selected-trend news evidence

The intelligence response includes `gdelt_evidence_enabled`, which is false unless the server environment variable `NEXUS_GDELT_EVIDENCE_ENABLED=true` is explicitly set. When enabled, the selected-trend panel exposes a manual news-evidence action. No GDELT request is made merely by loading the dashboard or selecting a trend.

`GET /api/hosted/workspaces/{workspace_id}/intelligence/news-evidence?query=...&timespan=7d&limit=30`

- Requires an authenticated hosted session and workspace membership.
- The query must contain 1–500 characters; response limit is 1–50 articles.
- Uses the public GDELT DOC 2.0 API with no API key; requests through one server process are paced at least five seconds apart.
- Returns article title, source URL, source country, language, domain, and GDELT seen time where provided.
- Response is ephemeral (`persisted=false`); it does not update trend counts, country coverage, timelines, or propagation edges.
- Article mentions are not proof of trend origin, popularity, sentiment, or causal cross-market propagation.
- The feature is disabled by default. It is not a scheduled collector and has no automatic background execution.

The GDELT provider can be temporarily unavailable or rate limited. The API maps provider errors to generic 502 responses rather than returning provider payloads to the browser.


Example response:

```json
{
  "as_of": "2026-12-03T00:00:00Z",
  "total": 1,
  "regions": [{"country_code": "KR", "trend_count": 1}],
  "trends": [{
    "topic": "Example topic",
    "country_code": "KR",
    "category": "",
    "language": "",
    "source": "Google Trends KR",
    "source_url": "https://trends.google.com/trending?geo=KR",
    "reach_estimate": null,
    "source_score": 82,
    "source_score_label": "Provider index",
    "source_rank": 1,
    "velocity_pct": null,
    "observed_at": "2026-12-03T00:00:00Z"
  }]
}
```

Unknown measurements stay `null` and render as an em dash. Do not infer reach, velocity, category, or coverage from missing fields. A trend's `observed_at` is populated only from an explicit, parseable ISO-8601 provider observation timestamp; malformed values are omitted. The snapshot `as_of` is the latest valid provider observation instant across all input rows (including rows beyond the display limit), compared in UTC; the original timestamp string is retained in the response. The signal row's `created_at` is a NEXUS storage timestamp and is not substituted when provider observation time is unavailable. Source-local score and rank are kept distinct from estimated views. Source rank percentile (`source_rank_percentile`) is a relative position within the same `(region, source)` result group (`rank_scope=same_region_and_source`), not a provider reliability/confidence score and not comparable across providers or markets. Equal provider ranks receive the same average-position percentile; a one-item group has no percentile (`null`). Provider score values remain in their original units and labels; NEXUS does not normalize unlike provider scales into a synthetic trust score. Only HTTP/HTTPS source links are accepted. The dashboard also renders the API's `country_coverage`, `category_summary`, and `cross_market_topics` aggregates. Each `country_coverage` row distinguishes `signal_count` (all returned signal rows) from `fresh_signal_count` (rows whose `source_status` is `success` and whose `stale` flag is false) and `stale_signal_count`. Source health is reported separately through `configured_source_count`, `successful_source_count`, and `failed_source_count`; Market source health also exposes `unknown_source_count` and `source_health_status`: `healthy` means all configured sources succeeded, `degraded` means successes and failures coexist, `unavailable` means all configured sources failed, `incomplete` means at least one source has an unrecognized/missing status without a success or failure, and `unknown` means no market-scoped source health was supplied. This health classification is independent of `coverage_status`: a market can have fresh signals and still have degraded source health. The `global_summary.source_health_market_counts` object rolls up configured markets by those five states, and `source_health_observed_market_count` counts markets with any source-health metadata. Markets with unknown health are not silently counted as healthy or unavailable. `latest_observed_at` is populated only from rows explicitly marked `timestamp_basis=source_observed_at` and may be null. `latest_recorded_at` and `latest_timestamp_basis` expose the newest history timestamp separately; collector-generated history uses `scan_completed_at`, which is a collection-completion proxy and must not be displayed as actual provider observation time. Cross-market first-observation gaps reject `scan_completed_at` because scan completion order cannot establish when a trend emerged in each market. `coverage_status` is one of `observed`, `stale_only`, `scanned_no_signals`, `source_failed`, or `not_observed`. `source_failed` is used only when configured market sources are all explicitly failed; if any source status is unknown or unrecognized and none succeeded, coverage remains `not_observed` rather than overstating a complete failure. Clients must use `fresh_signal_count` for current map intensity, live keyword/momentum summaries, and query eligibility; historical rows may remain visible in evidence lists but must not be presented as current activity. A market with no fresh signals is not evidence that the topic is absent from that market. Each persisted cross-market evidence entry includes `evidence_id` when its earliest matching observation exposes an immutable `observation_id`; fallback signal-record evidence has no observation ID. The UI displays this ID for traceability. The ID is provenance only and does not itself establish a directional market relationship or authorize a propagation arc. The same optional `evidence_id` is exposed for cross-language canonical-identity evidence when a matching persisted observation is available; canonical identity still does not establish a directional propagation relationship. When the opt-in on-demand fallback fills a market, exact-title overlap groups are merged with those fallback signals as well as persisted signals. Fallback evidence is marked `timestamp_basis=signal_record_created_at`; it is a record-creation timestamp, not a provider observation time, and must never be used to draw source-observation sequence paths. Existing persisted observation evidence retains its original timestamp basis. For each `cross_market_topics` entry, `market_count` counts listed signal markets, while `markets_without_source_evidence` identifies markets that lack an individual evidence record with a non-empty source name or valid source URL. A market may therefore contribute to the market count without being treated as source-attributed coverage; clients must display this disclosure rather than implying every listed market has verifiable source evidence. The response also includes `global_timeseries` (daily totals across observed markets) and `market_timeseries` (daily counts by region). These are computed only from persisted `public_trend_signal_observations`, sorted oldest-to-newest, and may be empty when history is unavailable or no observations exist. `global_timeseries[].observation_count` is an observation volume, not unique topics, views, or a popularity score; `market_count` and `source_count` describe the markets and distinct sources represented that day. Each `market_timeseries` point also exposes `observations_per_day` (the persisted observation count for that calendar day), `previous_day_observation_count`, `day_over_day_change_pct`, and `comparison_status`. The percentage is populated only when the immediately preceding calendar day has an observed bucket with a positive count; gaps and zero baselines remain null rather than being interpolated. This is an observation-volume change, not a change in search demand, audience reach, or popularity. Across `market_summary`, `category_summary`, `cross_market_topics`, `cross_language_topics`, and `global_summary.observed_source_count`, a distinct source is identified by a case-insensitive provider name when present, otherwise by its normalized valid source URL; URL-only records are included, and records with neither identifier are excluded. Current signal deduplication retains the source URL even when the provider name is blank, so same-title articles from different URL-only feeds remain separate. Source-local rank percentiles are calculated only within the same market and identified source; unattributed records do not share a fabricated comparison cohort. Historical article matching uses market, normalized topic, and normalized article URL as the stable article key, so missing or changing provider display names do not break history continuity and distinct article URLs remain separate. Observation time-series source counts use the provider-name-or-normalized-URL identity rule, including URL-only observations. Feed health for URL-only signals is resolved only by an exact normalized match against the scan summary's `source_url`; host, region, or display-name similarity is not treated as proof of provider success. The dashboard plots the most recent 14 available dates and does not synthesize missing dates. The market-timeseries replay displays its selected date, persisted observation total, and observed-market count in an overlay mounted inside the world-map frame; markets with observations on that date are highlighted on the map. The overlay is present even before playback starts and shows a localized idle prompt. Coverage notes are read from `global_summary.coverage_note`; category bars are relative to the largest returned category count, not a global popularity score. Each cross-market topic may also include `market_metrics`: `by_market` summarizes first/last recorded observation timestamps and the count of timestamped evidence records per region; `first_observation_gap` compares the first recorded observation in the two earliest markets only when both earliest records use the same non-empty `timestamp_basis`; otherwise it is `null` and `first_observation_gap_status` is `mixed_or_missing_timestamp_basis`. `first_observation_gap_status` is `comparable_timestamp_basis` when the comparison is valid, or `insufficient_markets` when fewer than two markets have valid timestamps. Each market's `timestamp_basis` belongs to its earliest timestamp, not the first row returned. This prevents mixing provider observation time (`source_observed_at`), NEXUS record-creation time (`signal_record_created_at`), and collector scan completion time (`scan_completed_at`). Hosted collector history currently uses `scan_completed_at` when the provider does not supply an observation timestamp; this is an ingestion-time proxy, not the time the trend was first observed by the provider. Clients must not label it as an actual source-observation time or use it to infer provider-level lead/lag. A valid gap remains `descriptive_only_not_causal`. Missing or invalid timestamps are excluded from timing calculations. These metrics describe the stored evidence window only; they are not market growth rates, source-normalized popularity, or proof of transmission.

## Collection and persistence

`.github/workflows/nexus-public-trend-collector.yml` is the opt-in free GitHub Actions collector. It has a six-hour scheduled trigger and supports manual dispatch. Scheduled and push-triggered runs are deliberately read-only skips; live collection is permitted only for a manual dispatch after the repository variable `NEXUS_TREND_COLLECTOR_ENABLED=true`, the `confirm_live_write=true` input, and the required secrets are all present. It uses public Google News/Google Trends RSS feeds and Hacker News; it does not require a paid trend API.

The collector requires repository Actions secrets:
- `NEXUS_SUPABASE_URL`
- either `NEXUS_SUPABASE_SECRET_KEY` or `NEXUS_SUPABASE_SERVICE_ROLE_KEY`

If credentials are absent, the workflow exits safely without writing to Supabase. Keep privileged keys in GitHub Actions secrets only; never expose them in browser code.

Current trend signals and scan status are persisted independently from append-only observations. If the observation-history table is not deployed yet, the worker keeps current signals and scan status but skips history; it does not invent historical data.

## Approval and Studio handoff

The workspace shell mounts this module at the top of the Global Intelligence dashboard and sends a selected signal to the existing `/trend-approvals` request endpoint. A selection never creates a production job directly. Only an approved trend is handed to AI Content Studio, and the existing workspace policy and human review remain authoritative. Final YouTube publication remains private by default.

## Frontend assets

Load `frontend/global-intelligence.css` and `frontend/global-intelligence.js`, then call:

```js
NexusGlobalIntelligence.mount({
  root: document.querySelector("#global-intelligence-root"),
  workspaceId: activeWorkspaceId,
  accessToken: session.access_token,
  onSelect: requestFirstStageTrendApproval
});
```

The module emits `nexus:trend-selected` with `detail.trend` and optionally invokes `onSelect`. The host workspace owns the approval request and Studio navigation so that existing authentication, authorization, and approval controls remain the enforcement boundary.

## Production migration gate

The current live Supabase project must have the approval-policy migration applied before the first-stage approval API can operate. That migration is explicitly marked for production only after explicit approval. Do not apply it automatically from CI or from a preview deployment.


## Verified cross-language topic groups

The response includes `cross_language_topics`, `canonical_identity_metadata_available`, and `global_summary.cross_language_topic_count`. Groups are built only from explicit canonical metadata on current market signals. A qualifying record must have:

- `canonical_topic_id`: stable, namespaced identifier (maximum 128 characters)
- `canonical_topic_label`: canonical display label
- `canonical_topic_language`: language tag
- `canonical_topic_match_method`: `curated_alias_registry`, `human_verified`, or `provider_entity_id`
- `canonical_topic_evidence` or a safe HTTPS `canonical_topic_evidence_url`

A group requires at least two configured country markets and two language tags with the same canonical ID. `GLOBAL` source scope and unknown regions do not count as country markets. Conflicting labels or match methods are withheld. Each evidence item retains the localized title, market, source, timestamp, and identity evidence. This is entity identity, not a causal propagation edge.

The additive migration `20261209010000_nexus_multilingual_topic_identity.sql` is not automatically applied. Before it is installed, the reader falls back to the legacy select list and reports `canonical_identity_metadata_available=false`. No existing rows are backfilled or assigned guessed IDs.


## Local cross-language candidate review API

The local collector exposes a review queue separate from the hosted workspace trends API:

- `GET /api/radar/identity-candidates?status=pending_human_review&limit=100` returns candidate pairs and their two source records.
- `POST /api/radar/identity-candidates/{candidate_id}/review` accepts `decision` (`approve` or `reject`), `reviewer_id`, and `review_note`. Approval additionally requires `canonical_topic_id` and `canonical_topic_label`.
- A candidate remains unverified until a human explicitly approves it. Approval is refused if either source observation no longer matches the current local trend inventory.
- Approved identity fields use `human_verified` and are synchronized by the opt-in hosted trend worker to `public_trend_signals` and `public_trend_signal_observations`. The worker remains disabled unless explicitly enabled; this change does not run it or write to hosted Supabase.


Candidate review is intentionally local-only: only `127.0.0.1` and `::1` callers may read or review this SQLite queue. Hosted workspace endpoints do not expose or approve local candidate rows.


### Replay lifecycle on market selection

Selecting a country—including reselecting the already active country—stops an in-progress dated-observation playback before the market detail request begins. The selected date remains visible, and the world map stays mounted; the replay does not continue advancing while the right-side country panel is changing. This is a UI lifecycle rule only and does not alter stored observations.


### Cross-market timestamp test maintenance

The timestamp provenance regression test now asserts the renderer's direct `timestamp_basis` conditional, matching the current source-observation versus recorded-time fallback. This removes a stale intermediate-variable expectation without changing runtime behavior.


Country selection also pauses dated-observation playback when the clicked country is not yet configured as a collection market. The country boundary and empty-state detail update without fabricating market observations; the active playback timer is stopped consistently for both configured and unconfigured countries.


For countries outside the configured collection markets, the right-side detail panel remains in place and explicitly reports that collection is not configured. Its summary, metric labels, and empty-state messages use the active KO/EN/JA locale; no market signals are fabricated for countries without configured sources.


## Evidence-backed directional market relationships

The hosted intelligence response now includes `relationships`, read from the additive `public_trend_market_relationships` table. Each rendered candidate must have distinct configured endpoint markets, kind `source_link` or `documented_association`, status `observed_relationship`, at least two immutable observation IDs, and a traceable HTTP(S) evidence URL. The migration trigger verifies that the referenced observation IDs are distinct and include persisted observations from both endpoint markets. Browser roles are read-only; only `service_role` can write relationship rows.

If the migration is not installed, the API returns an empty `relationships` array and keeps the dashboard available. Exact-title overlap, canonical identity, timestamp order, and hypotheses are never converted into directional routes. The schema and API reader are now present; a trusted collector/curation writer and live evidence records are still required before real arcs can appear. Applying the migration to live Supabase remains approval-gated.


### Observation timestamp provenance

Observation history rows now carry an explicit `timestamp_basis`:
- `source_observed_at`: the provider explicitly supplied the observation timestamp.
- `signal_record_created_at`: NEXUS recorded the signal/scan; this is not provider chronology.

The hosted collector currently writes `signal_record_created_at` because its RSS ingestion path does not parse a provider observation timestamp. Existing history rows are backfilled to this basis by migration `20261214190000_nexus_observation_timestamp_basis.sql`. Legacy readers without the new column default to record-time semantics. The UI labels each clock basis, and cross-market elapsed-time comparisons require matching, recognized bases. Matching record times may describe NEXUS collection order but never prove propagation or causation. Apply the additive migration before enabling the hosted collector; live migration remains approval-gated.


### Time-series clock comparability

Market daily observation counts retain their raw recorded volume, but day-over-day changes are emitted only when both adjacent days contain one identical recognized timestamp basis (`source_observed_at` or `signal_record_created_at`). If one day mixes clock bases, or the adjacent day uses a different basis, `day_over_day_change_pct` and `previous_day_observation_count` are null and `comparison_status` reports `mixed_or_missing_timestamp_basis` or `incomparable_timestamp_basis`. Each market time-series row includes `timestamp_basis`; the UI displays that basis and withholds the percentage. This prevents provider-observation chronology from being compared with NEXUS collection chronology.


### Per-signal growth clock comparability

Current hosted scan scores use the NEXUS record-time clock. A growth percentage is now calculated only from prior observations explicitly classified as `signal_record_created_at`; provider-observed history is still returned with its own `timestamp_basis` but is not used to calculate growth against a NEXUS scan timestamp. This prevents a metric comparison from selecting its prior sample using incomparable clocks.


Growth calculation selects the latest prior observation after sorting the timestamp-basis-matching history chronologically. The underlying history query is descending for efficient retrieval, so the read model must not reverse that unsorted provider response when choosing the prior sample.
