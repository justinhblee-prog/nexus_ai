$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

# Force fully local, code-only operation. This disables every LLM backend/provider fallback.
$env:GRAPHIFY_BACKEND = "none"
$env:GRAPHIFY_QUERY_LOG_DISABLE = "1"

if (-not (Get-Command graphify -ErrorAction SilentlyContinue)) {
    throw "Graphify CLI not found. Install Python 3.11.5-3.14 and uv, then run: uv tool install 'graphifyy[mcp,sql]'"
}

$version = (& graphify --version 2>&1 | Out-String).Trim()
Write-Host "Graphify: $version"

$graphArgs = @(
    "extract", ".", "--code-only", "--no-cluster",
    "--exclude", ".env",
    "--exclude", ".env.*",
    "--exclude", "**/tokens/**",
    "--exclude", "**/client_secret.json",
    "--exclude", "**/credentials.json",
    "--exclude", "**/.credentials/**",
    "--exclude", "**/data/**",
    "--exclude", "**/output/**",
    "--exclude", "**/uploads/**",
    "--exclude", "**/graphify-out/**"
)
& graphify @graphArgs
if ($LASTEXITCODE -ne 0) { throw "Graphify extraction failed with exit code $LASTEXITCODE" }

Write-Host "Generating deterministic community report without LLM labeling."
& graphify cluster-only . --no-label
if ($LASTEXITCODE -ne 0) { throw "Graphify clustering/report generation failed with exit code $LASTEXITCODE" }

$graphPath = Join-Path $repoRoot "graphify-out/graph.json"
if (-not (Test-Path -LiteralPath $graphPath -PathType Leaf)) {
    throw "Graphify completed without the expected graph: $graphPath"
}
Write-Host "Graph ready: $graphPath"
Write-Host "Report: $(Join-Path $repoRoot 'graphify-out/GRAPH_REPORT.md')"
Write-Host "Visualization: $(Join-Path $repoRoot 'graphify-out/graph.html')"
Write-Host "Example: graphify query content-generation"
Write-Host "Local MCP command: graphify-mcp $graphPath"
