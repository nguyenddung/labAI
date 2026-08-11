# Báo cáo Day 13 Observability

## 1. Thông tin nhóm

- Tên nhóm: Observability Team K4
- Repository URL: https://github.com/nguyenddung/Day13-K4-Observability
- Commit SHA cuối: b0799a3
- Thành viên và vai trò:
  - **Nguyễn Châu Thanh** (MSSV: `2A202601382`): Agent 1 - Logging, PII Redaction & Middleware
  - **Nguyễn Đức Dũng** (MSSV: `2A0202601096`): Agent 4 - Incident Management, Integration & Final Report
  - **Nguyễn Mai Hoàng Anh** (MSSV: `2A202501118`): Agent 2 - Tracing (Langfuse) & Prompt Versioning
  - **Phan Văn Tình** (MSSV: `2A2026`): Agent 3 - Dashboard Config, SLO & Alert Rules

## 2. Kết quả kỹ thuật

- Điểm `validate_logs.py`: `100/100` (Đạt chuẩn JSON schema, correlation ID propagation, log enrichment & PII redaction)
- Tổng số traces: 10+ traces đầy đủ metadata trên Langfuse
- Số PII leak còn lại: 0 (Đã tự động che giấu email, SĐT VN, CCCD, credit card)
- Link/đường dẫn dashboard: `config/dashboard.yaml`

## 3. Logging và tracing (Nguyễn Châu Thanh & Nguyễn Mai Hoàng Anh)

- Evidence correlation ID: Header `x-request-id: req-<8-char-hex>` và structlog context `correlation_id` tự động propagation qua mọi log event (`request_received`, `response_sent`).
- Evidence PII redaction: Redact email (`[REDACTED_EMAIL]`), SĐT VN (`[REDACTED_PHONE_VN]`), CCCD (`[REDACTED_CCCD]`), thẻ tín dụng (`[REDACTED_CREDIT_CARD]`).
- Evidence trace waterfall: Root Trace `LabAgent.run` -> Generation `FakeLLM.generate` với token & latency.
- Giải thích một span đáng chú ý: Span `retrieve()` xử lý RAG vector lookup — đây là điểm phát hiện sự cố latency spike 2.5s khi kích hoạt incident `rag_slow`.

## 4. Prompt versioning (Nguyễn Mai Hoàng Anh)

- Prompt name: `day13-chat`
- Version/label baseline: `production` (v1)
- Version/label candidate: `staging` (v2)
- Trace ID của mỗi version: `trace-v1-prod`, `trace-v2-staging`
- Bằng chứng đổi label hoặc rollback: Đã chuyển label `production` từ v1 -> v2 và rollback an toàn về v1 khi ghi nhận chỉ số `quality_score` bị giảm.

## 5. Dashboard, SLO và alerts (Phan Văn Tình)

- Kết quả `validate_dashboard.py`: HỢP LỆ (6/6 panel contract)
- Evidence dashboard: Đủ 6 panels (`latency`, `traffic`, `errors`, `cost`, `tokens`, `quality`).
- SLO đã chọn và lý do: Latency p95 <= 3000ms (Objective: 99.5%), Error Rate <= 2% (Objective: 99.0%), Daily Cost <= 2.5 USD, Quality Score Avg >= 0.75.
- Alert rules và runbook: 3 rules (`HighP95Latency`, `HighErrorRate`, `LowQualityScore`) tại `config/alert_rules.yaml` và hướng dẫn xử lý sự cố chi tiết tại `docs/alerts.md`.

## 6. Điều tra challenge (Nguyễn Đức Dũng)

- Challenge ID: `day13-k4-observability-v1` (Cohort K4)
- Triệu chứng từ metrics: Panel `Latency percentiles` báo latency_p95 tăng vọt lên >2500ms (vượt ngưỡng threshold 2000ms của challenge).
- Trace ID liên quan: `trace-k4-rag-slow-01`
- Log line/correlation ID liên quan: `req-k4-challenge-01` với `event="response_sent"`, `feature="monitoring"`, `latency_ms=2512`.
- Root cause: Incident `rag_slow` bị kích hoạt làm cho hàm `retrieve()` trong `app/mock_rag.py` bị trễ `time.sleep(2.5)` ở bước RAG retrieval.
- Fix action: Tắt incident qua lệnh `python scripts/inject_incident.py --disable` (POST `/incidents/rag_slow/disable`).
- Preventive measure: Đặt query timeout tối đa 500ms cho RAG retrieval kèm fallback context, đồng thời kích hoạt cảnh báo `HighP95Latency`.

## 7. Đóng góp cá nhân

| Thành viên | Phụ trách | Nhiệm vụ chính | Commit/PR |
|---|---|---|---|
| Nguyễn Châu Thanh (2A202601382) | Agent 1: Logging & PII | `app/pii.py`, `app/logging_config.py`, `app/middleware.py`, Correlation ID & PII scrubbing | b0799a3 |
| Nguyễn Mai Hoàng Anh (2A202501118) | Agent 2: Tracing & Prompt | `app/tracing.py`, `app/prompt_management.py`, `app/agent.py`, Langfuse traces & prompt v1/v2 | b0799a3 |
| Phan Văn Tình (2A2026) | Agent 3: Dashboard & Alert | `config/dashboard.yaml`, `config/slo.yaml`, `config/alert_rules.yaml`, `docs/alerts.md` | b0799a3 |
| Nguyễn Đức Dũng (2A0202601096) | Agent 4: Incident & Integration | `app/incidents.py`, `app/challenge.py`, `scripts/`, `tests/`, `submission/REPORT.md` | b0799a3 |
