# Graphify local knowledge graph for NEXUS

## Purpose
Graphify is an optional, local-first codebase knowledge graph for understanding dependencies and change impact across NEXUS application and engine tracks. It supplements source review and tests; it is not an authority over source code and does not replace CI.

Official project: https://github.com/Graphify-Labs/graphify  
Official CLI package: graphifyy (executable: graphify).

## Safety and privacy
- Set `GRAPHIFY_BACKEND=none` before every Graphify command. This explicitly disables all LLM backends and provider auto-detection/fallbacks; do not rely on `--code-only` alone as the backend safety control.
- Also use `--code-only` for extraction so only code files are selected. Together, `GRAPHIFY_BACKEND=none` and `--code-only` enforce a local code-only graph with no LLM/API calls. `cluster-only --no-label` keeps community reporting deterministic and avoids LLM labeling.
- Do not run semantic extraction over documents or media unless separately reviewed and explicitly configured for local Ollama.
- Never index or publish .env files, OAuth tokens, client secrets, credentials, private uploads, user data, databases, generated media, or local runtime data.
- graphify-out/ is generated local analysis output and is git-ignored. Do not commit graph.json, graph.html, or reports unless a maintainer explicitly approves a sanitized artifact.
- Do not configure Graphify Cloud or paid services without explicit approval.
- Graphify output is advisory. Verify relationships against source and tests.

## Windows installation
Prerequisites: Python 3.11.5–3.14 and uv.

```powershell
winget install astral-sh.uv
uv tool install "graphifyy[mcp,sql]"
uv tool update-shell
```

Open a new PowerShell session after PATH changes, then from the repository root. The setup script sets both safety variables itself; setting them explicitly in your session is also recommended:

```powershell
$env:GRAPHIFY_BACKEND = "none"
$env:GRAPHIFY_QUERY_LOG_DISABLE = "1"
./scripts/setup-graphify.ps1
```

The script checks the CLI, performs code-only extraction with explicit exclusions, and prints local query and MCP server commands. It does not install an assistant-specific integration, change Git hooks, contact a hosted service, or modify application runtime configuration.

## Build and refresh
```powershell
$env:GRAPHIFY_BACKEND = "none"
$env:GRAPHIFY_QUERY_LOG_DISABLE = "1"
graphify extract . --code-only --no-cluster --exclude .env --exclude ".env.*" --exclude "**/tokens/**" --exclude "**/client_secret.json" --exclude "**/credentials.json" --exclude "**/data/**" --exclude "**/output/**" --exclude "**/uploads/**" --exclude "**/graphify-out/**"
graphify update .
graphify cluster-only . --no-label
```

Re-run code-only extraction after large branch changes or when the graph is missing. Use graphify update . for incremental refreshes, then graphify cluster-only . --no-label to regenerate the deterministic report without invoking an LLM.

## Useful queries
```powershell
graphify query "How does content generation flow into video rendering?"
graphify query "Which modules schedule and retry platform deliveries?"
graphify path "content generation" "video rendering"
graphify affected "video_maker.py" --depth 3
graphify god-nodes --top 20
```

## Local MCP server
Install the MCP extra once with uv tool install "graphifyy[mcp,sql]". Run from the repository root after graph creation:

```powershell
graphify-mcp "$PWD/graphify-out/graph.json"
```

The stdio server is local and intended for an MCP-capable client. Start it with `GRAPHIFY_BACKEND=none` and `GRAPHIFY_QUERY_LOG_DISABLE=1` in its process environment. The first setting disables all LLM backends; the second disables local query-text logging. Do not add Claude/Codex configuration. The current custom Ollama runner must be verified to support MCP before it can consume this server; until then, use CLI queries directly. Installing the package does not mean MCP integration is active.

## Agent workflow
1. Query Graphify for relevant files/symbols and likely callers before changing a shared subsystem.
2. Inspect actual source and tests; treat inferred edges as hypotheses.
3. Record affected subsystems and regression tests in the task/PR description.
4. After changes, refresh the graph and run targeted tests plus normal CI.
5. If the graph is stale, missing, or contradictory, use source-of-truth code and rebuild it.

## Known limitations
- This initial integration is setup/documentation only. A graph has not yet been generated against the user's Windows/OneDrive checkout.
- GitHub CI does not certify that the local graph was built or that the user's local Ollama runner can call MCP.
- Static graph relationships do not prove runtime behavior, GPU throughput, platform permissions, or production readiness.
