# Báo Cáo Cá Nhân — Lab 7: Embedding & Vector Store

**Họ tên:** Nguyễn Mai Hoàng Anh
**Nhóm:** T010
**Ngày:** 3/8/2026

> **Nộp 1 bản / sinh viên.** Phần nhóm (lựa chọn tài liệu, thiết kế chiến lược, bộ câu hỏi đánh giá, demo) nộp chung 1 bản trong `REPORT_NHOM.md`. Chi tiết thang điểm: `docs/SCORING.md`.

**Tổng điểm phần cá nhân: 60** = Khởi động (5) + Hướng tiếp cận (10) + Hoàn thiện code (30) + Dự đoán độ tương tự (5) + Kết quả truy xuất của tôi (10).

---

## 1. Khởi động (Warm-up) — Cá nhân (5 điểm)

### Độ tương tự Cosine (Cosine Similarity) (Bài tập 1.1)

**Độ tương tự cosine cao (High cosine similarity) nghĩa là gì?**

> Độ tương tự cosine cao nghĩa là hai vector embedding gần cùng hướng, vì vậy hai đoạn văn thường được mô hình biểu diễn là gần nhau về ý nghĩa. Điểm gần `1` biểu thị rất tương đồng, gần `0` là ít liên quan và gần `-1` là ngược hướng.

**Ví dụ có độ tương tự CAO:**

- Câu A: Người bán phải cung cấp thông tin sản phẩm chính xác.
- Câu B: Thông tin về giá và mô tả sản phẩm cần chính xác.
- Tại sao tương đồng: Cả hai câu đều nói về nghĩa vụ cung cấp thông tin chính xác khi đăng sản phẩm.

**Ví dụ có độ tương tự THẤP:**

- Câu A: Chính sách đổi trả bảo vệ quyền lợi của người mua.
- Câu B: Python là một ngôn ngữ lập trình bậc cao.
- Tại sao khác: Hai câu thuộc hai chủ đề độc lập là chính sách thương mại điện tử và ngôn ngữ lập trình.

**Tại sao độ tương tự cosine (cosine similarity) được ưu tiên hơn khoảng cách Euclid (Euclidean distance) cho text embeddings?**

> Cosine similarity tập trung vào hướng của vector và ít bị ảnh hưởng bởi độ lớn của embedding, trong khi khoảng cách Euclid thay đổi theo cả hướng lẫn độ lớn. Vì ý nghĩa của text embedding thường được mã hóa chủ yếu qua hướng, cosine phù hợp hơn để xếp hạng mức liên quan ngữ nghĩa.

### Bài toán tính toán Chunking (Bài tập 1.2)

**Tài liệu 10,000 ký tự, chunk_size=500, overlap=50. Bao nhiêu chunks?**

> Số chunk = `ceil((10,000 - 50) / (500 - 50)) = ceil(9,950 / 450) = ceil(22.111...) = 23`.
>
> **Đáp án: 23 chunks.**

**Nếu độ chồng chéo (overlap) tăng lên 100, số lượng chunk thay đổi thế nào? Tại sao muốn độ chồng chéo nhiều hơn?**

> Khi overlap tăng lên 100, số chunk là `ceil((10,000 - 100) / (500 - 100)) = ceil(9,900 / 400) = 25`, tức tăng từ 23 lên 25. Overlap lớn hơn giúp giữ ngữ cảnh ở ranh giới giữa hai chunk, nhưng đổi lại làm tăng dữ liệu trùng lặp, dung lượng lưu trữ và chi phí embedding/truy xuất.

---

## 2. Hướng tiếp cận của tôi (My Approach) — Cá nhân (10 điểm)

Giải thích cách tiếp cận của bạn khi lập trình (implement) các phần chính trong gói `src`.

### Các hàm chia nhỏ (Chunking Functions)

**`SentenceChunker.chunk`** — hướng tiếp cận:

> Tôi dùng regex `(?<=[.!?])(?:[ \t]+|\r?\n+)` để tách tại khoảng trắng hoặc xuống dòng đứng sau `.`, `!`, `?`, đồng thời giữ dấu câu ở câu phía trước. Sau đó tôi loại phần rỗng, `strip()` khoảng trắng và ghép tối đa `max_sentences_per_chunk` câu; chuỗi rỗng hoặc chỉ có khoảng trắng trả về danh sách rỗng.

**`RecursiveChunker.chunk` / `_split`** — hướng tiếp cận:

> Thuật toán thử lần lượt các separator `\n\n`, `\n`, `. `, khoảng trắng và cuối cùng là ký tự. Các mảnh nhỏ được ghép tham lam đến gần `chunk_size`; mảnh còn quá dài được xử lý đệ quy bằng separator tiếp theo, đồng thời separator được giữ lại để tránh mất dấu câu hoặc cấu trúc. Base case là đoạn đã không vượt `chunk_size`; separator rỗng cắt theo ký tự, còn danh sách separator tùy chỉnh đã hết thì giữ nguyên phần không thể tách.

### Lớp EmbeddingStore

**`add_documents` + `search`** — hướng tiếp cận:

> `add_documents()` sao chép metadata, bổ sung `doc_id` nếu thiếu, tạo ID lưu trữ duy nhất, gọi embedding function và lưu bản ghi gồm nội dung, vector và metadata. Store luôn có bản sao trong bộ nhớ và dùng ChromaDB khi thư viện sẵn sàng; `search()` embed query, tính tích vô hướng với từng vector, sắp xếp score giảm dần và trả tối đa `top_k` kết quả.

**`search_with_filter` + `delete_document`** — hướng tiếp cận:

> `search_with_filter()` lọc ứng viên trước khi tính điểm; một bản ghi chỉ hợp lệ khi mọi cặp khóa–giá trị trong `metadata_filter` đều khớp. `delete_document()` tìm toàn bộ chunk có `metadata['doc_id']` bằng ID cần xóa, xóa đồng bộ khỏi backend tùy chọn và danh sách trong bộ nhớ, rồi trả `True` chỉ khi thực sự tìm thấy bản ghi.

### Tác tử KnowledgeBaseAgent

**`answer`** — hướng tiếp cận:

> `answer()` gọi `store.search(question, top_k)`, ghép từng chunk cùng nguồn thành khối `Context`, rồi thêm câu hỏi và chỉ dẫn chỉ được trả lời dựa trên bằng chứng đã cung cấp. Prompt cũng yêu cầu thừa nhận thiếu thông tin thay vì bịa dữ kiện; cuối cùng toàn bộ prompt được truyền vào `llm_fn` đã inject qua constructor.

---

## 3. Hoàn thiện code (Core Implementation) — Cá nhân (30 điểm)

Vượt qua bộ kiểm thử là điều kiện tính điểm phần này.

### Kết Quả Kiểm Thử (Test Results)

```
platform win32 -- Python 3.11.14, pytest-9.1.1
collected 42 items

tests/test_solution.py .......................................... [100%]

============================== 42 passed in 0.10s ==============================
```

Ngoài unit test, tôi đã chạy `python -m compileall -q src ingest.py main.py`, self-check của `ingest.py`, demo đầu-cuối trong `main.py` và kiểm tra mô phỏng nhánh ChromaDB; tất cả đều hoàn thành thành công.

**Số lượng bài test vượt qua (pass): 42 / 42**

---

## 4. Dự đoán độ tương tự (Similarity Predictions) — Cá nhân (5 điểm)

Phép đo dưới đây dùng `compute_similarity()` với mô hình đa ngôn ngữ `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, cùng backend với benchmark nhóm. Trước khi chạy, tôi dự đoán ba cặp diễn đạt cùng ý có độ tương tự cao và hai cặp khác chủ đề có độ tương tự thấp.

| Cặp | Câu A | Câu B | Dự đoán | Điểm thực tế | Đúng? |
| ---- | ------ | ------ | ----------- | ---------------- | ------- |
| 1 | Người bán phải cung cấp thông tin sản phẩm chính xác. | Thông tin về giá và mô tả sản phẩm cần chính xác. | Cao | 0.803367 | Có |
| 2 | Người mua cần gửi yêu cầu đổi trả khi hàng bị lỗi. | Khách hàng phải yêu cầu hoàn trả nếu sản phẩm không đúng mô tả. | Cao | 0.745249 | Có |
| 3 | Sản phẩm bị cấm không được đăng bán. | Người bán không được niêm yết hàng hóa thuộc danh mục cấm. | Cao | 0.807879 | Có |
| 4 | Chính sách đổi trả bảo vệ người mua. | Python là một ngôn ngữ lập trình bậc cao. | Thấp | -0.061583 | Có |
| 5 | Người bán phải phản hồi yêu cầu đổi trả. | Thời tiết hôm nay có nhiều mây. | Thấp | -0.092515 | Có |

**Kết quả nào bất ngờ nhất? Điều này nói gì về cách embeddings biểu diễn ý nghĩa?**

> Kết quả phù hợp với cả năm dự đoán. Cặp 3 cao nhất (`0.807879`) dù hai câu dùng cách diễn đạt khác nhau, cho thấy mô hình đặt các paraphrase tiếng Việt gần nhau trong không gian vector. Hai cặp khác chủ đề có điểm âm, còn ba cặp cùng ý đều trên `0.74`; điều này cũng cho thấy vì sao embedding thật cần được dùng thay cho `_mock_embed` khi đánh giá chất lượng truy xuất.

---

## 5. Kết quả truy xuất của tôi (Competition Results) — Cá nhân (10 điểm)

Tôi chạy đúng 5 câu hỏi đánh giá chung trong `data/k4_ecommerce/benchmark_queries.json` trên corpus 6 tài liệu. Pipeline dùng `KnowledgeBaseAgent`, mô hình `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` và chiến lược cá nhân **Heading-aware + Recursive 700**: chia theo tiêu đề cấp hai, gắn lại tiêu đề cấp một để giữ chủ đề, rồi chỉ recursive-split mục vượt quá 700 ký tự. Câu 5 dùng `metadata_filter={"customer_role": "seller"}`. Agent extractive làm cho lần chạy không phụ thuộc API trả phí.

Lệnh tái tạo kết quả là `python scripts/evaluate_phase2.py --provider local --output report/phase2_results.json`. Chiến lược của tôi tạo 17 chunks, độ dài trung bình 434,59 ký tự, đạt Hit@1 `4/5`, Hit@3 `5/5`, MRR `0,90` và tổng điểm `9/10`.

| # | Câu hỏi (Query) | Top-1 Chunk truy xuất được (tóm tắt) | Điểm Score | Có liên quan không? (Relevant) | Câu trả lời của Agent (tóm tắt) |
| - | ----------------- | ------------------------------------------ | ------------ | --------------------------------- | ------------------------------------- |
| 1 | Thời hạn yêu cầu trả hàng Shopee đối với đơn thông thường và thực phẩm tươi sống/đông lạnh là bao lâu? | `shopee-return-eligibility`, chunk 1: mục thời hạn gửi yêu cầu. | 0.837489 | Có, đúng top-1. | Đơn thông thường là 15 ngày từ khi giao thành công; thực phẩm tươi sống/đông lạnh là 24 giờ, trừ lý do chưa nhận hàng. |
| 2 | Người mua phải đóng gói và cung cấp bằng chứng gì khi hoàn trả sản phẩm Shopee? | `shopee-returns-policy`, chunk 0: yêu cầu với kiện hoàn trả. | 0.761435 | Có, đúng top-1. | Giữ đủ phụ kiện, hóa đơn GTGT, tem/phiếu bảo hành nếu có và hàng nguyên vẹn; quay video hoặc chụp ảnh khi nhận và đóng gói. |
| 3 | Phí vận chuyển ban đầu được xử lý thế nào khi trả toàn bộ so với chỉ trả một số sản phẩm? | `shopee-return-shipping-fees`, chunk 1: phí vận chuyển ban đầu. | 0.783166 | Có, đúng top-1. | Trả toàn bộ và được hoàn đủ thì phí ban đầu được hoàn; chỉ trả một số sản phẩm thì phí ban đầu không được hoàn. |
| 4 | TikTok Shop phân biệt sản phẩm bị cấm và sản phẩm không được hỗ trợ như thế nào? | `tiktok-prohibited-products`, chunk 1: trách nhiệm người bán. | 0.851962 | Chunk đúng tài liệu ở top-1 nhưng bằng chứng định nghĩa đầy đủ ở top-2 (`0.845271`). | Bị cấm là bị pháp luật Việt Nam cấm bán; không được hỗ trợ là nền tảng không cho bán dù sản phẩm có thể vẫn hợp pháp. |
| 5 | Nội dung mô tả sản phẩm do AI tạo phải đáp ứng yêu cầu gì? | `tiktok-inconsistent-promotion`, chunk 0 sau khi lọc `customer_role=seller`. | 0.556651 | Có, đúng top-1. | Phải phản ánh chính xác sản phẩm thực tế và khớp bài niêm yết về hình thức, tính năng, màu sắc và kích thước. |

**Bao nhiêu câu hỏi trả về chunk có liên quan trong top-3? 5 / 5.** Bốn câu có đúng bằng chứng ở top-1; câu 4 có đúng tài liệu ở top-1 nhưng mục định nghĩa đáp án ở top-2. So với mock embedding ban đầu, mô hình đa ngôn ngữ làm thứ hạng phản ánh ngữ nghĩa câu hỏi rõ ràng hơn.

**Failure case:** Ở câu 4, top-1 (`0.851962`) là mục “Trách nhiệm của người bán” trong đúng tài liệu, trong khi mục “Phân biệt hai nhóm sản phẩm” chứa đầy đủ hai định nghĩa đứng top-2 (`0.845271`). Việc lặp lại tiêu đề tài liệu trong mỗi chunk giúp giữ chủ đề nhưng cũng làm hai mục có điểm rất sát nhau. Có thể cải thiện bằng cách tăng trọng số cho heading cấp hai, rerank top-k theo cụm từ hỏi “phân biệt”, hoặc ghép các chunk liền kề cùng `doc_id` trước khi tạo câu trả lời.

**Điều hay nhất tôi học được từ thành viên khác / nhóm khác (qua demo):**

> Từ bảng so sánh chung, tôi học được rằng giữ heading làm context giúp câu 1 đạt score top-1 cao nhất, nhưng không phải lúc nào cũng tạo thứ hạng tốt nhất ở cấp mục. Recursive 450 và Fixed 500/50 cùng đạt 10/10, trong khi cấu hình của tôi đạt 9/10 vì mục định nghĩa ở câu 4 đứng top-2. Do đó cần đánh giá đồng thời Hit@k, độ đầy đủ của câu trả lời và failure case, không chỉ nhìn score cosine cao nhất.

---

## Tự Đánh Giá (Phần Cá Nhân)

| Tiêu chí                                           | Điểm tự đánh giá |
| ---------------------------------------------------- | ---------------------- |
| Khởi động (Warm-up)                               | 5 / 5                    |
| Hướng tiếp cận của tôi (My Approach)           | 10 / 10                   |
| Hoàn thiện code (Core Implementation — tests)     | 30 / 30                   |
| Dự đoán độ tương tự (Similarity Predictions) | 5 / 5                    |
| Kết quả truy xuất của tôi (Competition Results) | 9 / 10                   |
| **Tổng phần cá nhân**                      | **59 / 60**         |
