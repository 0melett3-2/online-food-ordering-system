# Kiểm tra giai đoạn 6 (Delivery: shipment, cập nhật trạng thái, tracking, báo ngược Order). Chạy từ thư mục gốc dự án:
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check_phase6.ps1
# Thêm -SkipFailureTests để bỏ phần dừng/bật lại order-service.
# Cần hệ thống đang chạy và đã đạt check_phase5.ps1. Script tự gửi webhook đã ký để đưa đơn sang PAID.
param([switch]$SkipFailureTests)

$fail = 0
function Pass($name) { Write-Host "[OK]   $name" -ForegroundColor Green }
function Fail($name, $extra = "") { Write-Host "[FAIL] $name $extra" -ForegroundColor Red; $script:fail++ }
function Expect($name, $condition, $detail = "") { if ($condition) { Pass $name } else { Fail $name $detail } }

function Call([string]$Method, [string]$Url, $Body = $null, [hashtable]$Headers = @{}) {
  $params = @{ Uri = $Url; Method = $Method; Headers = $Headers; UseBasicParsing = $true; TimeoutSec = 30 }
  if ($null -ne $Body) {
    $params.Body = ($Body | ConvertTo-Json -Compress -Depth 6)
    $params.ContentType = "application/json"
  }
  $status = 0; $content = ""
  try {
    $r = Invoke-WebRequest @params
    $status = [int]$r.StatusCode
    $content = $r.Content
  } catch {
    if ($_.Exception.Response) {
      $status = [int]$_.Exception.Response.StatusCode
      if ($_.ErrorDetails -and $_.ErrorDetails.Message) { $content = $_.ErrorDetails.Message }
    }
  }
  $json = $null
  if ($content) { try { $json = $content | ConvertFrom-Json } catch { } }
  return [pscustomobject]@{ Status = $status; Json = $json; Raw = $content }
}

function Read-EnvValue($key) {
  $line = Get-Content .env | Where-Object { $_ -match "^$key=" } | Select-Object -First 1
  if (-not $line) { return $null }
  return ($line -split "=", 2)[1].Trim()
}

function Login($email, $password) {
  $r = Call "POST" "$gw/auth/login" @{ email = $email; password = $password }
  if ($r.Status -ne 200) { return $null }
  return @{ Authorization = "Bearer $($r.Json.access_token)" }
}

function Register-And-Login($email) {
  $null = Call "POST" "$gw/auth/register" @{ email = $email; password = "MatKhau12345"; full_name = "Khach Thu" }
  return Login $email "MatKhau12345"
}

function Wait-Gateway-Ready {
  for ($i = 0; $i -lt 40; $i++) {
    if ((Call "GET" "$gw/ready").Status -eq 200) { return $true }
    Start-Sleep -Seconds 3
  }
  return $false
}

function Order-Body($items, $address = "19 Nguyen Huu Tho, Quan 7") {
  return @{ items = @($items); delivery_address = $address }
}

# Giả lập Stripe gửi webhook: ký HMAC-SHA256 bằng STRIPE_WEBHOOK_SECRET đúng chuẩn Stripe (t=...,v1=...).
function Send-Webhook([string]$eventId, [string]$type, [string]$sessionId, [string]$paymentStatus = "paid", [string]$secret = $script:whsec, [bool]$sign = $true) {
  $payload = '{"id":"' + $eventId + '","type":"' + $type + '","data":{"object":{"id":"' + $sessionId + '","payment_status":"' + $paymentStatus + '"}}}'
  $headers = @{}
  if ($sign) {
    $ts = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
    $hmac = New-Object System.Security.Cryptography.HMACSHA256
    $hmac.Key = [Text.Encoding]::UTF8.GetBytes($secret)
    $hash = $hmac.ComputeHash([Text.Encoding]::UTF8.GetBytes("$($ts).$($payload)"))
    $sig = ($hash | ForEach-Object { $_.ToString("x2") }) -join ""
    $headers["Stripe-Signature"] = "t=$($ts),v1=$($sig)"
  }
  $status = 0; $content = ""
  try {
    $r = Invoke-WebRequest -Uri "$script:gw/payments/webhook/stripe" -Method Post -Body $payload -ContentType "application/json" -Headers $headers -UseBasicParsing -TimeoutSec 60
    $status = [int]$r.StatusCode; $content = $r.Content
  } catch {
    if ($_.Exception.Response) {
      $status = [int]$_.Exception.Response.StatusCode
      if ($_.ErrorDetails -and $_.ErrorDetails.Message) { $content = $_.ErrorDetails.Message }
    }
  }
  $json = $null
  if ($content) { try { $json = $content | ConvertFrom-Json } catch { } }
  return [pscustomobject]@{ Status = $status; Json = $json; Raw = $content }
}

function Session-Id([string]$url) {
  if ($url -match "cs_(test|live)_[A-Za-z0-9]+") { return $Matches[0] }
  return $null
}

function Wait-Order-Status($headers, $id, [string]$status, [int]$seconds = 15) {
  for ($i = 0; $i -lt $seconds; $i++) {
    $o = (Call "GET" "$script:gw/orders/$id" $null $headers).Json
    if ($o.status -eq $status) { return $true }
    Start-Sleep -Seconds 1
  }
  return $false
}

if (-not (Test-Path .env)) { Write-Host "Không thấy file .env. Chạy từ thư mục gốc dự án." -ForegroundColor Red; exit 1 }

$gw = "http://localhost:8000"
$stamp = Get-Date -Format "yyyyMMddHHmmss"
$internalKey = Read-EnvValue "INTERNAL_API_KEY"
$whsec = Read-EnvValue "STRIPE_WEBHOOK_SECRET"
$stripeKey = Read-EnvValue "STRIPE_SECRET_KEY"
if (-not $stripeKey -or -not $stripeKey.StartsWith("sk_test_")) { Write-Host "Chi chay kiem thu gia lap voi Stripe Test Mode (sk_test_...)." -ForegroundColor Red; exit 1 }
if (-not $whsec) { Write-Host "Thiếu STRIPE_WEBHOOK_SECRET trong .env." -ForegroundColor Red; exit 1 }

$adminEmail = Read-EnvValue "SEED_ADMIN_EMAIL"; if (-not $adminEmail) { $adminEmail = "admin@foodapp.local" }
$adminPassword = Read-EnvValue "SEED_ADMIN_PASSWORD"
$admin = Login $adminEmail $adminPassword
if (-not $admin) { Write-Host "Không đăng nhập được admin. Hãy chạy check_phase2.ps1 trước." -ForegroundColor Red; exit 1 }
$alice = Register-And-Login "alice$stamp@example.com"
$bob = Register-And-Login "bob$stamp@example.com"

$list = (Call "GET" "$gw/restaurants?page_size=100").Json.items
$menu1 = @((Call "GET" "$gw/restaurants/$($list[0].id)/menu").Json)
$a = $menu1[0]

function New-Order([string]$address = "19 Nguyen Huu Tho, Quan 7") {
  $r = Call "POST" "$script:gw/orders" (Order-Body @(@{ menu_item_id = $script:a.id; quantity = 1 }) $address) $script:alice
  return $r
}

function New-Paid-Order([string]$address, [string]$tag) {
  $o = (New-Order $address).Json
  $null = Send-Webhook "evt_${stamp}_$tag" "checkout.session.completed" (Session-Id $o.checkout_url)
  $null = Wait-Order-Status $script:alice $o.id "PAID"
  return $o
}
function Wait-Shipment($id, [int]$seconds = 15) {
  for ($i = 0; $i -lt $seconds; $i++) {
    $t = (Call "GET" "$script:gw/orders/$id/tracking" $null $script:alice).Json
    if ($t.shipment) { return $t }
    Start-Sleep -Seconds 1
  }
  return $null
}
function Set-Shipment($sid, [string]$status, [string]$note = "") {
  $b = @{ status = $status }; if ($note) { $b.note = $note }
  return Call "PATCH" "$script:gw/shipments/$sid/status" $b $script:admin
}

Write-Host "`n== Shipment tự tạo sau khi đơn PAID"
$pending = (New-Order "3 Pasteur, Quan 1").Json
$t = (Call "GET" "$gw/orders/$($pending.id)/tracking" $null $alice).Json
Expect "đơn chưa thanh toán: tracking có shipment = null" (($t.order_status -eq "PENDING") -and ($null -eq $t.shipment))
$o = New-Paid-Order "19 Nguyen Huu Tho, Quan 7" "s1"
$t = Wait-Shipment $o.id
Expect "đơn PAID có shipment trạng thái CREATED" (($null -ne $t) -and ($t.shipment.status -eq "CREATED")) "(tracking: $($t | ConvertTo-Json -Compress -Depth 5))"
$sid = $t.shipment.id
$full = (Call "GET" "$gw/orders/$($o.id)" $null $alice).Json
Expect "phí ship của shipment khớp phí lúc tạo đơn" (($t.shipment.shipping_fee -eq $full.shipping_fee) -and ($t.shipment.distance_km -ge 1))
Expect "lịch sử có sự kiện CREATED" (@($t.shipment.events).Count -eq 1)
Expect "người khác xem tracking bị 404" ((Call "GET" "$gw/orders/$($o.id)/tracking" $null $bob).Status -eq 404)
Expect "không token xem tracking bị 401" ((Call "GET" "$gw/orders/$($o.id)/tracking").Status -eq 401)

Write-Host "`n== Phân quyền Delivery"
Expect "customer xem /shipments bị 403" ((Call "GET" "$gw/shipments" $null $alice).Status -eq 403)
Expect "không token xem /shipments bị 401" ((Call "GET" "$gw/shipments").Status -eq 401)
$r = Call "GET" "$gw/shipments?status=CREATED&page_size=100" $null $admin
Expect "admin xem danh sách, lọc theo trạng thái" (($r.Status -eq 200) -and ($r.Json.total -ge 1))
Expect "lọc trạng thái sai bị 422" ((Call "GET" "$gw/shipments?status=BAY" $null $admin).Status -eq 422)
Expect "customer cập nhật shipment bị 403" ((Call "PATCH" "$gw/shipments/$sid/status" @{ status = "PICKING_UP" } $alice).Status -eq 403)
$r = Call "GET" "$gw/internal/shipments/order/$($o.id)" $null $admin
Expect "/internal/shipments qua Gateway bị 404" ($r.Status -eq 404)

Write-Host "`n== Cập nhật trạng thái đúng thứ tự"
$r = Set-Shipment $sid "DELIVERED"
Expect "nhảy bước CREATED -> DELIVERED bị 409 INVALID_STATUS_TRANSITION" (($r.Status -eq 409) -and ($r.Json.code -eq "INVALID_STATUS_TRANSITION")) "(nhận $($r.Status))"
Expect "trạng thái sai giá trị bị 422" ((Set-Shipment $sid "BAY").Status -eq 422)
$r = Set-Shipment $sid "PICKING_UP" "Tai xe da nhan don"
Expect "PICKING_UP: 200, không cần báo Order" (($r.Status -eq 200) -and ($r.Json.order_sync -eq "NOT_REQUIRED")) "(nhận $($r.Status): $($r.Raw))"
Expect "đơn vẫn PAID khi shipment PICKING_UP" ((Call "GET" "$gw/orders/$($o.id)" $null $alice).Json.status -eq "PAID")
Expect "lặp lại PICKING_UP bị 409" ((Set-Shipment $sid "PICKING_UP").Status -eq 409)
$r = Set-Shipment $sid "DELIVERING"
Expect "DELIVERING: 200 và Order đồng bộ" (($r.Status -eq 200) -and ($r.Json.order_sync -eq "OK")) "(nhận $($r.Status): $($r.Raw))"
Expect "đơn chuyển DELIVERING" ((Call "GET" "$gw/orders/$($o.id)" $null $alice).Json.status -eq "DELIVERING")
$r = Set-Shipment $sid "DELIVERED"
Expect "DELIVERED: 200 và Order đồng bộ" (($r.Status -eq 200) -and ($r.Json.order_sync -eq "OK"))
Expect "đơn chuyển COMPLETED" ((Call "GET" "$gw/orders/$($o.id)" $null $alice).Json.status -eq "COMPLETED")
Expect "đi lùi DELIVERED -> PICKING_UP bị 409" ((Set-Shipment $sid "PICKING_UP").Status -eq 409)
$t = (Call "GET" "$gw/orders/$($o.id)/tracking" $null $alice).Json
Expect "tracking có đủ 4 bước theo thứ tự" ((@($t.shipment.events | ForEach-Object { $_.status }) -join ",") -eq "CREATED,PICKING_UP,DELIVERING,DELIVERED") "($(@($t.shipment.events | ForEach-Object { $_.status }) -join ','))"
Expect "ghi chú của admin được lưu" (@($t.shipment.events | Where-Object { $_.note -eq "Tai xe da nhan don" }).Count -eq 1)
$r = Set-Shipment $sid "DELIVERED"
Expect "gửi lại đúng DELIVERED: 200, báo lại Order, không thêm sự kiện" (($r.Status -eq 200) -and (@((Call "GET" "$gw/orders/$($o.id)/tracking" $null $alice).Json.shipment.events).Count -eq 4))
Expect "đơn COMPLETED không hủy được (409)" ((Call "POST" "$gw/orders/$($o.id)/cancel" $null $alice).Status -eq 409)

Write-Host "`n== Chịu lỗi: Order không phản hồi lúc cập nhật giao hàng"
if ($SkipFailureTests) {
  Write-Host "[SKIP] Bỏ qua theo tham số -SkipFailureTests" -ForegroundColor Yellow
} elseif (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  Write-Host "[SKIP] Không thấy lệnh docker" -ForegroundColor Yellow
} else {
  $o2 = New-Paid-Order "9 Ly Tu Trong, Quan 1" "s2"
  $t2 = Wait-Shipment $o2.id
  $sid2 = $t2.shipment.id
  $null = Set-Shipment $sid2 "PICKING_UP"
  try {
    docker compose stop order-service 2>&1 | Out-Null
    $r = Set-Shipment $sid2 "DELIVERING"
    Expect "Order chết: vẫn lưu shipment, order_sync = FAILED" (($r.Status -eq 200) -and ($r.Json.status -eq "DELIVERING") -and ($r.Json.order_sync -eq "FAILED")) "(nhận $($r.Status): $($r.Raw))"
  } finally {
    docker compose start order-service 2>&1 | Out-Null
    if (-not (Wait-Gateway-Ready)) { Fail "order-service không khởi động lại được sau 2 phút" }
  }
  $r = Set-Shipment $sid2 "DELIVERING"
  Expect "gửi lại đúng trạng thái hiện tại: order_sync = OK" (($r.Status -eq 200) -and ($r.Json.order_sync -eq "OK")) "(nhận $($r.Status): $($r.Raw))"
  Expect "đơn đã sang DELIVERING" ((Call "GET" "$gw/orders/$($o2.id)" $null $alice).Json.status -eq "DELIVERING")
}

Write-Host ""
if ($fail -eq 0) { Write-Host "Giai đoạn 6 ĐẠT." -ForegroundColor Green } else { Write-Host "$fail kiểm tra lỗi." -ForegroundColor Red; exit 1 }
