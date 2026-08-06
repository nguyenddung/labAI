# Báo cáo vai trò thành viên — Nguyễn Mai Hoàng Anh

## 1. Thông tin cá nhân

| Thông tin | Nội dung |
| --- | --- |
| Họ và tên | Nguyễn Mai Hoàng Anh |
| MSSV | 2A202601118 |
| Khóa/Lớp | K4 |
| Tên nhóm | K4 |
| Vai trò chính | Data model & evaluation-set owner |
| Repository | https://github.com/nguyenddung/Day10_2A202601096_NguyenDucDung |
| Ngày hoàn thành báo cáo | 2026-08-06 |

## 2. Vai trò và phạm vi công việc

### Phần việc sở hữu

| Phần việc | File/hàm | Input | Output/artifact | Trạng thái |
| --- | --- | --- | --- | --- |
| Xây clean dataframe | `build_clean_dataframe` trong `src/ingestion/cleaning.py` | 98 `PaperRecord`, run time UTC | 98 dòng với 16 cột | Hoàn thành, có CSV/JSON/Parquet |
| Tạo text cho embedding | `build_clean_dataframe` | Title, summary, authors, categories | `text_for_embedding` không trống | Hoàn thành |
| Sinh evaluation set | `build_test_set` và helpers trong `src/evaluation/testset.py` | Clean dataframe | `data/eval/test_set.json` | Hoàn thành; 30 câu hỏi |
| Giữ ground truth ổn định | Test-set generation | DOI và metadata | `ground_truth_doc_ids` | Hoàn thành |

### Việc hỗ trợ ngoài phạm vi chính

| Công việc | Phối hợp với | Kết quả và bằng chứng |
| --- | --- | --- |
| Thống nhất clean schema cho index | Integration owner | Manifest có 98 documents, collection `papers_baseline` |
| Đối chiếu completeness | Observability owner | 68 summary trống nhưng 0 embedding text trống |
| Kiểm tra dùng chung test set | Corruption owner | Hash test set đã ghi; phát hiện corrupted/repaired chưa được evaluate |

## 3. Kết quả theo vai trò

| Kết quả | File | Artifact/metric | Cách xác minh |
| --- | --- | --- | --- |
| Clean dataset giữ đủ 98 record hợp lệ | `cleaning.py` | `papers_clean.csv/json/parquet` | Count = 98, unique DOI = 98 |
| Schema phục vụ retrieval và observability | `cleaning.py` | 16 cột gồm `age_days`, `summary_chars`, `text_for_embedding` | Header CSV |
| Test set tái lập được từ clean data | `testset.py` | 30 mẫu, hash SHA-256 cố định | `data/eval/test_set.json` |
| Phân bố câu hỏi cân bằng cho ba loại có ground truth | `testset.py` | 10 summary, 10 authors, 10 date | Group theo `question_type` |

Artifact quan trọng nhất của tôi là test set: nó gắn câu hỏi và đáp án với DOI cụ thể, tạo cầu nối giữa data model và evaluation. Không có `categories` question trong artifact vì các paper được chọn không có ground truth category; code chủ động bỏ candidate thiếu ground truth.

## 4. Giải thích phần kỹ thuật đã thực hiện

### Vấn đề cần giải quyết

Raw metadata chứa list, chuỗi rỗng và ngày không đồng nhất; nếu đưa trực tiếp vào embedding/evaluation sẽ làm schema khó lưu, text nghèo hoặc ground truth rỗng. Cần clean một lần theo contract chung và sinh câu hỏi chỉ khi có đáp án kiểm chứng được.

### Cách triển khai

- Chuẩn hóa title/summary và từng phần tử authors/categories; tạo cả cột list và cột joined.
- Parse `published`/`updated` về datetime UTC với `errors="coerce"`; tính `age_days` từ run time.
- Lowercase DOI, bỏ DOI/title trống, deduplicate theo DOI, bỏ embedding text dưới 20 ký tự và sort theo ngày giảm dần.
- Tạo embedding text theo format thống nhất `Title/Abstract/Authors/Categories`.
- Với test set, lọc paper có DOI/title, xếp theo số optional fields có dữ liệu và lấy 10 paper đại diện.
- Sinh tối đa bốn loại câu hỏi nhưng bỏ câu có ground truth rỗng; summary dùng câu đầu tiên để khớp behavior trong `qa.py`.

### Input, output và contract

| Thuộc tính | Mô tả |
| --- | --- |
| Input | List `PaperRecord` và UTC run time |
| Clean output | 16 cột; DOI/title/text embedding là contract cốt lõi |
| Test output | `id`, `question_type`, `question`, `ground_truth`, `ground_truth_doc_ids` |
| Module phụ thuộc | Ingestion parser và utility normalize/first sentence |
| Module dùng output | Embedding index, evaluation, quality/freshness và corruption |
| Điều kiện lỗi | Dataframe rỗng, thiếu required columns, không còn paper có DOI/title hoặc không tạo được ground truth |

### Cách xác minh

```powershell
$rows = Import-Csv data/clean/papers_clean.csv
$tests = Get-Content data/eval/test_set.json -Raw | ConvertFrom-Json
$rows.Count
$tests | Group-Object question_type | Select-Object Name, Count
```

- **Kết quả mong đợi:** Clean rows có identity/text hợp lệ; test samples đều có answer và DOI.
- **Kết quả thực tế:** 98 clean rows, 0 DOI/title/embedding text trống; 30 test samples chia đều 10/10/10.
- **Artifact:** `data/clean/papers_clean.*`, `data/eval/test_set.json`.

## 5. Một quyết định kỹ thuật quan trọng

- **Bối cảnh:** Không phải paper nào cũng có summary, authors, categories và date.
- **Phương án cân nhắc:** Điền placeholder để luôn có bốn câu/paper, hoặc chỉ tạo câu có ground truth thật.
- **Phương án chọn:** Ưu tiên row có metadata đầy đủ và bỏ candidate có ground truth rỗng.
- **Lý do:** Placeholder sẽ làm metric sai nghĩa; bỏ candidate bảo đảm đáp án có thể kiểm chứng. Trade-off là test set thiên về nhóm dữ liệu đầy đủ.
- **Bằng chứng:** Cả 30 samples có ground truth và DOI; baseline token F1 0.9653. Mặt khác, toàn corpus vẫn có 69.39% summary trống, cho thấy sampling bias cần được công bố.

## 6. Một lỗi hoặc blocker đã xử lý

- **Triệu chứng:** Nếu sinh câu hỏi cho mọi optional field, nhiều câu sẽ có đáp án rỗng và không thể chấm.
- **Bước tái hiện:** Kiểm tra `authors_joined`, `categories_joined`, `summary`, `published` trên các row được chọn.
- **Nguyên nhân gốc:** Crossref không bắt buộc cung cấp các metadata này; clean schema giữ giá trị thiếu để observability đo được.
- **Cách xử lý:** Tạo candidate theo từng loại, chỉ append khi `ground_truth` khác rỗng; dùng `_as_text`/`_as_published_text` để thống nhất kiểu.
- **Cách xác minh:** Artifact có 30 câu hợp lệ và không có ground truth rỗng; categories không xuất hiện thay vì tạo câu không chấm được.
- **Điều học được:** Data contract nên cho phép missing ở corpus nhưng evaluation contract phải chặt hơn.

Blocker còn lại là chưa chạy cùng test set cho corrupted/repaired. Tôi đã loại trừ việc test set thiếu hoặc thay đổi bằng hash `CE312B...ECAA`; bước tiếp theo là giữ nguyên file này khi gọi `evaluate_pipeline` trên hai index còn lại.

## 7. Hiểu biết về luồng end-to-end

Ingestion biến Crossref JSON thành record có DOI; cleaning chuẩn hóa thành dataframe và tạo text cho MiniLM; Chroma lưu vector lẫn DOI metadata. Evaluation dùng cùng DOI trong test set để đo top-4 retrieval hit, rồi so answer với ground truth bằng F1/judge. Quality trả lời “dữ liệu có đủ, duy nhất, hợp lệ và ít noise không?”, trong khi freshness trả lời “mốc thời gian mới nhất có còn phù hợp không?”. Nếu mỗi trạng thái dùng test set khác nhau, thay đổi metric có thể do câu dễ/khó khác nhau nên không quy cho corruption được. Repair thành công phải vừa khôi phục dataframe/drift vừa khôi phục retrieval và answer metrics trên đúng hash test set; hiện mới đạt vế dữ liệu.

## 8. Phân tích kết quả

| Metric/signal | Baseline | Corrupted | Repaired | Nhận xét cá nhân |
| --- | ---: | ---: | ---: | --- |
| `retrieval_hit_rate` | 1.0000 | N/A | N/A | Test set và DOI contract hoạt động ở baseline |
| `mean_token_f1` | 0.9653 | N/A | N/A | Cao nhưng test set ưu tiên row đủ metadata |
| `judge_accuracy` | 0.9667 | N/A | N/A | 29/30 correct; judge là heuristic fallback |
| `mean_judge_score` | 4.8667 | N/A | N/A | Chưa có đối chứng post-corruption |
| Quality | Pass, 0.9218 | Fail, 0.3586* | Fail, 0.3061* | `*` Comparison dùng scorer khác, không so trực tiếp |
| Freshness | Warning | N/A | N/A | 3 future dates làm warning |

1. Blank/noise/truncate → summary/title embedding thay đổi và mean summary chars giảm 4.1432 → agent metric chưa được sinh nên không kết luận mức giảm.
2. Rebuild clean từ raw → mean summary chars và age drift trở về 0 → cần re-index và chạy lại đúng 30 samples để xác nhận phục hồi.

Từ góc nhìn data model, `truncate_title` có thể ảnh hưởng rõ tới cả semantic search và exact-title QA, còn `blank_summary` làm mất tín hiệu nội dung. Chưa có bằng chứng để xếp hạng hai loại. Kết quả khác kỳ vọng là 68/98 summary baseline đã trống nhưng metric vẫn rất cao; nguyên nhân hợp lý là test generator ưu tiên row đầy đủ và QA có lookup theo title/DOI. Cần test set phân tầng để kiểm tra giả thuyết này.

## 9. Điều học được và hướng cải thiện

1. Clean schema phải phục vụ đồng thời storage, retrieval, evaluation và observability.
2. Không nên “điền đẹp” missing data vì sẽ che mất vấn đề completeness.
3. Evaluation sampling có thể làm metric lạc quan dù pipeline đúng kỹ thuật.

Nếu có thêm thời gian, tôi sẽ xây test set phân tầng: paper đủ summary, thiếu summary, title ngắn và ngày invalid; báo metric theo strata và overall. Mục tiêu là mỗi strata có số mẫu tối thiểu xác định và cùng DOI set qua ba trạng thái.

## 10. Cam kết của thành viên

- [x] Nội dung phản ánh đúng vai trò và trạng thái artifact.
- [x] Tôi có thể giải thích luồng end-to-end, không chỉ cleaning/test set.
- [x] Mọi kết luận định lượng đều có artifact đối chiếu.
- [x] Phần chưa chạy được được ghi rõ, không nhận là đã hoàn thành.
- [x] Báo cáo không chứa `.env`, API key, token hoặc secret.
- [x] Báo cáo có phân tích riêng, không sao chép nguyên văn báo cáo nhóm/thành viên khác.

**Họ và tên:** Nguyễn Mai Hoàng Anh  
**Ngày xác nhận:** 2026-08-06
