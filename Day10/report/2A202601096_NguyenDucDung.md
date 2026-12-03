# Báo cáo vai trò thành viên — Nguyễn Đức Dũng

## 1. Thông tin cá nhân

| Thông tin | Nội dung |
| --- | --- |
| Họ và tên | Nguyễn Đức Dũng |
| MSSV | 2A202601096 |
| Khóa/Lớp | K4 |
| Tên nhóm | K4 |
| Vai trò chính | Source owner |
| Repository | https://github.com/nguyenddung/Day10_2A202601096_NguyenDucDung |
| Ngày hoàn thành báo cáo | 2026-08-06 |

## 2. Vai trò và phạm vi công việc

### Phần việc sở hữu

| Phần việc | File/hàm | Input | Output/artifact | Trạng thái |
| --- | --- | --- | --- | --- |
| Parse Crossref payload | `parse_crossref_payload`, các hàm `_extract_*` trong `src/ingestion/crossref.py` | JSON `message.items` | Danh sách `PaperRecord` nhất quán | Hoàn thành ở mức code và artifact |
| Fetch, retry và lưu raw | `fetch_source_records` | Query, filter, rows, mailto | `data/raw/crossref_response.json`, `data/raw/raw_records.json` | Có artifact; current rerun bị blocker cấu hình/môi trường |
| Load raw có khả năng tái sử dụng | `load_raw_records` | Raw records hoặc raw API response | 98 `PaperRecord` | Hoàn thành |

### Việc hỗ trợ ngoài phạm vi chính

| Công việc | Phối hợp với | Kết quả và bằng chứng |
| --- | --- | --- |
| Thống nhất DOI làm document identity | Cleaning, evaluation và index | 98 raw DOI duy nhất khớp 98 clean DOI duy nhất |
| Kiểm tra nguồn repair | Corruption/integration | Repaired dataframe được rebuild từ `data/raw/raw_records.json`, không dựa trên corrupted data |
| Rà soát an toàn credential | Cả nhóm | `.env` bị ignore và không được Git track; report không chứa secret |

## 3. Kết quả theo vai trò

| Kết quả | Code liên quan | Artifact/bằng chứng | Cách xác minh |
| --- | --- | --- | --- |
| Nhận 100 Crossref items và giữ 98 record hợp lệ | `parse_crossref_payload` | `crossref_response.json`, `raw_records.json` | Hai source items thiếu title; không có item thiếu DOI |
| Chuẩn hóa 11 trường đầu vào | `PaperRecord` | Mẫu record có DOI, title, summary, authors, categories, dates và URL | Đọc `data/raw/raw_records.json` |
| Lưu cả response gốc và records đã parse | `fetch_source_records` | Hai file trong `data/raw/` | Đối chiếu count 100 → 98 |
| Giữ identity ổn định | DOI lowercase | `raw_unique_ids = clean_unique_ids = 98` | So tập `paper_id` raw/clean |

Artifact quan trọng nhất của tôi là `data/raw/crossref_response.json`, vì nó cho phép truy vết và repair mà không phải phụ thuộc lại vào nguồn sống. `data/raw/raw_records.json` là contract nhẹ hơn cho các module sau.

## 4. Giải thích phần kỹ thuật đã thực hiện

### Vấn đề cần giải quyết

Crossref trả metadata không đồng nhất: title là mảng, tác giả là danh sách object, ngày có thể nằm ở nhiều field và không đủ tháng/ngày, link PDF không cố định. Ingestion phải chuyển các dạng đó thành một schema ổn định nhưng vẫn giữ response gốc để audit.

### Cách triển khai

- Dùng DOI lowercase làm `paper_id`; chỉ nhận item có cả DOI và title.
- Lấy ngày theo thứ tự `published-print`, `published-online`, `published`, `issued`; nếu chỉ có năm thì mặc định tháng/ngày là 1.
- Ghép `given` và `family` cho tác giả, bỏ tên rỗng; làm sạch subject thành categories.
- Ưu tiên `URL` của Crossref cho landing page, fallback sang `https://doi.org/{doi}`; duyệt `link` để tìm content type PDF.
- Retry tối đa 5 lần với status 429/5xx đã chọn, exponential backoff và timeout 60 giây.
- Ghi response gốc trước, sau đó ghi danh sách dataclass đã parse.

### Input, output và contract

| Thuộc tính | Mô tả |
| --- | --- |
| Input | Crossref JSON có `message.items`; query mặc định `retrieval augmented generation`, rows 100 |
| Output | `PaperRecord(paper_id, title, summary, authors, categories, primary_category, published, updated, abs_url, pdf_url, comment)` |
| Module phụ thuộc | `core.config.Settings`, `core.utils.normalize_text/save_json/load_json` |
| Module dùng output | `ingestion.cleaning`, baseline pipeline và repair flow |
| Điều kiện lỗi | HTTP không retry được, response rỗng, item thiếu DOI/title, ngày/link không chuẩn |

### Cách xác minh

```powershell
$p = Get-Content data/raw/crossref_response.json -Raw | ConvertFrom-Json
$r = Get-Content data/raw/raw_records.json -Raw | ConvertFrom-Json
$p.message.items.Count
$r.Count
```

- **Kết quả mong đợi:** Source response được lưu; mọi raw record có DOI và title.
- **Kết quả thực tế:** 100 source items, 98 raw records; 2 item bị loại vì thiếu title; 98 DOI đều duy nhất.
- **Artifact:** `data/raw/crossref_response.json`, `data/raw/raw_records.json`.

## 5. Một quyết định kỹ thuật quan trọng

- **Bối cảnh:** Cần một identity xuyên suốt ingestion, Chroma và evaluation.
- **Phương án cân nhắc:** Dùng thứ tự dòng/hash title, hoặc dùng DOI chuẩn hóa.
- **Phương án chọn:** DOI lowercase làm `paper_id`.
- **Lý do:** DOI ổn định giữa các lần sắp xếp dữ liệu, cho phép deduplicate, lookup exact và dùng trực tiếp trong `ground_truth_doc_ids`. Hash title dễ thay đổi sau normalize/truncate; index dòng thay đổi sau drop/duplicate.
- **Bằng chứng:** Raw và clean đều có 98 ID duy nhất; baseline retrieval tìm thấy ground-truth DOI ở cả 30 câu.

## 6. Một lỗi hoặc blocker đã xử lý

- **Triệu chứng:** Số mục response là 100 nhưng raw records chỉ còn 98.
- **Bước tái hiện:** Đếm `message.items`, item thiếu DOI/title và số record trong raw JSON.
- **Nguyên nhân gốc:** Hai Crossref item không có title; parser yêu cầu DOI và title để bảo đảm document có thể index/lookup.
- **Cách xử lý:** Bỏ item thiếu field bắt buộc, nhưng vẫn lưu response gốc để không mất khả năng audit.
- **Cách xác minh:** `missing_doi = 0`, `missing_title = 2`, `raw_records = 98`.
- **Điều học được:** Count nguồn và count hợp lệ phải được báo cáo tách biệt; silent drop chỉ chấp nhận khi có raw artifact và rule rõ ràng.

Blocker còn lại: current `Settings` chưa định nghĩa `source_url` và `crossref_mailto`, nên nhánh fetch mới sẽ lỗi nếu raw cache không tồn tại. Phần này chưa được sửa trong phạm vi báo cáo; bước tiếp theo là bổ sung hai field, tạo lại môi trường Python và test fetch có mock/fixture trước khi gọi API thật.

## 7. Hiểu biết về luồng end-to-end

Crossref response được giữ nguyên, sau đó parser tạo `PaperRecord`; cleaning chuẩn hóa, tính ngày/age và ghép `text_for_embedding`; MiniLM mã hóa text và Chroma lưu vector kèm DOI metadata. Test set dùng DOI làm ground truth: nếu DOI xuất hiện trong top-4 thì tính retrieval hit, còn answer được so bằng token F1 và judge. Quality kiểm tra schema, thiếu dữ liệu, duplicate, noise và ngày sai; freshness chỉ tập trung tuổi/ngày mới nhất của corpus. Cùng một test set là điều kiện để chênh lệch baseline/corrupted/repaired phản ánh thay đổi dữ liệu thay vì thay đổi câu hỏi. Repair chỉ được coi là hoàn tất khi dataframe, index, quality/freshness và bốn agent metrics trở về gần baseline; repository hiện mới chứng minh được dataframe/drift, chưa có metric agent sau repair.

## 8. Phân tích kết quả

| Metric/signal | Baseline | Corrupted | Repaired | Nhận xét cá nhân |
| --- | ---: | ---: | ---: | --- |
| `retrieval_hit_rate` | 1.0000 | N/A | N/A | Source identity hoạt động tốt ở baseline; thiếu hai lần evaluate sau |
| `mean_token_f1` | 0.9653 | N/A | N/A | Không suy ra post-corruption từ row count |
| `judge_accuracy` | 0.9667 | N/A | N/A | 29/30 đúng, nhưng judge dùng heuristic fallback |
| `mean_judge_score` | 4.8667 | N/A | N/A | Cần LLM judge/Ragas để kiểm tra chéo |
| Quality | Pass, 0.9218 | Fail, 0.3586* | Fail, 0.3061* | `*` Hai giá trị sau đến từ comparison scorer khác baseline |
| Freshness | Warning | N/A | N/A | Baseline có 3 future dates |

1. Drop 4 latest records và shift 8 dates → tuổi trung bình tăng 16.5253 ngày → chưa có corrupted retrieval metric để chứng minh tác động tới agent.
2. Rebuild từ raw → repaired drift về 0 ở row count/summary chars/age → agent recovery chưa được xác nhận vì thiếu re-index/evaluation.

Về rủi ro, `drop_latest` đáng chú ý nhất với source owner vì record bị xóa không thể được retrieval tìm thấy. Kết quả khác kỳ vọng là chất lượng giản lược trong comparison lại tăng từ 0.3061 lên 0.3586 sau corruption; nguyên nhân có thể do drop/noise làm số summary được coi là non-empty thay đổi. Tôi chỉ coi duplicate/drift là bằng chứng chắc chắn cho đến khi thống nhất scorer.

## 9. Điều học được và hướng cải thiện

1. Raw response bất biến là nền tảng của lineage và repair, không chỉ là file trung gian.
2. Completeness và freshness phải được quan sát độc lập; corpus có thể retrieval tốt nhưng vẫn thiếu nhiều summary và có ngày tương lai.
3. Stable document identity là điều kiện để metric retrieval có nghĩa qua nhiều trạng thái.

Nếu có thêm thời gian, tôi sẽ bổ sung manifest ingestion gồm endpoint, params, `fetched_at`, status, response hash và count trước/sau parse. Cải thiện được đo bằng khả năng tái dựng cùng raw set và giải thích mọi record bị loại mà không cần truy cập API lại.

## 10. Cam kết của thành viên

- [x] Nội dung phản ánh đúng vai trò và trạng thái artifact.
- [x] Tôi có thể giải thích luồng end-to-end, không chỉ ingestion.
- [x] Mọi kết luận định lượng đều có artifact đối chiếu.
- [x] Phần chưa chạy được được ghi rõ, không nhận là đã hoàn thành.
- [x] Báo cáo không chứa `.env`, API key, token hoặc secret.
- [x] Báo cáo có phân tích riêng, không sao chép nguyên văn báo cáo nhóm/thành viên khác.

**Họ và tên:** Nguyễn Đức Dũng  
**Ngày xác nhận:** 2026-08-06
