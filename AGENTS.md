# NEXUS STUDIO PRO — Repository Guardrails

These instructions are authoritative for AI-assisted work in this repository.

## Canonical project identity

- Product: **NEXUS STUDIO PRO**.
- Canonical GitHub repository: **`justinhblee-prog/nexus_ai`**.
- Connected Vercel project: **`neural-network`** (`prj_yBDCsWLWzBwMrF2H4aStWNo8gWAz`), linked to `justinhblee-prog/nexus_ai`.
- Active branch and PR are task-specific, not repository identity. Resolve them from the current GitHub PR/branch state for each task; never treat a branch or PR number embedded in this file or an older handover as permanently current.
- At the 2026-12-04 reconciliation, the active continuous-autopilot candidate is Draft PR [#57](https://github.com/justinhblee-prog/nexus_ai/pull/57), branch `feat/nexus-continuous-autopilot-20261204`, HEAD `13af930516e94360392d30c68488378e861c2529`. This is a dated snapshot, not a standing active-branch declaration; re-check GitHub before use.
- **Do not confuse this project with the separate `justinhblee-prog/shorts` repository.** Never use `shorts` as the NEXUS source repository, never switch NEXUS work to it, and never describe the product as the Shorts automation project. NEXUS may contain creator/content workflow features; that does not change its repository identity.

If repository identity is unclear, inspect the connected Vercel Git source and GitHub repository list before editing. Never infer a repository name, owner, branch, or URL.

## User operating constraints

- Do not use Work mode handoff.
- Do not use Claude or Codex for this project.
- Stay within free-plan and free-usage limits. Do not enable paid APIs, paid infrastructure, plan upgrades, or paid add-ons without explicit prior approval.
- Report in Korean and distinguish verified, pending, blocked, and unverified work.
- Do not ask the user to repeat a task or type a continuation command when work can proceed safely.
- Do not claim a task is complete until its exact-head tests and required runtime checks pass.

## Git and deployment safety

- Keep existing pull requests **Draft / Open / Unmerged**.
- Never push directly to `main`, merge a PR, deploy to Production, force-push, rewrite branch history, or delete/replace an existing branch.
- Work only on the authorized feature branch and its existing Draft PR unless the user explicitly authorizes a different target.
- Preview deployments are permitted only through the existing free-plan Git integration. Do not bypass quota limits or upgrade the plan.
- If GitHub or Vercel blocks access, stop that path and report the exact blocker. Never substitute another repository or project.

## Product and design requirements

- Preserve one fixed **Editorial Dark Intelligence** visual theme across all navigation options.
- Preserve four selectable navigation placements only: A left sidebar, B top navigation, C compact icon rail, D right sidebar.
- Switching navigation placement must not change palette, typography, card treatment, density, content hierarchy, or data.
- Implement the complete menu and screen hierarchy in `docs/NEXUS_SCREEN_BLUEPRINT.md`; do not reduce the agreed product to a dashboard mockup or a few menu cards.
- Keep all workspace destinations usable on desktop, tablet, and mobile.
- Visual changes must not weaken authentication, OAuth, tenant isolation, RLS, role checks, human approval, private-upload defaults, or publishing safeguards.

## Live Supabase and account safety

- Treat live Supabase as read-only unless the user explicitly approves a specific maintenance operation.
- Do not apply live migrations, execute privileged ACL scripts, change Auth settings, revoke live credentials, mutate user/workspace data, activate workers, delete accounts, or upload/publish content without separate explicit approval.
- Never request or expose service-role keys, OAuth secrets, encryption keys, refresh tokens, passwords, or database credentials in chat or committed files.
- Never edit an already-applied historical migration. Generate new timestamped migrations with the Supabase CLI in the authorized local checkout, then test them against a disposable local database.
- Keep OAuth callback logs free of authorization codes, state values, PKCE verifiers, provider identity, email, and tokens.

## Required workflow

1. Verify the canonical repository and active branch before any write.
2. Read the latest PR, exact head SHA, current CI results, and current Preview deployment.
3. Inspect existing implementation before adding or repeating a feature.
4. Make minimal, scoped changes on the authorized feature branch.
5. Verify the exact resulting commit with relevant CI, browser tests, and Preview checks.
6. Keep the PR Draft/Open/Unmerged and report exact commit, test evidence, Preview status, remaining blockers, and any user-only action.


## Completion-state and anti-repeat enforcement

- `docs/DEVELOPMENT_WORK_LEDGER.md` is the canonical task-state record; `docs/DEVELOPMENT_OPERATING_PROCESS.md` defines mandatory transitions.
- A `VERIFIED` item stays verified across sessions. Never re-open it, ask the user to repeat it, or run it again merely because a new conversation starts or recent logs are empty.
- Re-open only with a concrete regression, a relevant code/configuration change that invalidates evidence, an explicit provider reauthorization requirement, or changed acceptance criteria. Record the exact evidence and reason in the ledger first.
- Split broad tasks so completed outcomes remain `VERIFIED` while distinct unfinished outcomes remain `IMPLEMENTED_UNVERIFIED` or `BLOCKED`.
- Record user-completed external actions (including Google OAuth consent) and corroborating provider evidence. Do not ask for repeat consent unless Google explicitly requires reauthorization or a reproducible failure proves it is necessary.
- Before any user-facing status, reconcile the current PR head and exact-head CI with the ledger; supersede stale statements instead of copying them forward.


## Ponytail development rules (upstream: DietrichGebert/ponytail, MIT)

Apply Ponytail in **full** mode to every coding, debugging, refactoring, and review task in this repository. This is an instruction-layer integration for the existing local Ollama/Qwen workflow; do not install or invoke Claude Code or Codex.

- Read the relevant implementation and trace callers, tests, fixtures, configuration, and exports before editing.
- Prefer the smallest complete change that solves the requested behavior. Reuse existing project helpers, components, dependencies, conventions, and API contracts; avoid speculative abstractions and unnecessary dependencies.
- Do not confuse minimal implementation with incomplete work: update all affected callers and tests, and preserve validation, error handling, security, accessibility, and data-loss safeguards.
- For bug fixes, inspect all callers and fix the root cause at the shared source.
- Add a focused regression test or assert-based check for non-trivial branches, loops, parsers, financial/security logic, or new scripts/apps.
- Mark known shortcuts in code as shortcut: <the limit>, <when to upgrade>.
- Before final reporting, review the diff for correctness, security, test coverage, unnecessary code, and compatibility. State what was not checked and remaining risks.
- Never delete or weaken existing guardrails, tests, approval gates, tenant isolation, private-upload defaults, or user-requested functionality in the name of reducing code.

### Parallel workstream boundaries

- Core engine: real/provenance-backed trend ingestion and ranking; topic selection; script/voice/video/subtitle production; policy/copyright checks; approval-gated publishing and analytics feedback.
- Frontend: continue independently; preserve the four selectable visual themes and four structural layouts, all workspace navigation, responsive behavior, accessibility, and existing user preferences. Connect to real API contracts; do not replace real data with fixtures in production paths.
- Integration: define and test shared API contracts; avoid concurrent edits to the same files; integrate only through Draft PRs and exact-head CI.
- Do not claim parallel agents are running unless an actual runner/agent dispatch is observable. The GitHub PR/CI workstreams are the source of truth.


## Graphify-assisted development

When `graphify-out/graph.json` exists, use Graphify as an optional navigation aid before broad source searches or shared-subsystem changes. Suggested commands: `graphify query`, `graphify path`, `graphify affected --depth 3`, and `graphify explain`. Verify every important finding against source, tests, and runtime behavior; inferred edges are hypotheses. If the graph is missing or stale, continue with normal inspection. Run `./scripts/setup-graphify.ps1` from the repository root to build or refresh a local code-only graph. The script forces `GRAPHIFY_BACKEND=none` and disables query logging. Never index secrets, OAuth tokens, private data, databases, uploads, or generated media. Keep `graphify-out/` local and uncommitted. Do not use Graphify Cloud, Claude, or Codex integrations.
