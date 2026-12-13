# Kiểm tra giai đoạn 4 (Order: tạo, xem, liệt kê đơn; Delivery: báo giá ship; từ giai đoạn 5 đơn kèm checkout_url, cần khóa Stripe test trong .env). Chạy từ thư mục gốc dự án:
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check_phase4.ps1
# Thêm -SkipFailureTests để bỏ phần dừng/bật lại container (mặc định script tự dừng restaurant-service và
# delivery-service để kiểm tra lỗi 503, rồi bật lại).
# Cần hệ thống đang chạy (docker compose up -d --build) và đã đạt check_phase2.ps1.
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

if (-not (Test-Path .env)) { Write-Host "Không thấy file .env. Chạy từ thư mục gốc dự án." -ForegroundColor Red; exit 1 }

$gw = "http://localhost:8000"
$ds = "http://localhost:8005"
$stamp = Get-Date -Format "yyyyMMddHHmmss"
$internalKey = Read-EnvValue "INTERNAL_API_KEY"

$adminEmail = Read-EnvValue "SEED_ADMIN_EMAIL"; if (-not $adminEmail) { $adminEmail = "admin@foodapp.local" }
$adminPassword = Read-EnvValue "SEED_ADMIN_PASSWORD"
$admin = Login $adminEmail $adminPassword
if (-not $admin) { Write-Host "Không đăng nhập được admin. Hãy chạy check_phase2.ps1 trước." -ForegroundColor Red; exit 1 }
$alice = Register-And-Login "alice$stamp@example.com"
$bob = Register-And-Login "bob$stamp@example.com"

# Lấy món từ hai nhà hàng mẫu khác nhau
$list = (Call "GET" "$gw/restaurants?page_size=100").Json.items
$menu1 = @((Call "GET" "$gw/restaurants/$($list[0].id)/menu").Json)
$menu2 = @((Call "GET" "$gw/restaurants/$($list[1].id)/menu").Json)
$a = $menu1[0]; $b = $menu1[1]; $other = $menu2[0]

Write-Host "`n== Báo giá ship (Delivery, nội bộ)"
$q = @{ address = "19 Nguyen Huu Tho, Quan 7" }
$r = Call "POST" "$ds/internal/shipping-fee" $q
Expect "thiếu khóa nội bộ bị 403" ($r.Status -eq 403) "(nhận $($r.Status))"
$r = Call "POST" "$ds/internal/shipping-fee" $q @{ "X-Internal-Key" = $internalKey }
$km = $r.Json.distance_km; $fee = $r.Json.shipping_fee
$expectedFee = 12000 + [Math]::Max(0, $km - 3) * 4000
Expect "báo giá hợp lệ: 1-10 km, phí = 12.000 + 4.000/km vượt 3 km" (($r.Status -eq 200) -and ($km -ge 1) -and ($km -le 10) -and ($fee -eq $expectedFee)) "(km=$km, phí=$fee)"
$r = Call "POST" "$ds/internal/shipping-fee" @{ address = "  19 NGUYEN HUU THO, QUAN 7  " } @{ "X-Internal-Key" = $internalKey }
Expect "cùng địa chỉ (khác hoa thường, khoảng trắng) cho cùng kết quả" (($r.Json.distance_km -eq $km) -and ($r.Json.shipping_fee -eq $fee))
$r = Call "POST" "$ds/internal/shipping-fee" @{ address = "abc" } @{ "X-Internal-Key" = $internalKey }
Expect "địa chỉ quá ngắn bị 422" ($r.Status -eq 422) "(nhận $($r.Status))"
$r = Call "POST" "$gw/internal/shipping-fee" $q $admin
Expect "qua Gateway bị 404 (kể cả admin)" ($r.Status -eq 404) "(nhận $($r.Status))"

Write-Host "`n== Tạo đơn hợp lệ"
$r = Call "POST" "$gw/orders" (Order-Body @(@{ menu_item_id = $a.id; quantity = 2 }, @{ menu_item_id = $b.id; quantity = 1 }))
Expect "ẩn danh đặt đơn bị 401" ($r.Status -eq 401) "(nhận $($r.Status))"
$r = Call "POST" "$gw/orders" (Order-Body @(@{ menu_item_id = $a.id; quantity = 2 }, @{ menu_item_id = $b.id; quantity = 1 })) $admin
Expect "admin đặt đơn bị 403 (chỉ customer được đặt)" ($r.Status -eq 403) "(nhận $($r.Status))"

$r = Call "POST" "$gw/orders" (Order-Body @(@{ menu_item_id = $a.id; quantity = 2 }, @{ menu_item_id = $b.id; quantity = 1 })) $alice
$o = $r.Json
Expect "customer tạo đơn thành công (201, PENDING)" (($r.Status -eq 201) -and ($o.status -eq "PENDING")) "(nhận $($r.Status): $($r.Raw))"
$oid = $o.id
$subtotal = 2 * $a.price + $b.price
Expect "tạm tính = tổng (giá x số lượng), lấy giá từ Restaurant" ($o.subtotal -eq $subtotal) "(nhận $($o.subtotal), mong đợi $subtotal)"
Expect "phí ship khớp báo giá của Delivery" ($o.shipping_fee -eq $fee) "(nhận $($o.shipping_fee), báo giá $fee)"
Expect "tổng tiền = tạm tính + phí ship" ($o.total_amount -eq ($subtotal + $fee))
Expect "đơn lưu snapshot tên và giá của 2 món" ((@($o.items).Count -eq 2) -and ($o.items[0].unit_price -eq $a.price) -and ($o.items[0].quantity -eq 2) -and ($o.items[0].item_name))
Expect "đơn có checkout_url của Stripe (Payment, giai đoạn 5)" ([string]$o.checkout_url -like "https://checkout.stripe.com/*") "(nhận $($o.checkout_url))"

$body = @{ items = @(@{ menu_item_id = $a.id; quantity = 1; unit_price = 1 }); delivery_address = "19 Nguyen Huu Tho, Quan 7"; status = "PAID"; total_amount = 1; user_id = 99999 }
$r = Call "POST" "$gw/orders" $body $alice
Expect "client không tự đặt được giá, trạng thái, tổng tiền hay user_id" (($r.Status -eq 201) -and ($r.Json.status -eq "PENDING") -and ($r.Json.total_amount -eq ($a.price + $fee)) -and ($r.Json.user_id -ne 99999)) "(nhận $($r.Status))"

Write-Host "`n== Kiểm tra đầu vào (422)"
$ok = @{ menu_item_id = $a.id; quantity = 1 }
$cases = @(
  @{ name = "danh sách món rỗng"; body = @{ items = @(); delivery_address = "19 Nguyen Huu Tho" } },
  @{ name = "số lượng 0"; body = Order-Body @(@{ menu_item_id = $a.id; quantity = 0 }) },
  @{ name = "số lượng 21"; body = Order-Body @(@{ menu_item_id = $a.id; quantity = 21 }) },
  @{ name = "món trùng nhau"; body = Order-Body @($ok, $ok) },
  @{ name = "địa chỉ quá ngắn"; body = Order-Body @($ok) "abc" },
  @{ name = "thiếu địa chỉ"; body = @{ items = @($ok) } }
)
foreach ($c in $cases) {
  $r = Call "POST" "$gw/orders" $c.body $alice
  Expect "$($c.name) bị 422" (($r.Status -eq 422) -and ($r.Json.code -eq "VALIDATION_ERROR")) "(nhận $($r.Status))"
}

Write-Host "`n== Quy tắc nghiệp vụ"
$r = Call "POST" "$gw/orders" (Order-Body @(@{ menu_item_id = 99999999; quantity = 1 })) $alice
Expect "món không tồn tại bị 422 MENU_ITEM_NOT_FOUND" (($r.Status -eq 422) -and ($r.Json.code -eq "MENU_ITEM_NOT_FOUND")) "(nhận $($r.Status))"
$r = Call "POST" "$gw/orders" (Order-Body @(@{ menu_item_id = $a.id; quantity = 1 }, @{ menu_item_id = $other.id; quantity = 1 })) $alice
Expect "món của hai nhà hàng bị 422 MIXED_RESTAURANTS" (($r.Status -eq 422) -and ($r.Json.code -eq "MIXED_RESTAURANTS")) "(nhận $($r.Status))"

# Nhà hàng riêng để thử hết hàng, đổi giá, ngừng hoạt động mà không đụng dữ liệu mẫu
$rest = (Call "POST" "$gw/restaurants" @{ name = "Quan Don Hang $stamp"; address = "1 Duong Thu, Quan 1" } $admin).Json
$itemOk = (Call "POST" "$gw/restaurants/$($rest.id)/menu-items" @{ name = "Mon Con"; price = 30000 } $admin).Json
$itemOut = (Call "POST" "$gw/restaurants/$($rest.id)/menu-items" @{ name = "Mon Het"; price = 20000 } $admin).Json
$null = Call "PATCH" "$gw/menu-items/$($itemOut.id)/availability" @{ is_available = $false } $admin

$r = Call "POST" "$gw/orders" (Order-Body @(@{ menu_item_id = $itemOut.id; quantity = 1 })) $alice
Expect "món hết hàng bị 409 ITEM_UNAVAILABLE (out_of_stock)" (($r.Status -eq 409) -and ($r.Json.code -eq "ITEM_UNAVAILABLE") -and ($r.Json.details.items[0].reason -eq "out_of_stock")) "(nhận $($r.Status))"

$r = Call "POST" "$gw/orders" (Order-Body @(@{ menu_item_id = $itemOk.id; quantity = 1 })) $alice
Expect "đặt món của nhà hàng thử thành công" (($r.Status -eq 201) -and ($r.Json.items[0].unit_price -eq 30000)) "(nhận $($r.Status))"
$snapOrderId = $r.Json.id

$null = Call "PUT" "$gw/menu-items/$($itemOk.id)" @{ name = "Mon Con Doi Ten"; description = $null; price = 99000; is_available = $true } $admin
$r = Call "GET" "$gw/orders/$snapOrderId" $null $alice
Expect "snapshot: đổi giá ở Restaurant, đơn cũ vẫn giữ giá cũ (30.000)" (($r.Json.items[0].unit_price -eq 30000) -and ($r.Json.items[0].item_name -eq "Mon Con"))
$r = Call "POST" "$gw/orders" (Order-Body @(@{ menu_item_id = $itemOk.id; quantity = 1 })) $alice
Expect "đơn mới lấy giá mới (99.000)" (($r.Status -eq 201) -and ($r.Json.items[0].unit_price -eq 99000))

$null = Call "PUT" "$gw/restaurants/$($rest.id)" @{ name = "Quan Don Hang $stamp"; address = "1 Duong Thu"; phone = $null; is_active = $false } $admin
$r = Call "POST" "$gw/orders" (Order-Body @(@{ menu_item_id = $itemOk.id; quantity = 1 })) $alice
Expect "nhà hàng đã ngừng hoạt động bị 409 (restaurant_inactive)" (($r.Status -eq 409) -and ($r.Json.details.items[0].reason -eq "restaurant_inactive")) "(nhận $($r.Status))"

Write-Host "`n== Xem và liệt kê đơn"
$r = Call "GET" "$gw/orders/$oid" $null $alice
Expect "chủ đơn xem được đơn của mình" (($r.Status -eq 200) -and ($r.Json.id -eq $oid))
$r = Call "GET" "$gw/orders/$oid" $null $bob
Expect "người khác xem đơn bị 404 ORDER_NOT_FOUND (không lộ đơn có tồn tại)" (($r.Status -eq 404) -and ($r.Json.code -eq "ORDER_NOT_FOUND")) "(nhận $($r.Status))"
Expect "admin xem được mọi đơn" ((Call "GET" "$gw/orders/$oid" $null $admin).Status -eq 200)
Expect "ẩn danh xem đơn bị 401" ((Call "GET" "$gw/orders/$oid").Status -eq 401)
Expect "đơn không tồn tại bị 404" ((Call "GET" "$gw/orders/99999999" $null $alice).Status -eq 404)

function Has-Order($resp, $id) { return (@($resp.Json.items | Where-Object { $_.id -eq $id }).Count -eq 1) }
$mine = Call "GET" "$gw/orders?page_size=100" $null $alice
Expect "danh sách của chủ đơn có đơn vừa tạo" ((Has-Order $mine $oid))
Expect "danh sách của chủ đơn: mới nhất trước" ($mine.Json.items[0].id -gt $mine.Json.items[-1].id)
Expect "danh sách của người khác không có đơn đó" (-not (Has-Order (Call "GET" "$gw/orders?page_size=100" $null $bob) $oid))
Expect "danh sách của admin có đơn đó" (Has-Order (Call "GET" "$gw/orders?page_size=100" $null $admin) $oid)
Expect "lọc ?status=PENDING có đơn" (Has-Order (Call "GET" "$gw/orders?status=PENDING&page_size=100" $null $alice) $oid)
Expect "lọc ?status=PAID không có đơn" (-not (Has-Order (Call "GET" "$gw/orders?status=PAID&page_size=100" $null $alice) $oid))
Expect "status không hợp lệ bị 422" ((Call "GET" "$gw/orders?status=NOPE" $null $alice).Status -eq 422)
Expect "page_size quá lớn bị 422" ((Call "GET" "$gw/orders?page_size=101" $null $alice).Status -eq 422)

Write-Host "`n== Chịu lỗi: service phía dưới không phản hồi"
if ($SkipFailureTests) {
  Write-Host "[SKIP] Bỏ qua theo tham số -SkipFailureTests" -ForegroundColor Yellow
} elseif (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  Write-Host "[SKIP] Không thấy lệnh docker" -ForegroundColor Yellow
} else {
  $payload = Order-Body @(@{ menu_item_id = $a.id; quantity = 1 })
  foreach ($svc in @("restaurant", "delivery")) {
    $total = { (Call "GET" "$gw/orders?page_size=1" $null $admin).Json.total }
    $before = & $total
    try {
      docker compose stop "$svc-service" 2>&1 | Out-Null
      $r = Call "POST" "$gw/orders" $payload $alice
      Expect "$svc không phản hồi: đặt đơn bị 503 UPSTREAM_UNAVAILABLE" (($r.Status -eq 503) -and ($r.Json.code -eq "UPSTREAM_UNAVAILABLE") -and ($r.Json.details.target -eq $svc)) "(nhận $($r.Status): $($r.Raw))"
      $after = & $total
      Expect "$svc không phản hồi: không tạo đơn dở dang ($before -> $after)" ($after -eq $before)
    } finally {
      docker compose start "$svc-service" 2>&1 | Out-Null
      $ready = Wait-Gateway-Ready
      if (-not $ready) { Fail "$svc không khởi động lại được sau 2 phút" }
    }
    $r = Call "POST" "$gw/orders" $payload $alice
    Expect "$svc hoạt động lại: đặt đơn thành công" ($r.Status -eq 201) "(nhận $($r.Status): $($r.Raw))"
  }
}

Write-Host ""
if ($fail -eq 0) { Write-Host "Giai đoạn 4 ĐẠT." -ForegroundColor Green } else { Write-Host "$fail kiểm tra lỗi." -ForegroundColor Red; exit 1 }
