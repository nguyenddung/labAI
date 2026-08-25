# Runbook 1 trang — Region chính (a) down

Runbook phải chạy được lúc 3h sáng bởi người KHÔNG viết nó. Mỗi bước: lệnh copy-paste
được + cách biết bước đó xong.

| # | Bước | Lệnh | Biết là xong khi | Ai làm |
|---|---|---|---|---|
| 1 | Xác nhận outage | `python chaos/kill_region.py status` | `a.alive=false` **3 lần liên tiếp** (không tin 1 lần fail — chống flapping) | on-call |
| 2 | Mở incident + bấm giờ RTO | `python dr/runbook.py --primary a --target b --backend fs` (bỏ `--auto` để được hỏi xác nhận) | dòng `step:2, name:thong_bao_incident` xuất hiện trong `reports/runbook-run.jsonl` | on-call |
| 3 | Restore state ở region phụ | (tự động — `dr/runbook.py` gọi `dr/failover.py`, bên trong gọi `python state/snapshot.py get --region b --backend fs`) | dòng `step:2_restore_snapshot` có `rpo_seconds` + `docs_lost` trong `reports/failover-events.jsonl` | incident commander |
| 4 | Scale pool warm→full | (tự động — `dr/failover.py` bước `3_scale_pool`, ghi `full` vào `state/region-b/pool_state`) | `curl localhost:8002/readyz` trả `200` và `pool_state:"full"` | incident commander |
| 5 | DNS/LB cutover | (tự động — CHỈ chạy sau khi bước 4 đã `ready:true`, không bao giờ trước) | `curl localhost:8080/edge/state` cho `active_region:"b"` | incident commander |
| 6 | Verify golden signals | (tự động — `dr/runbook.py` bước `6_verify_golden_signals`, 10 request thật qua edge) | `reports/runbook-run.jsonl` dòng `step:6` có `error_rate < 0.2` và `p95_ms` hợp lý (tham chiếu lần chạy gần nhất: p95≈119ms, error_rate=0.1 do 1/10 request rơi đúng lúc DNS cache chưa hết TTL) | on-call |
| 7 | Đo RTO + postmortem | `python tools/measure_rto.py --loadgen reports/drill-2-withdr.jsonl --target-rto 300` | `rto_verdict` = `"PASS"` (khác `null`/`"FAIL"`/`"NO_RECOVERY"`) | on-call → viết `reports/postmortem.md` |

**Rollback (failover ngược):** chỉ trả traffic về region A sau khi (a) region A đã
`healthz`/`readyz` ổn định liên tục ≥ 5 phút (không chỉ 1 lần đọc — cùng logic anti-flap
như bước 1), VÀ (b) đã chạy lại `state/replicate.py`/`state/snapshot.py put --region b`
để đồng bộ ngược dữ liệu region B ghi trong lúc failover về A, tránh mất dữ liệu lần thứ
hai. Người có quyền quyết định trigger rollback: **Incident Commander** (không phải
on-call tự quyết một mình) — vì full-auto rollback không có circuit breaker sẽ gây
flapping 2 chiều giữa 2 region (§4 Anti-Patterns), nên rollback LUÔN LUÔN là quyết định
thủ công, có xác nhận `y/N` (không dùng `--auto` cho hướng rollback).
