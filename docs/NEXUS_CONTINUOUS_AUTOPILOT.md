# NEXUS Continuous Autopilot

## Purpose

Run the remaining NEXUS engineering backlog as a resumable dependency graph rather than requiring a new chat instruction for each job. The runner records state under `.nexus-autopilot/state.json`, retries failed jobs within a fixed attempt limit, runs independent safe checks in parallel, and continues to the next ready job.

## Completion hierarchy

The product is managed as one top-level **L0 NEXUS STUDIO PRO process**. Its six independent **L1 tracks** are frontend, backend, AI production engine, automation/throughput, platform/account integration, and quality/security/verification. The quality track starts its independent preflight in parallel with the five engineering tracks; its final L1 gate then verifies all five track outputs. Each L1 track must reach its own implementation and verification gate before **L2** end-to-end business-process integration begins. **L3** then verifies every activity, task, and execution step, followed by full integration regression. The final **L0 acceptance gate** is unlocked only after all six L1 tracks, L2, L3, and integration regression succeed. Individual fixes or PRs never count as product completion.

## Local Windows start

From the repository root in PowerShell, with the project virtual environment active:

```powershell
# Inspect what is ready; no work is started.
.\scripts\nexus_autopilot.ps1 -Plan

# Run validation jobs only.
.\scripts\nexus_autopilot.ps1

# Enable local Qwen coding jobs and keep processing the queue.
.\scripts\nexus_autopilot.ps1 -EnableAgent -Workers 2 -MaxJobs 100
```

The coding agent uses only the local Ollama service at `127.0.0.1:11434` and defaults to the already-configured `qwen2.5-coder:7b` model. Override with `NEXUS_AUTOPILOT_MODEL` only if another local model is installed. The runner never downloads model weights. If Ollama or the model is unavailable, the job is marked blocked and can be resumed after the local dependency is available.

## Execution and recovery

- Tasks are defined in `automation/backlog.json`; each has a stable ID, dependencies, priority, bounded retries, and a task kind.
- Independent ready tasks can run concurrently. A single repository worktree is used, so code-writing jobs are deliberately serialized to prevent simultaneous edits to shared files. Parallelism is applied to independent command/check jobs.
- A coding-agent task runs in its own batch and never shares a worker batch with validation commands, so checks cannot observe partially written source files.
- State is written atomically after every claim and result. A cross-process lock prevents duplicate runners from claiming the same queue. A stale lock is recovered when its owner process is no longer running. A job left in `running` after interruption is reset to `pending` on the next invocation.
- Failed validation commands invoke the local agent for root-cause repair, then rerun the exact failed command. Failed jobs retry only up to `max_attempts`; the last two failure logs are fed into the next local-agent attempt. Exhausted failures remain visible in the state file.
- A code-edit job is not marked successful unless a predefined check passes after its final file edit.
- The local agent can list/read/write repository files and invoke only predefined checks. It cannot delete files, access secrets, access protected directories, run arbitrary shell commands, publish content, or deploy.
- The agent must read `AGENTS.md`, the operating process, and the work ledger before choosing work. Already VERIFIED ledger items must not be reopened without new regression evidence.
- Device sampling, live database rollout, provider E2E and Preview each have separate approval tasks. Record only the approval you intend to grant with `-ApproveTask <task-id>`; this records authorization but does not itself download models, migrate databases, publish, or deploy.

## GitHub Actions

The `NEXUS bounded autopilot` workflow is manually dispatched, restricted to this feature branch, read-only, and bounded by job count/time. It validates the queue and runs only safe validation jobs; it does not host the local coding model, access secrets, push commits, deploy, or merge.

## Boundaries

No paid APIs or infrastructure, model downloads, GPU inference, live Supabase writes/migrations, worker activation, account changes, YouTube/TikTok uploads, public publishing, Vercel Production changes, PR merge, or main-branch writes are performed by the runner.
