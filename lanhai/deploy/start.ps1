param(
  [int]$Port = 8776,
  [string]$HostAddress = "127.0.0.1"
)

$ErrorActionPreference = "Stop"
$DeployDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$AppRoot = (Resolve-Path (Join-Path $DeployDir "..\..")).Path
$VarDir = Join-Path $AppRoot "lanhai\var"
$LogDir = Join-Path $VarDir "logs"
$PidFile = Join-Path $VarDir "lanhai.pid"

New-Item -ItemType Directory -Force -Path $VarDir, $LogDir | Out-Null

function Test-Python($candidate) {
  if (-not $candidate -or -not (Test-Path $candidate)) { return $false }
  try {
    $major = & $candidate -c "import sys; print(sys.version_info[0])" 2>$null
    return ($major -eq "3")
  } catch { return $false }
}
function Find-Python {
  if (Test-Python $env:LANHAI_PYTHON) { return $env:LANHAI_PYTHON }
  $cmd = Get-Command python -ErrorAction SilentlyContinue
  if ($cmd -and (Test-Python $cmd.Source)) { return $cmd.Source }
  $candidates = @(
    "$env:USERPROFILE\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe",
    "C:\Python312\python.exe",
    "C:\Python311\python.exe"
  )
  foreach ($c in $candidates) { if (Test-Python $c) { return $c } }
  throw "Python 3.11+ not found. Set `$env:LANHAI_PYTHON to python.exe."
}

if (Test-Path $PidFile) {
  $oldPid = (Get-Content $PidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
  if ($oldPid -and (Get-Process -Id $oldPid -ErrorAction SilentlyContinue)) {
    Write-Host "LANHAI already running (PID $oldPid). Use status.ps1 or stop.ps1."
    exit 0
  }
}

$python = Find-Python
$outLog = Join-Path $LogDir "server.out.log"
$errLog = Join-Path $LogDir "server.err.log"
$serverArgs = @("-m", "lanhai.server", "--host", $HostAddress, "--port", "$Port")
$proc = Start-Process -FilePath $python -ArgumentList $serverArgs -WorkingDirectory $AppRoot `
  -WindowStyle Hidden -RedirectStandardOutput $outLog -RedirectStandardError $errLog -PassThru
Set-Content -Path $PidFile -Value $proc.Id -Encoding ascii

$url = "http://${HostAddress}:$Port"
$ok = $false
for ($i = 0; $i -lt 40; $i++) {
  Start-Sleep -Milliseconds 500
  try {
    $health = Invoke-RestMethod -Uri "$url/api/health" -TimeoutSec 2
    if ($health.ok) { $ok = $true; break }
  } catch { }
}
if (-not $ok) {
  Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
  Write-Host "LANHAI failed to become healthy. See:"
  Write-Host "  $errLog"
  Write-Host "  $outLog"
  exit 1
}
Write-Host "LANHAI running at $url"
Write-Host "Health: $url/api/health  |  PID: $($proc.Id)"
Write-Host "Boundary: public data / synthetic scenario / human-in-the-loop / not an operational system"
