# Kiểm tra giai đoạn 5 (Payment + Stripe: phiên thanh toán, webhook, hủy đơn, thanh toán lại). Chạy từ thư mục gốc dự án:
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check_phase5.ps1
# Thêm -SkipFailureTests để bỏ phần dừng/bật lại order-service.
# Cần hệ thống đang chạy (docker compose up -d --build), .env có STRIPE_SECRET_KEY (sk_test_...) và
# STRIPE_WEBHOOK_SECRET. Script KHÔNG cần nhập thẻ: nó tự gửi webhook đã ký giống Stripe.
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

$pd = "http://localhost:8004"

Write-Host "`n== Tạo đơn kèm phiên thanh toán"
$r = New-Order
$o1 = $r.Json
Expect "tạo đơn 201, PENDING, có checkout_url của Stripe" (($r.Status -eq 201) -and ($o1.status -eq "PENDING") -and ([string]$o1.checkout_url -like "https://checkout.stripe.com/*")) "(nhận $($r.Status): $($r.Raw))"
$sid1 = Session-Id $o1.checkout_url
Expect "tách được mã phiên cs_test_..." ([bool]$sid1) "(url: $($o1.checkout_url))"
$p = Call "GET" "$gw/payments/order/$($o1.id)" $null $alice
Expect "chủ đơn xem thanh toán: PENDING, đúng số tiền" (($p.Status -eq 200) -and ($p.Json.status -eq "PENDING") -and ($p.Json.amount -eq $o1.total_amount)) "(nhận $($p.Status): $($p.Raw))"
Expect "admin xem được thanh toán" ((Call "GET" "$gw/payments/order/$($o1.id)" $null $admin).Status -eq 200)
Expect "người khác xem bị 404" ((Call "GET" "$gw/payments/order/$($o1.id)" $null $bob).Status -eq 404)
Expect "không token bị 401" ((Call "GET" "$gw/payments/order/$($o1.id)").Status -eq 401)

Write-Host "`n== Webhook Stripe"
$r = Send-Webhook "evt_${stamp}_bad" "checkout.session.completed" $sid1 "paid" "whsec_sai_khoa"
Expect "chữ ký sai bị 400" ($r.Status -eq 400) "(nhận $($r.Status))"
$r = Send-Webhook "evt_${stamp}_nosig" "checkout.session.completed" $sid1 "paid" $whsec $false
Expect "thiếu chữ ký bị 400" ($r.Status -eq 400) "(nhận $($r.Status))"
Expect "đơn vẫn PENDING sau webhook sai" ((Call "GET" "$gw/orders/$($o1.id)" $null $alice).Json.status -eq "PENDING")

$r = Send-Webhook "evt_${stamp}_1" "checkout.session.completed" $sid1
Expect "webhook hợp lệ qua Gateway: 200, payment SUCCEEDED" (($r.Status -eq 200) -and ($r.Json.payment_status -eq "SUCCEEDED")) "(nhận $($r.Status): $($r.Raw))"
Expect "đơn chuyển PAID" (Wait-Order-Status $alice $o1.id "PAID")
$r = Send-Webhook "evt_${stamp}_1" "checkout.session.completed" $sid1
Expect "gửi lại cùng sự kiện: 200 duplicate, không đổi gì" (($r.Status -eq 200) -and ($r.Json.result -eq "duplicate")) "(nhận $($r.Status): $($r.Raw))"
$r = Send-Webhook "evt_${stamp}_x" "charge.refunded" $sid1
Expect "loại sự kiện không xử lý: 200 ignored" (($r.Status -eq 200) -and ($r.Json.result -eq "ignored"))
$r = Call "POST" "$gw/orders/$($o1.id)/cancel" $null $alice
Expect "hủy đơn đã PAID bị 409 ORDER_NOT_CANCELLABLE" (($r.Status -eq 409) -and ($r.Json.code -eq "ORDER_NOT_CANCELLABLE")) "(nhận $($r.Status))"
$r = Call "POST" "$gw/orders/$($o1.id)/pay" $null $alice
Expect "thanh toán lại đơn đã PAID bị 409" ($r.Status -eq 409) "(nhận $($r.Status))"

Write-Host "`n== Hủy đơn PENDING"
$o2 = (New-Order "5 Le Loi, Quan 1").Json
$sid2 = Session-Id $o2.checkout_url
Expect "người khác hủy bị 404" ((Call "POST" "$gw/orders/$($o2.id)/cancel" $null $bob).Status -eq 404)
Expect "admin hủy bị 403 (chỉ chủ đơn)" ((Call "POST" "$gw/orders/$($o2.id)/cancel" $null $admin).Status -eq 403)
$r = Call "POST" "$gw/orders/$($o2.id)/cancel" $null $alice
Expect "chủ đơn hủy đơn PENDING: 200 CANCELLED" (($r.Status -eq 200) -and ($r.Json.status -eq "CANCELLED")) "(nhận $($r.Status): $($r.Raw))"
Expect "payment chuyển CANCELLED" ((Call "GET" "$gw/payments/order/$($o2.id)" $null $alice).Json.status -eq "CANCELLED")
$r = Send-Webhook "evt_${stamp}_2" "checkout.session.expired" $sid2 "unpaid"
Expect "webhook expired đến sau khi hủy: 200 và đơn vẫn CANCELLED" (($r.Status -eq 200) -and ((Call "GET" "$gw/orders/$($o2.id)" $null $alice).Json.status -eq "CANCELLED"))
Expect "hủy lần hai bị 409" ((Call "POST" "$gw/orders/$($o2.id)/cancel" $null $alice).Status -eq 409)

Write-Host "`n== Phiên hết hạn rồi thanh toán lại"
$o3 = (New-Order "7 Hai Ba Trung, Quan 3").Json
$sid3 = Session-Id $o3.checkout_url
# Keep actual test Checkout state consistent before sending a simulated expired event.
try {
  $null = Invoke-RestMethod -Method Post -Uri "https://api.stripe.com/v1/checkout/sessions/$sid3/expire" -Headers @{ Authorization = "Bearer $stripeKey" } -TimeoutSec 30
} catch { Fail "Khong dong duoc Stripe test session truoc khi gia lap expired"; exit 1 }
$r = Send-Webhook "evt_${stamp}_3" "checkout.session.expired" $sid3 "unpaid"
Expect "webhook expired: đơn thành PAYMENT_FAILED" (($r.Status -eq 200) -and (Wait-Order-Status $alice $o3.id "PAYMENT_FAILED"))
Expect "người khác thanh toán lại bị 404" ((Call "POST" "$gw/orders/$($o3.id)/pay" $null $bob).Status -eq 404)
$r = Call "POST" "$gw/orders/$($o3.id)/pay" $null $alice
$sid3b = Session-Id $r.Json.checkout_url
Expect "thanh toán lại: 200, quay về PENDING, có phiên mới" (($r.Status -eq 200) -and ($r.Json.status -eq "PENDING") -and $sid3b -and ($sid3b -ne $sid3)) "(nhận $($r.Status): $($r.Raw))"
$r = Call "POST" "$gw/orders/$($o3.id)/pay" $null $alice
Expect "gọi /pay khi còn phiên mở: trả lại đúng phiên đó" (($r.Status -eq 200) -and ((Session-Id $r.Json.checkout_url) -eq $sid3b))

Write-Host "`n== Bảo vệ API nội bộ"
Expect "/internal/payments qua Gateway bị 404" ((Call "POST" "$gw/internal/payments" @{ order_id = 1; user_id = 1; amount = 1000 } $admin).Status -eq 404)
Expect "gọi thẳng Payment thiếu khóa nội bộ bị 403" ((Call "POST" "$pd/internal/payments" @{ order_id = 1; user_id = 1; amount = 1000 }).Status -eq 403)
$r = Call "GET" "$gw/payments/return?order_id=$($o1.id)"
Expect "trang /payments/return hiển thị được (200)" ($r.Status -eq 200)

Write-Host "`n== Chịu lỗi: Order không phản hồi lúc webhook đến"
if ($SkipFailureTests) {
  Write-Host "[SKIP] Bỏ qua theo tham số -SkipFailureTests" -ForegroundColor Yellow
} elseif (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  Write-Host "[SKIP] Không thấy lệnh docker" -ForegroundColor Yellow
} else {
  $o4 = (New-Order "9 Ly Tu Trong, Quan 1").Json
  $sid4 = Session-Id $o4.checkout_url
  try {
    docker compose stop order-service 2>&1 | Out-Null
    $r = Send-Webhook "evt_${stamp}_4" "checkout.session.completed" $sid4
    Expect "Order chết: webhook trả 500 để Stripe gửi lại" ($r.Status -eq 500) "(nhận $($r.Status): $($r.Raw))"
  } finally {
    docker compose start order-service 2>&1 | Out-Null
    if (-not (Wait-Gateway-Ready)) { Fail "order-service không khởi động lại được sau 2 phút" }
  }
  $r = Send-Webhook "evt_${stamp}_4" "checkout.session.completed" $sid4
  Expect "Stripe gửi lại cùng sự kiện: 200 processed" (($r.Status -eq 200) -and ($r.Json.result -eq "processed")) "(nhận $($r.Status): $($r.Raw))"
  Expect "Order cuối cùng cũng PAID (không bị kẹt PENDING)" (Wait-Order-Status $alice $o4.id "PAID")
}

Write-Host ""
if ($fail -eq 0) { Write-Host "Giai đoạn 5 ĐẠT." -ForegroundColor Green } else { Write-Host "$fail kiểm tra lỗi." -ForegroundColor Red; exit 1 }
