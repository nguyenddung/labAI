# Hướng dẫn chạy bài lab — Day 22: LangSmith + Prompt Versioning

Code của cả bốn bước đã được hoàn thiện. Tài liệu này tập trung vào việc cấu
hình, chạy bài, kiểm tra kết quả và thu thập đúng các bằng chứng trong rubric.

## 1. Chuẩn bị môi trường

Chạy các lệnh sau từ thư mục gốc của repository.

### PowerShell (Windows)

```powershell
py -m venv .venv
& .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Nếu execution policy không cho phép activate, bạn vẫn có thể gọi trực tiếp
`.\.venv\Scripts\python.exe` như các lệnh ở phần dưới.

### macOS/Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

## 2. Cấu hình `.env`

Tối thiểu, hãy thay các placeholder sau:

```env
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=lsv2_...
LANGSMITH_PROJECT=day22-lab
LANGSMITH_PROMPT_V1_NAME=ten-cua-ban-rag-prompt-v1
LANGSMITH_PROMPT_V2_NAME=ten-cua-ban-rag-prompt-v2

PROVIDER=openai
EMBEDDING_PROVIDER=openai
OPENAI_API_KEY=sk-...
```

`PROVIDER` chọn LLM; `EMBEDDING_PROVIDER` chọn model embedding độc lập:

| LLM provider | Giá trị `PROVIDER` | Embedding có thể dùng |
|---|---|---|
| OpenAI | `openai` | `openai`, `gemini`, `ollama` |
| Gemini | `gemini` | `openai`, `gemini`, `ollama` |
| Anthropic | `anthropic` | `openai`, `gemini`, `ollama` |
| Ollama | `ollama` | `openai`, `gemini`, `ollama` |
| OpenRouter | `openrouter` | `openai`, `gemini`, `ollama` |

Ví dụ, nếu dùng Anthropic cho LLM và Gemini cho embeddings, phải có cả
`ANTHROPIC_API_KEY`, `GOOGLE_API_KEY` và:

```env
PROVIDER=anthropic
EMBEDDING_PROVIDER=gemini
```

Nếu chạy hoàn toàn local bằng Ollama:

```powershell
ollama pull llama3.1
ollama pull nomic-embed-text
```

Sau đó đặt `PROVIDER=ollama` và `EMBEDDING_PROVIDER=ollama`. Bước 1–2 cần
`LANGSMITH_API_KEY` vì rubric yêu cầu traces và Prompt Hub. Bước 3 chủ động tắt
tracing cho dataset đánh giá; Bước 4 chạy offline.

Không commit `.env`; repository đã cấu hình `.gitignore` để loại tệp này.

## 3. Kiểm tra cấu hình và code offline

PowerShell:

```powershell
& .\.venv\Scripts\python.exe src\config.py
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

macOS/Linux:

```bash
.venv/bin/python src/config.py
.venv/bin/python -m unittest discover -s tests -v
```

`config.py` trả mã lỗi khác 0 nếu thiếu key, tracing chưa bật hoặc provider không
hợp lệ. Bộ test offline không dùng API key và không gửi trace ra ngoài.

## 4. Chạy từng bước

Các lệnh PowerShell dưới đây chạy từ thư mục gốc. Trên macOS/Linux, thay
`.\.venv\Scripts\python.exe` bằng `.venv/bin/python` và dấu `\` trong đường dẫn
bằng `/`.

### Bước 1 — RAG + LangSmith tracing

```powershell
& .\.venv\Scripts\python.exe src\01_langsmith_rag_pipeline.py
```

Script chia knowledge base thành chunk 500 ký tự, overlap 50, index bằng FAISS,
tạo retriever `k=3`, rồi chạy đúng 50 câu hỏi qua LCEL chain. Hàm `ask()` được
gắn `@traceable(name="rag-query")`.

Sau khi chạy:

1. Mở project trong LangSmith và lọc run `rag-query`.
2. Xác nhận có ít nhất 50 traces; mở một trace để thấy question, retrieval/context
   và answer trong cây run.
3. Lưu ảnh thành `evidence/01_langsmith_traces.png`.

Chỉ dùng knowledge base/câu hỏi mẫu cho project được chia sẻ công khai; không
đưa dữ liệu thật hoặc PII vào trace.

### Bước 2 — Prompt Hub + A/B routing

Hai prompt dùng chung nằm ở `src/prompt_versions.py`: V1 ngắn gọn/thân thiện,
V2 có cấu trúc Answer/Evidence/Confidence. Script bắt buộc push và pull lại cả
hai prompt từ Hub; lỗi Hub sẽ làm bước chạy thất bại, không báo thành công giả.

```powershell
& .\.venv\Scripts\python.exe src\02_prompt_hub_ab_routing.py 2>&1 |
  Tee-Object -FilePath evidence\02_ab_routing_log.txt
```

Sau khi chạy:

1. Kiểm tra log đủ 50 câu và có cả `[prompt-v1]` lẫn `[prompt-v2]`.
2. Mở Prompt Hub, xác nhận hai tên đã đặt trong `.env` tồn tại.
3. Lưu ảnh thành `evidence/02_prompt_hub.png`.

Router dùng MD5 của `request_id`, vì vậy cùng ID luôn đi vào cùng phiên bản.

### Bước 3 — RAGAS evaluation

```powershell
& .\.venv\Scripts\python.exe src\03_ragas_evaluation.py
```

Bước này tạo 50 câu trả lời cho mỗi prompt (100 tổng cộng), sau đó tính đủ bốn
metric: `faithfulness`, `answer_relevancy`, `context_recall` và
`context_precision`. Có thể mất nhiều phút và phát sinh chi phí API.

Script chỉ ghi báo cáo khi mỗi metric có đủ 50 điểm hợp lệ. Khi hoàn tất, nó:

- ghi `data/ragas_report.json`;
- sao chép sang `evidence/03_ragas_report.json`;
- cập nhật phân tích V1/V2 trong `evidence/README.md`;
- trả lỗi nếu faithfulness của cả hai phiên bản đều dưới `0.8`.

Chụp bảng điểm terminal và lưu thành `evidence/03_ragas_scores.png`.

### Bước 4 — Guardrails validators

Bước này không cần API key. Hai lệnh sau vừa chạy assertions vừa tạo log UTF-8:

```powershell
& .\.venv\Scripts\python.exe src\04_guardrails_validator.py `
  --demo pii --evidence-log evidence\04_pii_demo_log.txt

& .\.venv\Scripts\python.exe src\04_guardrails_validator.py `
  --demo json --evidence-log evidence\04_json_demo_log.txt
```

PII demo có 6 case (email, phone, SSN, thẻ, nhiều PII và input sạch). JSON demo
có 5 case (JSON hợp lệ, markdown fences, nháy đơn, trailing comma và fallback).

## 5. Chạy qua `run_all.py`

```powershell
& .\.venv\Scripts\python.exe src\run_all.py
& .\.venv\Scripts\python.exe src\run_all.py --step 4
```

Lệnh đầu chạy tuần tự cả bốn bước; lệnh sau chỉ chạy Bước 4. Runner trả mã lỗi
khác 0 nếu bất kỳ bước nào thất bại.

## 6. Checklist bằng chứng

Trước khi nộp, `evidence/` cần đủ bảy tệp thật:

- [ ] `01_langsmith_traces.png` — ít nhất 50 traces của Bước 1.
- [ ] `02_prompt_hub.png` — hai prompt trên Hub.
- [ ] `02_ab_routing_log.txt` — 50 query, có cả V1 và V2.
- [ ] `03_ragas_scores.png` — bảng bốn metric của cả hai phiên bản.
- [ ] `03_ragas_report.json` — bản sao báo cáo thật.
- [ ] `04_pii_demo_log.txt` — ít nhất 5 case.
- [ ] `04_json_demo_log.txt` — ít nhất 4 case.

Điền URL GitHub public và URL LangSmith public project vào
`evidence/README.md`. Không dùng điểm số, log hoặc ảnh mẫu.

## 7. Xử lý lỗi thường gặp

- `Thiếu biến môi trường`: sửa `.env`, bảo đảm không để nguyên `your_...`.
- Anthropic/OpenRouter vẫn báo thiếu key embedding: đặt
  `EMBEDDING_PROVIDER=gemini` hoặc `ollama`, hoặc cung cấp `OPENAI_API_KEY`.
- Không có trace: đặt `LANGSMITH_TRACING=true`, kiểm tra key/project rồi chạy lại.
- Push/pull Hub lỗi: đổi hai tên prompt thành tên duy nhất và kiểm tra quyền API key.
- Ollama kết nối lỗi: khởi động Ollama và pull cả model chat lẫn embedding.
- RAGAS gặp rate limit: đợi quota hồi phục rồi chạy lại; báo cáo một phần sẽ không
  được ghi đè lên kết quả hoàn chỉnh.

## 8. Trước khi push GitHub

```powershell
git status --short
git check-ignore .env
git diff --check
```

Chỉ push khi `.env` được ignore và cả bảy bằng chứng đã được kiểm tra thủ công.
