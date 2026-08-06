# Báo cáo vai trò thành viên — Phan Văn Tình

## 1. Thông tin cá nhân

| Thông tin | Nội dung |
| --- | --- |
| Họ và tên | Phan Văn Tình |
| MSSV | 2A202601430 |
| Khóa/Lớp | K4 |
| Tên nhóm | K4 |
| Vai trò chính | Observability owner |
| Repository | https://github.com/nguyenddung/Day10_2A202601096_NguyenDucDung |
| Ngày hoàn thành báo cáo | 2026-08-06 |

## 2. Vai trò và phạm vi công việc

### Phần việc sở hữu

| Phần việc | File/hàm | Input | Output/artifact | Trạng thái |
| --- | --- | --- | --- | --- |
| Data-quality checks | `evaluate_dataframe_quality`, `run_data_quality_checks` | Clean dataframe | `data/quality/baseline_quality.json` | Hoàn thành cho baseline |
| Freshness monitoring | `build_freshness_report` | Cột `published` | `data/quality/baseline_freshness.json` | Hoàn thành cho baseline |
| Baseline report | `generate_phase1_report` | Source summary, metrics, quality, freshness | `data/reports/phase1_report.md` | Hoàn thành |
| Comparison reporting contract | `generate_corruption_report` | Ba bộ metrics và post-state signals | Markdown comparison | Có hàm; flow chưa gọi và chưa có input đầy đủ |

### Việc hỗ trợ ngoài phạm vi chính

| Công việc | Phối hợp với | Kết quả và bằng chứng |
| --- | --- | --- |
| Review clean schema | Data model owner | Xác nhận đủ 5 required columns và 0 embedding text trống |
| Audit corruption comparison | Integration owner | Phát hiện scorer/version khác baseline và thiếu post-state freshness/metrics |
| Diễn giải cảnh báo ngày | Source owner | Xác định 3 future dates là nguyên nhân freshness `warning` |

## 3. Kết quả theo vai trò

| Kết quả | File | Artifact/metric | Cách xác minh |
| --- | --- | --- | --- |
| Đánh giá bốn nhóm tín hiệu quality | `quality.py` | Completeness, uniqueness, validity, corruption indicators | `baseline_quality.json` |
| Baseline vượt ngưỡng quality | `quality.py` | Score 0.9218, status `pass` | Đọc artifact/report |
| Không che giấu vấn đề summary/date | `quality.py` | 68 summary trống, 10 invalid dates, 3 future dates | Đọc chi tiết check |
| Freshness phát hiện mốc thời gian bất thường | `quality.py` | Status `warning` dù latest age = 0 | `baseline_freshness.json` |
| Báo cáo baseline nhất quán | `reporting.py` | Metrics 1.0000/0.9653/0.9667/4.8667 | `phase1_report.md` |

Artifact quan trọng nhất của tôi là cặp `baseline_quality.json` và `baseline_freshness.json`: quality tổng hợp nhiều dimension, còn freshness giữ logic thời gian độc lập để một ngày tương lai không bị score tổng hợp che lấp.

## 4. Giải thích phần kỹ thuật đã thực hiện

### Vấn đề cần giải quyết

Pipeline chạy xong không có nghĩa dữ liệu đáng tin cậy. Cần biến các lỗi như field trống, DOI trùng, title quá ngắn, noise marker và ngày sai thành số liệu có thể lưu, so sánh và cảnh báo trước khi chúng ảnh hưởng người dùng.

### Cách triển khai

- Kiểm tra required columns và đếm blank riêng cho `paper_id`, `title`, `summary`, `text_for_embedding`.
- Đếm duplicate theo DOI, title dưới 10 ký tự và row chứa marker `CORRUPTED_NOISE`.
- Parse `published` ở UTC để đếm invalid/future dates.
- Tạo weighted penalty: lỗi identity/embedding có trọng số cao hơn, rồi suy ra quality score trong khoảng 0–1.
- Đặt critical failure khi thiếu cột, dataset rỗng, thiếu DOI hoặc missing embedding text trên 10%; chỉ pass khi không critical và score >= 0.9.
- Freshness dùng ngày hợp lệ mới nhất, ngưỡng 365/730 ngày; bất kỳ future date nào cũng buộc `warning`.
- Reporting render mapping thành bảng Markdown và định dạng float bốn chữ số.

### Input, output và contract

| Thuộc tính | Mô tả |
| --- | --- |
| Input | Pandas dataframe có tối thiểu `paper_id`, `title`, `summary`, `published`, `text_for_embedding` |
| Output | JSON counts, ratios, score, status, timestamp; freshness có valid/invalid date counts và age thresholds |
| Module phụ thuộc | `pandas`, `core.utils.write_json` |
| Module dùng output | Baseline pipeline và Markdown reporting |
| Điều kiện lỗi | Thiếu cột, dataframe rỗng, toàn bộ ngày invalid, future dates, identity/embedding thiếu |

### Cách xác minh

```powershell
Get-Content data/quality/baseline_quality.json -Raw
Get-Content data/quality/baseline_freshness.json -Raw
Get-Content data/reports/phase1_report.md -Raw
```

- **Kết quả mong đợi:** JSON có đủ count/ratio/status và Markdown phản ánh đúng các giá trị đó.
- **Kết quả thực tế:** Baseline quality `pass` 0.9218; freshness `warning`; report khớp cả hai và baseline metrics.
- **Artifact:** Ba file trong lệnh trên, sinh khoảng `2026-08-06T07:05:37Z`.

## 5. Một quyết định kỹ thuật quan trọng

- **Bối cảnh:** Latest publication date là `2026-10-22`, lớn hơn thời điểm report.
- **Phương án cân nhắc:** Clamp age về 0 và vẫn báo fresh, hoặc giữ count future dates như tín hiệu bất thường.
- **Phương án chọn:** Vẫn clamp `latest_age_days` về 0 để tránh age âm nhưng ép status thành `warning` khi `future_date_count > 0`.
- **Lý do:** “Dữ liệu rất mới” và “timestamp không hợp lệ/đến từ tương lai” là hai ý nghĩa khác nhau; báo fresh sẽ bỏ qua validity issue.
- **Bằng chứng:** Artifact có `latest_age_days = 0`, `future_date_count = 3`, status `warning`.

## 6. Một lỗi hoặc blocker đã xử lý

- **Triệu chứng:** Hai artifact cùng mô tả clean data nhưng cho kết luận khác: baseline quality `0.9218/pass`, còn `data/reports/quality_report.json` và comparison ghi `0.3061/fail`.
- **Bước tái hiện:** Đọc ba JSON và so key/schema; baseline artifact có full counts/ratios, file report giản lược chỉ có missing summary/duplicate.
- **Nguyên nhân gốc:** Artifacts được sinh bởi scorer hoặc phiên bản flow khác nhau; comparison không dùng cùng schema/logic với `evaluate_dataframe_quality` hiện tại.
- **Cách xử lý trong báo cáo:** Chọn `data/quality/baseline_quality.json` làm nguồn chuẩn cho baseline, gắn nhãn scorer khác cho giá trị comparison và không tính delta score giữa chúng.
- **Cách xác minh:** `phase1_report.md` khớp 0.9218/pass; comparison tự nhất quán trong phạm vi schema riêng.
- **Điều học được:** Metric cần version và schema contract; trùng tên `quality_score` không bảo đảm cùng ý nghĩa.

Blocker kỹ thuật chưa xử lý là corrupted/repaired quality/freshness artifact chuẩn chưa tồn tại. Phạm vi bị ảnh hưởng là comparison end-to-end; bước tiếp theo là chạy cùng `evaluate_dataframe_quality` và `build_freshness_report` cho cả ba dataframe rồi ghi scorer version vào mỗi JSON.

## 7. Hiểu biết về luồng end-to-end

Crossref metadata được lưu raw, parse và clean trước khi ghép text; MiniLM tạo vector, Chroma query top-4 và agent tạo đáp án. Test set lưu DOI ground truth để tách metric retrieval khỏi answer metric. Quality quan sát cấu trúc/nội dung (missing, duplicate, noise, date validity), còn freshness quan sát tuổi và mốc thời gian của corpus. Cùng test set và cùng scorer là hai điều kiện để comparison có ý nghĩa. Repair thành công không chỉ là quality “pass”: cần drift về baseline, freshness hợp lý, retrieval hit/F1/judge phục hồi và artifact sinh cùng phiên bản code. Repository hiện xác nhận baseline và dataframe repair, chưa đủ phần post-state evaluation.

## 8. Phân tích kết quả

| Metric/signal | Baseline | Corrupted | Repaired | Nhận xét cá nhân |
| --- | ---: | ---: | ---: | --- |
| `retrieval_hit_rate` | 1.0000 | N/A | N/A | Observability chưa nối được tới post-state agent metrics |
| `mean_token_f1` | 0.9653 | N/A | N/A | Không dùng drift làm proxy cho F1 |
| `judge_accuracy` | 0.9667 | N/A | N/A | Baseline judge fallback, cần ghi provenance |
| `mean_judge_score` | 4.8667 | N/A | N/A | Chưa có comparison cùng evaluator |
| Quality | Pass, 0.9218 | Fail, 0.3586* | Fail, 0.3061* | `*` Không cùng scorer với baseline |
| Freshness | Warning | N/A | N/A | Thiếu hai freshness reports |

1. Duplicate/date corruption → 5 duplicate và age mean tăng 16.5253 ngày → có data signal rõ nhưng không có agent metric để nối chuỗi cuối.
2. Repair từ raw → duplicate về 0 và drift tuổi/summary về 0 → vẫn chưa thể tuyên bố retrieval/answer phục hồi.

Tín hiệu rõ nhất là duplicate rows vì baseline 0, corrupted 5 và repaired 0, không phụ thuộc cách tính quality score. Kết quả khác kỳ vọng là corrupted simplified score cao hơn clean; tôi kiểm tra schema và xác định đây không phải cải thiện thật mà là hạn chế của scorer/field selection. Các tín hiệu nguyên tử đáng tin hơn score tổng hợp trong trường hợp này.

## 9. Điều học được và hướng cải thiện

1. Một score tổng hợp luôn phải đi kèm count/ratio gốc để debug được nguyên nhân.
2. Freshness không chỉ là age; future timestamp cũng là data-quality incident.
3. Observability chỉ tạo giá trị khi được nối với outcome metric và dùng cùng version qua các trạng thái.

Nếu có thêm thời gian, tôi sẽ thêm `schema_version`, `scorer_version`, `dataset_hash` và ngưỡng vào mọi quality/freshness artifact, đồng thời viết validation fail nếu comparison trộn version. Thành công được đo bằng việc ba trạng thái có cùng schema/version và report không còn delta `N/A` do thiếu signal.

## 10. Cam kết của thành viên

- [x] Nội dung phản ánh đúng vai trò và trạng thái artifact.
- [x] Tôi có thể giải thích luồng end-to-end, không chỉ observability.
- [x] Mọi kết luận định lượng đều có artifact đối chiếu.
- [x] Phần chưa chạy được được ghi rõ, không nhận là đã hoàn thành.
- [x] Báo cáo không chứa `.env`, API key, token hoặc secret.
- [x] Báo cáo có phân tích riêng, không sao chép nguyên văn báo cáo nhóm/thành viên khác.

**Họ và tên:** Phan Văn Tình  
**Ngày xác nhận:** 2026-08-06
