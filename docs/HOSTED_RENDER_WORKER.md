# Hosted Shorts render worker

## Why queued jobs can stall

`POST /api/hosted/workspaces/{workspace_id}/jobs` only enqueues a `shorts_jobs`
row with `stage = 'queued'`. Rendering happens in a separate process,
`hosted_worker.py`, which claims one job, runs FFmpeg (`video_maker.render_pro_short`),
runs QA, stores the MP4 privately and moves the job to `review_pending`.

The Vercel deployment serves the API but cannot run that long-lived worker, so
without a worker the job stays `queued`.

## Activation options

1. **GitHub Actions (no server, free on this public repository)**

   Workflow: `.github/workflows/nexus-shorts-render-worker.yml`

   - One-off / manual: Actions → **NEXUS shorts render worker** → Run workflow with
     `confirm_live_write = true`, `workspace_id = wsp_...` and `max_jobs` (1–4).
   - Scheduled (every 10 minutes): set the repository Actions variables
     - `NEXUS_RENDER_WORKER_ENABLED = true`
     - `NEXUS_RENDER_WORKSPACE_ID = wsp_...`

   The workflow runs `python hosted_worker.py --drain --max-jobs N`, uses the
   existing `NEXUS_SUPABASE_URL` / `NEXUS_SUPABASE_SECRET_KEY` repository secrets,
   disables paid AI (`NEXUS_ALLOW_PAID_AI=false`) and only claims jobs in the one
   configured workspace (`claim_next_shorts_job_for_workspace`).

2. **Local / home PC drain**

   ```bash
   # .env must carry NEXUS_SUPABASE_URL and NEXUS_SUPABASE_SECRET_KEY
   NEXUS_HOSTED_WORKER_ENABLED=true set NEXUS_HOSTED_WORKER_WORKSPACE_ID=wsp_...
   python hosted_worker.py --drain --max-jobs 2
   ```

   Without `--workspace-id` / `NEXUS_HOSTED_WORKER_WORKSPACE_ID` the worker uses the
   legacy global `claim_next_shorts_job` RPC (all workspaces).

3. **Long-lived Docker worker**

   `docker compose --profile hosted up -d hosted-render-worker` (same env vars).

## Worker status in the dashboard

`GET /api/hosted/workspaces/{workspace_id}/render-queue` reports:

- `queued_count`, `oldest_queued_at`, `oldest_waiting_minutes`
- `last_render_event_type`, `last_render_event_at`, `last_render_event_minutes`
- `stalled` / `state` (`empty` | `queued` | `stalled`) and `action_hint`

A queue is reported `stalled` when it has queued jobs older than 15 minutes and no
`render.*` job event was recorded in the last 15 minutes. The workspace dashboard
shows the stale-wait notice in the pipeline panel when `stalled` is true.

## Safety boundaries

- The worker stops at `review_pending`; it never uploads to YouTube.
- Paid AI calls stay off (`openai_key=""`, `NEXUS_ALLOW_PAID_AI=false`).
- `claim_next_shorts_job_for_workspace` is `service_role` only and validates the
  workspace id; another tenant's queued job is never claimed by a scoped run.
