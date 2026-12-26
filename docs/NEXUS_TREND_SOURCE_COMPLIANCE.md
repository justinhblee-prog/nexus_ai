# NEXUS trend-source compliance and integration policy

**Reviewed:** 2026-12-08  
**Operating constraint:** free access only; no paid plans, credits, quotas, or vendor upgrades without explicit approval.

This register distinguishes an available public feed from a licensed commercial data integration. A source appearing in a browser or offering a personal free tier does not automatically grant NEXUS permission to collect, store, redistribute, or use its data in a commercial product.

## Provider decisions

| Provider | Current access and documented limits | NEXUS decision |
|---|---|---|
| YouTube Data API v3 | The public `videos.list` `mostPopular` chart is region-specific but currently covers trending music, movies, and gaming; it is not a general-interest Shorts chart and does not verify Shorts format. | Optional, disabled-by-default, read-only adapter. Collects public metrics for <=180-second candidates; marks Shorts format unverified and keeps them ineligible for verified Shorts recommendations. Bounded market calls; review quota and API terms before enabling. |
| Google Trends | The official Trends API is an alpha program for a limited set of accepted testers. Google documents country/sub-region and daily-to-yearly data, but it is not a generally available API. | Continue using the public RSS feed already implemented where it responds. Do not scrape undocumented Trends UI endpoints or assume alpha API access. |
| NAVER DataLab Search Trend | The API moved to NAVER API HUB. Current documentation specifies `POST /search-trend/v1/search`, API Gateway key headers, up to 5 keyword groups per request, and daily/weekly/monthly relative ratios. The API HUB overview currently documents up to 50,000 Data Lab calls per month per API and says the initial free-only model is temporary, with paid plans planned. | Eligible for an optional, disabled-by-default adapter after a NCP API HUB key is explicitly configured. Enforce the published quota locally. Keep ratios source-local and label them as relative indices; never compare a normalized ratio across unrelated keyword groups or treat it as absolute search volume. |
| NAVER legacy developer API | New applications through the legacy developer portal stopped on 2026-07-31. Existing applicants may continue through 2027-06-30; thereafter use API HUB. | Do not build new integrations against the legacy endpoint. |
| 썸트렌드 (Sometrend) | The free plan currently offers recent one-month blog/news analysis, but its terms restrict ordinary free-plan use to non-commercial personal purposes; commercial usage is directed to paid business products. | Excluded from automated NEXUS commercial collection unless a separate commercial licence is explicitly approved. No browser scraping, session reuse, or personal-plan exports. |
| retaildb | The official data request page states product information is supplied as a paid service at KRW 1,000 per barcode plus VAT; data is delivered by request. | Excluded from automated NEXUS collection under the free-only constraint. Do not buy data or scrape restricted data pages. |
| Public RSS / Hacker News | Public feeds and the documented Hacker News public API are already used by the collector. Availability and per-source errors are recorded separately. | Continue with source attribution, request timeouts, bounded retries, deduplication, and honest source-health states. |

## Short-form and meme sources (reviewed 2026-12-27)

| Provider | What was checked | NEXUS decision |
|---|---|---|
| 요즘.zip (yozm.zip) | Publishes a public RSS feed (`/rss.xml`); robots.txt disallows only `/api/`. No terms-of-use page was found. | Collect `/meme/` entries from the RSS only: title, link, date. No article text, no page scraping. Disable with `NEXUS_YOZM_RSS_ENABLED=false`; remove on the operator's request. |
| viralshooter | Terms forbid scraping, building a competing data set and republishing service data. | Excluded unless written permission is obtained. |
| 컷마케팅 (cutmarketing.app) | Terms forbid unauthorized collection; its public RSS covers blog posts, not the trend board. | Excluded unless written permission is obtained. |
| endless.app radar | No public feed found and no permission for collection confirmed. | On hold. |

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
- The adapter is not wired into scheduled collection and is not activated by credentials alone. The service-role-only `reserve_naver_search_trend_request` RPC provides an atomic shared monthly budget reservation (with a non-increasing cap for the current month); its migration must be applied before a caller can use it. API HUB credentials, legal retention review, and separate opt-in are still required before operational use.

## Collection and publishing guardrails

- Push-triggered collector runs are validation-only and must never write to Supabase.
- Manual collection requires the one-run `confirm_live_write=true` input in addition to the collector opt-in and configured credentials.
- Scheduled collection requires both `NEXUS_TREND_COLLECTOR_ENABLED=true` and the separate persistent `NEXUS_TREND_COLLECTOR_SCHEDULED_WRITE_APPROVED=true` variable. The latter is intentionally absent by default.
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
