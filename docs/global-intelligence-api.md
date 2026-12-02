# Global Intelligence API contract

## Read endpoint

`GET /api/hosted/workspaces/{workspace_id}/intelligence?limit=100` (maximum 100 rows)

The endpoint authenticates the hosted session and verifies workspace membership before reading the shared public trend store. It returns provider-local source ranks and measured fields; a missing measurement stays null:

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
    "source": "Provider name",
    "source_url": "https://example.com/trend",
    "reach_estimate": null,
    "source_score": 78,
    "source_score_label": "Provider index",
    "source_rank": 2,
    "velocity_pct": null,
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
  accessToken: session.access_token,
  onSelect: requestFirstStageTrendApproval
});
```

The hosted workspace shell mounts this module in Discovery and sends selected trends to the existing first-stage trend-approval request endpoint. A selection never starts production directly; the workspace approval policy and human review remain authoritative.


The endpoint is read-only. It does not create content jobs, change approval state, or publish to any platform. Trend selection must use the workspace first-stage approval workflow; Studio receives only a trend that the approval service reports as approved.


Workspace appearance preferences expose the four visual theme IDs (`spotify`, `pinterest`, `runwayml`, `apple`). The API maps them onto the legacy database enum values while preserving the selected palette accent, so existing hosted databases do not require a destructive table rebuild.
