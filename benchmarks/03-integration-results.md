# 03 - Integrate: RAG pipeline run

Host `Linux-x86_64` · llama.cpp `b10488` ·
retrieval backend: **keyword overlap** · 3 queries

| Query | Contexts retrieved | embed (ms) | retrieve (ms) | llm (ms) | total (ms) |
|:--|--:|--:|--:|--:|--:|
| Why is goodput more useful than raw throughp... | goodput, paged, radix | 0.0 | 0.0 | 4833.2 | 4833.2 |
| What problem does PagedAttention actually so... | paged, radix, disagg | 0.0 | 0.1 | 3536.2 | 3536.3 |
| When does splitting prefill and decode help?... | disagg, radix, batching | 0.0 | 0.0 | 5262.6 | 5262.7 |

Mean per stage (ms): embed **0.0** · retrieve **0.0** ·
llm **4544.0** · total **4544.1**
Dominant stage: **llm** (100% of total)

## Answers returned

**Why is goodput more useful than raw throughput?**

> Based on the provided context, **Goodput** is more useful than raw throughput because it specifically filters requests to only those that meet specific targets (TTFT and TPOT), whereas raw throughput ignores SLOs (Service Level Objectives) and only counts requests that hit the targets.

The text explicitly states: "Goodput@SLO counts only the requests per second that met the TTFT and TPOT targets.

**What problem does PagedAttention actually solve?**

> PagedAttention solves the problem of **internal fragmentation in GPU memory** caused by storing key-value pairs (KV cache) in non-contiguous pages.

By separating the KV cache into non-contiguous pages, the model avoids the wasted space that would occur if all KV data were packed tightly into a single contiguous block of memory. This optimization allows the engine to use more of the available GPU 

**When does splitting prefill and decode help?**

> Splitting prefill and decode helps when **prefill is compute-bound and decode is memory-bound**.

This is because the context explicitly states that prefill is compute-bound (requiring CPU processing) and decode is memory-bound (requiring GPU memory). By splitting these operations, the system can utilize different hardware resources more effectively:
1.  **Prefill**: Can be split across compute un


## Which N16-N19 pieces are real

| Day | Piece | Real hay stub? |
|---|---|---|
| N16 Cloud/IaC | không có trong pipeline này | không áp dụng |
| N17 Data pipeline | `TOY_DOCS` là 6 document viết tay | **stub** |
| N18 Lakehouse | không có store nào, docs nằm trong list Python | **stub** |
| N19 Vector + features | `retrieve()` dùng keyword overlap (đếm từ trùng), không dùng embedding thật vì không chạy `make serve-embed` | **stub** |
| N20 Serving | `llama-server` thật qua `/v1/chat/completions` | **real** |

Dominant stage đúng như kỳ vọng: **llm chiếm 100%** thời gian (mean 4544.1 ms/query),
vì `embed` và `retrieve` gần như 0 ms — retrieval chỉ là so khớp từ khoá trên 6 câu
văn bản tĩnh trong RAM, không có network call hay index thật nào để tốn thời gian.
Nếu có N19 thật (embedding server + vector index có hàng nghìn document), tôi kỳ vọng
`embed` và `retrieve` sẽ chiếm phần đáng kể hơn nhiều, nhưng với quy mô toy hiện tại
thì LLM decode luôn là nút thắt.

Nếu phải giảm latency pipeline này 2x, tôi sẽ tấn công **llm** vì nó là 100% total: cụ
thể là giảm `max_tokens` (hiện set 200 trong `pipeline.py`, các câu trả lời thực tế
dùng ~90-150 token decode), hoặc dùng thread count tối ưu từ `make tune` (`-t 8`) thay
vì mặc định `-t 16` — đây chính là "single change" đo được ở REFLECTION §5. Việc tối
ưu retrieve/embed sẽ vô nghĩa cho tới khi có N19 thật, vì hiện tại chúng đã gần 0 ms.
