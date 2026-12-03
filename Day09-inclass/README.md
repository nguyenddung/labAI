# Day 9 — Agent Systems Code Safari

**Đối tượng:** học viên  
**Mục tiêu:** đọc / chạy / so sánh code mẫu — **không** xây agent mới từ đầu.

Môi trường: conda **`ai-lab`**. LLM mặc định: **Gemini** (`GOOGLE_API_KEY`).

---

## 0. Trước khi bắt đầu

```bash
conda activate ai-lab
cd day9-code-safari
```

### API key (LangGraph)

```bash
cd langgraph-101
cp .env.example .env
# Điền GOOGLE_API_KEY=... (hoặc GEMINI_API_KEY)
```

Kiểm tra:

```bash
python -c "from utils.models import model; print(model.invoke('Say hi in 3 words').content)"
```

### Vai trò nhóm (gợi ý)

| Vai trò | Việc chính |
|---------|------------|
| Runner | Chạy lệnh, lưu output/log |
| Code Reader | Chỉ ra function/class/decorator quan trọng |
| Flow Mapper | Vẽ luồng state / message |
| Breaker | Làm micro-change |
| Reporter | Tổng hợp + trình bày 4–5 phút |

### Sản phẩm nộp tối thiểu

1. Screenshot/log baseline chạy được  
2. Sơ đồ luồng (input → state → bước → output)  
3. 1 micro-change: **prediction trước khi chạy** + kết quả thật + giải thích  
4. Bảng “dòng code ↔ khái niệm slide”  
5. Trình bày ngắn, trả lời được câu hỏi GV  

> Điểm cao = lập luận + bằng chứng, **không** = nhiều dòng code.

---

## 1. Cấu trúc repo

```
day9-code-safari/
├── README.md                 ← bạn đang đọc (học viên)
├── COMMIT_USED.txt
├── langgraph-101/            ← A: multi-agent notebook
├── mcp-python-sdk/           ← B: MCP quickstart
└── a2a-samples/              ← C: A2A helloworld
```

| Mã | Repo | File chính | Ai làm |
|----|------|------------|--------|
| A | LangGraph 101 | `notebooks/201/multi_agent.ipynb` | **Tất cả nhóm** |
| B | MCP Python SDK | `examples/snippets/servers/mcpserver_quickstart.py` | Nửa lớp |
| C | A2A Samples | `samples/python/agents/helloworld/` | Nửa lớp kia |

---

## 2. Lộ trình làm việc (theo checkpoint)

### Checkpoint 1 — LangGraph baseline (cả lớp)

**Chạy**

```bash
conda activate ai-lab
cd langgraph-101
# Kernel Jupyter = Python (ai-lab)
jupyter lab
# Mở notebooks/201/multi_agent.ipynb
```

Chạy phần build + test multi-agent / supervisor.  
**Skip** section **Evaluations** (cần LangSmith key) trừ khi GV phát key.

**Hiểu / ghi lại**

- [ ] Entry point, chỗ tạo worker/subagent  
- [ ] Chỗ compile graph + `invoke`  
- [ ] State chung là gì? Ai append message?  
- [ ] Ai quyết định worker tiếp theo (supervisor / route)?  
- [ ] Pattern: supervisor-worker — vì sao không phải debate/pipeline thuần?  
- [ ] Vẽ sơ đồ node / edge / state / stop  

**Câu hỏi tự kiểm**

- Xóa/đổi dòng route → luồng đổi ra sao?  
- Final answer sai: phân biệt **route sai** vs **worker sai** bằng evidence nào?

---

### Checkpoint 2 — Chuyên sâu giao thức (MCP **hoặc** A2A)

Nhóm được chia 1 trong 2 nhánh.

#### Nhánh B — MCP

```bash
# Terminal 1
conda activate ai-lab
cd mcp-python-sdk
python examples/snippets/servers/mcpserver_quickstart.py

# Terminal 2
npx -y @modelcontextprotocol/inspector
```

Trong Inspector: **không** chọn `filesystem-server-default` / `everything-server-default`.  
Add server → Transport **Streamable HTTP** → URL:

```text
http://127.0.0.1:8000/mcp
```

| Tab | Thử | Kết quả kỳ vọng |
|-----|-----|-----------------|
| Tools | `add(2,3)` | `5` |
| Resources (template) | `greeting://Alice` | `Hello, Alice!` |
| Prompts | `greet_user(name=Alice, style=friendly)` | câu *Please write a … greeting…* |

**Hiểu / ghi lại**

- [ ] Phân biệt tool / resource / prompt  
- [ ] Schema đầu vào–đầu ra  
- [ ] MCP = app/model dùng **capability ngoài** (không phải agent giao việc cho agent)

#### Nhánh C — A2A

```bash
conda activate ai-lab
cd a2a-samples/samples/python/agents/helloworld
# lần đầu trên máy:
pip install -r requirements.txt

# Terminal 1
python __main__.py

# Terminal 2 (non-interactive)
python -c "from test_client import test_client_workflow; test_client_workflow('Say hello.')"
```

**Hiểu / ghi lại**

- [ ] `AgentCard`, `AgentSkill`, endpoint  
- [ ] Message / task / artifact / result  
- [ ] File: `__main__.py`, `agent_executor.py`, `test_client.py`  
- [ ] A2A = agent/service **giao việc** cho agent khác  

---

### Checkpoint 3 — Teach-back chéo

Ghép 1 nhóm MCP + 1 nhóm A2A. Điền bảng:

| Câu hỏi | MCP | A2A |
|---------|-----|-----|
| Ai cung cấp capability? | | |
| Client khám phá gì? | | |
| Đơn vị tương tác chính? | | |
| Dùng khi nào? | | |
| LangGraph đứng đâu? | | |

---

### Checkpoint 4 — Micro-change (chọn **1**)

**Bắt buộc:** ghi prediction **trước** khi chạy → chạy → so sánh → chỉ dòng code → cách rollback.

| Mã | Thay đổi | Giới hạn |
|----|----------|----------|
| D9-1 | Đổi mô tả 2 worker gần giống → xem routing đổi | ≤10 dòng |
| D9-2 | Buộc router luôn chọn 1 worker → giải thích symptom | ≤10 dòng |
| D9-3 | Giảm recursion limit / đổi điều kiện dừng | ≤5 dòng |
| D9-4 | MCP: đổi type tham số `add` hoặc resource URI | ≤10 dòng |
| D9-5 | A2A: đổi skill description hoặc client payload | ≤10 dòng |
| D9-6 | Đổi domain (CSKH / review / research) — chỉ tên worker/tool + prompt | ≤20 dòng |

---

### Checkpoint 5 — Trình bày (4–5 phút)

| Thời lượng | Nội dung |
|------------|----------|
| ~60s | Demo baseline / output |
| ~90s | Sơ đồ flow |
| ~60s | Micro-change + symptom |
| ~60s | MCP ≠ A2A; LangGraph vai trò gì |
| ~30s | Khi nào nên giữ **single-agent** |

---

## 3. Hướng nghiên cứu / tìm hiểu sâu (chọn theo nhóm)

Sau khi xong checkpoint bắt buộc, chọn **1–2** hướng để đào sâu (ghi note / slide ngắn):

### LangGraph / multi-agent

1. So sánh supervisor-worker vs pipeline vs debate vs hierarchical — đổi pattern trên giấy (không cần code đủ).  
2. Trace/reliability: field log tối thiểu để tách route-sai / worker-sai / tool-sai.  
3. Memory / checkpointer / store trong notebook — state ngắn hạn vs dài hạn.  
4. Giới hạn Gemini + tool schema (type hint bắt buộc) — bài học tương thích provider.

### MCP

5. Tool vs Resource vs Prompt trên use-case thật (CRM, docs, calculator).  
6. Boundary client–server: ai discover schema? ai enforce type?  
7. So sánh MCP Inspector vs gọi từ LangGraph node (orchestration client).

### A2A

8. AgentCard như “API catalog” giữa agents — skill discovery.  
9. Streaming vs non-streaming task lifecycle.  
10. Khi nào A2A, khi nào MCP, khi nào chỉ cần function call nội bộ.

### Câu hỏi mở (bonus)

- Thêm nhiều worker có lúc làm hệ thống **tệ hơn** single-agent — vì sao?  
- Một dòng code nào, nếu sửa, đổi control flow nhưng không đổi domain logic?

---

## 4. Lưu ý / lỗi thường gặp

| Lỗi | Cách xử lý |
|-----|------------|
| Jupyter không đúng env | Kernel → **Python (ai-lab)** |
| `LangSmithAuthError` / Evaluations | Skip phần Evaluations (cần `LANGSMITH_API_KEY`) |
| `song_title` ValidationError với Gemini | Tool phải có type hint: `song_title: str` |
| Inspector 2 server default | Đừng chọn; connect URL `http://127.0.0.1:8000/mcp` |
| A2A `ModuleNotFoundError: a2a` | `pip install -r requirements.txt` trong `ai-lab` |
| `test_client.py` EOF / interactive | Dùng `test_client_workflow(...)` |

Pin commit: xem `COMMIT_USED.txt`. Không `git pull` lung tung trong giờ học.
