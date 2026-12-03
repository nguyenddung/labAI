# Báo cáo nhóm — Day 10: Data Pipeline & Data Observability

## 1. Thông tin bài nộp

| Thông tin | Nội dung |
| --- | --- |
| Khóa/Lớp | K4 |
| Tên nhóm | K4 |
| Repository | https://github.com/nguyenddung/Day10_2A202601096_NguyenDucDung |
| Ngày hoàn thành báo cáo | 2026-08-06 |

### Thành viên và phân công

| STT | Họ và tên | MSSV | Vai trò chính | Module/deliverable sở hữu |
| --: | --- | --- | --- | --- |
| 1 | Nguyễn Đức Dũng | 2A202601096 | Source owner | `src/ingestion/crossref.py`; raw response và raw records |
| 2 | Nguyễn Mai Hoàng Anh | 2A202601118 | Data model & evaluation-set owner | `src/ingestion/cleaning.py`, `src/evaluation/testset.py`; clean dataset và test set |
| 3 | Phan Văn Tình | 2A202601430 | Observability owner | `src/observability/quality.py`, `src/observability/reporting.py`; quality, freshness và baseline report |
| 4 | Nguyễn Châu Thanh | 2A202601382 | Corruption & integration owner | `src/ingestion/corruption.py`, các pipeline; corrupted/repaired dataset và comparison |

## 2. Tóm tắt kết quả

Nhóm đã tạo được chuỗi artifact từ Crossref đến baseline RAG: phản hồi gồm 100 mục được parse thành 98 raw record hợp lệ, làm sạch thành 98 document, lập chỉ mục bằng `sentence-transformers/all-MiniLM-L6-v2` trong ChromaDB và tạo test set 30 câu hỏi. Baseline đạt `retrieval_hit_rate = 1.0000`, `mean_token_f1 = 0.9653`, `judge_accuracy = 0.9667` và `mean_judge_score = 4.8667`; bộ chấm LLM không sẵn sàng nên `judge` dùng heuristic fallback, còn Ragas chưa chạy. Artifact quality chính đánh giá baseline `pass` với điểm `0.9218`, nhưng 68/98 summary bị trống và freshness ở mức `warning` do có 3 ngày xuất bản trong tương lai.

Flow corruption đã tạo 6 loại lỗi với seed 42, dataset corrupted 99 dòng và dataset repaired 98 dòng. Duplicate tăng từ 0 lên 5, tuổi dữ liệu trung bình tăng 16.5253 ngày và độ dài summary trung bình giảm 4.1432 ký tự; rebuild từ raw đưa cả hai độ lệch về 0. Tuy nhiên flow hiện chưa re-index/re-evaluate corrupted và repaired, nên chưa có metric agent để chứng minh mức suy giảm hay phục hồi. Checkout hiện tại cũng chưa tái chạy được do virtual environment trỏ tới Python không còn tồn tại, thiếu `observability.drift` và một số thuộc tính cấu hình. Vì vậy báo cáo phân biệt rõ kết quả đã có artifact với phần còn thiếu, thay vì coi corruption flow đã hoàn thành end-to-end.

## 3. Kiến trúc và luồng dữ liệu

```text
Crossref API
    -> data/raw/crossref_response.json
    -> data/raw/raw_records.json
    -> cleaning + data contract
    -> data/clean/papers_clean.{csv,json,parquet}
    -> MiniLM embeddings + ChromaDB collection papers_baseline
    -> data/eval/test_set.json
    -> baseline answers/metrics + quality/freshness
    -> deterministic corruption (seed 42)
    -> corrupted dataset + corruption log + drift comparison
    -> rebuild repaired dataset từ raw records
```

Nhánh cần bổ sung để đạt đúng mục tiêu lab là re-index và evaluate lại cùng `data/eval/test_set.json` cho corrupted/repaired, sau đó sinh quality/freshness và báo cáo comparison chuẩn hóa.

### Trách nhiệm của từng khối

| Khối | Input | Xử lý chính | Output/artifact | Owner |
| --- | --- | --- | --- | --- |
| Ingestion | Crossref `/works`, query `retrieval augmented generation` | GET, retry/backoff, parse DOI/title/metadata | `data/raw/crossref_response.json`, `data/raw/raw_records.json` | Nguyễn Đức Dũng |
| Cleaning | 98 `PaperRecord` | Chuẩn hóa text/list/date, deduplicate DOI, tạo `age_days` và `text_for_embedding` | `data/clean/papers_clean.*` | Nguyễn Mai Hoàng Anh |
| Embedding/index | 98 clean rows | MiniLM, cosine HNSW, collection `papers_baseline` | `data/embeddings/baseline_embeddings.json`, `data/embeddings/chroma/` | Nguyễn Châu Thanh tích hợp |
| Evaluation | Clean dataframe và index | Chọn 10 paper đủ metadata, sinh câu hỏi, retrieval top-4, token F1 và judge | `data/eval/test_set.json`, `data/results/baseline_*` | Nguyễn Mai Hoàng Anh |
| Observability | Clean dataframe và metrics | Completeness, uniqueness, validity, noise, freshness, Markdown report | `data/quality/baseline_*`, `data/reports/phase1_report.md` | Phan Văn Tình |
| Corruption/repair | Baseline clean dataframe và raw records | Sáu lỗi có seed 42; repair bằng rebuild từ raw | `data/corrupted/`, `data/repaired/`, `data/corrupted/corruption_log.json` | Nguyễn Châu Thanh |
| Orchestration | Các module trên | Sắp thứ tự baseline và corruption flow | `src/pipelines/phase1.py`, `src/pipelines/corruption_flow.py` | Nguyễn Châu Thanh |

## 4. Cách tái hiện và trạng thái kiểm chứng

### Cấu hình không chứa secret

| Biến/cấu hình | Giá trị được code/artifact ghi nhận |
| --- | --- |
| `LLM_PROVIDER` | `gemini` (mặc định); artifact cho biết evaluator đã dùng heuristic fallback |
| `LLM_MODEL` | `gemini-2.5-flash` (mặc định) |
| Embedding model | `sentence-transformers/all-MiniLM-L6-v2` |
| Số lượng Crossref yêu cầu/nhận hợp lệ | 100/98 |
| Retrieval `top_k` | 4 |
| Chroma collection baseline | `papers_baseline` |
| Fresh/warning/stale threshold | `<=365` / `366–730` / `>730` ngày |
| Random seed corruption | 42 |

Không đưa `.env` hoặc API key vào báo cáo. `.env` được ignore và không nằm trong danh sách file Git theo kiểm tra ngày 2026-08-06.

### Lệnh cài đặt và chạy dự kiến

```powershell
uv sync
uv run python script/run_phase1.py
uv run python script/run_corruption_flow.py
```

### Kết quả tái hiện

| Lệnh/flow | Trạng thái hiện tại | Thời điểm artifact | Bằng chứng |
| --- | --- | --- | --- |
| Baseline pipeline | Có đầy đủ artifact của một lần chạy trước; chưa tái chạy được trong checkout hiện tại | Quality/freshness sinh lúc `2026-08-06T07:05:37Z` | `data/reports/phase1_report.md`, `data/results/baseline_metrics.json` |
| Corruption flow | Chạy một phần ở artifact: có corrupted/repaired dataset và drift; thiếu re-index, evaluation và report cuối | File hiện có ngày 2026-08-06 | `data/corrupted/corruption_log.json`, `data/reports/corruption_comparison.json` |
| Kiểm tra môi trường hiện tại | Thất bại trước khi chạy pipeline | 2026-08-06 | `.venv` trỏ tới `C:\Users\ADMIN\AppData\Local\Programs\Python\Python311\python.exe` không còn tồn tại; máy hiện không có `python`/`py` trên PATH |

## 5. Ingestion, cleaning và data contract

### Nguồn dữ liệu

| Thuộc tính | Giá trị |
| --- | --- |
| Source | Crossref REST API, endpoint được code dự kiến là `https://api.crossref.org/works` |
| Query/filter | `retrieval augmented generation`; không có filter |
| Thời điểm lấy dữ liệu | Request timestamp không được lưu; lần sinh quality artifact là `2026-08-06T07:05:37Z` |
| Số mục trả về/raw record hợp lệ | 100/98; 2 mục không có title bị loại khi parse |
| Retry/backoff | Tối đa 5 lần cho 429/500/502/503/504; sleep `2^attempt` giây; timeout 60 giây/request |

### Raw và clean schema

| Trường | Kiểu | Bắt buộc | Ý nghĩa | Xử lý khi thiếu/sai |
| --- | --- | --- | --- | --- |
| `paper_id` | string | Có | DOI chuẩn hóa, document identity | Lowercase; bỏ record nếu trống; deduplicate theo DOI |
| `title` | string | Có | Tiêu đề bài báo | Chuẩn hóa whitespace; bỏ record nếu trống |
| `summary` | string | Không | Abstract | Chuẩn hóa; giữ chuỗi rỗng để theo dõi completeness |
| `authors`/`authors_joined` | list/string | Không | Danh sách tác giả | Bỏ phần tử rỗng, nối bằng dấu phẩy |
| `categories`/`categories_joined` | list/string | Không | Chủ đề Crossref | Bỏ phần tử rỗng, nối bằng dấu phẩy |
| `published`, `updated` | datetime UTC | Không | Ngày công bố/cập nhật | `errors="coerce"`; giá trị sai thành `NaT` |
| `age_days` | number/null | Không | Tuổi dữ liệu tại thời điểm chạy | Tính từ run time; null nếu ngày không hợp lệ |
| `abs_url`, `pdf_url` | string | Không | Link DOI/landing page/PDF | Chuẩn hóa; DOI URL làm fallback cho `abs_url` |
| `summary_chars` | integer | Có sau cleaning | Độ dài abstract | Tính từ summary sau chuẩn hóa |
| `text_for_embedding` | string | Có | Title + abstract + authors + categories | Tái tạo sau cleaning/corruption; loại nếu ngắn hơn 20 ký tự |

`paper_id` được giữ xuyên suốt raw, clean, Chroma metadata và `ground_truth_doc_ids`, nên evaluation có thể đối chiếu retrieval hit mà không phụ thuộc thứ tự dòng.

### Quy tắc cleaning và tác động

| Quy tắc | Dimension | Số record bị tác động | Cách xác minh |
| --- | --- | ---: | --- |
| Bỏ Crossref item thiếu DOI hoặc title | Validity | 2/100 item (đều thiếu title) | So `crossref_response.json` với `raw_records.json` |
| Chuẩn hóa text/list và lowercase DOI | Consistency | Áp dụng 98 record | Schema `papers_clean.csv` |
| Deduplicate theo `paper_id`, giữ bản cuối | Uniqueness | 0 duplicate trong artifact cuối | `baseline_quality.json` |
| Parse ngày với `errors="coerce"` | Validity | 10 ngày không hợp lệ | `invalid_dates = 10` |
| Giữ summary thiếu để quan sát completeness | Completeness | 68/98 summary trống | `missing_summary_ratio = 0.6939` |
| Tạo `text_for_embedding`, yêu cầu dài tối thiểu 20 | Retrieval readiness | 0 dòng trống sau cleaning | `missing_embedding_text = 0` |

## 6. Evaluation setup

| Thuộc tính | Giá trị |
| --- | --- |
| Số câu hỏi | 30 |
| `question_type` | 10 `summary`, 10 `authors`, 10 `date`; không có `categories` vì ground truth tương ứng trống |
| Ground truth document ID | DOI trong `paper_id`, lưu thành mảng `ground_truth_doc_ids` |
| Cách chọn paper | Xếp theo số trường optional có dữ liệu, lấy tối đa 10 paper, rồi bỏ câu hỏi thiếu ground truth |
| Embedding/vector store | MiniLM `all-MiniLM-L6-v2`, ChromaDB cosine HNSW, collection `papers_baseline` |
| Retrieval `top_k` | 4 |
| Judge | LLM được thử trước; artifact ghi nhận fallback heuristic dựa trên token F1 |
| Test set dùng chung | `data/eval/test_set.json`, SHA-256 `CE312BF7F253D99001BF5F93AF50C3833AE5B95BD528D9C6A9513FBD9CFAECAA` |

Retrieval hit bằng 1 khi ít nhất một DOI ground truth xuất hiện trong danh sách tài liệu top-4. Token F1 đo overlap giữa đáp án và ground truth; judge cho điểm 1–5 và cờ correct. Vì corrupted/repaired chưa được đánh giá, hiện mới chứng minh được baseline trên test set này.

## 7. Kết quả baseline

### Artifact checklist

| Artifact | Đường dẫn | Trạng thái | Ghi chú |
| --- | --- | --- | --- |
| Raw response/records | `data/raw/` | Có | 100 source items, 98 parsed records |
| Cleaned dataset | `data/clean/` | Có | CSV, JSON, Parquet; 98 dòng |
| Embedding manifest/index | `data/embeddings/` | Có nhưng có lỗi portability | Manifest có 98 documents; `persist_path` còn ghi đường dẫn tuyệt đối của máy cũ |
| Evaluation set | `data/eval/test_set.json` | Có | 30 câu hỏi, hash được ghi tại mục 6 |
| Baseline answers/metrics | `data/results/baseline_*` | Có | 30 answer records |
| Quality/freshness | `data/quality/baseline_*` | Có | Quality `pass`, freshness `warning` |
| Baseline report | `data/reports/phase1_report.md` | Có | Khớp baseline metrics và baseline quality artifact |

### Baseline metrics

| Metric | Giá trị | Diễn giải |
| --- | ---: | --- |
| `retrieval_hit_rate` | 1.0000 | Cả 30 câu đều lấy được DOI ground truth trong top-4 |
| `mean_token_f1` | 0.9653 | Đáp án có overlap rất cao với ground truth |
| `judge_accuracy` | 0.9667 | 29/30 đáp án được đánh dấu đúng |
| `mean_judge_score` | 4.8667/5 | Điểm trung bình cao; phải lưu ý đây là heuristic fallback |
| Ragas | N/A | Bị skip vì `RUN_RAGAS` chưa bật |

## 8. Data quality và freshness

### Baseline quality checks

| Check | Ngưỡng/logic | Kết quả | Trạng thái |
| --- | --- | ---: | --- |
| Required columns | Không thiếu cột | 0 cột thiếu | Pass |
| Unique `paper_id` | Duplicate ratio = 0 | 0/98 | Pass |
| Missing `paper_id` | 0% | 0/98 | Pass |
| Missing `text_for_embedding` | Không quá 10% | 0/98 | Pass |
| Missing summary | Theo dõi, không critical | 68/98 = 69.39% | Cảnh báo phân tích |
| Short title `<10` ký tự | Theo dõi | 2/98 = 2.04% | Cảnh báo phân tích |
| Invalid/future dates | Theo dõi validity | 10/98 và 3/98 | Cảnh báo phân tích |
| Tổng hợp | Score >= 0.9 và không critical failure | 0.9218 | Pass |

File `data/reports/quality_report.json` và khối quality trong `corruption_comparison.json` dùng một phép chấm khác (`0.3061`, fail cho clean). Không dùng các giá trị đó thay cho baseline quality chuẩn nếu chưa thống nhất scorer/version.

### Freshness

| Thuộc tính | Giá trị |
| --- | --- |
| Đo trên | Cột `published` của 98 clean rows |
| Ngày mới nhất/cũ nhất | `2026-10-22T00:00:00Z` / `2024-01-01T00:00:00Z` |
| Ngày hợp lệ/không hợp lệ | 88/10 |
| Ngày trong tương lai | 3 |
| Ngưỡng | Fresh `<=365`, warning `366–730`, stale `>730` ngày |
| Baseline | `warning` |
| Lý do | Dù `latest_age_days = 0`, ba future dates buộc trạng thái chuyển thành warning |

## 9. Corruption scenarios và repair

| Loại | Mô tả | Số lượng | Tín hiệu kỳ vọng | Bằng chứng | Repair |
| --- | --- | ---: | --- | --- | --- |
| `drop_latest` | Xóa nhóm record mới nhất | 4 | Giảm freshness/recall với câu hỏi liên quan | Corruption log | Rebuild từ raw |
| `blank_summary` | Làm rỗng abstract | 9 | Tăng missing summary, giảm nội dung semantic | Corruption log | Rebuild từ raw |
| `inject_noise` | Thêm marker `CORRUPTED_NOISE` | 9 | Tăng noise ratio, làm lệch embedding | Corruption log | Rebuild từ raw |
| `truncate_title` | Cắt title còn 8 ký tự | 8 | Tăng short title, ảnh hưởng lookup/query | Corruption log | Rebuild từ raw |
| `shift_published_date` | Lùi ngày 3650 ngày | 8 | Tăng age/freshness drift | Age mean +16.5253 ngày | Rebuild từ raw |
| `duplicate_rows` | Chèn bản sao | 5 | Duplicate ratio > 0 và tăng row count | 99 dòng, 5 duplicate | Deduplicate khi rebuild clean |

Corruption log có seed, loại sự kiện, count và danh sách DOI bị tác động. Artifact đang nằm ở `data/corrupted/corruption_log.json`, khác với contract trong `DataPaths` là `data/results/corruption_log.json`.

Repair là tái chạy `build_clean_dataframe` từ raw records, không sửa trực tiếp dataframe lỗi. Kết quả repaired có 98 dòng, `row_count_delta = 0`, `summary_chars_mean_delta = 0` và `age_days_mean_delta = 0` so với clean baseline. Điều này chứng minh khôi phục dữ liệu ở cấp dataframe, nhưng chưa chứng minh khôi phục index/agent vì thiếu artifacts đánh giá tương ứng.

## 10. So sánh baseline, corrupted và repaired

| Metric/signal | Baseline | Corrupted | Repaired | Δ corrupted-baseline | Δ repaired-baseline | Nhận xét |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `retrieval_hit_rate` | 1.0000 | N/A | N/A | N/A | N/A | Chưa tạo `corrupted_metrics.json`/`repaired_metrics.json` |
| `mean_token_f1` | 0.9653 | N/A | N/A | N/A | N/A | Chưa re-evaluate cùng test set |
| `judge_accuracy` | 0.9667 | N/A | N/A | N/A | N/A | Không suy diễn từ quality/drift |
| `mean_judge_score` | 4.8667 | N/A | N/A | N/A | N/A | Baseline dùng heuristic fallback |
| Row count | 98 | 99 | 98 | +1 | 0 | Repair khớp baseline |
| Duplicate rows | 0 | 5 | 0 | +5 | 0 | Corruption được phát hiện và repair |
| Mean summary chars drift | 0 | -4.1432 | 0 | -4.1432 | 0 | Repair khớp baseline |
| Mean age-days drift | 0 | +16.5253 | 0 | +16.5253 | 0 | Shift date làm corpus già hơn |
| Quality status | Pass (`0.9218`, baseline scorer) | Fail (`0.3586`, comparison scorer) | Fail (`0.3061`, comparison scorer) | Không so trực tiếp | Không so trực tiếp | Hai scorer/version không đồng nhất |
| Freshness | Warning | N/A | N/A | N/A | N/A | Thiếu corrupted/repaired freshness artifacts |

Chuỗi bằng chứng hiện xác nhận được:

1. Corruption duplicate/date/summary → duplicate +5, mean age +16.5253 ngày và mean summary chars -4.1432 → **chưa có agent metrics để định lượng tác động cuối**.
2. Rebuild từ raw → row count, mean age và mean summary chars trở lại đúng baseline → **chưa có re-index/re-evaluation để xác nhận agent metric phục hồi**.

Không thể kết luận corruption nào làm giảm agent mạnh nhất. Về rủi ro, `drop_latest` có khả năng ảnh hưởng trực tiếp nhất vì xóa document có thể khiến retrieval miss, trong khi noise/blank summary chỉ làm giảm chất lượng nội dung; đây là giả thuyết cần kiểm tra, không phải kết quả đo được.

## 11. Vấn đề tích hợp quan trọng

### Flow corruption chưa đúng contract end-to-end

- **Triệu chứng:** Không có corrupted/repaired embeddings, answers, metrics, quality/freshness chuẩn hoặc `corruption_report.md`.
- **Nguyên nhân:** `src/pipelines/corruption_flow.py` hiện chỉ build dataframe, gọi quality/drift và ghi comparison; không gọi `LocalEmbeddingIndex.build`, `evaluate_pipeline`, `build_freshness_report` hay `generate_corruption_report`.
- **Tình trạng:** Chưa xử lý trong phạm vi hoàn thiện báo cáo.
- **Cách xác minh:** Kiểm tra các path đã khai báo trong `src/core/config.py`; 12 artifact dự kiến đều không tồn tại.

### Checkout hiện tại chưa tái chạy được

- **Triệu chứng:** `.venv\Scripts\python.exe` báo Python gốc không tồn tại; `python` và `py` không có trên PATH.
- **Nguyên nhân:** Virtual environment được sao chép từ máy khác. Ngoài ra flow corruption import `observability.drift` nhưng repository không có `drift.py`, gọi `settings.run_date`, và ghi `settings.paths.corruption_comparison_report` trong khi các thuộc tính này không được định nghĩa.
- **Bước xử lý đề xuất:** Cài Python 3.11–3.13, xóa/tạo lại `.venv` bằng `uv sync`, bổ sung contract cấu hình và module drift, rồi chạy lại hai entrypoint.
- **Cách xác minh sau sửa:** Hai lệnh kết thúc mã 0 và sinh đủ artifact nêu trong `report/README.md`.

### Artifact embedding chưa portable

- **Triệu chứng:** `baseline_embeddings.json` lưu `persist_path` tuyệt đối `D:\AI Thuc Chien\Lab\K3_Day10_Data-Pipeline-Data-Observability\data\embeddings\chroma`.
- **Ảnh hưởng:** Load index trên checkout hiện tại có thể trỏ sai thư mục.
- **Đề xuất:** Lưu path tương đối với project root hoặc luôn resolve từ `settings.paths.chroma_dir`; rebuild manifest sau khi sửa.

## 12. Giới hạn và hướng cải thiện

| Giới hạn | Ảnh hưởng | Đề xuất có thể đo |
| --- | --- | --- |
| Thiếu agent metrics sau corruption/repair | Chưa chứng minh quan hệ data quality → RAG quality | Hoàn thiện flow và yêu cầu đủ 30 samples ở cả ba trạng thái |
| Quality scorer không thống nhất giữa artifacts | Không thể so score trực tiếp | Version hóa schema/scorer, tái sinh ba quality artifact bằng cùng hàm |
| Test set ưu tiên record đủ metadata | Baseline có thể lạc quan so với toàn corpus có 69.39% summary trống | Tạo test set phân tầng theo completeness và báo metric từng nhóm |
| Heuristic judge thay LLM judge; Ragas bị skip | Judge metric phụ thuộc token overlap | Chạy LLM judge/Ragas khi có credential, giữ lại cả heuristic để đối chiếu |
| Raw request thiếu timestamp và request metadata | Khó truy vết chính xác lần fetch | Lưu URL/params, fetched_at, status và hash response cùng raw artifact |
| Đường dẫn tuyệt đối trong embedding manifest | Giảm reproducibility | Dùng path tương đối và test load index ở workspace mới |

## 13. Checklist trước khi nộp

- [x] Thông tin nhóm, thành viên và repository đã được điền.
- [x] Phân công gắn với module và artifact cụ thể.
- [ ] Hai pipeline đã được chạy lại thành công trên chính phiên bản nộp — còn blocker môi trường và code ở mục 11.
- [ ] Baseline, corrupted và repaired đã dùng cùng evaluation set — mới có baseline metrics.
- [x] Bảng metrics khớp artifact hiện có và ghi `N/A` cho số liệu chưa sinh.
- [x] Kết luận baseline quality/freshness khớp `data/quality/`.
- [x] Các artifact hiện có đã được kiểm tra; các artifact thiếu đã liệt kê rõ.
- [x] Có bốn báo cáo vai trò cá nhân riêng biệt trong `report/`.
- [x] `.env` không được Git track; báo cáo không chứa API key, token hoặc secret.
