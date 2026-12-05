# NEXUS isolated parallel coding worktrees

Status: implementation and automated contract tests are included in the Draft feature branch. Local Windows/Ollama execution remains a separate runtime verification gate.

## Execution contract

- A backlog task opts in with `"kind": "agent"`, `"isolated_worktree": true`, and a non-empty `write_set` of relative file paths.
- The runner creates or resumes one persistent local branch per task: `nexus/autopilot/<task-id>`.
- Each task receives a separate Git worktree outside the canonical checkout, under the sibling directory `.<repo-name>-nexus-worktrees/<task-id>`.
- The worktree and local branch are intentionally retained after success, failure, or interruption. The runner never auto-removes them, commits them, pushes them, merges them, or rewrites shared branch history.
- Two coding agents may share a batch only when both opt into isolated worktrees and their declared write sets are disjoint. Directory/file ancestor overlaps are treated as conflicts. Non-isolated coding agents remain serialized.
- The local Ollama tool loop can write only exact paths in that task's declared `write_set`. Read access continues to use the existing protected-path guard.
- Each task's worktree path, branch, and starting SHA are recorded in the resumable task state. A later tick reuses the same worktree and preserves uncommitted edits.

## Verification

The autopilot contract suite covers:
- required and safe write-set declarations;
- rejection of writes outside the task's declared scope;
- conflict detection for overlapping file/directory write sets;
- two simultaneously executing agent tasks receiving distinct real Git worktrees and branches;
- preservation of the existing shared-tree serialization rule for non-isolated agents.

The tests use temporary local Git repositories and stub only the model execution step; they do not claim a live Ollama coding session. No remote push, PR merge, deployment, provider call, live database mutation, or paid service is part of this feature.
