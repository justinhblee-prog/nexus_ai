# NEXUS Naver poster launcher (home PC). Ensures Chrome CDP on 9222 before posting.
param(
  [string]$ChromePath = "",
  [string]$ProfileDir = "$env:LOCALAPPDATA\nexus_naver_chrome",
  [int]$Port = 9222,
  [string]$PosterScript = "$PSScriptRoot\naver_blog_auto_poster.py"
)
$ErrorActionPreference = "Stop"

function Test-Cdp {
  try {
    $r = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/json/version" -TimeoutSec 2 -UseBasicParsing
    return $r.StatusCode -eq 200
  } catch { return $false }
}

if (-not (Test-Cdp)) {
  Write-Host "[nexus] Chrome CDP $Port not responding; cleaning stale processes/profile locks..."
  Get-CimInstance Win32_Process -Filter "Name='chrome.exe'" |
    Where-Object { $_.CommandLine -like "*nexus_naver_chrome*" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
  Start-Sleep -Seconds 1
  foreach ($lock in @("SingletonLock", "SingletonCookie", "SingletonSocket")) {
    Remove-Item -LiteralPath (Join-Path $ProfileDir $lock) -Force -ErrorAction SilentlyContinue
  }
  if (-not $ChromePath) {
    foreach ($candidate in @(
      "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
      "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
      "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe"
    )) { if (Test-Path $candidate) { $ChromePath = $candidate; break } }
  }
  if (-not $ChromePath -or -not (Test-Path $ChromePath)) {
    Write-Error "[nexus] Chrome executable not found. Pass -ChromePath. Searched Program Files and LOCALAPPDATA."
    exit 1
  }
  New-Item -ItemType Directory -Force -Path $ProfileDir | Out-Null
  Start-Process -FilePath $ChromePath -ArgumentList @(
    "--remote-debugging-port=$Port",
    "--user-data-dir=$ProfileDir",
    "--no-first-run", "--no-default-browser-check", "about:blank"
  )
  $deadline = (Get-Date).AddSeconds(45)
  while ((Get-Date) -lt $deadline) {
    if (Test-Cdp) { break }
    Start-Sleep -Milliseconds 500
  }
  if (-not (Test-Cdp)) {
    Write-Error "[nexus] Chrome CDP $Port did not open within 45s. Chrome=$ChromePath Profile=$ProfileDir. Check: another Chrome using the profile, port $Port in use (netstat -ano | findstr $Port), antivirus blocking loopback, or a corrupted profile (rename $ProfileDir and retry)."
    exit 1
  }
}
Write-Host "[nexus] Chrome CDP $Port ready."
if (-not (Test-Path $PosterScript)) {
  # A missing poster means nothing was posted; never report this as ready/success.
  Write-Error "[nexus] Poster script not found at $PosterScript; nothing was posted. Restore scripts/naver_blog_auto_poster.py or pass -PosterScript."
  exit 1
}
& python $PosterScript @args
exit $LASTEXITCODE
