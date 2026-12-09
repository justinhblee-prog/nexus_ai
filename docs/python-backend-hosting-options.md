# NEXUS Python backend hosting options — free-tier evaluation

**Decision status:** evaluation only. No new cloud account, resource, tunnel, billing account, or deployment has been created.
**Constraint:** no paid upgrade, usage-based charge, or billing exposure without explicit approval.
**Current split:** Cloudflare Workers hosts the frontend/edge proxy; the Python API, OAuth callback runtime, and media engine still need a separate non-Vercel runtime before the temporary migration bridge can be removed.

## Hosting decision boundary

Vercel is explicitly excluded from the final NEXUS architecture. Any Vercel Preview/API origin currently present in `wrangler.jsonc` is temporary migration scaffolding only; it does not satisfy the Cloudflare migration acceptance gate. Do not build new product capabilities around that bridge. A non-Vercel Python/API runtime must pass OAuth callback/state, Supabase JWT/RLS, persistent storage, worker scheduling, restart recovery, and local render-worker connectivity before the bridge can be removed. Until then, Cloudflare Preview is an edge/frontend integration test, not an independently deployable NEXUS application.

## Why a second runtime is required

The current NEXUS backend is a FastAPI/Python application with Supabase access, OAuth state handling, workspace authorization, collectors, local SQLite workflows, and long-running render/upload jobs. Cloudflare Workers Free is a lightweight edge runtime (100,000 requests/day, 10 ms CPU/request, 128 MB memory, 50 subrequests). It is appropriate for static delivery and a thin HTTP proxy, not a drop-in host for the entire current Python/media runtime.

Cloudflare Containers are not included in the Workers Free plan. The published Containers usage allowances are part of the $5/month Workers Paid plan; this is outside the current no-paid constraint. The included memory/CPU/disk allowances are also burst-oriented rather than an always-on free VM.

## Candidate comparison

| Candidate | Published free allowance / behavior | NEXUS fit | Decision |
|---|---|---|---|
| Cloudflare Workers Free | 100k requests/day; 10 ms CPU/request; 128 MB memory; 50 subrequests/request | Excellent for frontend/static assets and lightweight JS proxy; not a drop-in FastAPI + SQLite + FFmpeg/GPU runtime | Use for frontend/edge only |
| Cloudflare Containers | No Containers allowance on Workers Free. Containers usage is included with the $5/month Workers Paid plan (25 GiB-hours memory, 375 vCPU-minutes, 200 GB-hours disk) | Could run a containerized Python service, but requires a paid Workers plan and included compute is not enough for a continuously provisioned API | Reject under current constraint |
| Oracle Cloud Always Free Ampere A1 | Up to 2 OCPU and 12 GB RAM equivalent, plus 200 GB total Always Free block volume in the home region; Always Free resources do not expire | Plausible always-on FastAPI/collector host if the account's home region has capacity and the Python dependencies build on ARM64. No GPU; rendering remains on the local NVIDIA machine | Best public Python-host candidate to investigate; not selected yet |
| Google Cloud Run free tier | 2M requests/month, 180k vCPU-seconds, 360k GiB-seconds, and 1 GB North America egress; usage above free tier is billed | Strong container compatibility and scale-to-zero, but requires a billing account and creates overage exposure unless carefully constrained | Do not use without explicit billing approval |
| Render Free | 750 instance-hours/workspace/month; spins down after 15 minutes idle; cold start about one minute; ephemeral filesystem; no persistent disk or one-off jobs; Render says not to use Free for production | Poor fit for an always-available API, SQLite/local files, and background jobs | Reject for production |
| Existing Windows/NVIDIA PC + Cloudflare Tunnel | No separate compute-host bill if the PC is already running; availability depends on PC, power, home network, and tunnel | Good for private development, local render workers, and a queue-polling engine. Not a reliable public SaaS API unless the user accepts home-hosted uptime and operations | Keep for local engine/dev; not the default public API |

## NEXUS ARM64 API packaging

A CPU-only API container has been added as `Dockerfile.api`. It runs only the FastAPI process on port 8503; it does not start Streamlit, require a GPU device, or run the local render worker. The existing `Dockerfile` and GPU-enabled Compose services remain the local workstation path.

A pull-request CI workflow, `.github/workflows/nexus-arm64-api-image.yml`, uses GitHub's native `ubuntu-24.04-arm` hosted runner and Buildx to build the API image for `linux/arm64` without QEMU emulation. The repository is public, so standard GitHub-hosted ARM64 runners are free and unlimited for this workflow. A concurrency group cancels superseded builds. The workflow exports an OCI image artifact without pushing it to a registry. This is a compatibility test for the OCI A1 candidate, not a deployment. It still uses the repository's full `requirements.txt` to avoid accidentally omitting runtime dependencies. The build must pass before OCI is considered technically viable.

The API container is only one half of the hosted runtime. Keep the local Windows/NVIDIA machine as the render worker, with authenticated outbound job polling; do not expose its management port. Before production, verify the API's persistent data path, restart recovery, encrypted token storage, and Supabase RLS under the candidate host.

## OCI Always Free — why it is only a candidate

Advantages:
- The published Always Free allowance is materially larger than Cloudflare Containers' included paid-plan allowance for a small persistent Python service.
- FastAPI, Docker, SQLite, cron/collector processes, and a lightweight queue consumer can run on an ARM64 Linux VM if all required packages support AArch64.
- Supabase remains the managed database/auth authority; no database migration is required for the first hosting move.
- The local NVIDIA machine can remain the media-render worker and communicate with the API through an authenticated outbound polling channel.

Risks and gates:
- Always Free compute must be created in the tenancy's home region. Host capacity can be unavailable; the console may return an out-of-capacity error.
- Oracle documents idle-instance reclamation when CPU, network, and (for A1) memory utilization all remain below 20% at the 95th percentile over a seven-day period. A quiet early-stage service could be exposed to this policy.
- Sign-up requires phone and credit-card verification for most users; Oracle says the card is not charged unless the account is upgraded. Do not upgrade.
- A1 is ARM64. Build/test the complete dependency set (including cryptography, image/media libraries, database drivers, and FFmpeg integration) before selecting it.
- The VM is not a GPU host. Keep GPU inference and video rendering on the existing Windows/NVIDIA machine.
- Backups, firewall rules, OS patching, TLS, monitoring, secret rotation, recovery, and abuse protection become NEXUS operational responsibilities.
- Confirm home-region A1 availability and capacity before designing around it. Do not choose a different region or create paid resources automatically.

## Proposed target architecture if OCI is approved later

```
Browser
  |
  v
Cloudflare Workers Static Assets + lightweight edge proxy
  |
  +----> Supabase (auth, RLS, application data)
  |
  +----> OCI Always Free A1 FastAPI service (only after account/capacity approval)
             |
             +----> collector / scheduler / queue consumer
             |
             +----> authenticated outbound job queue
                         |
                         v
                 Windows + NVIDIA local engine
                 (FFmpeg, voice, render, upload staging)
```

The local engine should poll or receive authenticated outbound work; do not expose the home PC's management port directly to the Internet. Keep human approval mandatory and YouTube uploads private by default.

## Required evaluation before selecting OCI

- [ ] Confirm an existing OCI tenancy or obtain explicit approval before creating one.
- [ ] Confirm its home region and A1 Always Free capacity; no paid upgrade.
- [ ] Build the current Python backend as an ARM64 container and run all backend tests.
- [ ] Verify FastAPI health, Supabase JWT validation/RLS, OAuth state flow, encrypted token storage, and workspace isolation.
- [ ] Verify persistent volume, restart recovery, SQLite backup/restore, log rotation, and scheduled collector behavior.
- [ ] Verify outbound connectivity to Supabase, Google/TikTok OAuth, and the local engine tunnel.
- [ ] Define a no-charge stop condition and monitor OCI resource eligibility/idle reclamation.
- [ ] Only then prepare an isolated Preview deployment and compare it against the recorded API contract and acceptance suite.

## Official references

- Cloudflare Workers pricing and limits: https://developers.cloudflare.com/workers/platform/pricing/
- Cloudflare Containers pricing: https://developers.cloudflare.com/containers/platform/pricing/
- OCI Always Free resources: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- OCI Free Tier sign-up and billing behavior: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier.htm
- Google Cloud Run pricing/free tier: https://cloud.google.com/run/pricing
- Render Free limitations: https://render.com/docs/free

---
**Safety:** This document selects no provider and authorizes no account creation, paid plan, billing setup, deployment, DNS change, or production migration.
