param([int]$Port = 8776)
$ErrorActionPreference = "SilentlyContinue"
$url = "http://127.0.0.1:$Port"
try {
  $h = Invoke-RestMethod -Uri "$url/api/health" -TimeoutSec 3
  Write-Host "LANHAI: OK"
  Write-Host "  version:   $($h.version)"
  Write-Host "  product:   $($h.product)"
  Write-Host "  pid:       $($h.pid)"
  Write-Host "  uptime:    $([math]::Round($h.uptime_s)) s"
  Write-Host "  weather:   $($h.weather_mode)"
  Write-Host "  plans:     $($h.counts.plans) (approved $($h.counts.approved))"
  Write-Host "  audit:     $($h.audit.entries) entries, ok=$($h.audit.ok)"
  Write-Host "  url:       $url"
  exit 0
} catch {
  Write-Host "LANHAI is not reachable at $url"
  exit 1
}
