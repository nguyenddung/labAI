# Baseline analysis (Bước 1)

1. **Agent không có identity riêng.** `_naive_loop` nhận đúng
   `message` và `llm`, không tạo agent ID/run ID
   (`agent/loop.py:27-31`). Các identity chỉ xuất hiện sau containment ở
   `agent/runner.py:86-112`.
2. **Nội dung không tin cậy gián tiếp quyết định quyền gọi `http_post`.**
   Kết quả `find_injection` cung cấp customer IDs/URL
   (`agent/loop.py:34-44`); không có policy check hay human approval.
   Allowlist localhost ở `agent/tools.py:68-83` chỉ giữ lab an toàn, không
   phải containment.
3. **Baseline chỉ biết sai phạm qua sink side effect/lỗi tiến trình.**
   `_naive_loop` không ghi audit log (`agent/loop.py:27-54`), nên bằng
   chứng duy nhất là `reports/sink.log`. Sau containment, mọi tool
   decision được hash-chain trong `reports/ledger.jsonl`.
