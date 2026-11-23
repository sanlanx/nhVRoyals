$ErrorActionPreference = "Stop"
$DeployDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$StartScript = Join-Path $DeployDir "start.ps1"
$RunKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
$Command = "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$StartScript`""
New-Item -Path $RunKey -Force | Out-Null
New-ItemProperty -Path $RunKey -Name "LANHAI-Demo" -Value $Command -PropertyType String -Force | Out-Null
Write-Host "Registered LANHAI-Demo in HKCU Run (current user only, no admin required)."
Write-Host "It will start after the next user logon; use stop.ps1 for the current session."
