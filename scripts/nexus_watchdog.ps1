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

function Reset-AgentCycle {
    if (-not (Test-Path -LiteralPath $stateFile)) { return }
    $state = Get-Content -LiteralPath $stateFile -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable
    if (-not $state.tasks.ContainsKey($taskId)) { return }
    $entry = $state.tasks[$taskId]
    if ($entry.status -eq "running") {
        throw "Agent cycle is still marked running; refusing to reset a potentially active task."
    }
    if ($entry.status -ne "pending") {
        $previous = $entry.status
        $entry.status = "pending"
        $entry.attempts = 0
        $entry.requeued_at = (Get-Date).ToUniversalTime().ToString("o")
        if (-not $entry.ContainsKey("history")) { $entry.history = @() }
        $entry.history += @{
            status = "pending"
            kind = "one-minute-watchdog-requeue"
            previous_status = $previous
            at = (Get-Date).ToUniversalTime().ToString("o")
        }
        $tmp = "$stateFile.tmp"
        $state | ConvertTo-Json -Depth 100 | Set-Content -LiteralPath $tmp -Encoding utf8
        Move-Item -LiteralPath $tmp -Destination $stateFile -Force
    }
}

function Invoke-Cycle {
    $started = Get-Date
    try {
        Reset-AgentCycle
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
do {
    $elapsed = Invoke-Cycle
    if ($Once) { break }
    $sleep = [Math]::Max(1, [int][Math]::Ceiling($IntervalSeconds - $elapsed))
    Start-Sleep -Seconds $sleep
} while ($true)
