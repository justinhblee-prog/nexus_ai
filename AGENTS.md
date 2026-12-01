# NEXUS repository guidance

## Graphify-assisted development
Before changing a shared subsystem, use the local Graphify graph when available:
- `graphify query "<focused question>"` to locate related code.
- `graphify path "<node A>" "<node B>"` to trace dependencies.
- `graphify affected "<file or symbol>" --depth 3` to identify likely downstream impact.
- `graphify explain "<file or symbol>"` to inspect a node and its neighbors.

Then inspect the real source and tests. Use Graphify findings to recommend regression tests, not to declare correctness. Inferred edges are hypotheses. Missing/stale graph or Graphify failure must never block normal development or CI tests.

Run `./scripts/setup-graphify.ps1` from the repository root to build or refresh the local graph. It forces `GRAPHIFY_BACKEND=none`, disables query logging, and excludes secrets, private data, databases, uploads, and generated outputs. Keep `graphify-out/` local and uncommitted. Do not use Graphify Cloud, paid services, or Claude/Codex integrations without explicit approval.
