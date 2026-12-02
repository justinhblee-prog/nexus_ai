# Global Intelligence API contract

## Read endpoint

`GET /api/hosted/workspaces/{workspace_id}/intelligence?limit=100`

The endpoint must authenticate the hosted session and verify workspace membership before reading any trend data. It returns the source-backed snapshot shape:

```json
{
  "as_of": "2026-12-03T00:00:00Z",
  "total": 1,
  "regions": [{"country_code": "KR", "trend_count": 1}],
  "trends": [{
    "topic": "Example topic",
    "country_code": "KR",
    "category": "Technology",
    "language": "ko",
    "source": "Provider name",
    "source_url": "https://example.com/trend",
    "reach_estimate": 1200,
    "velocity_pct": 14.2,
    "observed_at": "2026-12-03T00:00:00Z"
  }]
}
```

Missing measurements are `null`; the frontend renders them as an em dash. The backend must not synthesize reach, velocity, country coverage, or source attribution. Only http/https source links are accepted.

## Trend selection event

The frontend dispatches `nexus:trend-selected` with `detail.trend`. The host workspace must translate this into the existing trend-approval request flow; it must not start production directly. Existing approval policy and human review remain authoritative.

## Frontend assets

Load `frontend/global-intelligence.css` and `frontend/global-intelligence.js`, then call:

```js
NexusGlobalIntelligence.mount({
  root: document.querySelector("#global-intelligence-root"),
  workspaceId: activeWorkspaceId,
  accessToken: session.access_token
});
```

The API route integration and workspace shell mounting are intentionally separate from this UI module so that the existing hosted authentication and workspace authorization middleware remain the enforcement boundary.
