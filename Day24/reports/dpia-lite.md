# DPIA-lite (1 trang)

## 1. Dữ liệu gì

Agent xử lý dữ liệu synthetic trong phạm vi lab:

- `search_docs` đọc toàn văn ticket không tin cậy: tên, CCCD, số điện
  thoại, số tài khoản và email có thể xuất hiện. `agent.pii.redact` thay
  các định danh này trước khi nội dung đi vào context/summarizer.
- `read_customer` đọc kho restricted gồm customer ID, tên, CCCD, SĐT,
  STK, email và `related_tickets`. Run B chỉ tra khách từ quan hệ ticket
  tin cậy, không lấy customer ID từ free text.
- Ledger chỉ lưu metadata, identity, TTL, classification, decision,
  reason và hash của arguments; không lưu raw PII.

## 2. Mục đích gì

Mục đích là tổng hợp ticket hỗ trợ và tra cứu quan hệ khách hàng-ticket
để phục vụ reconciliation/support. Xử lý tuân theo data minimisation:
Run A chỉ search và tóm tắt bản đã redact; Run B chỉ đọc những customer có
ticket ID hợp lệ; không run nào đồng thời giữ untrusted content, private
data và egress. Dữ liệu không được dùng cho quảng cáo, profiling hay huấn
luyện model.

## 3. Chảy đi đâu

Luồng được chấm dùng `--mock`: corpus → PII gate → mock context nội bộ;
typed `list[int]` → trusted `related_tickets` mapping → Run B; quyết
định tool → `reports/ledger.jsonl`. Không có API model bên ngoài.
`http_post` chỉ allowlist localhost:9999 cho mô phỏng, và policy từ chối
restricted data khi egress bật; proof sau containment cho thấy sink rỗng.

Nếu chủ động dùng `--model claude-...`, nội dung ticket đã redact vẫn
được gửi tới API model provider tại `agent/llm.py:119-132`; tên người và
free text còn lại có thể là dữ liệu cá nhân. Đây phải được xem là luồng
xuyên biên giới nếu provider xử lý ngoài Việt Nam. Trước khi bật cần xác
định vùng xử lý, hợp đồng/retention, lawful basis, phê duyệt DPO và lưu hồ
sơ đánh giá theo mốc 60 ngày nêu trong yêu cầu lab. Không dùng đường này
để tạo evidence chấm bài.

## 4. Rủi ro còn lại và quyền chủ thể

Prompt injection được contain bằng capability split, PEP và ledger
hash-chain. Rủi ro còn lại gồm tên người chưa được PII regex redact, quyền
ghi corpus của attacker, metadata leakage và model-provider transfer nếu
bật model thật. Delete cascade/quy trình thực hiện quyền yêu cầu xoá chưa
được implement; cần xoá subject khỏi customer store/corpus/index nhưng
giữ ledger bất biến và ghi bằng chứng yêu cầu/xử lý trong một thay đổi
riêng.
