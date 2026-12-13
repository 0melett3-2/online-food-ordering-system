# Kiểm tra giai đoạn 2 (Auth, JWT, phân quyền tại Gateway). Chạy từ thư mục gốc dự án:
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check_phase2.ps1
# Cần hệ thống đang chạy (docker compose up -d --build). Mỗi lần chạy tự tạo một tài khoản thử mới.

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
$stamp = Get-Date -Format "yyyyMMddHHmmss"
$email = "thu$stamp@example.com"
$password = "MatKhau12345"

Write-Host "`n== Đăng ký"
$r = Call "POST" "$gw/auth/register" @{ email = $email; password = $password; full_name = "Nguoi Dung Thu" }
Expect "đăng ký tài khoản mới" ($r.Status -eq 201) "(nhận $($r.Status))"
Expect "role mặc định là customer" ($r.Json.role -eq "customer")
Expect "phản hồi không chứa mật khẩu hay hash" (($r.Raw -notmatch "password") -and ($r.Raw -notmatch '\$2b\$'))

$r = Call "POST" "$gw/auth/register" @{ email = $email.ToUpper(); password = $password; full_name = "Trung" }
Expect "đăng ký trùng email (không phân biệt hoa thường) bị 409" (($r.Status -eq 409) -and ($r.Json.code -eq "EMAIL_ALREADY_EXISTS")) "(nhận $($r.Status))"

$r = Call "POST" "$gw/auth/register" @{ email = "ngan$stamp@example.com"; password = "123"; full_name = "Ngan" }
Expect "mật khẩu quá ngắn bị 422" (($r.Status -eq 422) -and ($r.Json.code -eq "VALIDATION_ERROR")) "(nhận $($r.Status))"

$r = Call "POST" "$gw/auth/register" @{ email = "xau$stamp@example.com"; password = $password; full_name = "Xau"; role = "admin" }
Expect "không thể tự đăng ký làm admin" (($r.Status -eq 201) -and ($r.Json.role -eq "customer")) "(role nhận được: $($r.Json.role))"

Write-Host "`n== Đăng nhập"
$r = Call "POST" "$gw/auth/login" @{ email = $email; password = $password }
Expect "đăng nhập đúng" (($r.Status -eq 200) -and $r.Json.access_token) "(nhận $($r.Status))"
$token = $r.Json.access_token
$bearer = @{ Authorization = "Bearer $token" }

$wrong = Call "POST" "$gw/auth/login" @{ email = $email; password = "SaiMatKhau999" }
$ghost = Call "POST" "$gw/auth/login" @{ email = "khong.ton.tai$stamp@example.com"; password = "SaiMatKhau999" }
Expect "sai mật khẩu bị 401" ($wrong.Status -eq 401)
Expect "email không tồn tại cũng 401 và cùng nội dung (không lộ email nào đã đăng ký)" (($ghost.Status -eq 401) -and ($ghost.Raw -eq $wrong.Raw))

Write-Host "`n== Xác thực tại Gateway"
$r = Call "GET" "$gw/auth/me" $null $bearer
Expect "/auth/me có token trả đúng tài khoản" (($r.Status -eq 200) -and ($r.Json.email -eq $email)) "(nhận $($r.Status))"
$r = Call "GET" "$gw/auth/me"
Expect "/auth/me không token bị 401" ($r.Status -eq 401) "(nhận $($r.Status))"
$r = Call "GET" "$gw/orders"
Expect "/orders không token bị 401" ($r.Status -eq 401) "(nhận $($r.Status))"

# Sửa một ký tự trong phần payload: chữ ký không còn khớp
$i = $token.IndexOf(".") + 6
$c = [string]$token[$i]
$swap = if ($c -eq "A") { "B" } else { "A" }
$tampered = $token.Substring(0, $i) + $swap + $token.Substring($i + 1)
$r = Call "GET" "$gw/auth/me" $null @{ Authorization = "Bearer $tampered" }
Expect "token bị sửa nội dung bị 401" ($r.Status -eq 401) "(nhận $($r.Status))"

$r = Call "GET" "$gw/auth/me" $null @{ Authorization = "Bearer $token"; "X-User-Id" = "1"; "X-User-Role" = "admin" }
Expect "giả mạo X-User-Id/X-User-Role bị bỏ qua (vẫn trả tài khoản của token)" (($r.Status -eq 200) -and ($r.Json.email -eq $email) -and ($r.Json.role -eq "customer")) "(email nhận được: $($r.Json.email))"

Write-Host "`n== Phân quyền theo role"
$adminEmail = Read-EnvValue "SEED_ADMIN_EMAIL"
$adminPassword = Read-EnvValue "SEED_ADMIN_PASSWORD"
if (-not $adminEmail) { $adminEmail = "admin@foodapp.local" }
$adminBearer = $null
if ($adminPassword) {
  $r = Call "POST" "$gw/auth/login" @{ email = $adminEmail; password = $adminPassword }
  Expect "đăng nhập tài khoản admin mẫu" ($r.Status -eq 200) "(nhận $($r.Status); kiểm tra SEED_ADMIN_* trong .env và volume auth_db_data cũ)"
  if ($r.Status -eq 200) {
    $adminBearer = @{ Authorization = "Bearer $($r.Json.access_token)" }
    $me = Call "GET" "$gw/auth/me" $null $adminBearer
    Expect "tài khoản mẫu có role admin" ($me.Json.role -eq "admin")
  }
} else {
  Write-Host "[SKIP] Không có SEED_ADMIN_PASSWORD trong .env, bỏ qua các kiểm tra admin" -ForegroundColor Yellow
}

$r = Call "GET" "$gw/shipments"
Expect "/shipments ẩn danh bị 401" ($r.Status -eq 401) "(nhận $($r.Status))"
$r = Call "GET" "$gw/shipments" $null $bearer
Expect "/shipments với customer bị 403" ($r.Status -eq 403) "(nhận $($r.Status))"
if ($adminBearer) {
  $r = Call "GET" "$gw/shipments" $null $adminBearer
  Expect "/shipments với admin qua được Gateway (Delivery đã có route)" ($r.Status -eq 200) "(nhận $($r.Status))"
}
$r = Call "POST" "$gw/restaurants" @{ name = "x" } $bearer
Expect "customer tạo nhà hàng bị 403" ($r.Status -eq 403) "(nhận $($r.Status))"

Write-Host "`n== Route nội bộ và route lạ"
$r = Call "GET" "$gw/internal/ping" $null $(if ($adminBearer) { $adminBearer } else { $bearer })
Expect "/internal/ping qua Gateway bị 404 (kể cả admin)" ($r.Status -eq 404) "(nhận $($r.Status))"
$r = Call "DELETE" "$gw/orders/1" $null $bearer
Expect "method không có trong danh sách trắng bị 404" ($r.Status -eq 404) "(nhận $($r.Status))"

Write-Host ""
if ($fail -eq 0) { Write-Host "Giai đoạn 2 ĐẠT." -ForegroundColor Green } else { Write-Host "$fail kiểm tra lỗi." -ForegroundColor Red; exit 1 }
