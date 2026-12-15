# NEXUS trend-source compliance and integration policy

**Reviewed:** 2026-12-08  
**Operating constraint:** free access only; no paid plans, credits, quotas, or vendor upgrades without explicit approval.

This register distinguishes an available public feed from a licensed commercial data integration. A source appearing in a browser or offering a personal free tier does not automatically grant NEXUS permission to collect, store, redistribute, or use its data in a commercial product.

## Provider decisions

| Provider | Current access and documented limits | NEXUS decision |
|---|---|---|
| YouTube Data API v3 | The public `videos.list` mostPopular chart returns regional public-video metadata and statistics; it does not identify Shorts format. API access is quota-limited and subject to YouTube API Services terms. | Optional, disabled-by-default, read-only on-demand adapter. Uses only a server-side API key, bounded market requests, and short-duration filtering (<=180 seconds). Candidates remain format-unverified and cannot be auto-recommended as Shorts. No video rows are persisted; review quota and terms before enabling. |\n| Google Trends | The official Trends API is an alpha program for a limited set of accepted testers. Google documents country/sub-region and daily-to-yearly data, but it is not a generally available API. | Continue using the public RSS feed already implemented where it responds. Do not scrape undocumented Trends UI endpoints or assume alpha API access. |
| NAVER DataLab Search Trend | The API moved to NAVER API HUB. Current documentation specifies `POST /search-trend/v1/search`, API Gateway key headers, up to 5 keyword groups per request, and daily/weekly/monthly relative ratios. The API HUB overview currently documents up to 50,000 Data Lab calls per month per API and says the initial free-only model is temporary, with paid plans planned. | Eligible for an optional, disabled-by-default adapter after a NCP API HUB key is explicitly configured. Enforce the published quota locally. Keep ratios source-local and label them as relative indices; never compare a normalized ratio across unrelated keyword groups or treat it as absolute search volume. |
| NAVER legacy developer API | New applications through the legacy developer portal stopped on 2026-07-31. Existing applicants may continue through 2027-06-30; thereafter use API HUB. | Do not build new integrations against the legacy endpoint. |
| 썸트렌드 (Sometrend) | The free plan currently offers recent one-month blog/news analysis, but its terms restrict ordinary free-plan use to non-commercial personal purposes; commercial usage is directed to paid business products. | Excluded from automated NEXUS commercial collection unless a separate commercial licence is explicitly approved. No browser scraping, session reuse, or personal-plan exports. |
| retaildb | The official data request page states product information is supplied as a paid service at KRW 1,000 per barcode plus VAT; data is delivered by request. | Excluded from automated NEXUS collection under the free-only constraint. Do not buy data or scrape restricted data pages. |
| Public RSS / Hacker News | Public feeds and the documented Hacker News public API are already used by the collector. Availability and per-source errors are recorded separately. | Continue with source attribution, request timeouts, bounded retries, deduplication, and honest source-health states. |

## Naver DataLab adapter requirements

The optional adapter is implemented but remains dormant until explicitly configured. Its runtime contract is:

1. Remain disabled unless `NEXUS_NAVER_DATALAB_ENABLED=true` and both API HUB credentials are present.
2. Keep credentials server-side; never return them to the browser, logs, telemetry, or trend records.
3. Use the API HUB endpoint and headers from the official documentation, not the retired legacy endpoint.
4. Batch at most five groups per request and at most twenty keywords per group.
5. Enforce a configurable monthly request budget below the provider's published ceiling, with a conservative default. `fetch_naver_datalab_trends_with_supabase_budget` uses the service-only `reserve_naver_search_trend_request` RPC before making a provider request; a failed reservation prevents the request. HTTP 429 is surfaced as a safe provider error.
6. Preserve the returned ratio as a relative index with its own normalization scope and observation interval. Never merge it with Google traffic counts, Hacker News points, or another keyword group's ratio into a common popularity score.
7. Record source URL, observed interval, request status, and the exact source metric label in the ephemeral response.
8. Never cause a production write or scheduled collection merely because credentials are present; the collector's explicit write gates still apply. The adapter returns an ephemeral-only payload and does not persist or cache the ratios.

No Naver API HUB credentials are assumed to exist. This change does not create credentials, call the API, or enable the adapter.

## NAVER API HUB adapter implementation

- The optional client is implemented in `naver_datalab.py`; it targets the current API HUB endpoint and credential headers documented by NAVER.
- It is disabled unless `NEXUS_NAVER_DATALAB_ENABLED=true`, requires server-side `NEXUS_NAVER_DATALAB_CLIENT_ID` and `NEXUS_NAVER_DATALAB_CLIENT_SECRET`, and validates the provider's five-group / twenty-keyword limits.
- Every request requires a caller-supplied atomic durable monthly budget guard. Without that guard, no provider request is sent. The configurable local budget defaults to 1,000 and cannot exceed the documented 50,000 monthly ceiling.
- The adapter returns provider-native ratios with the per-keyword-group peak=100 normalization scope. It does not combine ratios across groups, infer absolute search volume, cache results, or persist provider response data.
- The adapter is exposed only through the authenticated, workspace-member on-demand endpoint `POST /api/hosted/workspaces/{workspace_id}/intelligence/naver-datalab`. It remains unavailable unless `NEXUS_NAVER_DATALAB_ENABLED=true`; request input is bounded to five keyword groups and the provider's date/time-unit contract.
- Each endpoint call delegates to the service-role monthly-budget RPC before the provider request. If the budget migration/RPC, service credentials, or provider credentials are unavailable, the endpoint fails closed and does not fall back to an unmetered request.
- Responses are ephemeral to the request, carry the provider-native relative-ratio normalization scope, and are not cached, persisted, or merged into the global popularity ranking.
- The selected-country detail rail now exposes an explicit NAVER lookup action. It derives up to five query groups only from actual trends already observed in that selected market, requests the trailing 30 calendar days, and renders returned daily relative ratios in the side panel without changing the map or triggering background collection. The control is unavailable when no observed trend terms exist. Korean, English, and Japanese labels and responsive layout are included.
- The comparison is user-triggered only; opening the dashboard or selecting a country does not make a NAVER request. Each result is labelled as a per-group relative index, not a cross-platform comparable popularity score. The endpoint is not wired into scheduled collection and is not activated by credentials alone. The service-role-only `reserve_naver_search_trend_request` RPC provides an atomic shared monthly budget reservation (with a non-increasing cap for the current month); its migration must be applied before a caller can use it. API HUB credentials, legal retention review, and separate opt-in are still required before operational use.

## Collection and publishing guardrails

- Push-triggered collector runs are validation-only and must never write to Supabase.
- Manual collection requires the one-run `confirm_live_write=true` input in addition to the collector opt-in and configured credentials.
- The current collector workflow includes a six-hour schedule only as a dormant safety-visible trigger: every non-`workflow_dispatch` event (including scheduled and push events) is rejected before the worker is invoked. There is no scheduled-write approval path in this workflow. Enabling scheduled Supabase writes requires a separately reviewed code change and explicit owner authorization; setting credentials or the collector opt-in alone cannot activate it.
- Collector source health is market-scoped: a source observation or stale-row cleanup is permitted only when the scan summary explicitly reports that same source name and region as successful. Supabase cleanup filters period, region, source name, and scan start time together, so a same-named feed in another market is never cleared by this market's success. Legacy summaries without an explicit region fail closed for observation history and stale cleanup.
- Failed sources retain their last successful records but those records remain marked stale/failed.
- Missing observations are unknown, not zero. Growth is only calculated from comparable observations from the same source and metric.
- Provider licensing, pricing, and API quotas must be re-reviewed before enabling a new provider or changing its collection frequency.

## Official references

- Google Trends API alpha: https://developers.google.com/search/apis/trends
- NAVER API HUB Search Trend API: https://api.ncloud-docs.com/docs/naver-api-hub-search-trend
- NAVER API migration notice: https://developers.naver.com/notice/article/32530
- NAVER API HUB quota overview: https://guide.ncloud-docs.com/docs/apihub-overview
- Sometrend pricing and free-plan limits: https://some.co.kr/pricing
- Sometrend terms: https://m.some.co.kr/service/terms
- retaildb product/transaction data request: https://www.retaildb.or.kr/data/subscribe


## Selected-market provider status display

The selected-country detail rail displays per-source outcomes only from the current API response's scan summary and only when the scan record names that market. An absent row is rendered as **no run record**, not as a successful connection or a failed provider. Google Trends is identified only when a matching source appears in that run summary. NAVER DataLab displays its server-side feature flag separately; an enabled flag is not presented as proof of credential validity, budget availability, or a successful provider request. Those checks occur when the user explicitly starts a NAVER lookup. No provider request is triggered by opening the dashboard or selecting a country. All new status copy is localized in Korean, English, and Japanese.


### Provider-specific outcome details in the selected market panel

- Google Trends now reports the actual selected-market source-run outcomes from the fallback scan summary: successful feed count, failed feed count, and observed item count. Individual feed rows retain their own status and item count. Missing scan entries remain explicitly "no record"; they are not treated as provider success.
- NAVER DataLab continues to be queried only by the explicit user action. Its selected-market provider row transitions through request-in-progress, successful response (including returned group count), completed-with-no-observations, or failed. These are in-memory UI outcomes only; no NAVER result is persisted or represented as a historical collection run.
- The display does not infer that Google Trends or NAVER is configured globally from a single scan, and does not merge their incompatible metrics.

### Selected-market last-check timestamp

The selected-market source panel shows the scan's `completed_at` (or `updated_at`) using the browser's active locale and time zone. This timestamp describes when NEXUS completed the scan represented by the current API response; it is not a provider observation timestamp and must not be used as source chronology. When the response has no scan timestamp, the UI explicitly says the time was not provided rather than inventing one. Korean, English, and Japanese labels are localized.
