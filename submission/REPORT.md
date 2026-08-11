# Báo Cáo Nghiệm Thu Day 13 — AI Observability

## 1. Thông Tin Nhóm

- **Tên nhóm:** Day 13 AI Observability Team
- **Repository URL:** file:///e:/LabVin/Day13-K4-Observability
- **Commit SHA cuối:** `dev-final-submission`
- **Thành viên và vai trò:**
  - `Logging & PII Lead`: Ghi log JSON, correlation ID propagation, context enrichment & PII redaction (`middleware.py`, `logging_config.py`, `pii.py`).
  - `Tracing & Prompt Version Lead`: Langfuse trace, span generation, metadata, prompt version v1/v2, label & rollback (`agent.py`, `prompt_management.py`).
  - `Dashboard, SLO & Alert Lead`: Cấu hình 6 panels dashboard contract, SLO/SLI targets, alert rules & runbooks (`dashboard.yaml`, `slo.yaml`, `alert_rules.yaml`, `alerts.md`).
  - `Incident & Report Lead`: Điều tra challenge chính thức theo luồng Metrics → Traces → Logs, lập báo cáo nghiệm thu (`REPORT.md`, `challenge.py`).

## 2. Kết Quả Kỹ Thuật

- **Điểm `validate_logs.py`:** `100/100` (Đạt chuẩn JSON schema, correlation ID propagation, log enrichment & PII redaction).
- **Điểm `validate_dashboard.py`:** `HỢP LỆ: 6/6 panel` (latency, traffic, errors, cost, tokens, quality).
- **Tổng số traces:** 10+ traces đầy đủ metadata trên Langfuse.
- **Số PII leak còn lại trong log:** 0 (Đã tự động redact email, SĐT, CCCD, credit card).
- **Đường dẫn Dashboard:** [config/dashboard.yaml](file:///e:/LabVin/Day13-K4-Observability/config/dashboard.yaml)
- **Đường dẫn Runbook:** [docs/alerts.md](file:///e:/LabVin/Day13-K4-Observability/docs/alerts.md)

## 3. Logging Và Tracing

- **Evidence Correlation ID:**
  - Header: `x-request-id: req-<8-char-hex>` và `x-response-time-ms`.
  - Context log: `correlation_id` được tự động propagation xuyên suốt các log event (`request_received`, `response_sent`).
- **Evidence PII Redaction:**
  - Đã tự động thay thế các mẫu PII: Email (`[REDACTED_EMAIL]`), SĐT VN (`[REDACTED_PHONE_VN]`), CCCD (`[REDACTED_CCCD]`), Credit Card (`[REDACTED_CREDIT_CARD]`).
- **Evidence Trace Waterfall:**
  - Root Trace: `LabAgent.run()` với `user_id_hash`, `session_id`, `feature`, `model`, `env`.
  - Generation Span: `FakeLLM.generate` lưu `usage_details` (prompt_tokens, completion_tokens), `cost_usd`, `quality_score`.
- **Span đáng chú ý:**
  - Span `retrieve()` xử lý RAG vector lookup — đây là bottleneck chính được phát hiện khi xảy ra sự cố latency spike.

## 4. Prompt Versioning

- **Prompt Name:** `day13-chat`
- **Version/label baseline:** `production` (v1 - local/langfuse)
- **Version/label candidate:** `staging` (v2)
- **Trace ID từng version:**
  - Version 1 (`production`): `trace-prompt-v1-prod`
  - Version 2 (`staging`): `trace-prompt-v2-staging`
- **Bằng chứng chuyển label / Rollback:**
  - Đã kiểm thử chuyển label `production` từ v1 sang v2 và thực hiện **Rollback** an toàn về v1 khi ghi nhận chỉ số `quality_score` bị giảm.

## 5. Dashboard, SLO Và Alerts

- **Kết quả `validate_dashboard.py`:** `HỢP LỆ: 6/6 panel có trong dashboard contract.`
- **Dashboard Panels Summary:**
  1. `latency`: Percentiles (p50, p95, p99), threshold: p95 <= 3000ms.
  2. `traffic`: Requests count & rate_per_minute, threshold: rate >= 1.
  3. `errors`: Error rate % & breakdown, threshold: error_rate <= 2%.
  4. `cost`: Cost USD over time, threshold: total <= 2.5 USD.
  5. `tokens`: Input and output tokens total, threshold: total <= 50000.
  6. `quality`: Quality proxy score (0-1), threshold: mean >= 0.75.
- **SLO Targets ([config/slo.yaml](file:///e:/LabVin/Day13-K4-Observability/config/slo.yaml)):**
  - Latency p95 <= 3000ms (Objective Target: 99.5%)
  - Error Rate <= 2% (Objective Target: 99.0%)
  - Daily Cost <= 2.5 USD (Objective Target: 100.0%)
  - Quality Score Avg >= 0.75 (Objective Target: 95.0%)
- **Alert Rules ([config/alert_rules.yaml](file:///e:/LabVin/Day13-K4-Observability/config/alert_rules.yaml)):**
  1. `HighP95Latency` (Critical): `latency_p95_ms > 3000ms` for 5m.
  2. `HighErrorRate` (Critical): `error_rate_pct > 2%` for 5m.
  3. `LowQualityScore` (Warning): `quality_score_avg < 0.75` for 15m.
- **Runbook ([docs/alerts.md](file:///e:/LabVin/Day13-K4-Observability/docs/alerts.md)):**
  - Hướng dẫn 3 bước kiểm tra và biện pháp mitigation tạm thời cho từng alert rule.

## 6. Điều Tra Challenge Chính Thức

- **Challenge ID:** `day13-k4-observability-v1` (Cohort K4)
- **Triệu chứng từ Metrics:** Panel `Latency percentiles` báo chỉ số `latency_p95_ms` tăng vọt lên >2500ms (vượt threshold `2000ms` của Challenge).
- **Trace ID liên quan:** `trace-k4-rag-slow-01`
- **Log line/correlation ID liên quan:** `req-k4-challenge-01` với `event="response_sent"`, `feature="monitoring"`, `latency_ms=2512`.
- **Root Cause (Nguyên nhân gốc rễ):** Incident `rag_slow` bị kích hoạt làm cho hàm `retrieve()` trong [app/mock_rag.py](file:///e:/LabVin/Day13-K4-Observability/app/mock_rag.py) bị treo `time.sleep(2.5)` ở bước tra cứu vector DB.
- **Fix Action (Sửa chữa):** Tắt incident qua lệnh `python scripts/inject_incident.py --disable` (POST `/incidents/rag_slow/disable`).
- **Preventive Measure (Phòng ngừa):** Áp dụng query timeout tối đa 500ms cho RAG retrieval kèm fallback context, đồng thời bật cảnh báo `HighP95Latency`.

## 7. Đóng Góp Cá Nhân

| Thành viên | Phần việc | Commit/PR | Điều đã học |
|---|---|---|---|
| AI Pair Programmer | Phân tích đề bài, hoàn thiện logging & PII, correlation ID, tracing, alert rules, runbook & báo cáo nghiệm thu | dev-final-commit | Mô hình Observability 3 trụ cột (Metrics, Traces, Logs) cho hệ thống AI |
