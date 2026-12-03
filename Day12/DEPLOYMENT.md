# Thông Tin Deploy — Checkpoint 5

> Điền file này sau khi deploy xong. `pytest tests/test_cp5.py` đọc file này
> để tìm địa chỉ service của bạn và gọi thử.
>
> **Chỉ ghi TÊN biến môi trường, tuyệt đối không dán giá trị token vào đây.**
> Repo này công khai — dán token vào là mất token.

## Thông Tin Học Viên

| Mục | Nội dung |
|-----|----------|
| Họ và tên | Nguyễn Đức Dũng |
| Mã học viên | 2A202601096 |
| Repo | https://github.com/nguyenddung/K4-DAY12-2A202601096-NguyenDucDung |

## Service

| Mục | Nội dung |
|-----|----------|
| Public URL | Chưa được cấp — workflow chưa có credential Railway |
| Platform | Railway (đang chờ tạo project/credential) |
| Ngày kiểm tra | 2026-08-10 |

## Biến Môi Trường Đã Set Trên Cloud

Ghi tên biến và **nguồn giá trị**, không ghi giá trị:

| Biến | Đã set | Ghi chú |
|------|--------|---------|
| `PORT` | ⏳ | Railway sẽ tự gán khi service được tạo |
| `API_TOKEN` | ⏳ | cần đặt trong dashboard, không nằm trong repo |
| `REDIS_URL` | ⏳ | cần lấy từ Redis add-on của Railway |
| `BUCKET_CAPACITY` | ⏳ | giá trị dự kiến: 10 |
| `REFILL_PER_MINUTE` | ⏳ | giá trị dự kiến: 10 |
| `DAILY_BUDGET_USD` | ⏳ | giá trị dự kiến: 1.0 |
| `LOG_LEVEL` | ⏳ | giá trị dự kiến: INFO |

## Lệnh Kiểm Tra

Thay `<URL>` bằng Public URL ở trên:

```bash
# 1. Liveness — mong đợi 200 {"status":"ok"}
curl -i <URL>/healthz

# 2. Readiness — mong đợi 200 {"status":"ready"} (đã nối được Redis)
curl -i <URL>/readyz

# 3. Không có token — mong đợi 401 kèm header WWW-Authenticate
curl -i -X POST <URL>/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Hello"}'

# 4. Có token — mong đợi 200 kèm câu trả lời
curl -i -X POST <URL>/chat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $API_TOKEN" \
  -H "X-Client-Id: sv-test" \
  -d '{"message":"Deploy là gì?"}'

# 5. Rate limit — gọi 15 lần, những lần cuối phải trả 429
for i in $(seq 1 15); do
  curl -s -o /dev/null -w "%{http_code} " -X POST <URL>/chat \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer $API_TOKEN" \
    -H "X-Client-Id: sv-test" \
    -d '{"message":"test"}'
done; echo
```

## Kết Quả Chạy Thật

Dán output của các lệnh trên vào đây:

```text
GitHub Actions run 31368007108:
- Test CP1-CP4: passed
- Build single-stage image: passed (1.17 GB)
- Build multi-stage image: passed (183 MB)
- Deploy: skipped — RAILWAY_TOKEN is not configured
```

## Ảnh Chụp Màn Hình

Đặt ảnh trong thư mục `screenshots/`:

- `screenshots/dashboard.png` — trang quản lý service trên platform
- `screenshots/healthz.png` — kết quả gọi `/healthz` từ trình duyệt hoặc curl

---

## Nếu Dùng Phương Án Dự Phòng

Không đăng ký được tài khoản cloud? Vẫn nộp được bài, nhưng CP5 tối đa 60% điểm:

1. Đặt `LOCAL_FALLBACK=true` trong `.env`
2. Chạy `docker compose up -d` rồi kiểm tra `docker compose ps`
3. Chụp màn hình vào `screenshots/`
4. Chạy `pytest tests/test_cp5.py -v` — bộ test sẽ tự chuyển sang kiểm tra
   `http://localhost:8000`
5. Ghi rõ lý do không deploy được vào phần dưới đây:

```text
Chưa thể dùng phương án dự phòng trên máy hiện tại vì Docker CLI/daemon chưa
được cài. Không tạo screenshot giả và không ghi một Public URL chưa tồn tại.
```
