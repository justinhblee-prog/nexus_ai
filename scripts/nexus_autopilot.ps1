[CmdletBinding()]
param(
    [switch]$EnableAgent,
    [int]$MaxJobs = 100,
    [int]$Workers = 2,
    [int]$TimeoutSeconds = 1800,
    [string[]]$ApproveTask = @(),
    [switch]$RetryFailed,
    [switch]$Plan
)
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$pythonPath = $null
if ($env:NEXUS_PYTHON) {
    if (-not (Test-Path -LiteralPath $env:NEXUS_PYTHON -PathType Leaf)) {
        throw "NEXUS_PYTHON does not point to an existing Python executable: $env:NEXUS_PYTHON"
    }
    $pythonPath = (Resolve-Path -LiteralPath $env:NEXUS_PYTHON).Path
} else {
    $venvCandidates = @(
        (Join-Path $repo ".venv\Scripts\python.exe"),
        (Join-Path $repo "venv\Scripts\python.exe")
    )
    $pythonPath = $venvCandidates |
        Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
        Select-Object -First 1
    if (-not $pythonPath) {
        $pythonCommand = Get-Command python.exe -ErrorAction SilentlyContinue
        if (-not $pythonCommand) { $pythonCommand = Get-Command python -ErrorAction SilentlyContinue }
        if ($pythonCommand) { $pythonPath = $pythonCommand.Source }
    }
}
if (-not $pythonPath) {
    throw "Python 3 was not found. Set NEXUS_PYTHON or create .venv/venv in the repository."
}
$argsList = @(
    (Join-Path $PSScriptRoot "nexus_autopilot.py"),
    "--max-jobs", "$MaxJobs",
    "--workers", "$Workers",
    "--timeout", "$TimeoutSeconds"
)
if ($EnableAgent) { $argsList += "--enable-agent" }
if ($RetryFailed) { $argsList += "--retry-failed" }
foreach ($taskId in $ApproveTask) { $argsList += @("--approve-task", $taskId) }
if ($Plan) { $argsList += "--plan" }
Push-Location $repo
try {
    & $pythonPath @argsList
    if ($LASTEXITCODE -eq 130) {
        Write-Warning "NEXUS autopilot stopped by the operator. Unfinished jobs were checkpointed and can be resumed."
        return
    }
    if ($LASTEXITCODE -ne 0) { throw "NEXUS autopilot exited with code $LASTEXITCODE" }
}
finally { Pop-Location }
