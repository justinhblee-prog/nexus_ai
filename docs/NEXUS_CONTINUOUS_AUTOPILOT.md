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

## Continuous local watch mode

The normal invocation is deliberately bounded and exits after it drains the currently-ready queue. For unattended local operation, use the explicit watch mode:

```powershell
.\scripts\nexus_autopilot.ps1 -EnableAgent -Watch -IntervalSeconds 60 -MaxJobs 40 -Workers 2 -RestartDelaySeconds 15
```

Watch mode reloads the backlog on every cycle, reacquires the durable queue lock, reconciles task definitions and interrupted claims, and processes newly-ready work. It waits between cycles even when no work is ready. Ctrl+C stops cleanly; task state and attempt history remain checkpointed. The watch loop does not approve gated work, reset exhausted failures, publish content, or deploy. Failed tasks retain bounded retry limits; approval tasks remain blocked until explicitly approved. The PowerShell launcher supervises the Python watch process: an unexpected non-zero process exit is restarted after `-RestartDelaySeconds` (15 seconds by default), with durable state reloaded on restart. `-MaxRestarts 0` means unlimited restarts; set a positive value to cap them. Exit code 130 is treated as an intentional operator stop and is never restarted.

## Optional Windows logon resume

For recovery after a Windows restart or user sign-out/sign-in, the repository includes an opt-in per-user Task Scheduler registration. Run this once from the repository root in the intended Windows account:

```powershell
.\scripts\install_nexus_autopilot_task.ps1
```

The task starts at that user's next sign-in, runs the existing PowerShell supervisor in hidden/non-interactive mode, and is configured to restart after an unexpected task-process failure. The installer captures the active `python` executable (or accepts `-PythonPath <full-path>`) and passes that exact interpreter to the supervisor, so the scheduled task does not depend on an interactive shell's later virtual-environment activation. Run the installer with the project's virtual environment active, or supply its Python executable explicitly. It uses the current user's permissions (no administrator elevation or stored password) and the local Ollama service. It does not run before sign-in, while the machine is powered off, or while the user is signed out. The task never approves gated work or changes publishing/deployment policy.

Remove the scheduled task with:

```powershell
.\scripts\install_nexus_autopilot_task.ps1 -Uninstall
```

This registration is deliberately separate from the normal watch command: no scheduled task is installed unless the user explicitly runs the installer. It can be inspected in Windows Task Scheduler under Task Scheduler Library as NEXUS Studio Pro Autopilot.

## Execution and recovery

- Tasks are defined in `automation/backlog.json`; each has a stable ID, dependencies, priority, bounded retries, and a task kind.
- Independent ready tasks can run concurrently. A single repository worktree is used, so code-writing jobs are deliberately serialized to prevent simultaneous edits to shared files. Parallelism is applied to independent command/check jobs.
- A coding-agent task runs in its own batch and never shares a worker batch with validation commands, so checks cannot observe partially written source files.
- State is written atomically after every claim and result. A cross-process lock prevents duplicate runners from claiming the same queue. A stale lock is recovered when its owner process is no longer running. A job left in `running` after interruption is reset to `pending` on the next invocation.
- Failed validation commands invoke the local agent for root-cause repair, then rerun the exact failed command. Failed jobs retry only up to `max_attempts`; the last two failure logs are fed into the next local-agent attempt. Exhausted failures remain visible in the state file.
- In continuous watch mode, a failed command task can expand into one durable, pre-scoped agent repair task only when its manifest entry explicitly declares `auto_repair_write_paths`. The generated task is stored in `.nexus-autopilot/state.json`, depends on the original prerequisites, and becomes a prerequisite of the failed check. The original check is rerun after repair. No arbitrary task text or shell command is generated; tasks without the explicit write allowlist remain failed for review.
- A code-edit job is not marked successful unless a predefined check passes after its final file edit.
- The local agent can list/read/write repository files and invoke only predefined checks. It cannot delete files, access secrets, access protected directories, run arbitrary shell commands, publish content, or deploy.
- The agent must read `AGENTS.md`, the operating process, and the work ledger before choosing work. Already VERIFIED ledger items must not be reopened without new regression evidence.
- Device sampling, live database rollout, provider E2E and Preview each have separate approval tasks. Record only the approval you intend to grant with `-ApproveTask <task-id>`; this records authorization but does not itself download models, migrate databases, publish, or deploy.

## GitHub Actions

The `NEXUS bounded autopilot` workflow triggers on pull requests targeting the configured autopilot and Studio-waveform stack bases, and on pushes to the configured autopilot, L0-L3 orchestration, and L0-L3 integration branches. A manual `workflow_dispatch` entry is also declared, while the job-level ref guard limits execution to the explicitly listed feature/integration refs (pull-request events are admitted by the PR condition). The workflow is read-only and bounded by job count/time: it validates the DAG and runs safe acceptance commands only. GitHub Actions does not host the local Ollama coding model, enable agent editing, access secrets, push commits, deploy, or merge. The local `-EnableAgent` path remains opt-in and runs only against the user's already-installed local Ollama service.

## Boundaries

No paid APIs or infrastructure, model downloads, GPU inference, live Supabase writes/migrations, worker activation, account changes, YouTube/TikTok uploads, public publishing, Vercel Production changes, PR merge, or main-branch writes are performed by the runner.


## Current acceptance snapshot — 2026-12-04

The six L1 tracks, L2 process integration, L3 activity/task validation, integration regression, and L0 code-acceptance gate all passed on `59e06c6f96e2aed0420502433d0cb2f594fa1c72` in [autopilot run 47335500303](https://github.com/justinhblee-prog/nexus_ai/actions/runs/47335500303). Owner-gated local GPU sampling, live Supabase rollout, and provider E2E tasks remain blocked pending explicit approval. The latest available Preview is READY at [the f91fc snapshot](https://neural-network-aydj2z3it-justinhblee-9540.vercel.app), which contains the same application code but predates later documentation-only commits; the exact later head is rate-limited by Vercel. See `docs/DEVELOPMENT_WORK_LEDGER.md` for the exact track counts and CI evidence.

## Read-only operational status

Inspect the durable queue without starting a worker, taking the queue lock, retrying failures, or changing saved state:

```powershell
python .\scripts\nexus_autopilot.py --status
```

The PowerShell launcher exposes the same read-only view:

```powershell
.\\scripts\\nexus_autopilot.ps1 -Status
```

`-Status` is mutually exclusive with `-Plan` and `-Watch`; it does not start the supervisor or enable the local agent.

The JSON snapshot reports the manifest and generated-task totals, counts by task state, dependency-ready tasks, active/failed/blocked task IDs, the last state update timestamp, and whether the queue lock exists and its owner PID appears active. The command is read-only: it never removes a stale lock or rewrites interrupted task entries. An unreadable state or unverifiable lock is reported rather than repaired automatically.



### Process-health fields (2026-12-06)

The read-only status snapshot additionally reports:

- `process_health`: `active` when the queue-lock owner PID is verifiably alive, `orphaned` when saved tasks remain `running` without a live lock owner, `idle` when no task is stranded, or `unknown` when lock ownership cannot be inspected safely.
- `orphaned_running_tasks`: the exact saved task IDs that appear stranded. They are reported only; status inspection never resets them. The next normal runner invocation performs the existing interruption-recovery transition and records it in task history.
- `state_age_seconds`: age of the last durable state update, or null when no valid timestamp is available.

A stale lock with no stranded running task is not treated as proof of an active worker. The snapshot also preserves the raw lock fields (`exists`, `owner_pid`, and `owner_running`) so operators can distinguish an idle queue from an unverifiable process state.
