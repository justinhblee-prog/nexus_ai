# NEXUS One-Minute Watchdog

## Purpose

The local Windows watchdog closes the gap between the resumable DAG runner and unattended continuation. It checks the queue every 60 seconds, runs at most one autonomous local-Qwen implementation step per cycle, preserves checkpoints, and returns to the queue without requiring a chat message.

This is a **local process**, not a ChatGPT conversation loop. It runs only while the user's Windows session is active. It uses the already-installed Ollama model at `127.0.0.1:11434`; it does not download models or call hosted LLM APIs.

## Install once

From the repository root in PowerShell 7:

```powershell
.\scripts\install_nexus_watchdog.ps1
```

The installer registers a Task Scheduler task at user logon and starts it immediately. No administrator elevation is requested. The watchdog uses a 60-second interval and runs one bounded implementation step per cycle.

## Verify and operate

- Task Scheduler task: `NEXUS One-Minute Engineering Watchdog`
- Log: `.nexus-autopilot\watchdog.log`
- Queue checkpoint: `.nexus-autopilot\state.json`
- Manual single cycle: `.\scripts\nexus_watchdog.ps1 -Once`
- Remove: `.\scripts\install_nexus_watchdog.ps1 -Remove`

The runner's existing cross-process queue lock prevents duplicate claims. The watchdog refuses to reset a task still marked `running`, and it records each requeue in state history. It never approves owner-gated backlog tasks.

## Boundaries

The coding agent uses only loopback Ollama and the existing restricted repository tools. No secrets, protected data, paid APIs, hosted workers, live Supabase writes/migrations, account changes, provider uploads, public publishing, Vercel deployment, Production changes, PR merge, or main-branch writes are allowed. Human approval remains mandatory and YouTube publishing stays private-only.

The watchdog can only edit files in the local checkout. It does not automatically push commits or update GitHub PRs. Review and push local changes through the existing Draft PR process; do not treat a local passing test as exact-head CI evidence.
