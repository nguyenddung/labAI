# Báo cáo vai trò thành viên — Nguyễn Châu Thanh

## 1. Thông tin cá nhân

| Thông tin | Nội dung |
| --- | --- |
| Họ và tên | Nguyễn Châu Thanh |
| MSSV | 2A202601382 |
| Khóa/Lớp | K4 |
| Tên nhóm | K4 |
| Vai trò chính | Corruption & integration owner |
| Repository | https://github.com/nguyenddung/Day10_2A202601096_NguyenDucDung |
| Ngày hoàn thành báo cáo | 2026-08-06 |

## 2. Vai trò và phạm vi công việc

### Phần việc sở hữu

| Phần việc | File/hàm | Input | Output/artifact | Trạng thái |
| --- | --- | --- | --- | --- |
| Tạo corruption có kiểm soát | `corrupt_clean_dataframe` trong `src/ingestion/corruption.py` | 98 clean rows | 99 corrupted rows và event log | Hoàn thành ở cấp dataframe |
| Repair từ source of truth | `run_corruption_flow` | Raw records | 98 repaired rows | Hoàn thành ở cấp dataframe |
| Baseline orchestration | `src/pipelines/phase1.py` | Raw → modules | Baseline artifact chain | Có artifact lần chạy trước; current rerun bị blocker |
| Corruption orchestration | `src/pipelines/corruption_flow.py` | Clean/raw | Dataset quality và drift comparison | Một phần; chưa re-index/re-evaluate/report đầy đủ |

### Việc hỗ trợ ngoài phạm vi chính

| Công việc | Phối hợp với | Kết quả và bằng chứng |
| --- | --- | --- |
| Xây Chroma baseline | Data model/evaluation owner | Manifest 98 documents, collection `papers_baseline` |
| Giữ seed và test contract | Cả nhóm | Corruption seed 42; test set hash đã cố định |
| Audit Definition of Done | Observability owner | Liệt kê 12 artifact post-state còn thiếu và các lỗi portability/config |

## 3. Kết quả theo vai trò

| Kết quả | File | Artifact/metric | Cách xác minh |
| --- | --- | --- | --- |
| Sáu scenario corruption tái lập được | `corruption.py` | Counts 4/9/9/8/8/5, seed 42 | `data/corrupted/corruption_log.json` |
| Dataset thay đổi theo dự kiến ở cấp cấu trúc | `corruption_flow.py` | 98 clean → 99 corrupted | `papers_corrupted.parquet`, comparison JSON |
| Drift được định lượng | Comparison artifact | Summary chars -4.1432; age +16.5253 ngày | `corruption_comparison.json` |
| Repair khớp baseline dataframe | Rebuild từ raw | 98 rows; cả hai mean delta và row delta bằng 0 | Repaired parquet và comparison |
| Xác định phần tích hợp chưa hoàn tất | Code/artifact audit | Không có post-state index/answers/metrics/freshness/report | Đối chiếu `DataPaths` với filesystem |

Kết quả bàn giao chắc chắn nhất là corruption log có đủ seed, event type, count và DOI. Tôi không xem flow là end-to-end hoàn thành vì code hiện chưa đo agent sau corruption/repair.

## 4. Giải thích phần kỹ thuật đã thực hiện

### Vấn đề cần giải quyết

Cần tạo lỗi đủ đa dạng để ảnh hưởng các dimension khác nhau nhưng vẫn tái lập được, sau đó repair từ nguồn sạch và so sánh trên cùng contract. Nếu sửa trực tiếp các dòng corrupted, repair có thể bỏ sót hoặc che giấu lỗi.

### Cách triển khai

- Khởi tạo NumPy RNG bằng seed 42; chọn index không replacement cho từng scenario.
- Drop khoảng 5% record mới nhất; blank/noise khoảng 10%; truncate title và shift date khoảng 8%; duplicate khoảng 5%.
- Sau mọi thay đổi, tính lại `summary_chars` và rebuild `text_for_embedding` để corruption thật sự đi vào input của embedding.
- Ghi event log gồm loại, count và DOI.
- Repair bằng cách gọi lại cleaning trên raw records, rồi so dataframe với baseline.
- Baseline orchestration theo thứ tự load/clean/index/test/evaluate/quality/freshness/report.

### Input, output và contract

| Thuộc tính | Mô tả |
| --- | --- |
| Input | Clean dataframe có DOI/title/summary/published và các joined fields; raw records cho repair |
| Output hiện có | Corrupted/repaired Parquet, corruption log, quality/drift comparison JSON |
| Output phải bổ sung | Hai embedding manifests/index, hai answers/metrics, bốn quality/freshness JSON và `corruption_report.md` |
| Module phụ thuộc | Cleaning, quality, drift, index, evaluation, reporting và `Settings.DataPaths` |
| Điều kiện lỗi | Thiếu baseline, dataframe rỗng, path/config lệch, thiếu module, environment/model không sẵn sàng |

### Cách xác minh

```powershell
Get-Content data/corrupted/corruption_log.json -Raw
Get-Content data/reports/corruption_comparison.json -Raw
Get-ChildItem data/results, data/quality, data/embeddings, data/reports -File
```

- **Kết quả mong đợi:** Corruption làm thay đổi signal; repaired khớp baseline; cả ba trạng thái có metrics cùng test set.
- **Kết quả thực tế:** Signal dataframe thay đổi và repair về 0 drift; chỉ baseline có agent metrics.
- **Artifact:** `data/corrupted/papers_corrupted.parquet`, `data/repaired/papers_repaired.parquet`, log và comparison JSON.

## 5. Một quyết định kỹ thuật quan trọng

- **Bối cảnh:** Có thể repair bằng đảo từng phép corruption hoặc rebuild từ raw.
- **Phương án cân nhắc:** Reverse mutation theo event log, hoặc tái tạo clean dataframe từ raw source of truth.
- **Phương án chọn:** Rebuild từ raw records.
- **Lý do:** Drop/duplicate/noise có thể chồng lên cùng record; inverse logic phức tạp và dễ không hoàn nguyên chính xác. Rebuild tái sử dụng cleaning contract và có tính idempotent tốt hơn.
- **Bằng chứng:** Repaired row delta = 0, summary-character mean delta = 0 và age-days mean delta = 0 so với clean baseline.

## 6. Một lỗi hoặc blocker đã xử lý

- **Triệu chứng:** Artifact comparison tồn tại nhưng các path corrupted/repaired metrics, answers, quality/freshness và Markdown report đều thiếu.
- **Bước tái hiện:** Đối chiếu `src/core/config.py` với file thực tế và đọc `run_corruption_flow`.
- **Nguyên nhân gốc:** Flow hiện dừng sau dataframe quality/drift; không gọi index/evaluation/freshness/report. Checkout còn thiếu `observability.drift`, gọi `settings.run_date` và `settings.paths.corruption_comparison_report` chưa được định nghĩa.
- **Cách xử lý trong lần báo cáo:** Không điền metric giả; đánh dấu trạng thái “một phần”, ghi `N/A` và mô tả chính xác các artifact thiếu.
- **Cách xác minh:** 12 artifact dự kiến không tồn tại; chỉ `baseline_metrics.json` có bốn metric agent.
- **Điều học được:** “Có comparison JSON” không đồng nghĩa flow đạt Definition of Done; phải kiểm contract artifact và sample count.

Blocker chưa được sửa vì môi trường `.venv` cũng trỏ tới Python không tồn tại và máy không có Python trên PATH. Bước tiếp theo là sửa contract code, tái tạo environment, sau đó chạy integration theo thứ tự baseline → corrupted index/eval → repaired index/eval → report. Điều kiện pass là mỗi metrics file có `samples = 30` và test set hash không đổi.

## 7. Hiểu biết về luồng end-to-end

Raw Crossref là source of truth; cleaning tạo schema chung và embedding text; index biến text thành vector; evaluation dùng DOI ground truth để đo retrieval và answer. Quality đo các lỗi nội dung/cấu trúc, freshness đo độ mới và bất thường thời gian. Corruption phải rebuild index vì sửa dataframe mà vẫn dùng index cũ sẽ không đo đúng tác động. Ba trạng thái phải dùng cùng test set, top-k, model và scorer. Repair chỉ thành công khi không chỉ dataframe giống baseline mà index/answers/metrics cũng phục hồi; artifact hiện tại mới chứng minh row/drift recovery nên tôi không tuyên bố agent đã phục hồi.

## 8. Phân tích kết quả

| Metric/signal | Baseline | Corrupted | Repaired | Nhận xét cá nhân |
| --- | ---: | ---: | ---: | --- |
| `retrieval_hit_rate` | 1.0000 | N/A | N/A | Thiếu corrupted/repaired evaluation |
| `mean_token_f1` | 0.9653 | N/A | N/A | Cần cùng 30 samples |
| `judge_accuracy` | 0.9667 | N/A | N/A | Baseline dùng fallback judge |
| `mean_judge_score` | 4.8667 | N/A | N/A | Không có recovery metric |
| Quality | Pass, 0.9218 | Fail, 0.3586* | Fail, 0.3061* | `*` Scorer comparison khác baseline |
| Freshness | Warning | N/A | N/A | Shift date chưa được chạy freshness report |

1. Sáu corruption → 99 rows, 5 duplicates, mean summary chars -4.1432 và mean age +16.5253 → chưa nối được sang metric agent.
2. Rebuild raw → 98 rows và drift của hai mean về 0 → chưa có bằng chứng index/agent recovery.

Tôi dự đoán `drop_latest` ảnh hưởng retrieval rõ nhất nếu test set tham chiếu một DOI bị drop; `truncate_title` có thể ảnh hưởng exact-title QA. Muốn kết luận phải giao giữa danh sách DOI trong log và `ground_truth_doc_ids`, sau đó chạy evaluation. Kết quả khác kỳ vọng là corrupted row count tăng chỉ +1 dù thêm 5 duplicate, vì trước đó đã drop 4 record; đây là lý do không thể chỉ nhìn row count mà phải kiểm duplicate và event log riêng.

## 9. Điều học được và hướng cải thiện

1. Integration phải được kiểm bằng danh sách artifact và contract, không chỉ thông báo “flow completed”.
2. Corruption cần seed, ID bị tác động và tái tạo embedding text để thử nghiệm có ý nghĩa.
3. Repair ở data layer là cần thiết nhưng chưa đủ; luôn phải re-index và re-evaluate.

Nếu có thêm thời gian, tôi sẽ hoàn thiện một state runner dùng chung cho baseline/corrupted/repaired để build index, evaluate, quality và freshness với cùng config, rồi assert `samples = 30` và cùng test-set hash trước khi generate report. Cách này giảm code lặp và ngăn comparison giữa các contract khác nhau.

## 10. Cam kết của thành viên

- [x] Nội dung phản ánh đúng vai trò và trạng thái artifact.
- [x] Tôi có thể giải thích luồng end-to-end, không chỉ corruption/integration.
- [x] Mọi kết luận định lượng đều có artifact đối chiếu.
- [x] Phần chưa chạy được được ghi rõ, không nhận là đã hoàn thành.
- [x] Báo cáo không chứa `.env`, API key, token hoặc secret.
- [x] Báo cáo có phân tích riêng, không sao chép nguyên văn báo cáo nhóm/thành viên khác.

**Họ và tên:** Nguyễn Châu Thanh  
**Ngày xác nhận:** 2026-08-06
