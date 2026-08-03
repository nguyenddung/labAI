# Báo Cáo Nhóm — Lab 7: Embedding & Vector Store

**Nhóm:** T010
**Thành viên:** Nguyễn Mai Hoàng Anh (2A202601118), Phan Văn Tình (2A202601430), Nguyễn Đức Dũng (2A202601096), Nguyễn Châu Thanh (2A202601382)
**Ngày:** 03/08/2026

> Báo cáo sử dụng kết quả có thể tái tạo từ `scripts/evaluate_phase2.py` và dữ liệu chi tiết trong `report/phase2_results.json`. Backend chính thức là `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`; không dùng mock embedding để kết luận chất lượng retrieval.

**Tổng điểm phần nhóm: 40** = Lựa chọn tài liệu (10) + Thiết kế chiến lược (15) + Chất lượng truy xuất (10) + Thuyết trình (5).

---

## 1. Lựa chọn tài liệu (Document Set Quality) — Nhóm (10 điểm)

### Phạm vi bộ tài liệu

**Chủ đề cố định K4:** Chính sách thương mại điện tử và hỗ trợ khách hàng.

**Phạm vi cụ thể:** Quy định trả hàng/hoàn tiền cho người mua trên Shopee và quy định niêm yết, quảng bá sản phẩm cho người bán trên TikTok Shop Việt Nam. Phạm vi này tạo hai nhóm metadata rõ ràng (`buyer` và `seller`) để kiểm tra cả truy xuất ngữ nghĩa lẫn lọc theo vai trò.

### Danh sách tài liệu

| # | Tên tài liệu | Nguồn công khai | Ngày lấy / Phiên bản | Số ký tự | Metadata chính |
|---|---|---|---|---:|---|
| 1 | Chính sách trả hàng và hoàn tiền Shopee | [Shopee Help Center](https://help.shopee.vn/portal/4/article/77251?seo=1) | 2026-08-03 / `not-stated` | 1.346 | `shopee`, `both`, `returns-policy`, `vi` |
| 2 | Điều kiện và thời hạn yêu cầu trả hàng Shopee | [Shopee Help Center](https://help.shopee.vn/portal/4/article/188931-%5BTr%E1%BA%A3-h%C3%A0ng/Ho%C3%A0n-ti%E1%BB%81n%5D-Nh%E1%BB%AFng-quy-%C4%91%E1%BB%8Bnh-chung-v%E1%BB%81-Tr%E1%BA%A3-h%C3%A0ng/Ho%C3%A0n-ti%E1%BB%81n-c%E1%BB%A7a-Shopee) | 2026-08-03 / `not-stated` | 1.190 | `shopee`, `buyer`, `return-eligibility`, `vi` |
| 3 | Phương thức gửi hàng hoàn trả và phí hoàn trả Shopee | [Shopee Help Center](https://help.shopee.vn/portal/4/article/189477-%5BTr%E1%BA%A3-h%C3%A0ng/-Ho%C3%A0n-ti%E1%BB%81n%5D-C%C3%A1c-ph%C6%B0%C6%A1ng-th%E1%BB%A9c-g%E1%BB%ADi-h%C3%A0ng-ho%C3%A0n-tr%E1%BA%A3-v%C3%A0-ph%C3%AD-ho%C3%A0n-tr%E1%BA%A3) | 2026-08-03 / `not-stated` | 1.214 | `shopee`, `buyer`, `return-shipping`, `vi` |
| 4 | Sản phẩm bị cấm và không được hỗ trợ trên TikTok Shop | [TikTok Shop Academy](https://seller-vn.tiktok.com/university/essay?default_language=vi-VN&knowledge_id=7045464018339600) | 2026-08-03 / 2026-05-11 | 1.047 | `tiktok-shop`, `seller`, `listing-compliance`, `vi` |
| 5 | Chính sách nội dung TikTok Shop | [TikTok Shop Academy](https://seller-vn.tiktok.com/university/essay?course_type=1&from=search&knowledge_id=6837773789480706&role=1) | 2026-08-03 / 2026-03-17 | 1.056 | `tiktok-shop`, `seller`, `content-policy`, `vi` |
| 6 | Tránh quảng bá sản phẩm không nhất quán | [TikTok Shop Academy](https://seller-vn.tiktok.com/university/essay?knowledge_id=6388742173902593&lang=vi-VN) | 2026-08-03 / 2026-01-22 | 1.017 | `tiktok-shop`, `seller`, `content-accuracy`, `vi` |

Mỗi file là bản tóm lược tiếng Việt phục vụ lab, chỉ giữ thông tin cần cho benchmark và luôn dẫn URL gốc. File `data/k4_ecommerce/sources.csv` ánh xạ một-một giữa sáu `doc_id` và sáu nguồn.

**Danh sách kiểm tra quản trị dữ liệu:**

- [x] Corpus gồm 6 tài liệu trong yêu cầu 5–10 tài liệu và cùng phạm vi chính sách TMĐT.
- [x] Chỉ dùng trang công khai của Shopee và TikTok Shop; không chứa dữ liệu cá nhân, đăng nhập hoặc tài liệu nội bộ.
- [x] Mỗi tài liệu có `source_url`, `retrieved_at`, `document_version`, `customer_role` và metadata lọc bổ sung.
- [x] Nội dung được tóm lược, có cảnh báo phải đối chiếu nguồn gốc vì chính sách có thể thay đổi.

### Cấu trúc Metadata

| Trường metadata | Kiểu | Ví dụ | Lợi ích cho retrieval |
|---|---|---|---|
| `doc_id` | string | `shopee-return-eligibility` | ID ổn định để truy vết, đánh giá và xóa mọi chunk của một tài liệu. |
| `title` | string | `Điều kiện và thời hạn yêu cầu trả hàng Shopee` | Giúp hiển thị nguồn và bảo toàn chủ đề khi chunk theo heading. |
| `source_url` | string | URL trang Shopee/TikTok | Cho phép kiểm chứng câu trả lời với nguồn gốc. |
| `retrieved_at` | date string | `2026-08-03` | Phát hiện tài liệu cần thu thập lại khi quá cũ. |
| `document_version` | string | `2026-05-11` | Phân biệt phiên bản chính sách; dùng `not-stated` nếu nguồn không nêu. |
| `platform` | string | `tiktok-shop` | Lọc theo nền tảng khi câu hỏi chỉ áp dụng cho một sàn. |
| `customer_role` | string | `buyer`, `seller`, `both` | Ngăn trả quy trình dành cho sai đối tượng. |
| `category` | string | `return-shipping` | Thu hẹp truy xuất theo loại chính sách. |
| `language` | string | `vi` | Hữu ích khi corpus có nhiều ngôn ngữ. |
| `chunk_index` | integer | `2` | Xác định chính xác chunk cung cấp bằng chứng. |

---

## 2. Thiết kế chiến lược (Strategy Design) — Nhóm (15 điểm)

### Thiết lập so sánh

Tất cả chiến lược dùng cùng 6 tài liệu, đúng 5 câu hỏi, `top_k=3` và cùng multilingual embedder. Agent offline chọn các câu bằng chứng từ context để không phụ thuộc API trả phí. Một chunk được tính là liên quan khi đúng `doc_id` và chứa ít nhất một nửa số cụm bằng chứng trong `answer_terms`; điểm mỗi câu là 2 nếu bằng chứng ở top-1 và câu trả lời đủ, 1 nếu bằng chứng chỉ ở top-2/top-3 hoặc câu trả lời thiếu, 0 nếu không có bằng chứng trong top-3.

### Phân tích đường cơ sở

`ChunkingStrategyComparator(chunk_size=400)` được chạy trên ba tài liệu đại diện:

| Tài liệu | Chiến lược | Số chunk | Độ dài TB | Nhận xét mạch lạc |
|---|---|---:|---:|---|
| `shopee-return-eligibility` | Fixed (`fixed_size`) | 4 | 335,00 | Kích thước đều nhưng có thể cắt giữa quy tắc 15/20 ngày. |
| `shopee-return-eligibility` | Sentence (`by_sentences`) | 3 | 395,00 | Giữ trọn câu và nhóm điều kiện khá tốt. |
| `shopee-return-eligibility` | Recursive (`recursive`) | 5 | 236,60 | Giữ ranh giới heading/đoạn tốt, chunk nhỏ hơn. |
| `shopee-return-shipping-fees` | Fixed (`fixed_size`) | 4 | 341,00 | Dễ dự đoán nhưng có thể tách hai trường hợp toàn bộ/một phần. |
| `shopee-return-shipping-fees` | Sentence (`by_sentences`) | 3 | 403,00 | Bảo toàn so sánh trong câu, có chunk hơi vượt mục tiêu. |
| `shopee-return-shipping-fees` | Recursive (`recursive`) | 5 | 241,20 | Phân tách tốt theo mục phí và hình thức trả. |
| `tiktok-inconsistent-promotion` | Fixed (`fixed_size`) | 3 | 372,33 | Đủ nội dung nhưng có nguy cơ cắt danh sách ví dụ. |
| `tiktok-inconsistent-promotion` | Sentence (`by_sentences`) | 2 | 506,50 | Rất mạch lạc nhưng chunk dài hơn mục tiêu 400. |
| `tiktok-inconsistent-promotion` | Recursive (`recursive`) | 4 | 252,75 | Tách khái niệm, ví dụ và khuyến nghị rõ ràng. |

### Chiến lược của từng thành viên

| Thành viên | Cấu hình | Lý do thử nghiệm |
|---|---|---|
| Nguyễn Mai Hoàng Anh | Heading-aware + Recursive 700 | Giữ tiêu đề chính sách cùng từng mục; chỉ đệ quy khi một mục vượt kích thước. |
| Phan Văn Tình | Sentence, 2 câu/chunk | Ưu tiên câu hoàn chỉnh và tăng độ chi tiết của kết quả. |
| Nguyễn Đức Dũng | Fixed 500, overlap 50 | Baseline có overlap vừa đủ để giữ thông tin sát ranh giới. |
| Nguyễn Châu Thanh | Recursive 450 | Ưu tiên đoạn/heading rồi mới tách theo câu và từ. |

Phần tùy chỉnh của Hoàng Anh nằm trong `scripts/evaluate_phase2.py`:

```python
class HeadingRecursiveChunker:
    def chunk(self, text: str) -> list[str]:
        title_match = re.search(r"^#\s+.+$", text, flags=re.MULTILINE)
        title = title_match.group(0) if title_match else ""
        body = text[title_match.end():] if title_match else text
        sections = re.split(r"(?=^##\s)", body, flags=re.MULTILINE)
        # Gắn lại tiêu đề cấp 1 và recursive-split từng section quá dài.
```

### So Sánh Giữa Các Thành Viên

| Thành viên | Chiến lược | Chunk / độ dài TB | Hit@1 | Hit@3 | MRR | Điểm (/10) | Điểm mạnh | Điểm yếu |
|---|---|---|---:|---:|---:|---:|---|---|
| Nguyễn Mai Hoàng Anh | Heading + Recursive 700 | 17 / 434,59 | 4/5 | 5/5 | 0,90 | 9 | Giữ tiêu đề với nội dung, tốt cho chính sách có mục rõ. | Q4 ưu tiên mục trách nhiệm trước mục định nghĩa. |
| Phan Văn Tình | Sentence 2 | 23 / 297,17 | 4/5 | 5/5 | 0,90 | 9 | Chi tiết, bốn câu ở top-1. | Bằng chứng Q2 nằm ở top-2. |
| Nguyễn Đức Dũng | Fixed 500/50 | 18 / 415,00 | 5/5 | 5/5 | 1,00 | 10 | Ít chunk, retrieval rất tốt trên corpus ngắn. | Có thể cắt giữa câu và phụ thuộc overlap. |
| Nguyễn Châu Thanh | Recursive 450 | 22 / 310,82 | 5/5 | 5/5 | 1,00 | 10 | Cân bằng tốt nhất giữa mạch lạc và độ chi tiết. | Tạo nhiều chunk hơn Fixed 500. |

**Chiến lược tốt nhất:** Recursive 450 là lựa chọn mặc định tốt nhất cho corpus này. Nó cùng đạt 10/10 như Fixed 500/50 nhưng giữ được ranh giới cấu trúc tự nhiên hơn và có độ dài trung bình 310,82 ký tự, giảm nguy cơ đưa phần không liên quan vào context. Fixed 500/50 vẫn là baseline rất mạnh vì tài liệu ngắn và overlap 50 đủ bù cho các điểm cắt.

---

## 3. Câu hỏi đánh giá & Chất lượng truy xuất (Retrieval Quality) — Nhóm (10 điểm)

### Năm câu hỏi và câu trả lời chuẩn

| # | Câu hỏi | Câu trả lời chuẩn | Tài liệu/chunk chứa thông tin |
|---|---|---|---|
| 1 | Thời hạn yêu cầu trả hàng Shopee đối với đơn thông thường và thực phẩm tươi sống hoặc đông lạnh là bao lâu? | Đơn thông thường: 15 ngày từ khi giao thành công; thực phẩm tươi sống/đông lạnh: 24 giờ, trừ lý do chưa nhận hàng. | `shopee-return-eligibility`, mục “Thời hạn gửi yêu cầu”. |
| 2 | Người mua phải đóng gói và cung cấp bằng chứng gì khi hoàn trả sản phẩm Shopee? | Đủ phụ kiện, hóa đơn GTGT, tem/phiếu bảo hành nếu có, hàng nguyên vẹn; quay video hoặc chụp ảnh khi nhận và đóng gói. | `shopee-returns-policy`, mục “Yêu cầu đối với sản phẩm hoàn trả”. |
| 3 | Phí vận chuyển ban đầu được xử lý thế nào khi trả toàn bộ sản phẩm so với chỉ trả một số sản phẩm? | Trả toàn bộ và được hoàn đủ thì phí ban đầu được hoàn; chỉ trả một số sản phẩm thì phí ban đầu không được hoàn. | `shopee-return-shipping-fees`, mục “Phí vận chuyển ban đầu”. |
| 4 | TikTok Shop phân biệt sản phẩm bị cấm và sản phẩm không được hỗ trợ thế nào? | Bị cấm là pháp luật Việt Nam cấm bán; không được hỗ trợ là nền tảng không cho bán dù có thể vẫn hợp pháp. | `tiktok-prohibited-products`, mục “Phân biệt hai nhóm sản phẩm”. |
| 5 | Trong tài liệu dành cho người bán, nội dung mô tả sản phẩm do AI tạo phải đáp ứng yêu cầu gì? | Phản ánh chính xác sản phẩm thực tế và trùng khớp bài niêm yết về hình thức, tính năng, màu sắc, kích thước. | `tiktok-inconsistent-promotion`, mục “Khái niệm”; lọc `customer_role=seller`. |

### Tổng hợp chất lượng truy xuất

| # | Chiến lược tốt nhất cho câu này | Có chunk liên quan trong top-3? | Kết quả nổi bật |
|---|---|---|---|
| 1 | Heading + Recursive 700 | Có, top-1 | Score top-1 `0.837489`; mục thời hạn được giữ cùng tiêu đề tài liệu. |
| 2 | Recursive 450 | Có, top-1 | Score top-1 `0.787253`; context chứa cả yêu cầu đóng gói và bằng chứng. |
| 3 | Sentence 2 | Có, top-1 | Score top-1 `0.786522`; câu trả lời đủ cả trường hợp toàn bộ và một phần. |
| 4 | Sentence 2 | Có, top-1 | Score top-1 `0.845271`; định nghĩa hai loại sản phẩm đứng đầu. |
| 5 | Recursive 450 | Có, top-1 | Score top-1 `0.819917`; truy xuất đúng yêu cầu cho nội dung AI. |

Mọi chiến lược đều đạt Hit@3 `5/5`. Chênh lệch chủ yếu xuất hiện ở Hit@1 và việc một chunk có giữ đủ hai vế của câu trả lời hay không.

### Tác động của metadata filter

Câu 5 dùng `metadata_filter={"customer_role": "seller"}`. Với chiến lược Heading + Recursive, top-3 không lọc gồm hai chunk `tiktok-inconsistent-promotion` và một chunk `shopee-returns-policy`; sau lọc, chunk Shopee dành cho cả buyer/seller bị loại và được thay bằng `tiktok-content-policy`. Kết quả đúng vẫn ở top-1 nhưng context sạch hơn, chứng minh filter cải thiện precision và giảm nguy cơ trộn quy trình khác vai trò.

### Failure case

Heading + Recursive 700 truy xuất đúng tài liệu Q4 ở top-1, nhưng chunk top-1 (`0.851962`) là mục “Trách nhiệm của người bán”; mục “Phân biệt hai nhóm sản phẩm” chứa đầy đủ hai định nghĩa đứng top-2 (`0.845271`). Việc gắn lại tiêu đề cấp một giúp giữ chủ đề nhưng làm các mục trong cùng tài liệu có score rất sát nhau. Cách cải thiện là tăng trọng số cho heading cấp hai, rerank theo cụm từ “phân biệt”, hoặc ghép các chunk liền kề cùng `doc_id` trước khi tạo câu trả lời.

---

## 4. Thuyết trình (Demo) & Bài học nhóm — Nhóm (5 điểm)

### Những phân tích nhóm sẽ trình bày

- Mock embedding cho score gần ngẫu nhiên, còn multilingual model đưa cả 5 câu hỏi về đúng tài liệu trong top-3 ở mọi chiến lược; backend phải được giữ cố định khi so sánh chunking.
- Fixed 500/50 và Recursive 450 cùng đạt 10/10, nhưng Recursive tạo chunk mạch lạc hơn; điểm bằng nhau không có nghĩa hai chiến lược có cùng rủi ro khi corpus mở rộng.
- Metadata filter không nhất thiết đổi top-1, nhưng loại nguồn sai vai trò khỏi context và giúp câu trả lời an toàn, dễ truy vết hơn.

### Bài học khi so sánh

Cùng dữ liệu và model, thay đổi ranh giới chunk đã làm Hit@1 dao động từ 4/5 đến 5/5 và điểm từ 9/10 đến 10/10. Chunk nhỏ tăng precision cục bộ nhưng có thể làm mất câu trả lời nhiều vế; chunk theo câu/heading dễ đọc hơn nhưng cần tránh tạo chunk chỉ có tiêu đề hoặc quá dài.

### Nếu làm lại

Nhóm sẽ bổ sung thêm chính sách từ một nền tảng thứ ba để kiểm tra metadata `platform`, lưu lịch kiểm tra lại nguồn và loại phần ghi chú tóm lược trước khi embedding. Về retrieval, nhóm sẽ thử hybrid lexical+dense, rerank top-k và gộp các chunk liền kề cùng `doc_id` cho câu hỏi so sánh.

### Kịch bản demo ngắn

1. Chạy `python scripts/evaluate_phase2.py --provider local --output report/phase2_results.json`.
2. So sánh bảng 4 chiến lược và mở Q4 để minh họa failure của chiến lược theo heading.
3. Chạy Q5 có/không có `customer_role=seller` và chỉ ra chunk sai vai trò bị loại.
4. Mở `source_url` của chunk top-1 để xác minh câu trả lời chuẩn.

---

## Tự Đánh Giá (Phần Nhóm)

| Tiêu chí | Điểm tự đánh giá |
|---|---:|
| Lựa chọn tài liệu (Document Set Quality) | 10 / 10 |
| Thiết kế chiến lược (Strategy Design) | 15 / 15 |
| Chất lượng truy xuất (Retrieval Quality) | 10 / 10 |
| Thuyết trình (Demo) | 5 / 5 |
| **Tổng phần nhóm** | **40 / 40** |
