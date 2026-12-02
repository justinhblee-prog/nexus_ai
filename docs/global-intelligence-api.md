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
    "category": "",
    "language": "",
    "source": "Provider name",
    "source_url": "https://example.com/trend",
    "reach_estimate": null,
    "source_score": null,
    "source_score_label": null,
    "source_rank": 4,
    "rank_scope": "same_region_and_source",
    "source_status": "success",
    "velocity_pct": null,
    "observed_at": "2026-12-03T00:00:00Z",
    "stale": false
  }]
}
```

Missing measurements are `null`; the frontend renders them as an em dash. Source scores and ranks retain their provider-local meaning and must not be compared as a universal cross-provider popularity score. The current shared-signal table does not persist a category field, so category remains empty and its filter is disabled until source-backed category data is available. The backend must not synthesize reach, velocity, country coverage, category, or source attribution. Only safe http/https source links are rendered.

## Trend selection event

The frontend dispatches `nexus:trend-selected` with `detail.trend`. The Discovery host creates a first-stage approval request using the existing `/trend-approvals` endpoint; it never starts production directly. A separate authorized reviewer must approve the request. Selecting the same trend again after approval transfers its `approval_id`, country, category, source, provider score/rank, and observation timestamp into the AI Content Studio brief. Production still checks that the approval is current and that the selected topic and provenance match.

## Frontend assets

Load `frontend/global-intelligence.css` and `frontend/global-intelligence.js`, then call:

```js
NexusGlobalIntelligence.mount({
  root: document.querySelector("#global-intelligence-root"),
  workspaceId: activeWorkspaceId,
  accessToken: session.access_token
});
```

The FastAPI app serves the module under `/frontend` in both local and hosted runtimes. The API route is workspace-member scoped and the first-stage approval route enforces editor-level request permission; only owner/admin or a valid scoped delegate can review according to workspace policy. The workspace shell passes the hosted access token and active workspace ID to the module.


## Free scheduled collection

`.github/workflows/nexus-public-trend-collector.yml` collects the public Google News RSS, Google Trends RSS, and Hacker News feeds every six hours after the workflow is present on the repository's default branch. It uses a GitHub-hosted runner and the repository's Actions secret store; no paid trend API is called.

Configure these repository Actions secrets before enabling collection:

- `NEXUS_SUPABASE_URL`
- `NEXUS_SUPABASE_SECRET_KEY` (preferred) or `NEXUS_SUPABASE_SERVICE_ROLE_KEY`

The worker publishes current source-attributed snapshots and scan health. If the append-only observations table is not deployed yet, it still publishes current signals without inventing historical growth. Historical growth remains unavailable until the observation migration is applied and subsequent scans accumulate.

The workflow also runs once when the integrated command-center branch receives the merge commit. Its recurring six-hour schedule starts only after the workflow is present on the repository's default branch. Manual dispatch is available once GitHub exposes the workflow from the default branch.
