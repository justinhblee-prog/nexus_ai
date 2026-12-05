# NEXUS One-Minute Watchdog

## Purpose

The local Windows watchdog closes the gap between the resumable NEXUS DAG runner and unattended continuation. It checks the queue every 60 seconds, runs one bounded local-Qwen implementation step, then allows up to two independent ready validation tasks to execute in parallel (three successful DAG jobs maximum per tick). The shared working tree is protected: code-writing agent work is serialized, while independent validation commands use the configured worker pool.

This is a **local process**, not a ChatGPT conversation loop. It runs only while the user's Windows session is active. It uses the already-installed Ollama model at `127.0.0.1:11434`; it does not download models or call hosted LLM APIs.

## Install once

From the repository root in PowerShell 7:

```powershell
.\scripts\install_nexus_watchdog.ps1
```

The installer registers a Task Scheduler task at user logon and starts it immediately. No administrator elevation is requested. The watchdog uses a 60-second interval, two validation workers, and a maximum of three successful DAG jobs per tick.

The runner resolves Python in this order: explicit `NEXUS_PYTHON`, repository `.venv\\Scripts\\python.exe`, repository `venv\\Scripts\\python.exe`, then the system `python.exe`/ `python` on PATH. This avoids relying on an interactive shell's activated virtual environment. The scheduled task uses the absolute PowerShell executable path and repository working directory.

## Verify and operate

- Task Scheduler task: `NEXUS One-Minute Engineering Watchdog`
- Log: `.nexus-autopilot\watchdog.log`
- Queue checkpoint: `.nexus-autopilot\state.json`
- Manual single cycle: `.\scripts\nexus_watchdog.ps1 -Once`
- Remove: `.\scripts\install_nexus_watchdog.ps1 -Remove`

The runner's cross-process queue lock prevents duplicate claims. The watchdog refuses to reset a task still marked `running`, and records each requeue in state history. It never approves owner-gated backlog tasks.

## New-chat / session continuity

The durable handover entry point is [NEXUS Session Continuity](NEXUS_SESSION_CONTINUITY.md). It defines the repository-first resume procedure, the authoritative ledger, PR/branch evidence to refresh, the six L1 tracks, and the no-repeat rule. Every implementation cycle must update the work ledger; the assistant must update this continuity record whenever the authoritative PR, branch, head SHA, CI evidence, or owner gates materially change.

A new ChatGPT conversation can retrieve the current state from the canonical GitHub repository and continue from the latest Draft PR and ledger. This does not make ChatGPT itself run in the background or transfer a live conversation session.

## Boundaries

The coding agent uses only loopback Ollama and the existing restricted repository tools. No secrets, protected data, paid APIs, hosted workers, live Supabase writes/migrations, account changes, provider uploads, public publishing, Vercel deployment, Production changes, PR merge, or main-branch writes are allowed. Human approval remains mandatory and YouTube publishing stays private-only.

The watchdog edits only the local checkout. It does not automatically push commits or update GitHub PRs. Review and push local changes through the existing Draft PR process; do not treat a local passing test as exact-head CI evidence.
