# Evidence — Day 22 Lab

Thư mục này chứa các bằng chứng được tạo từ lần chạy thật. Không dùng điểm số,
log hoặc ảnh mẫu. `src/03_ragas_evaluation.py` sẽ tự chèn phần phân tích V1/V2
vào cuối tệp này sau khi đánh giá xong.

## Checklist

- [ ] `01_langsmith_traces.png` — LangSmith hiển thị ít nhất 50 trace Bước 1.
- [ ] `02_prompt_hub.png` — Prompt Hub hiển thị cả V1 và V2.
- [ ] `02_ab_routing_log.txt` — đủ 50 query và có cả nhãn V1/V2.
- [ ] `03_ragas_scores.png` — ảnh bảng so sánh 4 metric.
- [x] `03_ragas_report.json` — bản sao báo cáo thật từ `data/`.
- [x] `04_pii_demo_log.txt` — 6 case, PII đã được che; raw PII mẫu không lưu vào log.
- [x] `04_json_demo_log.txt` — 5 case, gồm cả fallback JSON.

## URL nộp bài

- GitHub repository: _điền sau khi push public_
- LangSmith public project: _điền sau khi bật chia sẻ_

<!-- BEGIN GENERATED RAGAS ANALYSIS -->
## Phân tích RAGAS V1 và V2

- Số mẫu mỗi phiên bản: 50; tổng số câu trả lời được đánh giá: 100.
- Faithfulness: V1 = 0.9676, V2 = 0.9228.
- Số metric có điểm cao hơn: V1 = 2, V2 = 1; kết quả tổng quan: V1.
- V1 ưu tiên câu trả lời ngắn 2-4 câu. V2 yêu cầu cấu trúc Answer/Evidence/Confidence; cấu trúc này có thể tăng tính minh bạch nhưng cũng tạo thêm nội dung để evaluator kiểm tra.
- Các con số trên được sinh trực tiếp bởi `src/03_ragas_evaluation.py`, không phải dữ liệu mẫu.
<!-- END GENERATED RAGAS ANALYSIS -->
