[CmdletBinding()]
param(
    [switch]$EnableAgent,
    [int]$MaxJobs = 100,
    [int]$Workers = 2,
    [int]$TimeoutSeconds = 1800,
    [string[]]$ApproveTask = @(),
    [switch]$RetryFailed,
    [switch]$Plan,
    [switch]$Status,
    [switch]$Watch,
    [int]$IntervalSeconds = 60,
    [int]$RestartDelaySeconds = 15,
    [int]$MaxRestarts = 0,
    [string]$PythonPath = ""
)
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if ($PythonPath) {
    if (-not (Test-Path -LiteralPath $PythonPath -PathType Leaf)) { throw "PythonPath does not exist: $PythonPath" }
    $pythonSource = (Resolve-Path -LiteralPath $PythonPath).Path
} else {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if (-not $python) { throw "Python 3 is required. Activate the project virtual environment first." }
    $pythonSource = $python.Source
}
if ($Status -and ($Plan -or $Watch -or $EnableAgent -or $RetryFailed -or $ApproveTask.Count -gt 0)) {
    throw "-Status is read-only and cannot be combined with execution, retry, agent, or approval options"
}
if ($Status) {
    $argsList = @((Join-Path $PSScriptRoot "nexus_autopilot.py"), "--status")
} else {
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
}
if ($RestartDelaySeconds -lt 1) { throw "RestartDelaySeconds must be at least 1" }
if ($MaxRestarts -lt 0) { throw "MaxRestarts cannot be negative (0 means unlimited)" }
Push-Location $repo
try {
    $restartCount = 0
    while ($true) {
        & $pythonSource @argsList
        $exitCode = $LASTEXITCODE
        if ($exitCode -eq 130) {
            Write-Warning "NEXUS autopilot stopped by the operator. Unfinished jobs were checkpointed and can be resumed."
            break
        }
        if (-not $Watch) {
            if ($exitCode -ne 0) { throw "NEXUS autopilot exited with code $exitCode" }
            break
        }
        if ($exitCode -eq 0) {
            Write-Warning "NEXUS watch process exited normally; supervisor is stopping."
            break
        }
        $restartCount++
        if ($MaxRestarts -gt 0 -and $restartCount -gt $MaxRestarts) {
            throw "NEXUS watch process failed after $MaxRestarts restart(s); durable checkpoints were preserved."
        }
        Write-Warning "NEXUS watch process exited with code $exitCode. Restarting in $RestartDelaySeconds second(s); checkpointed work will be resumed."
        Start-Sleep -Seconds $RestartDelaySeconds
    }
}
finally { Pop-Location }
