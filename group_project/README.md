# Sản phẩm nhóm — E-commerce Support RAG Chatbot

Nhóm T010 chọn **Yêu cầu 1: RAG Chatbot**. Ứng dụng trả lời câu hỏi về trả
hàng, hoàn tiền, thanh toán, vận chuyển và quy định người bán bằng tiếng Việt;
mỗi khẳng định được yêu cầu gắn citation tới chunk nguồn.

## Kiến trúc

```text
Streamlit chat + session history
              |
              v
Semantic search (multilingual MiniLM / Chroma) ----+
                                                    +--> RRF fusion
BM25 lexical search -------------------------------+        |
                                                            v
                                     intent routing + Qwen3-Reranker-0.6B
                                                            |
                    cosine gốc < 0.48 hoặc evidence yếu -----+
                                      |                     |
                                      v                     v
                          PageIndex / local          top-k evidence
                          structural fallback               |
                                                            v
                                            LLM + citation prompt
                                                            |
                                                            v
                                   Answer + source documents + scores
```

Điểm fallback được quyết định bằng cosine gốc của dense retrieval kết hợp evidence
coverage, không dùng điểm RRF như một xác suất. Intent routing giới hạn ứng viên
theo chủ đề rõ ràng; RRF hợp nhất thứ hạng và Qwen3-Reranker là tầng chấm độ liên
quan cuối. Nếu không có bằng chứng đủ mạnh, pipeline trả lời không thể xác minh
thay vì dùng đoạn cùng miền nhưng sai chủ đề. Khi weights Qwen hoặc API LLM/PageIndex chưa sẵn sàng, ứng dụng dùng
fallback local có đánh dấu rõ để demo không bị gián đoạn.

## Chức năng đáp ứng Yêu cầu 1

- Giao diện hội thoại Streamlit và nút xóa hội thoại.
- Conversation memory: các lượt trước được dùng để hiểu câu hỏi nối tiếp.
- Hybrid retrieval, RRF và `Qwen/Qwen3-Reranker-0.6B`.
- Chuẩn hóa tiếng Việt, mở rộng truy vấn song ngữ, intent routing và evidence gate.
- PageIndex vectorless; có local Markdown-structure fallback khi chưa có API key.
- Câu trả lời có citation và danh sách source, loại tài liệu, điểm retrieval.
- Fallback trích xuất có citation nếu hosted LLM tạm thời không truy cập được.

## Phân công

| Thành viên | MSSV | Nhiệm vụ | Trạng thái |
|---|---|---|---|
| Nguyễn Mai Hoàng Anh | 2A202601118 | Tích hợp pipeline, Qwen reranker, chatbot | Hoàn thành |
| Phan Văn Tình | 2A202601430 | Dữ liệu và lexical retrieval | Hoàn thành |
| Nguyễn Đức Dũng | 2A202601096 | Dense retrieval và kiểm thử | Hoàn thành |
| Nguyễn Châu Thanh | 2A202601382 | UI, citation và tài liệu demo | Hoàn thành |

## Chạy dự án

```powershell
# Từ thư mục DAY08_2A202601118_NguyenMaiHoangAnh
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }

# CP1: tạo snapshot, crawl/seed và chuẩn hóa
python -m src.task1_collect_legal_docs
python -m src.task2_crawl_news
python -m src.task3_convert_markdown

# CP2: tạo Chroma index
python -m src.task4_chunking_indexing

# Kiểm thử Task 1-10
python -m pytest tests/test_individual.py -v
python -m pytest tests/test_quality.py -v

# Sản phẩm nhóm
streamlit run app.py
```

Các giá trị chunking, embedding, Chroma, retrieval threshold, Ollama, PageIndex và
LLM đều được khai báo trong `.env.example`. `src/config.py` nạp `.env` theo đường
dẫn project và báo lỗi rõ ràng nếu boolean/số/threshold không hợp lệ. Chroma lưu
fingerprint của corpus cùng cấu hình embedding/chunking và tự rebuild khi chúng đổi.

Để Crawl4AI tải lại nội dung, cài Chromium bằng `python -m playwright install chromium`
rồi đặt `RAG_ENABLE_CRAWLING=1`. Task 7 mặc định tìm model Qwen3-Reranker trong
Ollama tại `http://127.0.0.1:11434`; nếu tag khác, đặt `OLLAMA_RERANKER_MODEL`.
Hãy mở Ollama Desktop hoặc chạy `ollama serve`, rồi dùng `ollama list` để kiểm tra
tag. Nếu Ollama chạy ở máy/WSL khác, đặt `OLLAMA_BASE_URL` tới API có thể truy cập.
Không phải mọi bản GGUF cộng đồng đều xuất được logit `yes/no`; backend `auto` sẽ
probe một lần, ghi `reranker_fallback_reason` và cách ly tag không tương thích để
không làm chậm các câu hỏi tiếp theo.
Để cho phép tải model chưa có trong Hugging Face cache, đặt `RAG_ALLOW_MODEL_DOWNLOADS=1`.
Không cần khóa PageIndex để chạy demo vì local structural fallback luôn sẵn có.

## Kịch bản demo

1. Hỏi: “Shopee hỗ trợ những phương thức thanh toán nào?” và mở danh sách nguồn.
2. Hỏi nối tiếp: “Sau khi đặt rồi có đổi được không?” để minh họa memory.
3. Hỏi: “Thời hạn trả thực phẩm đông lạnh là bao lâu?” để kiểm tra điều kiện 24 giờ.
4. Tăng threshold hoặc hỏi một chuỗi lạ để giải thích PageIndex fallback.
5. Hỏi: “Cách mua hàng trên Shopee của quốc gia khác?” để minh họa corpus quốc tế.

## Giới hạn

Dữ liệu là snapshot có dẫn URL nguồn, phù hợp mục đích lab. Chính sách nền tảng
có thể thay đổi; khi áp dụng thực tế phải thu thập lại và kiểm tra trang chính thức.
Các file trong `evaluation/` thuộc **Yêu cầu 2** và không phải deliverable mà nhóm
T010 lựa chọn trong Day 08.
