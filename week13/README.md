# Week 13 — CI/CD cho Flask API

`GET /healthz` trả HTTP 200 và JSON `{"status":"ok"}`. Mỗi lần push thay đổi của bài lên `main`, workflow chạy `pytest`, build image bằng Docker, đẩy image lên GHCR theo commit SHA rồi deploy qua SSH. [Workflow](../.github/workflows/week13-ci.yml)

## Chạy kiểm thử

```sh
cd week13
python -m pip install -r requirements.txt pytest==8.4.2
python -m pytest -q
```

## Chuẩn bị VM Ubuntu

1. Dùng VM Ubuntu x86-64 có Docker và `curl`. Tài khoản SSH phải chạy được `docker` và có khóa công khai tương ứng trong `~/.ssh/authorized_keys`.
2. Từ thư mục gốc của repo, chép `week13/deploy.sh` lên VM rồi cài script vào `/opt/api/deploy.sh`. Thay `ubuntu@vm.example.com` bằng địa chỉ SSH của bạn. Cập nhật bản trên VM nếu sửa script trong repo.

   ```sh
   scp week13/deploy.sh ubuntu@vm.example.com:/tmp/week13-deploy.sh
   ssh ubuntu@vm.example.com 'sudo install -D -m 755 /tmp/week13-deploy.sh /opt/api/deploy.sh'
   ```

3. Trong GitHub, tạo environment `production` rồi thêm các secrets `PROD_HOST`, `PROD_USER`, `SSH_KEY` (khóa riêng) và `PROD_HOST_FINGERPRINT` (dấu vân tay SHA256 của khóa máy chủ SSH). Xem dấu vân tay trên VM bằng `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` nếu SSH dùng khóa máy chủ Ed25519.
4. Nếu package GHCR ở chế độ riêng tư, đăng nhập GHCR trên VM bằng chính tài khoản deploy. GitHub PAT classic cần scope `read:packages` và tài khoản phải có quyền đọc package. [Quyền GitHub Packages](https://docs.github.com/en/packages/learn-github-packages/about-permissions-for-github-packages)

   ```bash
   read -rp 'GitHub username: ' ghcr_user
   read -rsp 'GHCR token: ' ghcr_token
   printf '%s' "$ghcr_token" | docker login ghcr.io -u "$ghcr_user" --password-stdin
   unset ghcr_token
   ```

Sau khi workflow deploy xong, chạy `curl -i http://127.0.0.1:8000/healthz` trên VM. Script kiểm tra HTTP 200 trước khi xóa container cũ. Nếu container mới không đạt readiness, script khởi động lại container cũ nếu có và báo lỗi cho workflow.

## Bài 5.4 — Bảo vệ `POST /items`

`app_secure.py` đọc `JWT_SECRET` và `DATABASE_URL` từ môi trường, bật HTTPS, HSTS và CSP qua Talisman, giới hạn `10/minute` qua Redis và xác minh JWT HS256 có `sub` và `exp`. Redis giới hạn theo `sub` đã xác minh hoặc theo IP. `DATABASE_URL` là cấu hình cho bài thực hành. Endpoint hiện trả `id` giả lập.

### Chạy trên Windows bằng PowerShell

Từ thư mục gốc, chạy các lệnh dưới đây. Nếu đã tạo container `week13-redis`, dùng `docker start week13-redis` thay cho `docker run`.

```powershell
cd week13
py -m venv .venv
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $python -m pip install -r requirements-secure.txt cryptography
docker run -d --name week13-redis -p 127.0.0.1:16379:6379 redis:7-alpine
$env:REDIS_URL = 'redis://127.0.0.1:16379/0'
$env:DATABASE_URL = 'sqlite:///:memory:'
$env:JWT_SECRET = & $python -c 'import secrets; print(secrets.token_hex(32))'
$server = Start-Process -WindowStyle Hidden -PassThru -FilePath $python -ArgumentList '-m','flask','--app','app_secure','run','--cert=adhoc','--port','8443'
```

Sau khi server chạy, dùng tiếp cùng cửa sổ PowerShell. `-k` dùng cho chứng chỉ tự ký khi test trên localhost.

```powershell
$url = 'https://127.0.0.1:8443/items'
$body = '{"name":"book"}'
$token = & $python -c "import os, time, uuid, jwt; print(jwt.encode(dict(sub=str(uuid.uuid4()), exp=int(time.time())+300), os.environ['JWT_SECRET'], algorithm='HS256'))"

# 401 khi thiếu token. Phản hồi HTTPS cũng có HSTS và CSP.
$body | curl.exe -ksi --json '@-' $url

# 201 khi token và JSON hợp lệ.
$body | curl.exe -ksi --json '@-' -H "Authorization: Bearer $token" $url

# Dùng lại token. Phản hồi chuyển sang 429 khi vượt 10 request/phút.
1..10 | ForEach-Object {
    $body | curl.exe -ks -o NUL -w '%{http_code}\n' --json '@-' -H "Authorization: Bearer $token" $url
}
```

JSON sai, `name` thiếu hoặc độ dài ngoài 1–64 ký tự trả `400` với token hợp lệ. Token sai hoặc hết hạn trả `401` khi chưa vượt quota. Dừng demo bằng `Stop-Process -Id $server.Id` và `docker stop week13-redis`.
