# NEXUS Global Trend Propagation Experience

Status: implementation contract for the Global Intelligence command center  
Scope: one selected trend, observed cross-market propagation, explainable analysis, and a safe handoff to content creation.

## Product intent

A selected trend should feel like an intelligence event unfolding across a digital Earth—not a static choropleth with decorative arrows. The experience combines a cinematic propagation view with an evidence-first analytical briefing. Visual spectacle must never imply evidence that the collectors did not observe.

## Experience architecture

### 1. Propagation theatre

The primary surface is a large, dark, subtly dimensional world map. A selected trend becomes the focus object.

- **Origin pulse:** mark the earliest *observed* market/time in the available evidence window. Label it "earliest observed", not "origin", unless source timestamps establish a defensible origin.
- **Propagation arcs:** animate only supported market-to-market relationships. A relationship requires temporal ordering plus an explicit relationship signal (shared canonical topic/entity, source-linked repost/reference, or a documented cross-market association). Mere simultaneous popularity is not proof of transmission.
- **Market nodes:** encode observed intensity, acceleration, and evidence confidence separately. Node size must not silently combine unlike measures.
- **Arrival pulse:** show the first observed time for each market and the delay from the earliest observation.
- **Unknown markets:** remain neutral/unobserved. Never draw a completed path through them.
- **Replay controls:** play/pause, scrubber, previous/next, and 1x/2x/4x speed. Playback advances through stored evidence records and stops at the end; changing the scrubber or stepping manually pauses playback. Replay is a reconstruction of stored observations, not a live-stream claim.

Use a restrained luminous palette: deep navy space, cyan/blue observed signals, warm amber for attention/uncertainty, muted gray for unobserved, and rose only for source failure or negative risk. Motion should be layered and deliberate: a soft origin pulse, a moving particle on each evidenced arc, and a brief arrival bloom. Respect reduced-motion settings; provide a static equivalent.

### 2. Trend event timeline

A horizontal timeline synchronizes with the globe:
- first observation per market;
- subsequent signal increases/decreases;
- platform-specific first observations;
- source outages or missing intervals;
- major topic/entity changes.

Selecting a timeline event focuses the corresponding market and updates the briefing. Never interpolate missing observations as if they were measured.

### 3. Intelligence briefing

A conversational analyst panel answers, in priority order:

1. What changed? (observed facts and comparison window)
2. Where was it first observed, and what is the earliest defensible timestamp?
3. Which markets followed, and what evidence supports each relationship?
4. Which platforms/categories are contributing signals?
5. How does local context differ by market (language, related terms, sentiment/aspects only where available)?
6. What is uncertain or missing?
7. What should the operator investigate or create next?

Every claim must carry provenance: source, market, observed time/window, metric, and evidence status. AI-generated explanations must link back to the underlying records and clearly label hypotheses.

### 4. Platform DNA and market response

For each market, compare available Search, Video, Social, News, Commerce, Reviews, and Technology signals. Only render categories with actual source observations. Missing categories are "not observed", not zero.

Show:
- contribution by source/category;
- signal velocity only when comparable historical samples exist;
- sentiment/aspects only when the source supports them;
- localized terms and topic variants;
- source health and freshness.

Avoid comparing raw views, searches, mentions, and sales as though they share a unit. Use normalized indices only when the normalization method, baseline, and coverage are disclosed.

### 5. Predictive frontier

Future spread is a separate, explicitly predictive layer—not an extension of observed arcs. Candidate markets should include:
- predicted likelihood/range and forecast horizon;
- model/version and last training/evaluation window;
- evidence features used;
- confidence/calibration status and uncertainty interval;
- reason the market is a candidate;
- abstention when coverage or sample size is inadequate.

Predicted nodes/arcs use a dashed amber treatment and a persistent "Forecast" label. They must never be counted as observed reach.

### 6. Opportunity engine handoff

The selected trend can be sent to AI Content Studio with a structured brief:
- canonical trend/topic and localized variants;
- target market(s) and rationale;
- platform fit supported by observed data;
- audience/context notes and source citations;
- suggested angle and freshness window;
- confidence and known data gaps.

The handoff creates a draft/production candidate only. It must not bypass policy checks, human review, or private-by-default publishing controls.

## Visual hierarchy

1. **Hero:** selected trend title, category, observation window, evidence freshness, and map replay controls.
2. **Digital Earth:** dominant canvas (roughly 55–65% of the first desktop viewport width), with observed arcs and selectable market nodes.
3. **Analyst rail:** concise AI briefing, key evidence, uncertainty, and next investigative question.
4. **Evidence strip:** market arrival timeline and platform/category response.
5. **Deep analysis:** market comparison, topic evolution, sentiment/aspects, source health, and forecast candidates.
6. **Action:** "Create content brief" handoff to AI Content Studio.

The same semantic content must remain usable in the four approved themes (Spotify, Pinterest, RunwayML, Apple). Themes may alter composition and visual treatment, not data semantics or evidence labels.

## Data contract (conceptual)

A propagation event should be representable without fabricating values:

```json
{
  "trend_id": "stable-canonical-id",
  "window": {"from": "ISO-8601", "to": "ISO-8601"},
  "markets": [{
    "market_code": "KR",
    "status": "observed | scanned_no_signals | source_failed | not_observed",
    "first_observed_at": "ISO-8601 or null",
    "metrics": {"signal_count": null, "velocity": null, "normalized_index": null},
    "sources": [{"source_id": "provider-id", "category": "search", "observed_at": "ISO-8601"}]
  }],
  "relationships": [{
    "from_market": "KR",
    "to_market": "JP",
    "kind": "source_link | temporal_topic_match | analyst_hypothesis",
    "evidence_ids": ["immutable-evidence-id-from-market-a", "immutable-evidence-id-from-market-b"],
    "confidence": null,
    "status": "observed_relationship | inferred_relationship"
  }],
  "forecasts": [{
    "market_code": "US",
    "horizon": "PT24H",
    "probability": null,
    "interval": null,
    "model_version": null,
    "status": "forecast"
  }]
}
```

The schema is illustrative. Do not persist or expose a field as observed unless its source and semantics are established. Null means unavailable; it must not be coerced to zero. Relationship confidence must not be invented when the underlying model does not produce it.

## Current evidence-timeline implementation

The selected-trend panel renders a **chronological source-observation ledger** from the available cross-market evidence records. Entries are ordered by parsed ISO-8601 record time, with missing or malformed timestamps placed last. Each entry retains its market, source name, timestamp, and validated source link when available.

The ledger is labelled **observation order — not a propagation path**. Timestamp order alone never creates a directional map connection. The map renderer now draws an arc only when the API supplies an explicit relationship with distinct supported market coordinates, `kind` equal to `source_link` or `documented_association`, `status=observed_relationship`, and at least one non-empty immutable `evidence_ids` entry. Inferred relationships, analyst hypotheses, exact-title overlap, shared timestamps, and missing evidence IDs are not drawn as observed routes. Each accepted arc exposes its evidence count in the SVG title.

The authenticated intelligence API now reads the dedicated `public_trend_market_relationships` collection and exposes only rows with configured, distinct endpoint markets, a supported kind/status, a safe HTTPS evidence URL, and 2–20 distinct canonical observation UUIDs. The UI further requires every relationship evidence ID and both endpoint markets to occur in the selected trend’s own evidence set; workspace-wide relationships therefore cannot leak onto an unrelated trend. Exact-title overlap still supplies only country nodes and the chronological source ledger; it never creates a directional arc. The current cross-market match remains normalized exact-title overlap only: trim leading/trailing whitespace, collapse internal whitespace, and compare case-insensitively. This is a conservative lexical match, not semantic/entity resolution; different-language or paraphrased titles do not match.\n\nA `source_link` additionally requires every cited persisted observation to have a non-null `observed_at` and the same recognized `timestamp_basis` (`source_observed_at` or `signal_record_created_at`) before chronological ordering is accepted. Mixed, missing, or unrecognized clocks fail closed. `documented_association` remains non-directional and does not imply chronology. This prevents comparing provider-observation time with NEXUS record-creation time as if they were one clock.

## Optional multilingual news evidence adapter: GDELT DOC 2.0

The free, no-key GDELT DOC 2.0 API is an optional evidence lookup for a user-selected trend. It can return recent article mentions, source country, language, domain, source URL, and GDELT seen time. Official API documentation: https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/ and project attribution: https://www.gdeltproject.org/.

The isolated `gdelt_doc.py` client:
- accepts an explicit topic query; it does not invent or continuously enumerate trend keywords
- limits results to 1–250 articles and a bounded recent timespan
- enforces at least five seconds between requests made through the same client instance and retries HTTP 429 at most once
- rejects non-JSON provider error bodies, malformed payloads, and unsafe source URLs
- preserves the provider's original source-country label and seen timestamp; it does not infer ISO country codes, publication time, popularity, or sentiment
- emits article-mention evidence only; it does not establish origin, causal propagation, reach, or cross-market influence

A workspace-member endpoint is available at `GET /api/hosted/workspaces/{workspace_id}/intelligence/news-evidence?query=...&timespan=24h&limit=20`. It requires `NEXUS_GDELT_EVIDENCE_ENABLED=true` (default off), checks workspace membership, limits each response to 50 articles, shares one process-local paced client, and returns `persisted=false`. When the server flag is enabled, the selected-trend panel exposes an explicit **news evidence lookup** button (last seven days, up to 30 articles); no provider request occurs on trend selection alone. Results are rendered as a separate, non-persisted article-evidence layer and never added to observed trend counts.

This adapter is not connected to the scheduled collector, does not write to SQLite/Supabase, and is not called automatically. It is free/public and no credentials are required, but it remains an isolated opt-in capability pending explicit product wiring and operational review.

## Analytical guardrails

- Distinguish **observed**, **derived**, **hypothesis**, and **forecast** in labels, color, tooltips, exports, and AI prose.
- "First observed" is not necessarily "origin". Collector coverage determines what can be claimed.
- Cross-market temporal sequence alone does not prove causality or transmission.
- Preserve source timestamps and timezone; normalize for display without losing originals.
- Deduplicate canonical topics while retaining source-level evidence and localized variants.
- Treat failed, stale, unconfigured, and unobserved sources as distinct states.
- Do not show global reach, market count, velocity, or sentiment if the required denominator/coverage is absent.
- No synthetic/demo values in production mode. Demo previews must be unmistakably labelled.
- No paid provider activation, credential collection, scheduled collection, live database writes, or production deployment as part of this UI contract.

## Acceptance criteria

1. Selecting a trend focuses the map and loads its evidence-backed market timeline.
2. Replay scrubbing updates map state, timeline cursor, and analyst context together.
3. Every rendered arc can be opened to inspect its relationship type and supporting evidence.
4. Unobserved markets never appear as observed nodes; missing metrics remain unavailable.
5. Observed and forecast layers are visually and semantically distinct.
6. The briefing cites evidence and separates fact from hypothesis.
7. Platform comparisons do not mix incomparable raw units.
8. Reduced-motion mode preserves all information without animated movement.
9. Keyboard navigation and accessible labels cover map controls, nodes, timeline, and briefing actions.
10. Creating a content brief transfers provenance and data-gap notes into the Studio draft; it does not publish.
11. The four approved themes preserve all labels, controls, and evidence semantics.
12. Tests cover empty coverage, partial coverage, source failure, conflicting timestamps, duplicate topics, unsupported relationship claims, and insufficient forecast samples.


## Evidence-gated multilingual topic identity

The read model now supports an optional canonical identity contract for source observations. A row can participate only when it includes a validated canonical topic ID, canonical label, BCP-47-style language tag, an allowlisted match method (`curated_alias_registry`, `human_verified`, or namespaced `provider_entity_id`), and a non-empty evidence note or safe HTTPS evidence URL.

- Cross-language groups require the same explicit canonical ID across at least two configured country markets and at least two language tags; `GLOBAL` source scope and unknown regions are excluded from country counts.
- Conflicting canonical labels or match methods are withheld rather than silently reconciled.
- Each member retains its localized topic, market, source, observation timestamp, and identity evidence.
- The relationship label is `verified_entity_identity_only`; it does not claim that one market caused another market's trend.
- Exact-title overlap remains a separate, weaker match method. Translation, transliteration, semantic similarity, and simultaneous appearance never create canonical identity automatically.
- The schema migration is additive and optional. The API read model falls back to legacy columns until the migration is applied; null identity metadata is not treated as a match.

No existing rows are backfilled, no aliases are fabricated, and no database migration is applied to the hosted project by this change.


## Cross-language identity candidate mining and human review

The collector now creates a separate review queue from fresh, source-attributed observations. It extracts explicit Latin-script named-entity/model tokens (for example, a brand or model string) and proposes a pair only when the exact token appears in two different configured markets with different language tags, safe HTTPS source links, and compatible broad channel classification.

- These are **candidate pairs**, not verified topic matches. The shared token may be a company, product, person, or model mentioned in unrelated stories.
- The candidate payload preserves each localized title, language, market, source name, source URL, and scan period. It carries no canonical ID and no propagation edge.
- The candidate queue is append-only/idempotent. Repeated scans do not overwrite review status or notes.
- Local review endpoints are `GET /api/radar/identity-candidates` and `POST /api/radar/identity-candidates/{candidate_id}/review`; both reject non-loopback clients.
- Approval requires a reviewer ID, a substantive review note, a canonical ID and label, and an exact match to every current source observation. Approval stamps `human_verified` metadata onto those precise SQLite signal rows; rejection never assigns identity.
- The hosted collector forwards only normalized, human-verified metadata to current signal and observation tables. Pending candidates are never promoted automatically.
- This first pass deliberately favors high-precision explicit entity strings over translation guesses. It currently scans only explicit Latin-script brand/model-style tokens, suppresses common headline boilerplate and country codes, and caps each token at 24 evidence rows to bound fan-out. Non-Latin-only names may be missed. It does not perform transliteration, machine translation, embedding similarity, or causal propagation inference.


## Evidence-led chronology emphasis (current UI increment)

For each market/source/article evidence row, the timeline uses the **earliest available persisted `observed_at` timestamp** within the bounded observation window, not the most recent repeat observation. This is the first recorded appearance in the available history window; it is not necessarily the article publication time or the trend's true origin. When no matching observation exists, the signal row's `created_at` is used and explicitly labelled as a fallback.

The selected-trend observation ledger now distinguishes three descriptive states without drawing a directional route:

- **Earliest observed record:** the first valid timestamp in the available evidence set. This is not labelled as the trend's origin.
- **First observation in this market:** the earliest timestamp for each market represented in the evidence set.
- **Additional observation:** subsequent records for a market already represented in the ledger.

Where timestamps are parseable, the UI shows elapsed time from the earliest recorded observation. Missing or malformed timestamps remain explicitly un-timed and are sorted after valid records. This elapsed duration is a display calculation over recorded timestamps, not a transmission delay or causal propagation metric. The earliest record and market-first entries receive restrained visual emphasis; reduced-motion preferences are respected. The test suite covers these labels and presentation hooks.

## Persisted market-history replay (UI increment)

The global observation timeline now has a date-step replay control driven by the API's persisted `market_timeseries` rows. Each selected date lists only markets with stored observations for that date; selecting a market focuses the existing map selection, and markets represented in that day's history receive a temporary map pulse.

- The replay uses daily observation counts, not views, popularity, or a normalized trend score.
- It does not interpolate missing dates or markets as zero and does not infer an unobserved path between markets.
- The replay window is bounded to the latest 14 dates represented in the returned history and at most 5,000 rows.
- This is a descriptive history browser, not a forecast or causal propagation animation.
- Reduced-motion preferences disable the repeating market pulse.

## Dashboard overview: map-first multilingual trend word cloud — 2026-12-12

This overview mode is distinct from the selected-trend propagation analysis below.

- The **Global Trend Spread Map** is now the first and dominant dashboard surface. Operational KPIs are compact and placed below the map; cross-market, cross-language, source-health, and workflow panels follow beneath it.
- A global word cloud is rendered directly over the world map from the returned observed trend records. The cloud displays up to 24 leading tokens; the right-side detail rail displays up to 8 leading words for the current scope.
- Tokenization uses `Intl.Segmenter` at word granularity, with per-record token deduplication. A token's count is the number of observed trend records containing it; font size is log-scaled from that record count only. Color classes represent the number of distinct observed markets (one, two-to-three, or four-plus). Provider scores, views, searches, mentions, and sales are not mixed into the word weight.
- Each word is positioned near the weighted geographic centroid of the markets where it was observed, with deterministic collision spacing. The word cloud is a visual layer that does not intercept map clicks.
- With no country selected, the right rail shows global top words. Selecting a country keeps the existing world-map SVG mounted, highlights words observed in that market, and refreshes only the right-side market detail and its country-specific word chips. Selecting a right-rail word shows its related trend titles and observed markets.
- The word cloud uses observed records only. Missing countries or tokens are not inferred as zero. The selected-trend route layer is separate from the chronological observation replay: timestamps, first-observed order, exact-title overlap, and shared market presence never create map routes. Only an explicit API relationship with supported market coordinates, an allowlisted evidence-backed relationship kind, `observed_relationship` status, and immutable evidence IDs may render a route. Until such records are supplied, no route is drawn; the chronological ledger remains available as a separate descriptive view.
- New overview labels, word-chip states, map accessibility labels, and the interaction guidance are localized in Korean, English, and Japanese.

### Exact application/test verification

- Verified application/test HEAD: `8f9ec977c89d81a17a5f48e6e7c9ebea942f2fbc`.
- NEXUS validation [48912299947](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48912299947): **1,201 Python tests** and frontend syntax passed.
- NEXUS UI/runtime [48912299969](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48912299969): browser word-cloud selection, country selection without map remount, responsive desktop/mobile, existing Studio/OAuth flows, production-image MP4 integration **6/6**, and Windows encrypted backup/isolated restore passed.
- Graphify [48912299944](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48912299944): code graph integrity and privacy validation passed.
- Isolated Supabase [48912300024](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48912300024): fresh migration replay, PKCE concurrency, workspace RLS, platform variant isolation, Studio settings/trend history, scheduled upload recovery, privileged ACL checks, and database lint passed.
- PR #175 remains OPEN / DRAFT / UNMERGED. No Production deployment, live database mutation, worker activation, or provider publication was performed.

### Preview visibility limitation

The current branch code is verified, but the existing Preview alias still resolves to deployment `dpl_GoZ9ioEZTpg6iMPknt6sj9U9iRn1` at source SHA `cf2e7b1609762e22cd995f9a4d6ace9e58ac291b`, not this word-cloud implementation. A new Preview deployment request was rejected by Vercel with HTTP 402, `api-deployments-free-per-day` (retry window 24 hours). No alias was reassigned and no Production deployment was attempted. The current Preview URL therefore does not yet show the new word-cloud layer.


## 2026-12-14 — Observation timestamp provenance

- Collector-created history rows use the collector/record timestamp, not a provider publication or observation timestamp. They are now explicitly tagged `signal_record_created_at`.
- A provider timestamp may be tagged `source_observed_at` only when the source actually supplies that timestamp. Missing/legacy basis metadata defaults to NEXUS record time.
- The additive migration `20261214190000_nexus_observation_timestamp_basis.sql` backfills existing observation rows as NEXUS record time. The dashboard labels the clock basis and only compares markets on a matching basis; this ordering remains descriptive, never causal.
- Exact application/test HEAD `0fc70a28eba51a7d20e0676a91983c6a6af69fc6`; CI run `49210680325` passed validation, browser/runtime checks, Windows backup/restore, and production-image MP4 render integration.
- Migration is not applied to live Supabase; worker remains disabled and no live provider request or write was made.


## 2026-12-14 — Market replay clock-basis guard

Daily market observation totals remain available as recorded counts. Day-over-day percentage changes are withheld whenever either day mixes clock types or adjacent days use different timestamp bases. The replay row identifies source-observed time versus NEXUS record time, and all unavailable states are localized. This is a descriptive data-quality guard; it does not imply propagation.
