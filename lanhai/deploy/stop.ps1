$ErrorActionPreference = "SilentlyContinue"
$DeployDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$AppRoot = (Resolve-Path (Join-Path $DeployDir "..\..")).Path
$PidFile = Join-Path $AppRoot "lanhai\var\lanhai.pid"
if (-not (Test-Path $PidFile)) {
  Write-Host "LANHAI PID file not found; nothing to stop."
  exit 0
}
$pidValue = Get-Content $PidFile | Select-Object -First 1
if ($pidValue -and (Get-Process -Id $pidValue -ErrorAction SilentlyContinue)) {
  Stop-Process -Id $pidValue -Force
  Write-Host "Stopped LANHAI (PID $pidValue)."
} else {
  Write-Host "Process $pidValue is not running."
}
Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
