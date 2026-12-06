[CmdletBinding()]
param(
    [switch]$Uninstall,
    [string]$TaskName = "NEXUS Studio Pro Autopilot",
    [int]$IntervalSeconds = 60,
    [int]$MaxJobs = 40,
    [int]$Workers = 2,
    [int]$RestartDelaySeconds = 15,
    [string]$PythonPath = ""
)

$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$launcher = (Resolve-Path (Join-Path $PSScriptRoot "nexus_autopilot.ps1")).Path
$userId = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name

if ($Uninstall) {
    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($existing) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Output "Removed scheduled task: $TaskName"
    } else {
        Write-Output "Scheduled task is not installed: $TaskName"
    }
    exit 0
}

if ($IntervalSeconds -lt 10) { throw "IntervalSeconds must be at least 10" }
if ($MaxJobs -lt 1) { throw "MaxJobs must be positive" }
if ($Workers -lt 1) { throw "Workers must be positive" }
if ($RestartDelaySeconds -lt 1) { throw "RestartDelaySeconds must be positive" }
if (-not $PythonPath) {
    $python = Get-Command python -ErrorAction Stop
    $PythonPath = $python.Source
}
if (-not (Test-Path -LiteralPath $PythonPath -PathType Leaf)) { throw "PythonPath does not exist: $PythonPath" }
$PythonPath = (Resolve-Path -LiteralPath $PythonPath).Path

$pwsh = (Get-Command pwsh.exe -ErrorAction Stop).Source
$arguments = @(
    "-WindowStyle", "Hidden", "-NoLogo", "-NoProfile", "-NonInteractive",
    "-File", "`"$launcher`"",
    "-EnableAgent", "-Watch",
    "-IntervalSeconds", "$IntervalSeconds",
    "-MaxJobs", "$MaxJobs",
    "-Workers", "$Workers",
    "-RestartDelaySeconds", "$RestartDelaySeconds",
    "-PythonPath", "`"$PythonPath`""
) -join " "

$action = New-ScheduledTaskAction -Execute $pwsh -Argument $arguments -WorkingDirectory $repo
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $userId
$principal = New-ScheduledTaskPrincipal -UserId $userId -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description "Resumes the local NEXUS autopilot after Windows sign-in. Uses local Ollama only; approvals and publishing gates remain enforced." -Force | Out-Null
Write-Output "Installed logon-resume task '$TaskName' for $userId."
Write-Output "It starts only after this Windows account signs in. Remove it with: .\scripts\install_nexus_autopilot_task.ps1 -Uninstall"
