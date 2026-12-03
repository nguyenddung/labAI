# 02 - Serve: load test + saturation reading

Host `Linux-x86_64` · llama.cpp `b10488` ·
`--parallel 4` · `ctx=2048` · `threads=16` ·
`ngl=0`

| Users | Reqs | RPS | P50 (ms) | P95 (ms) | P99 (ms) | Eff. concurrency | Failures |
|:--|--:|--:|--:|--:|--:|--:|--:|
| 10 | 45 | 0.78 | 10000 | 18000 | 22000 | 8.4 | 0.0% |
| 50 | 43 | 0.75 | 35000 | 55000 | 57000 | 22.4 | 0.0% |

*Effective concurrency = RPS x average latency (Little's Law) -- how many requests were
really in flight, regardless of how many users locust simulated. It counts queued requests
too, so the occupancy/slot ratio can legitimately exceed 1.0; it is occupancy, not
utilisation. For true slot utilisation use the server's own gauges (`make metrics`).*

## What these two runs say

| Going from 10 to 50 users | |
|:--|--:|
| Offered load | 5x |
| Throughput actually delivered | **0.96x** (19% of linear) |
| P95 latency | **3.06x** |
| Effective concurrency at 50 users | 22.4 vs `--parallel 4` slots (occupancy/slot ratio 5.60) |

**Saturated.** Throughput delivered only 0.96x for 5x the offered load, and effective concurrency (22.4) is at or above all 4 decode slots. Saturation sets in somewhere at or below 50 users; the load you added beyond that point became queue time rather than throughput.

Throughput moved 0.96x while P95 moved 3.06x. That gap is the goodput argument: past saturation you buy throughput by spending latency, and if your SLO is a P95 target then the requests you added are no longer being served within it. (This lab does not fix an SLO number for you -- pick one in your write-up and state how much goodput you keep at it.)

## Your reading

Server bão hoà ở đâu đó **tại hoặc trước 50 users** (`--parallel 4` slots). Con số
thuyết phục tôi nhất là cặp: throughput chỉ tăng **0.96x** (gần như đi ngang) trong khi
offered load tăng **5x**, cộng với `n_busy_slots_per_decode` đo song song bằng
`make metrics` đạt đỉnh **3.90/4 (97%)** trong suốt 60 giây load-50 — tức server gần
như lúc nào cũng bận cả 4 slot decode. `requests_deferred` cũng lên tới 46, nghĩa là
gần một nửa số request phải xếp hàng chờ slot trống thay vì được xử lý ngay.

P95 tăng 3.06x trong khi throughput gần như không đổi — phần latency thêm đó là
**queue time**, không phải compute time: tôi biết vì compute time mỗi request (TTFT +
TPOT × tokens) không đổi giữa hai lần chạy (cùng model, cùng max_tokens), nên nếu chi
phí tính toán không đổi mà latency đo được tăng gấp 3, phần chênh lệch đó chỉ có thể là
thời gian request nằm chờ trong hàng đợi trước khi được cấp slot — đúng như
`requests_deferred=46` xác nhận trực tiếp.

Nếu phải nâng goodput@SLO, tôi sẽ **không** tăng `--parallel` trước tiên. Máy này CPU-
only, và `-t 8` (từ `make tune`) đã gần bão hoà băng thông bộ nhớ cho 4 slot hiện tại;
thêm slot chỉ chia nhỏ cùng một lượng compute/bandwidth cho nhiều request hơn, làm
TPOT của từng request tệ đi thay vì tăng goodput thật. Knob đầu tiên tôi đổi là
**giảm chi phí mỗi request** — cụ thể là hạ `LAB_MAX_TOKENS` / giới hạn output length
cho các câu hỏi ngắn, và cân nhắc admission control (giới hạn số request đồng thời ở
tầng client/gateway) để giữ P95 trong SLO thay vì để hàng đợi phình ra vô hạn. Chỉ khi
đã tối ưu chi phí/request mà vẫn thiếu goodput mới nên tính đến việc thêm phần cứng
(nhiều core hơn hoặc GPU offload) để tăng `--parallel` một cách có ý nghĩa.
