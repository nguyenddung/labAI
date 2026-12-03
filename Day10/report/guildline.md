# 📌 BÁO CÁO TIẾN ĐỘ DỰ ÁN & HƯỚNG DẪN BÀI LAB (PROJECT GUIDELINE & PROGRESS TRACKER)

> 🟢 **TỔNG THỂ TIẾN ĐỘ: 90% / 100%**
> 
> - **Mã nguồn (Source Code) & Executable Pipelines:** `100% Completed` (Toàn bộ các module từ Ingestion -> Cleaning -> Vector Indexing -> Baseline -> Corruption -> Repair & Observability đã được viết và chạy thành công).
> - **Dữ liệu & Output Artifacts:** `100% Completed` (Đã sinh đầy đủ `data/raw/`, `data/clean/`, `data/eval/`, `data/results/`, `data/corrupted/`, `data/repaired/`, `data/reports/`).
> - **Báo cáo tổng kết (Documentation):** `60% In Progress` (Cần điền thông tin cá nhân MSSV, Họ tên và hoàn thiện phần nhận xét định tính trong `report/group_report.md` và `report/individual_[MSSV].md`).

---

## 📊 1. Bảng Theo Dõi Tiến Độ Chi Tiết (Progress Tracker)

| Checkpoint | Nội dung công việc | Trạng thái | Tỉ lệ (%) | Minh chứng / Output Artifacts |
| :--- | :--- | :---: | :---: | :--- |
| **C0: Setup Môi trường** | Cài đặt `uv` / `venv`, cấu hình `.env`, kiểm tra dependencies | 🟢 Completed | 100% | File `.env`, `.venv`, `pyproject.toml` |
| **C1: Data Contracts & Roles** | Thống nhất Data Contract giữa các module & phân vai 4 thành viên | 🟢 Completed | 100% | Bảng Data Contracts trong `group_report.md` |
| **C2: Ingestion & Frozen Testset** | Thu thập Crossref API, làm sạch data, đóng băng `test_set.json` | 🟢 Completed | 100% | `data/raw/*`, `data/clean/*`, `data/eval/test_set.json` |
| **C3: Baseline Pipeline & Quality** | Chạy RAG baseline, kiểm tra completeness/uniqueness/freshness | 🟢 Completed | 100% | `baseline_metrics.json`, `phase1_report.md`, `quality_report.json` |
| **C4: Corruption & Repair** | Gây lỗi 3+ kịch bản, rebuild index, repair từ raw snapshot & so sánh | 🟢 Completed | 100% | `papers_corrupted.*`, `corruption_log.json`, `corruption_comparison.json` |
| **C5: Đóng gói & Báo cáo** | Hoàn thiện Báo cáo Nhóm (`group_report.md`) & Báo cáo Cá nhân | 🟡 In Progress | 60% | Cần điền thông tin thành viên & nộp báo cáo Markdown |

---

## 👥 2. Phân Công Nhiệm Vụ 4 Thành Viên (Work Breakdown Structure - WBS)

### 👤 Thành viên 1: Source Ingestion Owner (Quản lý Thu thập Dữ liệu Thô)
* **Nhiệm vụ chính:** Chịu trách nhiệm kết nối API nguồn Crossref và lưu trữ bản sao lưu dữ liệu thô (raw snapshot).
* **File sở hữu:** [src/ingestion/crossref.py](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/src/ingestion/crossref.py)
* **Danh sách công việc:**
  - [x] Kết nối Crossref API (`https://api.crossref.org/works`) lấy bài báo theo từ khóa.
  - [x] Lọc loại bỏ bản ghi thiếu tiêu đề (title) hoặc tóm tắt (abstract/description).
  - [x] Triển khai cơ chế Retry & Exponential Backoff khi gặp lỗi HTTP 429 / 503.
  - [x] Lưu trữ 2 dạng raw artifacts:
    - Raw API HTTP response: [data/raw/crossref_response.json](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/data/raw/crossref_response.json)
    - Parsed flat records: [data/raw/raw_records.json](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/data/raw/raw_records.json)
* **Artifacts bàn giao (Outputs):** `crossref_response.json`, `raw_records.json`

---

### 👤 Thành viên 2: Data Modeling, Cleaning & Frozen Testset Owner
* **Nhiệm vụ chính:** Đưa dữ liệu thô về dạng chuẩn hóa, tính toán freshness và đóng băng bộ câu hỏi đánh giá.
* **File sở hữu:** [src/ingestion/cleaning.py](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/src/ingestion/cleaning.py), [src/evaluation/testset.py](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/src/evaluation/testset.py)
* **Danh sách công việc:**
  - [x] Loại bỏ bản ghi rác (summary < 100 ký tự).
  - [x] Làm sạch các thẻ XML/HTML (như `<jats:p>`, `<b>`).
  - [x] Chuẩn hóa trường tác giả (`authors_joined`) và danh mục (`categories_joined`).
  - [x] Tính độ tươi mới (`age_days`) so với mốc thời gian chạy.
  - [x] Ghép nối trường `text_for_embedding` (Title + Authors + Summary).
  - [x] Lưu file dữ liệu sạch: [data/clean/papers_clean.csv](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/data/clean/papers_clean.csv) và [data/clean/papers_clean.json](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/data/clean/papers_clean.json).
  - [x] Xây dựng và đóng băng bộ câu hỏi test (Frozen Evaluation Set) từ 5–10 câu hỏi factual có `ground_truth_doc_ids` chuẩn vào [data/eval/test_set.json](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/data/eval/test_set.json).
* **Artifacts bàn giao (Outputs):** `papers_clean.csv`, `papers_clean.json`, `test_set.json`

---

### 👤 Thành viên 3: Data Observability & Quality Evaluation Owner
* **Nhiệm vụ chính:** Xây dựng hệ thống giám sát chất lượng dữ liệu (Observability) và chấm điểm RAG.
* **File sở hữu:** [src/observability/quality.py](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/src/observability/quality.py), [src/observability/reporting.py](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/src/observability/reporting.py), [src/evaluation/rag_metrics.py](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/src/evaluation/rag_metrics.py)
* **Danh sách công việc:**
  - [x] Thiết lập các quy tắc Data Quality: Completeness, Uniqueness, Freshness Check.
  - [x] Xây dựng các chỉ số đánh giá RAG: `retrieval_hit_rate`, `mean_token_f1`, và tích hợp LLM Judge.
  - [x] Tự động xuất báo cáo chất lượng dữ liệu ra [data/reports/quality_report.json](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/data/reports/quality_report.json).
  - [x] Xuất kết quả Baseline RAG ra [data/results/baseline_metrics.json](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/data/results/baseline_metrics.json) và [data/results/baseline_answers.json](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/data/results/baseline_answers.json).
* **Artifacts bàn giao (Outputs):** `quality_report.json`, `baseline_metrics.json`, `baseline_answers.json`, `phase1_report.md`

---

### 👤 Thành viên 4: Controlled Corruption, Repair & Pipeline Integration Owner
* **Nhiệm vụ chính:** Thực hiện giả lập sự cố dữ liệu, xây dựng cơ chế phục hồi từ raw snapshot và so sánh 3 trạng thái.
* **File sở hữu:** [src/ingestion/corruption.py](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/src/ingestion/corruption.py), [src/pipelines/phase1.py](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/src/pipelines/phase1.py), [src/pipelines/corruption_flow.py](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/src/pipelines/corruption_flow.py)
* **Danh sách công việc:**
  - [x] Phát triển ít nhất 3 kịch bản gây lỗi dữ liệu có kiểm soát (Blank Summary, Stale Date, Duplicates, Add Noise) đụng trúng tài liệu trong Frozen Testset.
  - [x] Lưu dữ liệu bị lỗi ra `data/corrupted/papers_corrupted.parquet` và ghi log vào [data/corrupted/corruption_log.json](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/data/corrupted/corruption_log.json).
  - [x] Tái tạo lại ChromaDB vector store từ dữ liệu lỗi và chạy đánh giá trên frozen testset.
  - [x] Xây dựng luồng Repair: Đọc lại `raw_records.json` thô từ C2, chạy lại logic cleaning chuẩn để sinh `papers_repaired`.
  - [x] Re-index ChromaDB và thu thập metrics trạng thái Repaired.
  - [x] Xuất báo cáo so sánh đối chiếu 3 trạng thái (Baseline - Corrupted - Repaired) vào [data/reports/corruption_comparison.json](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/data/reports/corruption_comparison.json).
* **Artifacts bàn giao (Outputs):** `corruption_log.json`, `papers_corrupted.*`, `papers_repaired.*`, `corruption_comparison.json`

---

## 3. Bức Tranh Toàn Cảnh & Kiến Trúc Hệ Thống

### 🎯 Mục tiêu bài Lab
Trong 3.5 giờ (210 phút), nhóm 4 thành viên xây dựng một **pipeline RAG hoàn chỉnh từ Crossref API**, áp dụng cơ chế giám sát chất lượng dữ liệu (**Data Observability**), giả lập sự cố mất mát/hỏng dữ liệu (**Controlled Corruption**) để quan sát ảnh hưởng, sau đó khôi phục hệ thống từ các bản sao lưu thô (**Raw Snapshot**).

```text
[Crossref API (Source)]
        │
        ▼
[Raw Artifacts (crossref_response.json, raw_records.json)] ──(Snapshot Backup)
        │
        ▼
[Clean Dataset (papers_clean.csv, papers_clean.json)] ──► [Quality & Freshness Checks]
        │                                                           │
        ├───────────────────────────────┐                           ▼
        ▼                               ▼                   [Baseline Evidence]
[Embedding + ChromaDB]        [Frozen Evaluation Set]
        │                               │
        ▼                               ▼
 [Agent Answers] ◄────────────── [RAG Evaluator]
                                        │
        ┌───────────────────────────────┴───────────────────────────────┐
        ▼                                                               ▼
[Controlled Corruption]                                         [Data Repair]
(Blank Summary, Stale Date, Duplicates)                          (Re-ETL from Raw Snapshot)
        │                                                               │
        ▼                                                               ▼
[Corrupted Evidence (FAIL Signals)]                             [Repaired Evidence (Recovered)]
```

### ⏱️ Lộ trình thực hiện (Timeline)
* **0:00–0:20 (Cả nhóm):** Setup môi trường, `uv sync`, `.env`, xác định TODOs.
* **0:20–0:40 (Cả nhóm):** Phân chia 4 vai trò & chốt Data Contracts.
* **0:40–1:45 (Mỗi người):** Phát triển module cá nhân (Ingestion, Clean, Testset, Observability).
* **1:45–2:25 (Mỗi người):** Chạy Baseline Pipeline & sinh báo cáo mốc đối chứng.
* **2:25–3:10 (Nhóm/Mỗi người):** Thí nghiệm Corruption, đo lường suy giảm & Khôi phục (Repair).
* **3:10–3:30 (Cả nhóm):** Đóng gói code, viết báo cáo nhóm (`group_report.md`) & cá nhân.

---

## 4. Chi Tiết Hợp Đồng Dữ Liệu (Data Contracts)

Để 4 thành viên phát triển song song không bị nghẽn interface, các hợp đồng dữ liệu sau được quy định bắt buộc:

| Schema | File sản phẩm | Cấu trúc / Trường bắt buộc | Đơn vị tiêu thụ (Consumer) |
| :--- | :--- | :--- | :--- |
| **Raw Schema** | `data/raw/raw_records.json` | Danh sách JSON dict chứa: `paper_id`, `title`, `abstract`, `published`, `authors`, `categories` | Thành viên 2 (`cleaning.py`) |
| **Clean Schema** | `data/clean/papers_clean.csv`<br>`data/clean/papers_clean.json` | `paper_id` (unique, non-null), `title`, `summary`, `published`, `authors_joined`, `categories_joined`, `age_days`, `text_for_embedding`, `abs_url`, `pdf_url` | Thành viên 3 & 4 (`index.py`, `testset.py`, `quality.py`) |
| **Evaluation Schema** | `data/eval/test_set.json` | JSON list chứa: `id`, `question_type`, `question`, `ground_truth`, `ground_truth_doc_ids` | Thành viên 3 & 4 (`rag_metrics.py`, `phase1.py`, `corruption_flow.py`) |
| **Corruption Log Schema** | `data/corrupted/corruption_log.json` | Dict chứa: `timestamp`, `scenarios_applied`, `corrupted_doc_ids`, `details` | Thành viên 4 (`corruption_flow.py`) |

---

## 5. Tiêu Chí Chấm Điểm (Rubric & Deliverables)

### 📋 Bảng sản phẩm nộp bài (Deliverables)
1. **Toàn bộ mã nguồn hoàn thiện:** Thư mục `src/` (hoàn thành các TODOs).
2. **Bộ dữ liệu 3 trạng thái:** `data/raw/`, `data/clean/`, `data/corrupted/`, `data/repaired/`.
3. **Bộ câu hỏi đánh giá cố định:** `data/eval/test_set.json`.
4. **Metrics & Câu trả lời 3 trạng thái:** `data/results/` và `data/reports/`.
5. **Báo cáo chất lượng dữ liệu:** `data/reports/quality_report.json` và `phase1_report.md`.
6. **Báo cáo nhóm hoàn chỉnh:** [report/group_report.md](file:///e:/LabVin/Day10_2A202601096_NguyenDucDung/report/group_report.md).
7. **Báo cáo cá nhân từng thành viên:** `report/individual_[MSSV].md`.

### 💯 Phân bổ điểm số (Tổng: 90 điểm + 10 điểm Bonus)
* **Code Structure & Organization (10đ):** Chia module rõ ràng, tuân thủ data contracts.
* **Raw Data Ingestion (15đ):** Fetch API Crossref, parse, xử lý retry/backoff & lưu raw snapshot.
* **Cleaning & Data Modeling (15đ):** Strip HTML/XML, tính freshness `age_days`, tạo `text_for_embedding`.
* **Embedding & Vector Store (10đ):** ChromaDB + `all-MiniLM-L6-v2` hoạt động ổn định.
* **Agent & LLM Integration (10đ):** Tích hợp Agent RAG linh hoạt (Gemini/OpenAI).
* **Evaluation & Scoring (10đ):** Frozen testset hợp lệ, chấm điểm `retrieval_hit_rate`, Token F1, LLM Judge.
* **Data Observability (10đ):** Completeness, Uniqueness, Freshness check và xuất report JSON.
* **Corruption & Comparison (10đ):** Gây lỗi đụng trúng testset, repair từ raw snapshot, bảng so sánh 3 cột rõ ràng.
* **Bonus (10đ):** Phân tích sâu, kịch bản corruption sáng tạo, visual đẹp.
