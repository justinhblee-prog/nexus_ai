[CmdletBinding()]
param(
    [switch]$EnableAgent,
    [int]$MaxJobs = 100,
    [int]$Workers = 2,
    [int]$TimeoutSeconds = 1800,
    [string[]]$ApproveTask = @(),
    [switch]$RetryFailed,
    [switch]$Plan,
    [switch]$Watch,
    [int]$IntervalSeconds = 60
)
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) { throw "Python 3 is required. Activate the project virtual environment first." }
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
if ($Watch) { $argsList += @("--watch", "--interval-seconds", "$IntervalSeconds") }
Push-Location $repo
try {
    & $python.Source @argsList
    if ($LASTEXITCODE -eq 130) {
        Write-Warning "NEXUS autopilot stopped by the operator. Unfinished jobs were checkpointed and can be resumed."
        return
    }
    if ($LASTEXITCODE -ne 0) { throw "NEXUS autopilot exited with code $LASTEXITCODE" }
}
finally { Pop-Location }
