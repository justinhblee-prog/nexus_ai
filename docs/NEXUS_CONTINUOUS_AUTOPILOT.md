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

The `NEXUS bounded autopilot` workflow triggers on pull requests targeting the configured autopilot and Studio-waveform stack bases, and on pushes to the configured autopilot, L0-L3 orchestration, and L0-L3 integration branches. A manual `workflow_dispatch` entry is also declared, while the job-level ref guard limits execution to the explicitly listed feature/integration refs (pull-request events are admitted by the PR condition). The workflow is read-only and bounded by job count/time: it validates the DAG and runs safe acceptance commands only. GitHub Actions does not host the local Ollama coding model, enable agent editing, access secrets, push commits, deploy, or merge. The local `-EnableAgent` path remains opt-in and runs only against the user's already-installed local Ollama service.

## Boundaries

No paid APIs or infrastructure, model downloads, GPU inference, live Supabase writes/migrations, worker activation, account changes, YouTube/TikTok uploads, public publishing, Vercel Production changes, PR merge, or main-branch writes are performed by the runner.


## Current acceptance snapshot — 2026-12-04

The six L1 tracks, L2 process integration, L3 activity/task validation, integration regression, and L0 code-acceptance gate all passed on `59e06c6f96e2aed0420502433d0cb2f594fa1c72` in [autopilot run 47335500303](https://github.com/justinhblee-prog/nexus_ai/actions/runs/47335500303). Owner-gated local GPU sampling, live Supabase rollout, and provider E2E tasks remain blocked pending explicit approval. The latest available Preview is READY at [the f91fc snapshot](https://neural-network-aydj2z3it-justinhblee-9540.vercel.app), which contains the same application code but predates later documentation-only commits; the exact later head is rate-limited by Vercel. See `docs/DEVELOPMENT_WORK_LEDGER.md` for the exact track counts and CI evidence.

## Recurring local Windows orchestration

GitHub-hosted Actions validates pushed commits; it cannot host the private local Ollama model. Continuous code editing runs on the owner's Windows PC using the existing local runner. Install the supervisor once after updating the local clone to the latest PR #131 branch:

~~~powershell
.\scripts\install_nexus_autopilot_task.ps1 -RepositoryPath "C:\path\to\nexus_ai"
~~~

The installer checks the exact feature branch, clean working tree, GitHub CLI authentication, Git credential integration, Ollama service, and the already-installed qwen2.5-coder:7b model. It does not download model weights. It registers a current-user Task Scheduler job at logon and every 30 minutes while Windows is available.

Each cycle verifies PR #131 is still OPEN/Draft/Unmerged on the expected branch and requires all four required GitHub Actions workflows to be successful on the exact local HEAD. It then runs the resumable DAG and one bounded coding-agent task. The recurring task selects one unfinished ledger item, adds a regression test, and updates the ledger. After a passing agent check, full Python suite, compile check, and diff checks, the supervisor commits and fast-forward-pushes only to feat/nexus-studio-persistent-undo-redo-20261207. Pushes trigger the bounded autopilot workflow and PR checks; the next cycle waits for exact-head CI before editing again.

Branch divergence, dirty worktree, missing model/credentials, incomplete or failed CI, blocked paths, or test failures stop the cycle. It never resets, stashes, rebases, force-pushes, merges, deploys, changes live databases, activates workers, or publishes. Logs and resumable state are stored under .nexus-autopilot/.

Uninstall with:

~~~powershell
.\scripts\install_nexus_autopilot_task.ps1 -Uninstall
~~~

This is unattended while the user's Windows PC is awake and the account session is available; it is not a cloud daemon. Device, live-provider, publishing, and release approvals remain separate.

The local runner binds every queue checkpoint to the exact source commit. When the PR branch head changes, all non-approval task results are invalidated and re-run; explicit owner approvals remain recorded. This prevents a previously successful task from being reused against newer code.