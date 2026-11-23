$RunKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
Remove-ItemProperty -Path $RunKey -Name "LANHAI-Demo" -ErrorAction SilentlyContinue
Write-Host "Removed LANHAI-Demo autostart entry."
