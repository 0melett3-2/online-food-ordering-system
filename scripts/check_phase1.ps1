# Kiểm tra giai đoạn 1 trên Windows PowerShell. Chạy từ thư mục gốc dự án:
#   .\scripts\check_phase1.ps1
# Nếu bị chặn bởi Execution Policy:
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check_phase1.ps1
# Prometheus cần vài giây để thu metrics sau khi khởi động; nếu mục Prometheus lỗi, chạy lại sau 15 giây.

$fail = 0
function Pass($name) { Write-Host "[OK]   $name" -ForegroundColor Green }
function Fail($name, $extra = "") { Write-Host "[FAIL] $name $extra" -ForegroundColor Red; $script:fail++ }

function Get-Status([string]$Url, [hashtable]$Headers = @{}) {
  try {
    return [int](Invoke-WebRequest -Uri $Url -Headers $Headers -UseBasicParsing -TimeoutSec 10).StatusCode
  } catch {
    if ($_.Exception.Response) { return [int]$_.Exception.Response.StatusCode }
    return 0
  }
}

function Expect-Status($name, $url, $expected, $headers = @{}) {
  $got = Get-Status $url $headers
  if ($got -eq $expected) { Pass "$name ($got)" } else { Fail $name "(mong đợi $expected, nhận $got)" }
}

function Read-EnvValue($key) {
  $line = Get-Content .env | Where-Object { $_ -match "^$key=" } | Select-Object -First 1
  if (-not $line) { return $null }
  return ($line -split "=", 2)[1].Trim()
}

if (-not (Test-Path .env)) { Write-Host "Không thấy file .env. Chạy từ thư mục gốc dự án." -ForegroundColor Red; exit 1 }
$key = Read-EnvValue "INTERNAL_API_KEY"
$keyHeader = @{ "X-Internal-Key" = $key }

Write-Host "`n== Từng service (cổng host 8001-8005)"
$services = @{ auth = 8001; restaurant = 8002; order = 8003; payment = 8004; delivery = 8005 }
foreach ($name in $services.Keys | Sort-Object) {
  $base = "http://localhost:$($services[$name])"
  Expect-Status "$name /health" "$base/health" 200
  Expect-Status "$name /ready" "$base/ready" 200
  Expect-Status "$name /internal/ping không có khóa" "$base/internal/ping" 403
  Expect-Status "$name /internal/ping có khóa" "$base/internal/ping" 200 $keyHeader
}

Write-Host "`n== Gateway (cổng 8000)"
Expect-Status "gateway /health" "http://localhost:8000/health" 200
Expect-Status "gateway /ready (mọi service up)" "http://localhost:8000/ready" 200
foreach ($prefix in "auth", "restaurants", "menu-items", "orders", "payments", "shipments") {
  Expect-Status "gateway chuyển tiếp /$prefix/x (service trả 404)" "http://localhost:8000/$prefix/x" 404
}
Expect-Status "gateway chặn /internal/ping" "http://localhost:8000/internal/ping" 404
Expect-Status "gateway từ chối đường dẫn lạ" "http://localhost:8000/unknown" 404

Write-Host "`n== Prometheus (cổng 9090)"
try {
  $targets = (Invoke-RestMethod -Uri "http://localhost:9090/api/v1/targets" -TimeoutSec 10).data.activeTargets
  $up = @($targets | Where-Object { $_.health -eq "up" }).Count
  if ($up -eq 6) { Pass "6/6 target đang UP" } else { Fail "target UP" "($up/6): $(($targets | Where-Object { $_.health -ne 'up' } | ForEach-Object { $_.labels.job }) -join ', ')" }
} catch { Fail "Prometheus" "($($_.Exception.Message))" }

Write-Host "`n== Grafana (cổng 3000)"
Expect-Status "grafana /api/health" "http://localhost:3000/api/health" 200
try {
  $pw = Read-EnvValue "GF_SECURITY_ADMIN_PASSWORD"
  $cred = [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes("admin:$pw"))
  $ds = Invoke-RestMethod -Uri "http://localhost:3000/api/datasources" -Headers @{ Authorization = "Basic $cred" } -TimeoutSec 10
  if (@($ds | Where-Object { $_.type -eq "prometheus" }).Count -ge 1) { Pass "Grafana có datasource Prometheus" } else { Fail "Grafana datasource Prometheus" }
} catch { Fail "Grafana datasource" "($($_.Exception.Message))" }

Write-Host ""
if ($fail -eq 0) { Write-Host "Giai đoạn 1 ĐẠT." -ForegroundColor Green } else { Write-Host "$fail kiểm tra lỗi." -ForegroundColor Red; exit 1 }
