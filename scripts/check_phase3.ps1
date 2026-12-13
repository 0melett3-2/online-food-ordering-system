# Kiểm tra giai đoạn 3 (Restaurant service). Chạy từ thư mục gốc dự án:
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check_phase3.ps1
# Cần hệ thống đang chạy (docker compose up -d --build).
# Mỗi lần chạy tạo thêm một nhà hàng thử rồi ngừng hoạt động nó (khách không thấy, admin vẫn thấy).
# Script chỉ dùng chữ không dấu trong dữ liệu gửi đi và không so sánh tên tiếng Việt,
# vì Windows PowerShell 5.1 hiển thị sai tiếng Việt trong phản hồi JSON (lỗi hiển thị, không phải lỗi API).

$fail = 0
function Pass($name) { Write-Host "[OK]   $name" -ForegroundColor Green }
function Fail($name, $extra = "") { Write-Host "[FAIL] $name $extra" -ForegroundColor Red; $script:fail++ }
function Expect($name, $condition, $detail = "") { if ($condition) { Pass $name } else { Fail $name $detail } }

function Call([string]$Method, [string]$Url, $Body = $null, [hashtable]$Headers = @{}) {
  $params = @{ Uri = $Url; Method = $Method; Headers = $Headers; UseBasicParsing = $true; TimeoutSec = 20 }
  if ($null -ne $Body) {
    $params.Body = ($Body | ConvertTo-Json -Compress)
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

if (-not (Test-Path .env)) { Write-Host "Không thấy file .env. Chạy từ thư mục gốc dự án." -ForegroundColor Red; exit 1 }

$gw = "http://localhost:8000"
$rs = "http://localhost:8002"
$stamp = Get-Date -Format "yyyyMMddHHmmss"
$internalKey = Read-EnvValue "INTERNAL_API_KEY"

# --- chuẩn bị tài khoản ---
$adminEmail = Read-EnvValue "SEED_ADMIN_EMAIL"; if (-not $adminEmail) { $adminEmail = "admin@foodapp.local" }
$adminPassword = Read-EnvValue "SEED_ADMIN_PASSWORD"
if (-not $adminPassword) { Write-Host "Cần SEED_ADMIN_PASSWORD trong .env" -ForegroundColor Red; exit 1 }
$r = Call "POST" "$gw/auth/login" @{ email = $adminEmail; password = $adminPassword }
if ($r.Status -ne 200) { Write-Host "Không đăng nhập được admin (nhận $($r.Status)). Hãy chạy check_phase2.ps1 trước." -ForegroundColor Red; exit 1 }
$admin = @{ Authorization = "Bearer $($r.Json.access_token)" }

$custEmail = "khach$stamp@example.com"
$null = Call "POST" "$gw/auth/register" @{ email = $custEmail; password = "MatKhau12345"; full_name = "Khach Thu" }
$r = Call "POST" "$gw/auth/login" @{ email = $custEmail; password = "MatKhau12345" }
$customer = @{ Authorization = "Bearer $($r.Json.access_token)" }

Write-Host "`n== Xem công khai (không cần đăng nhập)"
$r = Call "GET" "$gw/restaurants"
Expect "danh sách nhà hàng trả 200 và có ít nhất 3 nhà hàng mẫu" (($r.Status -eq 200) -and ($r.Json.total -ge 3)) "(nhận $($r.Status), total=$($r.Json.total))"
$firstId = $r.Json.items[0].id

$r = Call "GET" "$gw/restaurants?page_size=2"
Expect "phân trang page_size=2 trả đúng 2 nhà hàng" (@($r.Json.items).Count -eq 2)

$r = Call "GET" "$gw/restaurants/$firstId"
Expect "xem chi tiết một nhà hàng" (($r.Status -eq 200) -and ($r.Json.id -eq $firstId))

$r = Call "GET" "$gw/restaurants/$firstId/menu"
$menu = @($r.Json)
Expect "thực đơn nhà hàng mẫu có đủ 5 món, giá là số nguyên dương" (($r.Status -eq 200) -and ($menu.Count -ge 5) -and (@($menu | Where-Object { $_.price -gt 0 }).Count -eq $menu.Count)) "(số món: $($menu.Count))"

$r = Call "GET" "$gw/restaurants/99999999"
Expect "nhà hàng không tồn tại bị 404 RESTAURANT_NOT_FOUND" (($r.Status -eq 404) -and ($r.Json.code -eq "RESTAURANT_NOT_FOUND")) "(nhận $($r.Status))"

Write-Host "`n== Quản trị nhà hàng"
$body = @{ name = "Quan Thu $stamp"; address = "1 Duong Thu, Quan 1"; phone = "0281234567" }
$r = Call "POST" "$gw/restaurants" $body
Expect "ẩn danh tạo nhà hàng bị 401" ($r.Status -eq 401) "(nhận $($r.Status))"
$r = Call "POST" "$gw/restaurants" $body $customer
Expect "customer tạo nhà hàng bị 403" ($r.Status -eq 403) "(nhận $($r.Status))"
$r = Call "POST" "$gw/restaurants" $body $admin
Expect "admin tạo nhà hàng thành công (201, mặc định đang hoạt động)" (($r.Status -eq 201) -and ($r.Json.is_active -eq $true)) "(nhận $($r.Status))"
$rid = $r.Json.id

$r = Call "POST" "$gw/restaurants" @{ name = ""; address = "x" } $admin
Expect "tên nhà hàng rỗng bị 422" ($r.Status -eq 422) "(nhận $($r.Status))"
$r = Call "POST" "$gw/restaurants" @{ name = "x"; address = "y"; phone = "abc" } $admin
Expect "số điện thoại sai định dạng bị 422" ($r.Status -eq 422) "(nhận $($r.Status))"

$r = Call "PUT" "$gw/restaurants/$rid" @{ name = "Quan Thu Doi Ten $stamp"; address = "2 Duong Thu"; phone = $null; is_active = $true } $admin
Expect "admin sửa nhà hàng (đổi tên, xóa số điện thoại)" (($r.Status -eq 200) -and ($r.Json.name -like "Quan Thu Doi Ten*") -and ($null -eq $r.Json.phone)) "(nhận $($r.Status))"
$r = Call "PUT" "$gw/restaurants/$rid" @{ name = "a"; address = "b" } $admin
Expect "PUT thiếu is_active bị 422 (tránh vô tình bật lại nhà hàng)" ($r.Status -eq 422) "(nhận $($r.Status))"

Write-Host "`n== Quản trị món"
$r = Call "POST" "$gw/restaurants/$rid/menu-items" @{ name = "Mon Thu"; price = 45000; description = "Mon de thu nghiem" } $admin
Expect "admin thêm món (201, mặc định còn hàng)" (($r.Status -eq 201) -and ($r.Json.price -eq 45000) -and ($r.Json.is_available -eq $true)) "(nhận $($r.Status))"
$itemId = $r.Json.id

foreach ($bad in @(0, -5, 12.5, "abc")) {
  $r = Call "POST" "$gw/restaurants/$rid/menu-items" @{ name = "Sai gia"; price = $bad } $admin
  Expect "giá không hợp lệ ($bad) bị 422" ($r.Status -eq 422) "(nhận $($r.Status))"
}
$r = Call "POST" "$gw/restaurants/99999999/menu-items" @{ name = "x"; price = 1000 } $admin
Expect "thêm món vào nhà hàng không tồn tại bị 404" ($r.Status -eq 404) "(nhận $($r.Status))"
$r = Call "POST" "$gw/restaurants/$rid/menu-items" @{ name = "x"; price = 1000 } $customer
Expect "customer thêm món bị 403" ($r.Status -eq 403) "(nhận $($r.Status))"

$r = Call "PUT" "$gw/menu-items/$itemId" @{ name = "Mon Thu Moi"; description = $null; price = 50000; is_available = $true } $admin
Expect "admin sửa món (đổi giá)" (($r.Status -eq 200) -and ($r.Json.price -eq 50000)) "(nhận $($r.Status))"

Write-Host "`n== Bật/tắt còn hàng"
$r = Call "PATCH" "$gw/menu-items/$itemId/availability" @{ is_available = $false } $customer
Expect "customer đổi trạng thái còn hàng bị 403" ($r.Status -eq 403) "(nhận $($r.Status))"
$r = Call "PATCH" "$gw/menu-items/$itemId/availability" @{ is_available = $false } $admin
Expect "admin tắt món" (($r.Status -eq 200) -and ($r.Json.is_available -eq $false)) "(nhận $($r.Status))"
$menu = @((Call "GET" "$gw/restaurants/$rid/menu").Json)
$thisItem = $menu | Where-Object { $_.id -eq $itemId }
Expect "thực đơn công khai vẫn hiện món tạm hết, kèm cờ is_available=false" (($menu.Count -eq 1) -and ($thisItem.is_available -eq $false))

Write-Host "`n== Tra cứu nội bộ cho Order (lookup)"
$lookupBody = @{ ids = @($itemId, 99999999) }
$r = Call "POST" "$rs/internal/menu-items/lookup" $lookupBody
Expect "gọi trực tiếp Restaurant không có khóa nội bộ bị 403" ($r.Status -eq 403) "(nhận $($r.Status))"
$r = Call "POST" "$rs/internal/menu-items/lookup" $lookupBody @{ "X-Internal-Key" = $internalKey }
Expect "lookup có khóa trả 200, đúng 1 món tìm thấy và 1 id thiếu" (($r.Status -eq 200) -and (@($r.Json.items).Count -eq 1) -and (@($r.Json.missing_ids) -contains 99999999)) "(nhận $($r.Status))"
Expect "lookup trả đúng giá và trạng thái tạm hết" (($r.Json.items[0].price -eq 50000) -and ($r.Json.items[0].is_available -eq $false) -and ($r.Json.items[0].restaurant_is_active -eq $true))
$r = Call "POST" "$gw/internal/menu-items/lookup" $lookupBody $admin
Expect "lookup qua Gateway bị 404 (kể cả admin)" ($r.Status -eq 404) "(nhận $($r.Status))"

Write-Host "`n== Nhà hàng ngừng hoạt động"
$r = Call "PUT" "$gw/restaurants/$rid" @{ name = "Quan Thu Ngung $stamp"; address = "2 Duong Thu"; phone = $null; is_active = $false } $admin
Expect "admin ngừng hoạt động nhà hàng" (($r.Status -eq 200) -and ($r.Json.is_active -eq $false)) "(nhận $($r.Status))"
Expect "ẩn danh không thấy nhà hàng đã ngừng (404)" ((Call "GET" "$gw/restaurants/$rid").Status -eq 404)
Expect "ẩn danh không thấy thực đơn của nhà hàng đã ngừng (404)" ((Call "GET" "$gw/restaurants/$rid/menu").Status -eq 404)
Expect "admin vẫn xem được nhà hàng đã ngừng (200)" ((Call "GET" "$gw/restaurants/$rid" $null $admin).Status -eq 200)

function Has-Id($resp, $id) { return (@($resp.Json.items | Where-Object { $_.id -eq $id }).Count -eq 1) }
Expect "danh sách công khai không chứa nhà hàng đã ngừng" (-not (Has-Id (Call "GET" "$gw/restaurants?page_size=100") $rid))
Expect "customer thêm include_inactive vẫn không thấy" (-not (Has-Id (Call "GET" "$gw/restaurants?include_inactive=true&page_size=100" $null $customer) $rid))
Expect "admin thêm include_inactive thì thấy" (Has-Id (Call "GET" "$gw/restaurants?include_inactive=true&page_size=100" $null $admin) $rid)

$r = Call "POST" "$rs/internal/menu-items/lookup" $lookupBody @{ "X-Internal-Key" = $internalKey }
Expect "lookup báo restaurant_is_active=false cho món của nhà hàng đã ngừng" ($r.Json.items[0].restaurant_is_active -eq $false)

Write-Host ""
if ($fail -eq 0) { Write-Host "Giai đoạn 3 ĐẠT." -ForegroundColor Green } else { Write-Host "$fail kiểm tra lỗi." -ForegroundColor Red; exit 1 }
