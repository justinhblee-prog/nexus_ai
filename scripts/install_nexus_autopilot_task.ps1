[CmdletBinding()]
param([string]$RepositoryPath = (Get-Location).Path,[string]$TaskName = "NEXUS-Studio-Continuous-Autopilot",[switch]$Uninstall)
$ErrorActionPreference = "Stop"
if ($Uninstall) {
    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($existing) { Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false; Write-Output "Removed scheduled task: $TaskName" }
    else { Write-Output "Scheduled task is not installed: $TaskName" }
    exit 0
}
$repo = (Resolve-Path $RepositoryPath).Path
$branch = "feat/nexus-studio-persistent-undo-redo-20261207"
$git = Get-Command git -ErrorAction Stop
$gh = Get-Command gh -ErrorAction Stop
$venvPython = Join-Path $repo ".venv\Scripts\python.exe"
if (Test-Path $venvPython -PathType Leaf) { $python = Get-Item $venvPython } else { $python = Get-Command python -ErrorAction Stop }
$ollama = Get-Command ollama -ErrorAction Stop
function Invoke-Checked {
    param([string]$File,[string[]]$Arguments,[string]$Failure)
    $output = & $File @Arguments 2>&1
    if ($LASTEXITCODE -ne 0) { throw ($Failure + " " + ($output -join " ")) }
    return ($output -join " ").Trim()
}
$remoteUrl = Invoke-Checked $git.Source @("-C",$repo,"remote","get-url","origin") "Git origin is unavailable."
if ($remoteUrl -notmatch "github\.com[:/]justinhblee-prog/nexus_ai(?:\.git)?$") { throw "Origin must point to github.com/justinhblee-prog/nexus_ai." }
$currentBranch = Invoke-Checked $git.Source @("-C",$repo,"branch","--show-current") "Cannot determine current Git branch."
if ($currentBranch -ne $branch) { throw "Checkout must be on $branch; current branch is $currentBranch. No checkout or rebase is performed." }
$dirtyLines = & $git.Source -C $repo status --porcelain --untracked-files=all 2>&1
if ($LASTEXITCODE -ne 0) { throw "Cannot inspect Git working tree." }
$unexpectedChanges = @($dirtyLines | Where-Object { $_ -and $_ -notmatch "^\?\? \.nexus-autopilot(/|$)" })
if ($unexpectedChanges.Count -gt 0) { throw ("Working tree has non-autopilot changes. Preserve or commit them first: " + ($unexpectedChanges -join " ")) }
Invoke-Checked $git.Source @("-C",$repo,"fetch","--quiet","origin",$branch) "Could not fetch the PR branch."
$localHead = Invoke-Checked $git.Source @("-C",$repo,"rev-parse","HEAD") "Cannot read local HEAD."
$remoteHead = Invoke-Checked $git.Source @("-C",$repo,"rev-parse","refs/remotes/origin/$branch") "Cannot read remote PR branch."
if ($localHead -ne $remoteHead) {
    $null = & $git.Source -C $repo merge-base --is-ancestor $localHead $remoteHead 2>&1
    if ($LASTEXITCODE -ne 0) { throw "Local branch is not a strict ancestor of origin/$branch. Automatic rebase/reset is prohibited." }
    Invoke-Checked $git.Source @("-C",$repo,"merge","--ff-only","origin/$branch") "Safe fast-forward update failed."
}
Invoke-Checked $gh.Source @("auth","status","--hostname","github.com") "GitHub CLI authentication is required."
Invoke-Checked $gh.Source @("auth","setup-git") "Could not configure Git to use authenticated GitHub CLI."
$model = if ($env:NEXUS_AUTOPILOT_MODEL) { $env:NEXUS_AUTOPILOT_MODEL } else { "qwen2.5-coder:7b" }
$modelList = & $ollama.Source list 2>&1
if (($modelList -join " ") -notmatch [regex]::Escape($model)) { throw "Required local model '$model' is not installed. No model download is attempted." }
try { $null = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 4 }
catch { throw "Ollama must already be running at http://127.0.0.1:11434. No model download or service start is attempted." }
$cycleScript = Join-Path $repo "scripts\run_nexus_autopilot_cycle.ps1"
if (-not (Test-Path $cycleScript -PathType Leaf)) { throw "Missing cycle supervisor: $cycleScript" }
$pythonPath = $python.Source
if (-not $pythonPath) { $pythonPath = $python.FullName }
$powerShell = (Get-Command powershell.exe -ErrorAction Stop).Source
$arguments = '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + $cycleScript + '" -RepositoryPath "' + $repo + '" -PythonPath "' + $pythonPath + '" -GitPath "' + $git.Source + '" -GhPath "' + $gh.Source + '" -OllamaPath "' + $ollama.Source + '"'
$action = New-ScheduledTaskAction -Execute $powerShell -Argument $arguments
$firstRun = (Get-Date).AddMinutes(2)
$daily = New-ScheduledTaskTrigger -Once -At $firstRun -RepetitionInterval (New-TimeSpan -Minutes 30) -RepetitionDuration (New-TimeSpan -Days 3650)
$logon = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger @($daily,$logon) -Principal $principal -Settings $settings -Description "Runs NEXUS local Ollama coding agent after exact-head GitHub CI gates; commits and fast-forward-pushes only validated work to PR #131 feature branch." -Force | Out-Null
Start-ScheduledTask -TaskName $TaskName
Write-Output "Installed and started initial cycle: $TaskName"
Write-Output "Repository: $repo"
Write-Output "Branch: $branch"
Write-Output "Schedule: at user logon and every 30 minutes while Windows is available."
Write-Output "First cycle waits for all required GitHub Actions checks on the exact local HEAD."
Write-Output "Uninstall with: .\scripts\install_nexus_autopilot_task.ps1 -Uninstall"
