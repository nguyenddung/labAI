# Alert và Runbook

Mỗi alert phải dựa trên triệu chứng người dùng hoặc SLO, không dựa trực tiếp vào tên implementation nội bộ.
Các ngưỡng, cửa sổ đo và owner dưới đây là nguồn hướng dẫn vận hành cho
`config/alert_rules.yaml`. SLO tương ứng nằm trong `config/slo.yaml`.

## Alert 1

- Tên: `ChatLatencyP95SLOBreach`
- Severity: warning.
- SLI/SLO liên quan: `latency_p95_ms`, mục tiêu P95 <= 3000 ms.
- Điều kiện và thời gian duy trì: P95 > 3000 ms trong cửa sổ 5 phút, duy trì 5 phút.
- Ảnh hưởng tới người dùng: phản hồi chat chậm, tăng timeout và bỏ phiên.
- Ba bước kiểm tra đầu tiên:
  1. Xác nhận P95 và traffic trong cùng cửa sổ để loại trừ mẫu quá nhỏ.
  2. Mở các trace chậm nhất, so sánh thời gian từng span và ghi lại trace ID.
  3. Tìm log bằng correlation ID của trace, kiểm tra `feature`, `model`, `error_type` và thời điểm bắt đầu tăng latency.
- Mitigation tạm thời: giảm concurrency hoặc lưu lượng vào đường chậm, bỏ bước xử lý tùy chọn, hoặc chuyển sang model/route khỏe đã được phê duyệt.
- Owner: `ai-platform-oncall`.

## Alert 2

- Tên: `ChatErrorRateSLOBreach`
- Severity: critical.
- SLI/SLO liên quan: `error_rate_pct`, mục tiêu error rate <= 2%.
- Điều kiện và thời gian duy trì: error rate > 2% trong cửa sổ 5 phút, duy trì 5 phút.
- Ảnh hưởng tới người dùng: request chat thất bại hoặc không nhận được câu trả lời.
- Ba bước kiểm tra đầu tiên:
  1. So sánh số `request_failed` với `request_received` và breakdown theo `error_type`.
  2. Mở trace của loại lỗi chiếm ưu thế, xác định span lỗi và ghi lại trace ID.
  3. Đối chiếu correlation ID trong log để xác nhận model, feature và lỗi cụ thể trước khi kết luận.
- Mitigation tạm thời: rollback thay đổi gần nhất hoặc chuyển lưu lượng sang route/model khỏe; giảm tải nếu lỗi đi cùng saturation.
- Owner: `api-oncall`.

## Alert 3

- Tên: `ChatQualityScoreSLOBreach`
- Severity: warning.
- SLI/SLO liên quan: `quality_score_avg`, mục tiêu mean >= 0.75.
- Điều kiện và thời gian duy trì: mean < 0.75 trong cửa sổ 10 phút, duy trì 10 phút.
- Ảnh hưởng tới người dùng: câu trả lời kém liên quan hoặc không đáp ứng tiêu chí chất lượng proxy.
- Ba bước kiểm tra đầu tiên:
  1. Xác nhận sample size, mean quality và phân bố theo `prompt_version`, `model`, `feature`.
  2. So sánh trace giữa phiên bản prompt hiện tại và phiên bản tốt gần nhất với cùng loại input.
  3. Dùng correlation ID đối chiếu log và loại trừ lỗi/latency làm sai lệch quality proxy.
- Mitigation tạm thời: chuyển label prompt về phiên bản tốt gần nhất đã có trace chứng minh; theo dõi lại cửa sổ 10 phút sau rollback.
- Owner: `ai-quality-oncall`.

Mỗi lần xử lý phải lưu metric/cửa sổ vi phạm, trace ID và correlation ID thật vào báo cáo. Không kết luận chỉ từ tên alert.
