[CmdletBinding()]
param([switch]$Remove)

$ErrorActionPreference = "Stop"
$taskName = "NEXUS One-Minute Engineering Watchdog"
$script = Join-Path $PSScriptRoot "nexus_watchdog.ps1"
if ($Remove) {
    Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Removed $taskName"
    exit 0
}
if (-not (Test-Path -LiteralPath $script)) { throw "Watchdog script not found: $script" }

$arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + $script + '" -Watch'
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $arguments
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description "Runs one safe local NEXUS engineering queue cycle every 60 seconds. Uses the existing loopback Ollama model; never performs owner-gated operations." -Force | Out-Null
Start-ScheduledTask -TaskName $taskName
Write-Host "Installed and started: $taskName"
Write-Host "Logs: <repo>\.nexus-autopilot\watchdog.log"
Write-Host "To remove: .\scripts\install_nexus_watchdog.ps1 -Remove"
