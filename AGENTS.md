# NEXUS repository guidance

## Codebase graph
When graphify-out/graph.json exists, use Graphify CLI as an additional navigation aid before broad source searches or shared-subsystem changes:
- graphify query "<focused question>" to locate related code.
- graphify path "<node A>" "<node B>" to trace a dependency path.
- graphify affected "<file or symbol>" --depth 3 to identify likely downstream impact.
- graphify explain "<file or symbol>" to inspect a node and its neighbors.

Graphify is advisory only. Verify important edges and conclusions in actual source, tests, and runtime behavior. An INFERRED edge is a lead, not proof. If the graph is missing or stale, continue with normal source inspection; do not block development.

Do not index or commit secrets, OAuth tokens, private user data, local databases, or generated media. Do not install Claude or Codex integrations for this repository. Do not use Graphify Cloud or paid services without explicit approval.
