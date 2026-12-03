# 02 - Continuous batching under load (u50)

Host `Linux-x86_64` · `--parallel 4` · 30 samples over
60s at 2.0s intervals · raw CSV: `02-server-metrics-u50.csv`

| Gauge | Peak observed |
|:--|--:|
| `n_busy_slots_per_decode` (avg/decode) | 3.90 of 4 slots (97%) |
| `requests_processing` | 4 |
| `requests_deferred` | 46 |
| `kv_cache_usage_ratio` | n/a — not exported by llama.cpp `b10488` |
| `tokens_predicted_total` (final) | 5705 |

Highest sampled value was **3.90 of 4** slots. Note this gauge is llama.cpp's *average* busy slots per decode step, so the number below is the highest average we sampled, not an instantaneous maximum batch width. A peak near 1 means
requests were served one at a time -- either the load was too light to overlap, or
they arrived too far apart. A peak approaching `--parallel` means the scheduler was
genuinely packing concurrent requests into shared decode steps.
`requests_deferred` went above zero: more requests arrived than there were slots, so some waited. That wait is the queue time in your P95.

## Your observation

Peak batch width là **3.90 của 4 slot (97%)** — server gần như luôn bận hết công suất
decode trong suốt 60 giây có load-50 chạy. Con số này **không** trùng với effective
concurrency 22.4 tính bằng Little's Law trong `02-server-results.md`, nhưng hai số
không mâu thuẫn nhau — chúng đo hai thứ khác nhau. `n_busy_slots_per_decode` là số đo
trực tiếp từ server: có bao nhiêu slot decode *thực sự đang chạy compute* tại mỗi
bước, nên nó bị chặn cứng ở `--parallel=4`. Effective concurrency (Little's Law =
RPS × latency trung bình) đếm **tất cả** request đang "sống" trong hệ thống, kể cả 46
request đang nằm trong hàng đợi (`requests_deferred`) chưa được cấp slot nào.

Tôi tin cả hai, nhưng dùng cho hai câu hỏi khác nhau: muốn biết compute có bão hoà
không thì nhìn `n_busy_slots_per_decode` (3.90/4 ⇒ có, gần như tối đa); muốn biết
người dùng cảm nhận độ trễ ra sao thì nhìn effective concurrency (22.4 ⇒ phần lớn
request đang chờ, không đang được phục vụ). Chênh lệch 22.4 vs 3.90 chính là bằng
chứng định lượng cho khoảng cách giữa "server đang bận tối đa" và "request đang phải
xếp hàng" — đúng là hai điều khác nhau, và queue mới là nguyên nhân P95 phồng lên.
