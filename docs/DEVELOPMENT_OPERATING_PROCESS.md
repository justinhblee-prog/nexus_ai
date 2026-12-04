# NEXUS Development Operating Process

Status: Mandatory operating procedure
Scope: All NEXUS STUDIO PRO code, infrastructure, workflow, documentation, and release work.

## 1. Non-negotiable rule: inspect before answering or acting

Before every development response or task:
1. Read this procedure and the current work ledger.
2. Read the current PR, head/base refs, branch list, recent commits, changed files, and latest relevant GitHub Actions runs.
3. Check the authoritative project status and handover documents for existing decisions and completed work.
4. Inspect the actual implementation before classifying a feature as missing, partial, complete, or blocked.
5. Reconcile conflicting records by recency and evidence. A current GitHub API result or exact-head CI result outranks an older narrative, stale status snapshot, or prior assistant statement.
6. Never claim a tool action, permission, test, deployment, or implementation succeeded unless its result was observed.

If a check cannot be performed, mark it UNKNOWN/BLOCKED and state the precise limitation. Do not guess and do not ask the user to repeat information already available in the repository or conversation history.

## 2. Source-of-truth hierarchy

Use evidence in this order:
1. Live provider/API state read during this task (read-only unless explicitly authorized).
2. Current GitHub PR/branch/commit/file state and exact-head CI results.
3. Current code, migrations, tests, and workflow configuration.
4. Current operational documents and work ledger.
5. Historical handover notes and conversation summaries.

A document is not current merely because it exists. Check its stated date, branch, commit, and evidence links. Mark stale snapshots as stale; do not silently treat them as current.

## 3. Work intake and decomposition

For each request:
- Convert the goal into concrete work items with unique IDs.
- For each item record: outcome, acceptance criteria, dependencies, owner/track, touched paths, risk, verification, and status.
- Classify status only as: NOT_STARTED, READY, IN_PROGRESS, BLOCKED, IMPLEMENTED_UNVERIFIED, VERIFIED, or DEFERRED_BY_USER.
- A feature is VERIFIED only when the stated acceptance criteria have passing evidence on the exact relevant commit/environment.
- Separate code completion from live-provider, user-device, security, and release gates.
- Do not re-open verified work unless a regression, changed requirement, or newer contradictory evidence exists.


## 3A. Completion lock and anti-repeat control (mandatory)

A task that has reached `VERIFIED` is closed to routine rework. It must remain verified across conversations, handoffs, status summaries, and branch sessions.

Before asking the user to repeat an action or starting a previously completed task:
1. Resolve its stable work-item ID in the ledger.
2. Read the latest evidence linked to that ID (provider state, callback/audit logs, exact-head CI, Preview, or user-confirmed outcome).
3. Compare evidence timestamps and the current code/configuration version.
4. Re-open the task only when one of these is true:
   - a new reproducible failure/regression exists;
   - a relevant code/configuration change invalidates prior evidence;
   - a provider explicitly reports reauthorization/credential invalidation;
   - acceptance criteria materially changed.
5. Record the new evidence and the specific reason for reopening before asking the user to repeat anything.

No regression evidence = keep VERIFIED and proceed to the next unfinished dependency. Missing recent logs, a new chat, stale narrative text, or an empty log window are not regression evidence.

### Status transition rules

- `VERIFIED -> IN_PROGRESS/BLOCKED` is prohibited without a linked regression, changed requirement, or invalidated environment/evidence.
- `IMPLEMENTED_UNVERIFIED -> VERIFIED` requires the exact acceptance evidence.
- `BLOCKED -> READY/IN_PROGRESS` requires the blocker to be removed or a safe alternative to be established.
- `DEFERRED_BY_USER` remains deferred until the user changes the decision.
- If a broad task contains both completed and unfinished outcomes, split it into smaller IDs. Do not downgrade the completed subtask to reflect a different unfinished subtask.

### User-action ledger

When the user completes an external action (OAuth consent, account authentication, approval, device setup, or other interaction), record:
- the action and affected work-item ID;
- the user's confirmation and/or independent provider evidence;
- timestamp/environment when available;
- what remains unverified separately.

Never request the same action again unless the provider explicitly requires it or a reproducible failure proves it must be repeated. In particular, Google OAuth consent already completed by the account owner is not a pending task merely because a later log query is empty.

### Pre-response duplicate check

Before every user-facing update, verify:
- no VERIFIED item is being presented as pending;
- no completed user action is being requested again;
- no historical status line overrides a newer evidence entry;
- any re-opened task names the regression and its evidence;
- the next action is the highest-priority unfinished task whose dependencies are satisfied.

## 4. Dependency analysis and parallel execution

Create a dependency graph before assigning parallel work.
- Parallelize only tasks with independent write sets or explicitly coordinated interfaces.
- Define API schemas, DB ownership, state transitions, and shared contracts before dependent implementation.
- Never allow concurrent writes to the same file or migration sequence.
- Use isolated branches/worktrees for independent code tracks where the available execution environment supports them.
- If true parallel execution is unavailable, process independent read/analysis tasks concurrently and serialize conflicting writes. Never pretend that multiple agents or workers are running when they are not.
- Integrate in dependency order and preserve traceability from task ID to branch, commit, PR, CI run, and acceptance evidence.

## 5. Implementation loop

For every work item:
1. Inspect the current implementation and tests.
2. Write/confirm acceptance criteria.
3. Implement the smallest coherent change.
4. Run focused syntax/unit/contract checks.
5. Review the diff for security, tenant isolation, secrets, data loss, and scope creep.
6. Update the work ledger with commit and evidence.
7. If a check fails: diagnose root cause, fix, rerun the failed check and relevant regression suite.
8. Do not mark complete based on code presence alone.

## 6. Integration and final verification

After feature implementation:
- Verify migrations from an empty isolated database and compare migration history with the live ledger read-only.
- Verify API authorization, tenant boundaries, state transitions, queue leases/retries, worker idempotency, and audit events.
- Verify UI behavior in browser at desktop and mobile breakpoints.
- Verify hosted runtime/provider flows only with authorized test accounts and explicit safe settings.
- Exercise the full user journey: signup/session -> workspace -> discovery -> create -> render -> QA -> human approval -> private upload -> analytics.
- Verify failure/retry/recovery paths and regression coverage.
- Record environment and exact commit for every result.
- For every PR, verify each required Actions run's `head_sha` exactly matches the current PR head SHA. A green run from an older SHA, a canceled run, or a run against a different source commit is not current evidence. Both UI/runtime and migration workflows must validate the GitHub event base/head against the checked-out PR source.
- Keep unavailable real-user, provider-consent, Windows-device, and production-only tests explicitly pending; do not replace them with static tests.

## 7. Safety and user authorization boundaries

Unless the user explicitly changes these decisions:
- Keep PRs Draft/Open/Unmerged.
- Never push to main, merge, force-push, rewrite history, or deploy to Production.
- Do not apply live database migrations or modify live data.
- Do not activate hosted workers, account deletion, public publishing, or external SNS registrations.
- YouTube upload remains private-only and requires human approval.
- Do not use paid APIs, paid infrastructure, paid plans, or quota upgrades.
- Never expose or commit OAuth tokens, service-role keys, encryption keys, or other secrets.
- Do not use Work mode or hand off to it for this project.
- Do not use Claude or Codex for this project.
- Do not ask the user to repeat a confirmed setup or decision. Ask only when a real external authorization or product decision is indispensable.


## Explicit stacked pull-request base exception

The default pull-request base is `integration/nexus-full-stack-20261127`. A dependent, isolated follow-up may target an explicitly allowlisted parent feature branch when its change relies on that branch's contract or schema and retargeting would pull the parent's unrelated integration history into the child diff. Approved exceptions currently include `feat/nexus-user-onboarding-web-oauth-20261127` for provider-capability follow-up, `feat/nexus-studio-audio-waveform-20261204` as the explicit parent stack for the six-track L0-L3 integration candidate PR #81, and the exact pair `integration/nexus-main-product-stack-20261205` → `feat/nexus-one-minute-watchdog-20261205` for watchdog PR #87. The governance checker enforces this exact allowlist; arbitrary feature-branch bases remain rejected. Keep each child PR Draft/Open/Unmerged and validate its exact head independently.

## 8. Communication and stop conditions

- Do not send progress-only messages or ask the user to type a continuation token.
- Continue through fix-and-retest loops while actions are safe and within authorization.
- Ask one concise question only for a genuine user-owned blocker.
- If blocked, report the exact external dependency, evidence, and safe work that can continue.
- Final report only after the current requested scope is complete or all remaining items are genuinely blocked. Distinguish DONE, VERIFIED, BLOCKED, and DEFERRED.
- Never promise background or between-chat work unless an actual automation/supervisor is configured and observed running.

## 9. Required work ledger fields

Each work item must include:
- ID and title
- status
- acceptance criteria
- dependencies
- track/owner
- branch and exact commit
- changed paths
- tests and exact CI run IDs
- live/device/provider evidence
- blocker and next safe action
- last verified timestamp

Update the ledger in the same change as implementation or documentation changes. Keep this file concise and link detailed evidence rather than copying large logs.

## 10. Session-start checklist

- [ ] Read this procedure and `docs/DEVELOPMENT_WORK_LEDGER.md`.
- [ ] Fetch current PR and branch state from GitHub.
- [ ] Confirm exact PR head SHA and base SHA.
- [ ] Inspect latest CI runs and ensure every required check's `head_sha` exactly matches the current PR head; ignore stale or canceled runs.
- [ ] Check changed files and uncommitted/parallel work before editing.
- [ ] Reconcile `docs/BUILD_STATUS.md` and `docs/PROJECT_HANDOVER_CURRENT.md` recency.
- [ ] Build dependency graph and parallel-safe write sets.
- [ ] Execute authorized work; update ledger and evidence.
- [ ] Preserve all safety boundaries.


## Explicit main-based integration PR exception

A single, dedicated `integration/nexus-main-product-stack-*` pull request may target `main` while remaining Draft/Open/Unmerged. This exception exists only to reconcile a verified product stack onto the current default-branch history and is enforced by the governance checker against both the base and head branch names. It does not permit direct pushes to `main`, merging, force-pushing, Production deployment, live migrations, or bypassing exact-head CI and Preview verification. Arbitrary feature branches targeting `main` remain rejected.
