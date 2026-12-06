# Hosted render capacity analysis

The hosted worker records stage durations in job events. Export the workspace
job-event API response (including all pages) to a JSON file, then run:

```powershell
python scripts/analyze-render-capacity.py .\render-events.json --concurrency 2 --output .\render-capacity-report.json
```

The input can be the API response object containing an `items` array or a
plain array of event objects. Export from the authenticated, workspace-scoped
endpoint:

```
GET /api/hosted/workspaces/{workspace_id}/render-capacity-events?limit=500&offset=0
```

Follow `next_offset` while `has_more` is true and combine every page into one
JSON `items` array before analysis. The endpoint checks workspace membership,
returns only render phase/completion/failure events, and filters event details
through a strict allowlist. Do not combine workspaces: analyze one workspace
at a time. Preserve the event fields `job_id`, `event_type`, `details`, and
`created_at`.

The report calculates p50/p95 stage durations and completed-job duration from
observed hosted events. Capacity math is withheld until the configured minimum
number of completed samples (20 by default) exists. When shown, the daily
number is explicitly a theoretical upper bound based on concurrency and p95
single-job duration. It is not proof of 30 outputs/day: it excludes queue gaps,
CPU/GPU contention, retries, platform-variant work, provider constraints, and
daily operating windows.

The report does not upload, publish, or modify jobs. It is an offline analysis
of an exported event file. The existing human-review gate remains unchanged.
