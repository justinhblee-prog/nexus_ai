$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot
$env:GRAPHIFY_BACKEND = "none"
$env:GRAPHIFY_QUERY_LOG_DISABLE = "1"
if (-not (Get-Command graphify -ErrorAction SilentlyContinue)) {
    throw "Graphify CLI not found. Install with: uv tool install graphifyy"
}
$version = (& graphify --version 2>&1 | Out-String).Trim()
Write-Host "Graphify: $version"
$graphArgs = @(
    "extract", ".", "--code-only", "--no-cluster",
    "--exclude", ".env", "--exclude", ".env.*",
    "--exclude", "**/tokens/**", "--exclude", "**/client_secret.json",
    "--exclude", "**/credentials.json", "--exclude", "**/.credentials/**",
    "--exclude", "**/data/**", "--exclude", "**/output/**",
    "--exclude", "**/uploads/**", "--exclude", "**/graphify-out/**"
)
& graphify @graphArgs
if ($LASTEXITCODE -ne 0) { throw "Graphify extraction failed: $LASTEXITCODE" }
& graphify cluster-only . --no-label
if ($LASTEXITCODE -ne 0) { throw "Graphify clustering failed: $LASTEXITCODE" }
$graphPath = Join-Path $repoRoot "graphify-out/graph.json"
if (-not (Test-Path -LiteralPath $graphPath -PathType Leaf)) {
    throw "Graphify graph output is missing: $graphPath"
}
Write-Host "Graph ready: $graphPath"
