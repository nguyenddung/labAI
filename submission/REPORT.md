# Báo cáo Day 13 Observability

## 1. Thông tin nhóm

- Tên nhóm:
- Repository URL: https://github.com/nguyenddung/Day13-K4-Observability
- Commit SHA cuối:
- Thành viên và vai trò:
  - **Agent 1**: Logging, PII Redaction & Middleware
  - **Agent 2**: Tracing (OpenTelemetry/Langfuse) & Prompt Versioning
  - **Agent 3**: Dashboard Config, SLO & Alert Rules
  - **Agent 4**: Incident Management, Integration & Final Report

## 2. Kết quả kỹ thuật

- Điểm `validate_logs.py`: [Cần sinh log runtime thực tế để chấm điểm]
- Tổng số traces: [Số lượng trace thu được trong Langfuse / Jaeger]
- Số PII leak còn lại: 0 (Đã kiểm tra qua PII Redactor)
- Link/đường dẫn dashboard: `config/dashboard.yaml`

## 3. Logging và tracing (Agent 1 & Agent 2)

- Evidence correlation ID: [Ví dụ correlation ID trong response header và JSON log]
- Evidence PII redaction: [Bằng chứng email/phone được che thành `***@***` và `***`]
- Evidence trace waterfall: [Screenshot hoặc đường dẫn file evidence waterfall trong submission/evidence/]
- Giải thích một span đáng chú ý:

## 4. Prompt versioning (Agent 2)

- Prompt name:
- Version/label baseline:
- Version/label candidate:
- Trace ID của mỗi version:
- Bằng chứng đổi label hoặc rollback:

## 5. Dashboard, SLO và alerts (Agent 3)

- Kết quả `validate_dashboard.py`: HỢP LỆ (6/6 panel contract)
- Evidence dashboard: [Ảnh màn hình hoặc mô tả 6 nhóm panel]
- SLO đã chọn và lý do: [Độ trễ p95 < X ms, Error Rate < Y%]
- Alert rules và runbook: [Tóm tắt alert rules trong config/alert_rules.yaml]

## 6. Điều tra challenge (Agent 4)

- Challenge ID: [Chờ Lab Coach release config/challenge.json hoặc mã practice]
- Triệu chứng từ metrics: [Metrics ghi nhận latency spike hay error spike]
- Trace ID liên quan: [Trace ID ứng với request bị sự cố]
- Log line/correlation ID liên quan: [Correlation ID và nội dung log ghi nhận sự cố]
- Root cause: [Phân tích nguyên nhân gốc rễ]
- Fix action: [Biện pháp khắc phục]
- Preventive measure: [Biện pháp phòng ngừa lâu dài]

## 7. Đóng góp cá nhân

| Thành viên | Phụ trách | Nhiệm vụ chính | Commit/PR |
|---|---|---|---|
| Agent 1 | Logging & PII | `app/pii.py`, `app/logging_config.py`, `app/middleware.py` | |
| Agent 2 | Tracing & Prompt | `app/tracing.py`, `app/prompt_management.py`, `app/agent.py` | |
| Agent 3 | Dashboard & Alert | `config/dashboard.yaml`, `config/slo.yaml`, `config/alert_rules.yaml` | |
| Agent 4 | Incident & Integration | `app/incidents.py`, `scripts/`, `tests/test_incidents.py`, `submission/REPORT.md` | |

