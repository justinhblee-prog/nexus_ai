[CmdletBinding()]
param([string]$RepositoryPath = (Split-Path -Parent $PSScriptRoot),[string]$Branch = "feat/nexus-studio-persistent-undo-redo-20261207",[int]$PullRequest = 131,[int]$MaxJobs = 40,[int]$Workers = 2,[int]$TimeoutSeconds = 1800,[string]$PythonPath = "",[string]$GitPath = "",[string]$GhPath = "",[string]$OllamaPath = "")
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path $RepositoryPath).Path
$script:GitExecutable = if ($GitPath) { $GitPath } else { (Get-Command git -ErrorAction Stop).Source }
$script:GitHubExecutable = if ($GhPath) { $GhPath } else { (Get-Command gh -ErrorAction Stop).Source }
$script:OllamaExecutable = if ($OllamaPath) { $OllamaPath } else { (Get-Command ollama -ErrorAction Stop).Source }
$stateDir = Join-Path $repo ".nexus-autopilot"
$logDir = Join-Path $stateDir "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir ("cycle-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".log")
$lockPath = Join-Path $stateDir "supervisor.lock"
$lock = $null
function Write-Log([string]$Message) { Add-Content -LiteralPath $log -Value ("[{0}] {1}" -f (Get-Date -Format o),$Message) }
function Invoke-Git([string[]]$Arguments,[switch]$AllowFailure) {
    $result = & $script:GitExecutable -C $repo @Arguments 2>&1
    $code = $LASTEXITCODE
    if ($code -ne 0 -and -not $AllowFailure) { throw "git $($Arguments -join ' ') failed ($code): $($result -join ' ')" }
    return [pscustomobject]@{Code=$code;Text=($result -join ' ').Trim()}
}
function Invoke-Gh([string[]]$Arguments) {
    $result = & $script:GitHubExecutable @Arguments 2>&1
    if ($LASTEXITCODE -ne 0) { throw "gh $($Arguments -join ' ') failed: $($result -join ' ')" }
    return ($result -join ' ').Trim()
}
function Assert-RequiredCi([string]$Commit) {
    $required = @("NEXUS UI and runtime validation","Shorts runtime checks","NEXUS bounded autopilot","Supabase local migration validation")
    $json = Invoke-Gh @("run","list","--repo","justinhblee-prog/nexus_ai","--commit",$Commit,"--limit","100","--json","workflowName,status,conclusion,headSha")
    $runs = @($json | ConvertFrom-Json)
    foreach ($name in $required) {
        $match = @($runs | Where-Object {$_.workflowName -eq $name -and $_.headSha -eq $Commit} | Select-Object -First 1)
        if ($match.Count -eq 0) { throw "Waiting: required workflow '$name' has no run for exact HEAD $Commit." }
        if ($match[0].status -ne "completed" -or $match[0].conclusion -ne "success") { throw "Waiting: '$name' is $($match[0].status)/$($match[0].conclusion) for exact HEAD $Commit." }
    }
}
try {
    $lock = [System.IO.File]::Open($lockPath,[System.IO.FileMode]::OpenOrCreate,[System.IO.FileAccess]::ReadWrite,[System.IO.FileShare]::None)
    $lock.SetLength(0)
    $lockBytes = [System.Text.Encoding]::UTF8.GetBytes([string]$PID)
    $lock.Write($lockBytes,0,$lockBytes.Length)
    $lock.Flush()
    $pythonExecutable = if ($PythonPath) { if (-not (Test-Path $PythonPath -PathType Leaf)) { throw "Configured Python executable is missing: $PythonPath" }; $PythonPath } else { (Get-Command python -ErrorAction Stop).Source }
    $currentBranch = (Invoke-Git @("branch","--show-current")).Text
    if ($currentBranch -ne $Branch) { throw "Wrong branch '$currentBranch'; expected '$Branch'. No branch switching is performed." }
    $pr = Invoke-Gh @("pr","view","$PullRequest","--repo","justinhblee-prog/nexus_ai","--json","state,isDraft,mergedAt,headRefName,headRefOid,baseRefName")
    $prData = $pr | ConvertFrom-Json
    if ($prData.state -ne "OPEN" -or -not $prData.isDraft -or $prData.mergedAt -or $prData.headRefName -ne $Branch -or $prData.baseRefName -ne "integration/nexus-safe-stack-20261206") { throw "PR #$PullRequest is not OPEN/Draft/Unmerged on the approved branch/base. Refusing to run." }
    $dirty = (Invoke-Git @("status","--porcelain","--untracked-files=all")).Text
    if ($dirty) { throw "Working tree is not clean. No files are staged, reset, stashed, or overwritten." }
    $null = Invoke-Gh @("auth","status","--hostname","github.com")
    $model = if ($env:NEXUS_AUTOPILOT_MODEL) { $env:NEXUS_AUTOPILOT_MODEL } else { "qwen2.5-coder:7b" }
    $modelList = & $script:OllamaExecutable list 2>&1
    if (($modelList -join " ") -notmatch [regex]::Escape($model)) { throw "Local Ollama model '$model' is missing; no download is attempted." }
    $null = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 4
    $null = Invoke-Git @("fetch","--quiet","origin",$Branch)
    $head = (Invoke-Git @("rev-parse","HEAD")).Text
    $remote = (Invoke-Git @("rev-parse","refs/remotes/origin/$Branch")).Text
    if ($prData.headRefOid -ne $remote) { throw "PR head SHA differs from origin/$Branch; refusing to act on a stale PR reference." }
    if ($remote -ne $head) {
        $ancestor = Invoke-Git @("merge-base","--is-ancestor",$remote,$head) -AllowFailure
        if ($ancestor.Code -ne 0) { throw "Local branch is behind or diverged from origin. Automatic pull/rebase is prohibited." }
        $subjects = @(& $script:GitExecutable -C $repo log --format=%s "$remote..$head" 2>&1 | Where-Object { $_ })
        if ($LASTEXITCODE -ne 0 -or $subjects.Count -eq 0 -or @($subjects | Where-Object { $_ -notlike "chore(autopilot): *" }).Count -gt 0) { throw "Local-only commits are not all supervisor-generated; refusing automatic push." }
        $null = Invoke-Git @("push","origin","HEAD:refs/heads/$Branch")
        Write-Log "Recovered a previously validated fast-forward push to $Branch."
        exit 0
    }
    Assert-RequiredCi $head
    $runner = Join-Path $repo "scripts\nexus_autopilot.py"
    $runnerArgs = @($runner,"--enable-agent","--source-head",$head,"--repeat-agent-task","continuous-engineering-agent","--max-jobs","$MaxJobs","--workers","$Workers","--timeout","$TimeoutSeconds")
    & $pythonExecutable @runnerArgs 2>&1 | Tee-Object -FilePath $log -Append
    if ($LASTEXITCODE -ne 0) { throw "NEXUS autopilot exited with code $LASTEXITCODE." }
    $statePath = Join-Path $stateDir "state.json"
    if (-not (Test-Path $statePath)) { throw "Autopilot state file was not created." }
    $state = Get-Content -Raw -LiteralPath $statePath | ConvertFrom-Json
    $agentState = $state.tasks.'continuous-engineering-agent'
    if (-not $agentState -or $agentState.status -ne "succeeded") { throw "Recurring coding-agent task did not succeed; no commit or push is permitted." }
    $status = (Invoke-Git @("status","--porcelain","--untracked-files=all")).Text
    if (-not $status) { Write-Log "Agent completed without repository changes; no commit or push required."; exit 0 }
    $changed = @((Invoke-Git @("diff","--name-only")).Text -split [Environment]::NewLine | Where-Object {$_})
    $untracked = @((Invoke-Git @("ls-files","--others","--exclude-standard")).Text -split [Environment]::NewLine | Where-Object {$_})
    $paths = @($changed + $untracked | Select-Object -Unique)
    $blockedPatterns = @(
        '^\.github/',
        '^AGENTS\.md$',
        '^\.gitignore$',
        '^automation/backlog\.json$',
        '^docs/DEVELOPMENT_OPERATING_PROCESS\.md$',
        '^scripts/(nexus_autopilot|nexus_track_acceptance|check-development-governance)(\.py|\.ps1)$',
        '^tests/test_development_governance\.py$',
        '^scripts/(install_nexus_autopilot_task|run_nexus_autopilot_cycle)\.ps1$',
        '^supabase/migrations/',
        '(^|/)\.env($|\.)',
        '(^|/)(secrets?|credentials?|tokens?)(/|$)',
        '\.(pem|key|p12|pfx|sqlite|db)$',
        '(^|/)(node_modules|backups|uploads|\.nexus-autopilot)/'
    )
    foreach ($path in $paths) { foreach ($pattern in $blockedPatterns) { if ($path -match $pattern) { throw "Changed path is outside unattended push allowlist: $path. Changes remain local for review." } } }
    $null = Invoke-Git @("diff","--check")
    & $pythonExecutable -m compileall -q scripts tests
    if ($LASTEXITCODE -ne 0) { throw "Python compile check failed; no commit or push." }
    & $pythonExecutable -m unittest discover -s tests -p "test_*.py"
    if ($LASTEXITCODE -ne 0) { throw "Full Python test suite failed; no commit or push." }
    $null = Invoke-Git @("add","--all")
    $staged = @((Invoke-Git @("diff","--cached","--name-only")).Text -split [Environment]::NewLine | Where-Object {$_})
    if ($staged.Count -eq 0) { Write-Log "No staged source changes after validation."; exit 0 }
    $null = Invoke-Git @("diff","--cached","--check")
    $null = Invoke-Git @("commit","-m","chore(autopilot): validated local agent increment")
    $newHead = (Invoke-Git @("rev-parse","HEAD")).Text
    $prAfter = (Invoke-Gh @("pr","view","$PullRequest","--repo","justinhblee-prog/nexus_ai","--json","state,isDraft,mergedAt,headRefName,headRefOid,baseRefName")) | ConvertFrom-Json
    if ($prAfter.state -ne "OPEN" -or -not $prAfter.isDraft -or $prAfter.mergedAt -or $prAfter.headRefName -ne $Branch -or $prAfter.baseRefName -ne "integration/nexus-safe-stack-20261206" -or $prAfter.headRefOid -ne $head) { throw "PR safety state or head changed before push. Commit retained locally; no push attempted." }
    $remoteNow = (Invoke-Git @("ls-remote","origin","refs/heads/$Branch")).Text -split "\s+" | Select-Object -First 1
    if ($remoteNow -ne $head) { throw "Remote branch changed during cycle. Commit retained locally; no force push or rebase." }
    $null = Invoke-Git @("push","origin","HEAD:refs/heads/$Branch")
    Write-Log "Validated agent changes committed and fast-forward-pushed to $Branch at $newHead. PR remains Draft/Open/Unmerged."
}
catch { Write-Log ("BLOCKED: " + $_.Exception.Message); exit 1 }
finally {
    if ($lock) { $lock.Dispose() }
}
,'^\.gitignore,'^docs/DEVELOPMENT_OPERATING_PROCESS\.md$','^scripts/nexus_autopilot(\.py|\.ps1)$','^scripts/(install_nexus_autopilot_task|run_nexus_autopilot_cycle)\.ps1$','^supabase/migrations/','(^|/)\.env($|\.)','(^|/)(secrets?|credentials?|tokens?)(/|$)','\.(pem|key|p12|pfx|sqlite|db)$','(^|/)(node_modules|backups|uploads|\.nexus-autopilot)/')
    foreach ($path in $paths) { foreach ($pattern in $blockedPatterns) { if ($path -match $pattern) { throw "Changed path is outside unattended push allowlist: $path. Changes remain local for review." } } }
    $null = Invoke-Git @("diff","--check")
    & $pythonExecutable -m compileall -q scripts tests
    if ($LASTEXITCODE -ne 0) { throw "Python compile check failed; no commit or push." }
    & $pythonExecutable -m unittest discover -s tests -p "test_*.py"
    if ($LASTEXITCODE -ne 0) { throw "Full Python test suite failed; no commit or push." }
    $null = Invoke-Git @("add","--all")
    $staged = @((Invoke-Git @("diff","--cached","--name-only")).Text -split [Environment]::NewLine | Where-Object {$_})
    if ($staged.Count -eq 0) { Write-Log "No staged source changes after validation."; exit 0 }
    $null = Invoke-Git @("diff","--cached","--check")
    $null = Invoke-Git @("commit","-m","chore(autopilot): validated local agent increment")
    $newHead = (Invoke-Git @("rev-parse","HEAD")).Text
    $prAfter = (Invoke-Gh @("pr","view","$PullRequest","--repo","justinhblee-prog/nexus_ai","--json","state,isDraft,mergedAt,headRefName,headRefOid")) | ConvertFrom-Json
    if ($prAfter.state -ne "OPEN" -or -not $prAfter.isDraft -or $prAfter.mergedAt -or $prAfter.headRefName -ne $Branch -or $prAfter.baseRefName -ne "integration/nexus-safe-stack-20261206" -or $prAfter.headRefOid -ne $head) { throw "PR safety state or head changed before push. Commit retained locally; no push attempted." }
    $remoteNow = (Invoke-Git @("ls-remote","origin","refs/heads/$Branch")).Text -split "\s+" | Select-Object -First 1
    if ($remoteNow -ne $head) { throw "Remote branch changed during cycle. Commit retained locally; no force push or rebase." }
    $null = Invoke-Git @("push","origin","HEAD:refs/heads/$Branch")
    Write-Log "Validated agent changes committed and fast-forward-pushed to $Branch at $newHead. PR remains Draft/Open/Unmerged."
}
catch { Write-Log ("BLOCKED: " + $_.Exception.Message); exit 1 }
finally {
    if ($lock) { $lock.Dispose() }
}
,'^automation/backlog\.json,'^docs/DEVELOPMENT_OPERATING_PROCESS\.md$','^scripts/nexus_autopilot(\.py|\.ps1)$','^scripts/(install_nexus_autopilot_task|run_nexus_autopilot_cycle)\.ps1$','^supabase/migrations/','(^|/)\.env($|\.)','(^|/)(secrets?|credentials?|tokens?)(/|$)','\.(pem|key|p12|pfx|sqlite|db)$','(^|/)(node_modules|backups|uploads|\.nexus-autopilot)/')
    foreach ($path in $paths) { foreach ($pattern in $blockedPatterns) { if ($path -match $pattern) { throw "Changed path is outside unattended push allowlist: $path. Changes remain local for review." } } }
    $null = Invoke-Git @("diff","--check")
    & $pythonExecutable -m compileall -q scripts tests
    if ($LASTEXITCODE -ne 0) { throw "Python compile check failed; no commit or push." }
    & $pythonExecutable -m unittest discover -s tests -p "test_*.py"
    if ($LASTEXITCODE -ne 0) { throw "Full Python test suite failed; no commit or push." }
    $null = Invoke-Git @("add","--all")
    $staged = @((Invoke-Git @("diff","--cached","--name-only")).Text -split [Environment]::NewLine | Where-Object {$_})
    if ($staged.Count -eq 0) { Write-Log "No staged source changes after validation."; exit 0 }
    $null = Invoke-Git @("diff","--cached","--check")
    $null = Invoke-Git @("commit","-m","chore(autopilot): validated local agent increment")
    $newHead = (Invoke-Git @("rev-parse","HEAD")).Text
    $prAfter = (Invoke-Gh @("pr","view","$PullRequest","--repo","justinhblee-prog/nexus_ai","--json","state,isDraft,mergedAt,headRefName,headRefOid")) | ConvertFrom-Json
    if ($prAfter.state -ne "OPEN" -or -not $prAfter.isDraft -or $prAfter.mergedAt -or $prAfter.headRefName -ne $Branch -or $prAfter.baseRefName -ne "integration/nexus-safe-stack-20261206" -or $prAfter.headRefOid -ne $head) { throw "PR safety state or head changed before push. Commit retained locally; no push attempted." }
    $remoteNow = (Invoke-Git @("ls-remote","origin","refs/heads/$Branch")).Text -split "\s+" | Select-Object -First 1
    if ($remoteNow -ne $head) { throw "Remote branch changed during cycle. Commit retained locally; no force push or rebase." }
    $null = Invoke-Git @("push","origin","HEAD:refs/heads/$Branch")
    Write-Log "Validated agent changes committed and fast-forward-pushed to $Branch at $newHead. PR remains Draft/Open/Unmerged."
}
catch { Write-Log ("BLOCKED: " + $_.Exception.Message); exit 1 }
finally {
    if ($lock) { $lock.Dispose() }
}
,'^docs/DEVELOPMENT_OPERATING_PROCESS\.md$','^scripts/nexus_autopilot(\.py|\.ps1)$','^scripts/(install_nexus_autopilot_task|run_nexus_autopilot_cycle)\.ps1$','^supabase/migrations/','(^|/)\.env($|\.)','(^|/)(secrets?|credentials?|tokens?)(/|$)','\.(pem|key|p12|pfx|sqlite|db)$','(^|/)(node_modules|backups|uploads|\.nexus-autopilot)/')
    foreach ($path in $paths) { foreach ($pattern in $blockedPatterns) { if ($path -match $pattern) { throw "Changed path is outside unattended push allowlist: $path. Changes remain local for review." } } }
    $null = Invoke-Git @("diff","--check")
    & $pythonExecutable -m compileall -q scripts tests
    if ($LASTEXITCODE -ne 0) { throw "Python compile check failed; no commit or push." }
    & $pythonExecutable -m unittest discover -s tests -p "test_*.py"
    if ($LASTEXITCODE -ne 0) { throw "Full Python test suite failed; no commit or push." }
    $null = Invoke-Git @("add","--all")
    $staged = @((Invoke-Git @("diff","--cached","--name-only")).Text -split [Environment]::NewLine | Where-Object {$_})
    if ($staged.Count -eq 0) { Write-Log "No staged source changes after validation."; exit 0 }
    $null = Invoke-Git @("diff","--cached","--check")
    $null = Invoke-Git @("commit","-m","chore(autopilot): validated local agent increment")
    $newHead = (Invoke-Git @("rev-parse","HEAD")).Text
    $prAfter = (Invoke-Gh @("pr","view","$PullRequest","--repo","justinhblee-prog/nexus_ai","--json","state,isDraft,mergedAt,headRefName,headRefOid")) | ConvertFrom-Json
    if ($prAfter.state -ne "OPEN" -or -not $prAfter.isDraft -or $prAfter.mergedAt -or $prAfter.headRefName -ne $Branch -or $prAfter.baseRefName -ne "integration/nexus-safe-stack-20261206" -or $prAfter.headRefOid -ne $head) { throw "PR safety state or head changed before push. Commit retained locally; no push attempted." }
    $remoteNow = (Invoke-Git @("ls-remote","origin","refs/heads/$Branch")).Text -split "\s+" | Select-Object -First 1
    if ($remoteNow -ne $head) { throw "Remote branch changed during cycle. Commit retained locally; no force push or rebase." }
    $null = Invoke-Git @("push","origin","HEAD:refs/heads/$Branch")
    Write-Log "Validated agent changes committed and fast-forward-pushed to $Branch at $newHead. PR remains Draft/Open/Unmerged."
}
catch { Write-Log ("BLOCKED: " + $_.Exception.Message); exit 1 }
finally {
    if ($lock) { $lock.Dispose() }
}
,'^tests/test_development_governance\.py,'^scripts/(install_nexus_autopilot_task|run_nexus_autopilot_cycle)\.ps1$','^supabase/migrations/','(^|/)\.env($|\.)','(^|/)(secrets?|credentials?|tokens?)(/|$)','\.(pem|key|p12|pfx|sqlite|db)$','(^|/)(node_modules|backups|uploads|\.nexus-autopilot)/')
    foreach ($path in $paths) { foreach ($pattern in $blockedPatterns) { if ($path -match $pattern) { throw "Changed path is outside unattended push allowlist: $path. Changes remain local for review." } } }
    $null = Invoke-Git @("diff","--check")
    & $pythonExecutable -m compileall -q scripts tests
    if ($LASTEXITCODE -ne 0) { throw "Python compile check failed; no commit or push." }
    & $pythonExecutable -m unittest discover -s tests -p "test_*.py"
    if ($LASTEXITCODE -ne 0) { throw "Full Python test suite failed; no commit or push." }
    $null = Invoke-Git @("add","--all")
    $staged = @((Invoke-Git @("diff","--cached","--name-only")).Text -split [Environment]::NewLine | Where-Object {$_})
    if ($staged.Count -eq 0) { Write-Log "No staged source changes after validation."; exit 0 }
    $null = Invoke-Git @("diff","--cached","--check")
    $null = Invoke-Git @("commit","-m","chore(autopilot): validated local agent increment")
    $newHead = (Invoke-Git @("rev-parse","HEAD")).Text
    $prAfter = (Invoke-Gh @("pr","view","$PullRequest","--repo","justinhblee-prog/nexus_ai","--json","state,isDraft,mergedAt,headRefName,headRefOid")) | ConvertFrom-Json
    if ($prAfter.state -ne "OPEN" -or -not $prAfter.isDraft -or $prAfter.mergedAt -or $prAfter.headRefName -ne $Branch -or $prAfter.baseRefName -ne "integration/nexus-safe-stack-20261206" -or $prAfter.headRefOid -ne $head) { throw "PR safety state or head changed before push. Commit retained locally; no push attempted." }
    $remoteNow = (Invoke-Git @("ls-remote","origin","refs/heads/$Branch")).Text -split "\s+" | Select-Object -First 1
    if ($remoteNow -ne $head) { throw "Remote branch changed during cycle. Commit retained locally; no force push or rebase." }
    $null = Invoke-Git @("push","origin","HEAD:refs/heads/$Branch")
    Write-Log "Validated agent changes committed and fast-forward-pushed to $Branch at $newHead. PR remains Draft/Open/Unmerged."
}
catch { Write-Log ("BLOCKED: " + $_.Exception.Message); exit 1 }
finally {
    if ($lock) { $lock.Dispose() }
}
,'^\.gitignore,'^docs/DEVELOPMENT_OPERATING_PROCESS\.md$','^scripts/nexus_autopilot(\.py|\.ps1)$','^scripts/(install_nexus_autopilot_task|run_nexus_autopilot_cycle)\.ps1$','^supabase/migrations/','(^|/)\.env($|\.)','(^|/)(secrets?|credentials?|tokens?)(/|$)','\.(pem|key|p12|pfx|sqlite|db)$','(^|/)(node_modules|backups|uploads|\.nexus-autopilot)/')
    foreach ($path in $paths) { foreach ($pattern in $blockedPatterns) { if ($path -match $pattern) { throw "Changed path is outside unattended push allowlist: $path. Changes remain local for review." } } }
    $null = Invoke-Git @("diff","--check")
    & $pythonExecutable -m compileall -q scripts tests
    if ($LASTEXITCODE -ne 0) { throw "Python compile check failed; no commit or push." }
    & $pythonExecutable -m unittest discover -s tests -p "test_*.py"
    if ($LASTEXITCODE -ne 0) { throw "Full Python test suite failed; no commit or push." }
    $null = Invoke-Git @("add","--all")
    $staged = @((Invoke-Git @("diff","--cached","--name-only")).Text -split [Environment]::NewLine | Where-Object {$_})
    if ($staged.Count -eq 0) { Write-Log "No staged source changes after validation."; exit 0 }
    $null = Invoke-Git @("diff","--cached","--check")
    $null = Invoke-Git @("commit","-m","chore(autopilot): validated local agent increment")
    $newHead = (Invoke-Git @("rev-parse","HEAD")).Text
    $prAfter = (Invoke-Gh @("pr","view","$PullRequest","--repo","justinhblee-prog/nexus_ai","--json","state,isDraft,mergedAt,headRefName,headRefOid")) | ConvertFrom-Json
    if ($prAfter.state -ne "OPEN" -or -not $prAfter.isDraft -or $prAfter.mergedAt -or $prAfter.headRefName -ne $Branch -or $prAfter.baseRefName -ne "integration/nexus-safe-stack-20261206" -or $prAfter.headRefOid -ne $head) { throw "PR safety state or head changed before push. Commit retained locally; no push attempted." }
    $remoteNow = (Invoke-Git @("ls-remote","origin","refs/heads/$Branch")).Text -split "\s+" | Select-Object -First 1
    if ($remoteNow -ne $head) { throw "Remote branch changed during cycle. Commit retained locally; no force push or rebase." }
    $null = Invoke-Git @("push","origin","HEAD:refs/heads/$Branch")
    Write-Log "Validated agent changes committed and fast-forward-pushed to $Branch at $newHead. PR remains Draft/Open/Unmerged."
}
catch { Write-Log ("BLOCKED: " + $_.Exception.Message); exit 1 }
finally {
    if ($lock) { $lock.Dispose() }
}
,'^automation/backlog\.json,'^docs/DEVELOPMENT_OPERATING_PROCESS\.md$','^scripts/nexus_autopilot(\.py|\.ps1)$','^scripts/(install_nexus_autopilot_task|run_nexus_autopilot_cycle)\.ps1$','^supabase/migrations/','(^|/)\.env($|\.)','(^|/)(secrets?|credentials?|tokens?)(/|$)','\.(pem|key|p12|pfx|sqlite|db)$','(^|/)(node_modules|backups|uploads|\.nexus-autopilot)/')
    foreach ($path in $paths) { foreach ($pattern in $blockedPatterns) { if ($path -match $pattern) { throw "Changed path is outside unattended push allowlist: $path. Changes remain local for review." } } }
    $null = Invoke-Git @("diff","--check")
    & $pythonExecutable -m compileall -q scripts tests
    if ($LASTEXITCODE -ne 0) { throw "Python compile check failed; no commit or push." }
    & $pythonExecutable -m unittest discover -s tests -p "test_*.py"
    if ($LASTEXITCODE -ne 0) { throw "Full Python test suite failed; no commit or push." }
    $null = Invoke-Git @("add","--all")
    $staged = @((Invoke-Git @("diff","--cached","--name-only")).Text -split [Environment]::NewLine | Where-Object {$_})
    if ($staged.Count -eq 0) { Write-Log "No staged source changes after validation."; exit 0 }
    $null = Invoke-Git @("diff","--cached","--check")
    $null = Invoke-Git @("commit","-m","chore(autopilot): validated local agent increment")
    $newHead = (Invoke-Git @("rev-parse","HEAD")).Text
    $prAfter = (Invoke-Gh @("pr","view","$PullRequest","--repo","justinhblee-prog/nexus_ai","--json","state,isDraft,mergedAt,headRefName,headRefOid")) | ConvertFrom-Json
    if ($prAfter.state -ne "OPEN" -or -not $prAfter.isDraft -or $prAfter.mergedAt -or $prAfter.headRefName -ne $Branch -or $prAfter.baseRefName -ne "integration/nexus-safe-stack-20261206" -or $prAfter.headRefOid -ne $head) { throw "PR safety state or head changed before push. Commit retained locally; no push attempted." }
    $remoteNow = (Invoke-Git @("ls-remote","origin","refs/heads/$Branch")).Text -split "\s+" | Select-Object -First 1
    if ($remoteNow -ne $head) { throw "Remote branch changed during cycle. Commit retained locally; no force push or rebase." }
    $null = Invoke-Git @("push","origin","HEAD:refs/heads/$Branch")
    Write-Log "Validated agent changes committed and fast-forward-pushed to $Branch at $newHead. PR remains Draft/Open/Unmerged."
}
catch { Write-Log ("BLOCKED: " + $_.Exception.Message); exit 1 }
finally {
    if ($lock) { $lock.Dispose() }
}
,'^docs/DEVELOPMENT_OPERATING_PROCESS\.md$','^scripts/nexus_autopilot(\.py|\.ps1)$','^scripts/(install_nexus_autopilot_task|run_nexus_autopilot_cycle)\.ps1$','^supabase/migrations/','(^|/)\.env($|\.)','(^|/)(secrets?|credentials?|tokens?)(/|$)','\.(pem|key|p12|pfx|sqlite|db)$','(^|/)(node_modules|backups|uploads|\.nexus-autopilot)/')
    foreach ($path in $paths) { foreach ($pattern in $blockedPatterns) { if ($path -match $pattern) { throw "Changed path is outside unattended push allowlist: $path. Changes remain local for review." } } }
    $null = Invoke-Git @("diff","--check")
    & $pythonExecutable -m compileall -q scripts tests
    if ($LASTEXITCODE -ne 0) { throw "Python compile check failed; no commit or push." }
    & $pythonExecutable -m unittest discover -s tests -p "test_*.py"
    if ($LASTEXITCODE -ne 0) { throw "Full Python test suite failed; no commit or push." }
    $null = Invoke-Git @("add","--all")
    $staged = @((Invoke-Git @("diff","--cached","--name-only")).Text -split [Environment]::NewLine | Where-Object {$_})
    if ($staged.Count -eq 0) { Write-Log "No staged source changes after validation."; exit 0 }
    $null = Invoke-Git @("diff","--cached","--check")
    $null = Invoke-Git @("commit","-m","chore(autopilot): validated local agent increment")
    $newHead = (Invoke-Git @("rev-parse","HEAD")).Text
    $prAfter = (Invoke-Gh @("pr","view","$PullRequest","--repo","justinhblee-prog/nexus_ai","--json","state,isDraft,mergedAt,headRefName,headRefOid")) | ConvertFrom-Json
    if ($prAfter.state -ne "OPEN" -or -not $prAfter.isDraft -or $prAfter.mergedAt -or $prAfter.headRefName -ne $Branch -or $prAfter.baseRefName -ne "integration/nexus-safe-stack-20261206" -or $prAfter.headRefOid -ne $head) { throw "PR safety state or head changed before push. Commit retained locally; no push attempted." }
    $remoteNow = (Invoke-Git @("ls-remote","origin","refs/heads/$Branch")).Text -split "\s+" | Select-Object -First 1
    if ($remoteNow -ne $head) { throw "Remote branch changed during cycle. Commit retained locally; no force push or rebase." }
    $null = Invoke-Git @("push","origin","HEAD:refs/heads/$Branch")
    Write-Log "Validated agent changes committed and fast-forward-pushed to $Branch at $newHead. PR remains Draft/Open/Unmerged."
}
catch { Write-Log ("BLOCKED: " + $_.Exception.Message); exit 1 }
finally {
    if ($lock) { $lock.Dispose() }
}
,'^scripts/(install_nexus_autopilot_task|run_nexus_autopilot_cycle)\.ps1$','^supabase/migrations/','(^|/)\.env($|\.)','(^|/)(secrets?|credentials?|tokens?)(/|$)','\.(pem|key|p12|pfx|sqlite|db)$','(^|/)(node_modules|backups|uploads|\.nexus-autopilot)/')
    foreach ($path in $paths) { foreach ($pattern in $blockedPatterns) { if ($path -match $pattern) { throw "Changed path is outside unattended push allowlist: $path. Changes remain local for review." } } }
    $null = Invoke-Git @("diff","--check")
    & $pythonExecutable -m compileall -q scripts tests
    if ($LASTEXITCODE -ne 0) { throw "Python compile check failed; no commit or push." }
    & $pythonExecutable -m unittest discover -s tests -p "test_*.py"
    if ($LASTEXITCODE -ne 0) { throw "Full Python test suite failed; no commit or push." }
    $null = Invoke-Git @("add","--all")
    $staged = @((Invoke-Git @("diff","--cached","--name-only")).Text -split [Environment]::NewLine | Where-Object {$_})
    if ($staged.Count -eq 0) { Write-Log "No staged source changes after validation."; exit 0 }
    $null = Invoke-Git @("diff","--cached","--check")
    $null = Invoke-Git @("commit","-m","chore(autopilot): validated local agent increment")
    $newHead = (Invoke-Git @("rev-parse","HEAD")).Text
    $prAfter = (Invoke-Gh @("pr","view","$PullRequest","--repo","justinhblee-prog/nexus_ai","--json","state,isDraft,mergedAt,headRefName,headRefOid")) | ConvertFrom-Json
    if ($prAfter.state -ne "OPEN" -or -not $prAfter.isDraft -or $prAfter.mergedAt -or $prAfter.headRefName -ne $Branch -or $prAfter.baseRefName -ne "integration/nexus-safe-stack-20261206" -or $prAfter.headRefOid -ne $head) { throw "PR safety state or head changed before push. Commit retained locally; no push attempted." }
    $remoteNow = (Invoke-Git @("ls-remote","origin","refs/heads/$Branch")).Text -split "\s+" | Select-Object -First 1
    if ($remoteNow -ne $head) { throw "Remote branch changed during cycle. Commit retained locally; no force push or rebase." }
    $null = Invoke-Git @("push","origin","HEAD:refs/heads/$Branch")
    Write-Log "Validated agent changes committed and fast-forward-pushed to $Branch at $newHead. PR remains Draft/Open/Unmerged."
}
catch { Write-Log ("BLOCKED: " + $_.Exception.Message); exit 1 }
finally {
    if ($lock) { $lock.Dispose() }
}
,'^\.gitignore,'^docs/DEVELOPMENT_OPERATING_PROCESS\.md$','^scripts/nexus_autopilot(\.py|\.ps1)$','^scripts/(install_nexus_autopilot_task|run_nexus_autopilot_cycle)\.ps1$','^supabase/migrations/','(^|/)\.env($|\.)','(^|/)(secrets?|credentials?|tokens?)(/|$)','\.(pem|key|p12|pfx|sqlite|db)$','(^|/)(node_modules|backups|uploads|\.nexus-autopilot)/')
    foreach ($path in $paths) { foreach ($pattern in $blockedPatterns) { if ($path -match $pattern) { throw "Changed path is outside unattended push allowlist: $path. Changes remain local for review." } } }
    $null = Invoke-Git @("diff","--check")
    & $pythonExecutable -m compileall -q scripts tests
    if ($LASTEXITCODE -ne 0) { throw "Python compile check failed; no commit or push." }
    & $pythonExecutable -m unittest discover -s tests -p "test_*.py"
    if ($LASTEXITCODE -ne 0) { throw "Full Python test suite failed; no commit or push." }
    $null = Invoke-Git @("add","--all")
    $staged = @((Invoke-Git @("diff","--cached","--name-only")).Text -split [Environment]::NewLine | Where-Object {$_})
    if ($staged.Count -eq 0) { Write-Log "No staged source changes after validation."; exit 0 }
    $null = Invoke-Git @("diff","--cached","--check")
    $null = Invoke-Git @("commit","-m","chore(autopilot): validated local agent increment")
    $newHead = (Invoke-Git @("rev-parse","HEAD")).Text
    $prAfter = (Invoke-Gh @("pr","view","$PullRequest","--repo","justinhblee-prog/nexus_ai","--json","state,isDraft,mergedAt,headRefName,headRefOid")) | ConvertFrom-Json
    if ($prAfter.state -ne "OPEN" -or -not $prAfter.isDraft -or $prAfter.mergedAt -or $prAfter.headRefName -ne $Branch -or $prAfter.baseRefName -ne "integration/nexus-safe-stack-20261206" -or $prAfter.headRefOid -ne $head) { throw "PR safety state or head changed before push. Commit retained locally; no push attempted." }
    $remoteNow = (Invoke-Git @("ls-remote","origin","refs/heads/$Branch")).Text -split "\s+" | Select-Object -First 1
    if ($remoteNow -ne $head) { throw "Remote branch changed during cycle. Commit retained locally; no force push or rebase." }
    $null = Invoke-Git @("push","origin","HEAD:refs/heads/$Branch")
    Write-Log "Validated agent changes committed and fast-forward-pushed to $Branch at $newHead. PR remains Draft/Open/Unmerged."
}
catch { Write-Log ("BLOCKED: " + $_.Exception.Message); exit 1 }
finally {
    if ($lock) { $lock.Dispose() }
}
,'^automation/backlog\.json,'^docs/DEVELOPMENT_OPERATING_PROCESS\.md$','^scripts/nexus_autopilot(\.py|\.ps1)$','^scripts/(install_nexus_autopilot_task|run_nexus_autopilot_cycle)\.ps1$','^supabase/migrations/','(^|/)\.env($|\.)','(^|/)(secrets?|credentials?|tokens?)(/|$)','\.(pem|key|p12|pfx|sqlite|db)$','(^|/)(node_modules|backups|uploads|\.nexus-autopilot)/')
    foreach ($path in $paths) { foreach ($pattern in $blockedPatterns) { if ($path -match $pattern) { throw "Changed path is outside unattended push allowlist: $path. Changes remain local for review." } } }
    $null = Invoke-Git @("diff","--check")
    & $pythonExecutable -m compileall -q scripts tests
    if ($LASTEXITCODE -ne 0) { throw "Python compile check failed; no commit or push." }
    & $pythonExecutable -m unittest discover -s tests -p "test_*.py"
    if ($LASTEXITCODE -ne 0) { throw "Full Python test suite failed; no commit or push." }
    $null = Invoke-Git @("add","--all")
    $staged = @((Invoke-Git @("diff","--cached","--name-only")).Text -split [Environment]::NewLine | Where-Object {$_})
    if ($staged.Count -eq 0) { Write-Log "No staged source changes after validation."; exit 0 }
    $null = Invoke-Git @("diff","--cached","--check")
    $null = Invoke-Git @("commit","-m","chore(autopilot): validated local agent increment")
    $newHead = (Invoke-Git @("rev-parse","HEAD")).Text
    $prAfter = (Invoke-Gh @("pr","view","$PullRequest","--repo","justinhblee-prog/nexus_ai","--json","state,isDraft,mergedAt,headRefName,headRefOid")) | ConvertFrom-Json
    if ($prAfter.state -ne "OPEN" -or -not $prAfter.isDraft -or $prAfter.mergedAt -or $prAfter.headRefName -ne $Branch -or $prAfter.baseRefName -ne "integration/nexus-safe-stack-20261206" -or $prAfter.headRefOid -ne $head) { throw "PR safety state or head changed before push. Commit retained locally; no push attempted." }
    $remoteNow = (Invoke-Git @("ls-remote","origin","refs/heads/$Branch")).Text -split "\s+" | Select-Object -First 1
    if ($remoteNow -ne $head) { throw "Remote branch changed during cycle. Commit retained locally; no force push or rebase." }
    $null = Invoke-Git @("push","origin","HEAD:refs/heads/$Branch")
    Write-Log "Validated agent changes committed and fast-forward-pushed to $Branch at $newHead. PR remains Draft/Open/Unmerged."
}
catch { Write-Log ("BLOCKED: " + $_.Exception.Message); exit 1 }
finally {
    if ($lock) { $lock.Dispose() }
}
,'^docs/DEVELOPMENT_OPERATING_PROCESS\.md$','^scripts/nexus_autopilot(\.py|\.ps1)$','^scripts/(install_nexus_autopilot_task|run_nexus_autopilot_cycle)\.ps1$','^supabase/migrations/','(^|/)\.env($|\.)','(^|/)(secrets?|credentials?|tokens?)(/|$)','\.(pem|key|p12|pfx|sqlite|db)$','(^|/)(node_modules|backups|uploads|\.nexus-autopilot)/')
    foreach ($path in $paths) { foreach ($pattern in $blockedPatterns) { if ($path -match $pattern) { throw "Changed path is outside unattended push allowlist: $path. Changes remain local for review." } } }
    $null = Invoke-Git @("diff","--check")
    & $pythonExecutable -m compileall -q scripts tests
    if ($LASTEXITCODE -ne 0) { throw "Python compile check failed; no commit or push." }
    & $pythonExecutable -m unittest discover -s tests -p "test_*.py"
    if ($LASTEXITCODE -ne 0) { throw "Full Python test suite failed; no commit or push." }
    $null = Invoke-Git @("add","--all")
    $staged = @((Invoke-Git @("diff","--cached","--name-only")).Text -split [Environment]::NewLine | Where-Object {$_})
    if ($staged.Count -eq 0) { Write-Log "No staged source changes after validation."; exit 0 }
    $null = Invoke-Git @("diff","--cached","--check")
    $null = Invoke-Git @("commit","-m","chore(autopilot): validated local agent increment")
    $newHead = (Invoke-Git @("rev-parse","HEAD")).Text
    $prAfter = (Invoke-Gh @("pr","view","$PullRequest","--repo","justinhblee-prog/nexus_ai","--json","state,isDraft,mergedAt,headRefName,headRefOid")) | ConvertFrom-Json
    if ($prAfter.state -ne "OPEN" -or -not $prAfter.isDraft -or $prAfter.mergedAt -or $prAfter.headRefName -ne $Branch -or $prAfter.baseRefName -ne "integration/nexus-safe-stack-20261206" -or $prAfter.headRefOid -ne $head) { throw "PR safety state or head changed before push. Commit retained locally; no push attempted." }
    $remoteNow = (Invoke-Git @("ls-remote","origin","refs/heads/$Branch")).Text -split "\s+" | Select-Object -First 1
    if ($remoteNow -ne $head) { throw "Remote branch changed during cycle. Commit retained locally; no force push or rebase." }
    $null = Invoke-Git @("push","origin","HEAD:refs/heads/$Branch")
    Write-Log "Validated agent changes committed and fast-forward-pushed to $Branch at $newHead. PR remains Draft/Open/Unmerged."
}
catch { Write-Log ("BLOCKED: " + $_.Exception.Message); exit 1 }
finally {
    if ($lock) { $lock.Dispose() }
}
