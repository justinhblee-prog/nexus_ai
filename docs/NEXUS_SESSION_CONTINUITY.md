# NEXUS Session Continuity — authoritative resume entry

Last reconciled: 2026-12-05 (KST)
Canonical repository: https://github.com/justinhblee-prog/nexus_ai
Do not use the retired `shorts` repository.

## Resume protocol for every new ChatGPT conversation

1. Start here, then read `docs/DEVELOPMENT_OPERATING_PROCESS.md`, `docs/DEVELOPMENT_WORK_LEDGER.md`, `docs/BUILD_STATUS.md`, and `docs/PROJECT_HANDOVER_CURRENT.md`.
2. Refresh live GitHub state before acting: current PRs, branch heads, commits, changed files, exact-head Actions runs, and review status. Never trust a stale SHA copied from this document.
3. Read the latest integration candidate and all active feature PRs. Current watchdog implementation is PR [#87](https://github.com/justinhblee-prog/nexus_ai/pull/87), branch `feat/nexus-one-minute-watchdog-20261205`, targeting `integration/nexus-main-product-stack-20261205`. It must remain Draft/Open/Unmerged.
4. Continue the highest-priority unfinished safe work immediately. Do not ask the user to repeat context, re-run completed OAuth, type `ㄱㄱ`, or approve actions already authorized.
5. Update the work ledger and this entry whenever the authoritative branch/PR/head, CI evidence, task status, or blocker changes. Link exact commit and run IDs; never mark code VERIFIED without exact acceptance evidence.
6. If the conversation is nearing its context limit, write a concise handover update before stopping. The next conversation must resume from the repository, not reconstruct progress from chat history.

## Product and engineering objective

NEXUS STUDIO PRO is a trend-first global content intelligence and production platform:

Global/country trend discovery → select a trend → create content → script/video/voice → policy and quality checks → mandatory human approval → private-by-default YouTube publishing → real platform analytics.

The dashboard begins with country-by-country/global trend intelligence. Do not regress to a Shorts-only product framing or make editing/voice tools the first screen.

## Six parallel L1 tracks

1. Frontend — global map, country/market trend dashboard, trend selection and workspace UX.
2. Backend — trend-to-create APIs, job lifecycle, persistence, tenant boundaries.
3. AI production engine — script/render/voice pipeline, local-first quality and safety.
4. Automation and throughput — resumable DAG, bounded retries, multi-platform batch processing.
5. Platform/account integration — Google/YouTube/TikTok accounts, OAuth, private upload and analytics.
6. Independent QA/security — regression, policy, authorization, evidence and recovery.

Then complete L2 business-process integration, L3 activity/task/step validation, and L0 product acceptance. Parallelize independent track work and validation; serialize conflicting writes to shared files, schemas, and the shared local working tree. Never claim concurrent coding agents are running unless separate isolated workers are actually configured and observed.

## Execution model and limits

- The one-minute watchdog is a local Windows Task Scheduler process, not a ChatGPT self-wake loop. It only runs while the user's Windows session/device is active.
- It uses the existing loopback Ollama model only; no model download, hosted LLM, paid API, paid infrastructure, or upgrade.
- Each tick runs one bounded code-agent step and can run independent validation jobs with two workers. Shared-tree code edits remain serialized to prevent collisions.
- The watchdog does not push commits or update GitHub. Remote PR state changes only when an authorized GitHub action is explicitly performed.
- A new ChatGPT conversation can resume by reading this repository and the latest PR/ledger; it cannot inherit a live process or continue typing in the old chat.

## Non-negotiable owner gates

No main writes, merge, force-push/history rewrite, Production deployment, live Supabase migration/data/ACL/Auth changes, worker activation, account/credential changes, provider uploads, public publishing, paid services, or quota upgrades without explicit user authorization. Keep PRs Draft/Open/Unmerged. YouTube remains private-only and human-approved. Google OAuth consent was already completed; do not request it again absent provider evidence of invalidation.

## Current continuity anchors (refresh before relying)

- Watchdog PR: [#87](https://github.com/justinhblee-prog/nexus_ai/pull/87) — Draft/Open/Unmerged. Always refresh its live head SHA and exact-head CI before continuing; do not rely on a copied SHA.
- Main-based integration candidate: [#86](https://github.com/justinhblee-prog/nexus_ai/pull/86) — Draft/Open/Unmerged; latest known base head before this continuity update: `f10d3e59f3829a672ba3a31ad7d756d019580cdb`.
- Existing integration exact-head CI evidence and four owner-controlled gates are recorded in the work ledger and prior handover. Refresh the GitHub API before citing any status as current.
- User preference: parallel track execution, no step-by-step progress reports, and one integrated completion report. Never make the user type a continuation token.

## New-chat resume instruction

“Continue NEXUS STUDIO PRO from the canonical `nexus_ai` repository. Read the session continuity entry, operating process, work ledger and handover documents; refresh live PR/branch/Actions state; then continue all safe unfinished L1 tracks in parallel where write sets are independent, followed by L2/L3/L0. Do not ask me to repeat context or type ㄱㄱ. Keep all owner gates and Draft/Open/Unmerged restrictions.”
