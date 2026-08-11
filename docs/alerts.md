# Hướng Dẫn Runbook Chi Tiết Cho Alert Rules

Mỗi alert dựa trên triệu chứng người dùng hoặc SLO, tuân thủ đúng định hướng Observability: `Metrics → Traces → Logs`.

---

## Alert 1: HighP95Latency

- **Tên:** HighP95Latency
- **Severity:** Critical
- **SLI/SLO liên quan:** `latency_p95_ms` <= 3000ms (SLO Target: 99.5%)
- **Điều kiện và thời gian duy trì:** `latency_p95_ms > 3000ms` duy trì trong 5 phút.
- **Ảnh hưởng tới người dùng:** Người dùng bị trải nghiệm phản hồi chậm, timeout hoặc giật lag khi truy vấn API AI.
- **Ba bước kiểm tra đầu tiên:**
  1. Mở Panel **Latency percentiles** trên Dashboard để xác định xu hướng p50 vs p95 vs p99.
  2. Mở **Langfuse Tracing** và lọc các trace có duration > 3000ms, xem span waterfall để khoanh vùng bottleneck (ví dụ: RAG retrieval hay LLM generation slow).
  3. Lọc log trong `data/logs.jsonl` theo `correlation_id` của trace bị chậm để xem chi tiết error/payload context.
- **Mitigation tạm thời:** Tắt incident/feature bị chậm nếu có hoặc bật cache cho RAG retrieval context.
- **Owner:** Dashboard, SLO & Alert Team

---

## Alert 2: HighErrorRate

- **Tên:** HighErrorRate
- **Severity:** Critical
- **SLI/SLO liên quan:** `error_rate_pct` <= 2% (SLO Target: 99.0%)
- **Điều kiện và thời gian duy trì:** `error_rate_pct > 2%` duy trì trong 5 phút.
- **Ảnh hưởng tới người dùng:** Các request bị trả về lỗi HTTP 500/HTTPException, dịch vụ AI bị gián đoạn.
- **Ba bước kiểm tra đầu tiên:**
  1. Kiểm tra Panel **Error rate and breakdown** trên Dashboard để xem phân bố `error_type`.
  2. Lọc log sự kiện `request_failed` trong `data/logs.jsonl` và kiểm tra trường `error_type` cũng như `payload.detail`.
  3. Tra cứu `correlation_id` của các request lỗi trên Langfuse Tracing để kiểm tra stack trace chi tiết.
- **Mitigation tạm thời:** Khởi động lại dịch vụ API hoặc fallback về model/prompt ổn định trước đó.
- **Owner:** Dashboard, SLO & Alert Team

---

## Alert 3: LowQualityScore

- **Tên:** LowQualityScore
- **Severity:** Warning
- **SLI/SLO liên quan:** `quality_score_avg` >= 0.75 (SLO Target: 95.0%)
- **Điều kiện và thời gian duy trì:** `quality_score_avg < 0.75` duy trì trong 15 phút.
- **Ảnh hưởng tới người dùng:** Chất lượng câu trả lời từ AI bị giảm sút (ví dụ: trả lời quá ngắn, không liên quan, hoặc bị che quá nhiều thông tin).
- **Ba bước kiểm tra đầu tiên:**
  1. Xem Panel **Quality proxy** trên Dashboard để kiểm tra chất lượng trung bình theo thời gian.
  2. Lọc các trace có `quality_score < 0.75` trên Langfuse để kiểm tra `prompt_version` và `prompt_label` đang chạy.
  3. So sánh câu trả lời của prompt version hiện tại với version trước đó để phát hiện thoái hóa chất lượng (regression).
- **Mitigation tạm thời:** Thực hiện **Rollback Prompt** về version/label ổn định trước đó trên Langfuse.
- **Owner:** Dashboard, SLO & Alert Team
