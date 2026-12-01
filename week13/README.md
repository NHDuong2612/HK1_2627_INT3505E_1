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
