[CmdletBinding()]
param(
    [int]$IntervalSeconds = 60,
    [int]$Workers = 2,
    [int]$TimeoutSeconds = 1800,
    [switch]$Once,
    [switch]$Watch
)

$ErrorActionPreference = "Stop"
if ($IntervalSeconds -lt 60) { throw "IntervalSeconds must be at least 60." }
if ($Workers -lt 1 -or $Workers -gt 2) { throw "Workers must be between 1 and 2." }

$repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$runner = Join-Path $PSScriptRoot "nexus_autopilot.ps1"
$stateDir = Join-Path $repo ".nexus-autopilot"
$stateFile = Join-Path $stateDir "state.json"
$logFile = Join-Path $stateDir "watchdog.log"
$taskId = "watchdog-continuous-engineering"
New-Item -ItemType Directory -Force -Path $stateDir | Out-Null

function Write-WatchdogLog([string]$Message) {
    $line = "{0} {1}" -f (Get-Date).ToString("o"), $Message
    Add-Content -LiteralPath $logFile -Value $line -Encoding utf8
    Write-Host $line
}

function Invoke-Cycle {
    $started = Get-Date
    try {
        # The Python runner acquires the cross-process queue lock before recovering
        # stale running entries. Do not mutate state before that lock is held.
        & $runner -EnableAgent -MaxJobs 3 -Workers $Workers -TimeoutSeconds $TimeoutSeconds
        $exit = $LASTEXITCODE
        if ($exit -eq 0) {
            Write-WatchdogLog "Cycle completed; exit=0. Next eligible task will be selected on the next tick."
        } elseif ($exit -eq 130) {
            Write-WatchdogLog "Runner checkpointed an interruption; next tick will resume."
        } else {
            Write-WatchdogLog "Runner returned exit=$exit; queue state retained for recovery."
        }
    } catch {
        Write-WatchdogLog ("Cycle error: " + $_.Exception.Message)
    }
    return ((Get-Date) - $started).TotalSeconds
}

Write-WatchdogLog "NEXUS one-minute watchdog started. interval=$IntervalSeconds sec; local Ollama coding agent enabled; approval gates remain enforced."
# Keep cycle start times on a fixed interval. If a cycle overruns one or more
# ticks, skip those missed ticks instead of immediately starting another cycle.
$nextTick = [DateTimeOffset]::UtcNow
do {
    $elapsed = Invoke-Cycle
    if ($Once) { break }

    $nextTick = $nextTick.AddSeconds($IntervalSeconds)
    $now = [DateTimeOffset]::UtcNow
    $missedTicks = 0
    while ($nextTick -le $now) {
        $nextTick = $nextTick.AddSeconds($IntervalSeconds)
        $missedTicks++
    }
    if ($missedTicks -gt 0) {
        Write-WatchdogLog "Cycle exceeded its interval; skipped $missedTicks missed tick(s)."
    }
    $sleep = [Math]::Max(1, [int][Math]::Ceiling(($nextTick - [DateTimeOffset]::UtcNow).TotalSeconds))
    Start-Sleep -Seconds $sleep
} while ($true)
