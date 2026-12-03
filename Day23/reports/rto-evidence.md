# RTO/RPO Evidence — Lab 23 (điền bằng số đo thật từ drill của tôi)

Quy tắc duy nhất: mỗi con số ở đây phải trỏ được về **một dòng log thật**
(`đường/dẫn.jsonl:số_dòng`). `pytest tests/test_rto_evidence.py` sẽ mở từng file ra kiểm tra.
Con số không có evidence = trượt, bất kể các phần khác.

> Ghi chú môi trường: máy chạy Windows, Python không có `signal.SIGSTOP`/`SIGKILL` nên
> `chaos/kill_region.py` được chạy với `--backend docker` (container `serving-a`/`serving-b`,
> `iptables DROP` cho `netblock`) thay vì `--backend bare`. Cơ chế đo (loadgen JSONL,
> health-events, failover-events) không đổi — chỉ khác cách "region" bị giết.

## 1. Drill 1 — không có DR (baseline)

| Chỉ số | Giá trị | Cách đo | Evidence |
|---|---|---|---|
| t_outage | `2026-08-25T18:06:19` | chaos kill | `chaos/chaos-events.jsonl:1` |
| Request fail đầu tiên | `+0.4s` | dòng `ok:false` đầu tiên sau t_outage | `reports/drill-1-nodr.jsonl:18` |
| Request thành công sau đó | không có | không có dòng `ok:true` nào sau t_outage | `reports/measure-drill-1.json` |
| RTO | `NO_RECOVERY` | `tools/measure_rto.py` | `reports/measure-drill-1.json` |
| Requests fail | `16/33` | đếm dòng `ok:false` sau t_outage | `reports/measure-drill-1.json` |

## 2. Drill 2 — có DR

| Mốc | +giây từ t_outage | Cách đo | Evidence |
|---|---:|---|---|
| t_outage (mốc 0) | 0 | `action:kill` | `chaos/chaos-events.jsonl:3` |
| User thấy lỗi đầu tiên | 0.5s | dòng `ok:false` đầu | `reports/drill-2-withdr.jsonl:26` |
| Health check phát hiện | 19.6s | `to:UNHEALTHY, region:a` | `reports/health-events.jsonl:2` |
| Snapshot restore xong | 20.2s | `step:2_restore_snapshot` | `reports/failover-events.jsonl:2` |
| Pool scale warm→full | 20.2s | `step:3_scale_pool` | `reports/failover-events.jsonl:3` |
| Region phụ ready | 26.6s | `step:4_wait_ready` | `reports/failover-events.jsonl:4` |
| DNS cutover | 26.6s | `step:5_dns_cutover` | `reports/failover-events.jsonl:5` |
| **RTO đo được** | **28.8s** | dòng `ok:true` đầu sau lỗi, `served_by:"b"` | `reports/drill-2-withdr.jsonl:40` |

| Chỉ số | Đo được | Mục tiêu (slide §1) | Verdict |
|---|---|---|---|
| RTO — Inference API | `28.8s` | 300s (5 phút) | PASS |
| RPO — Vector DB | `8.0s` / `4` doc | 300s (5 phút) | PASS |

## 3. RTO của tôi gồm những gì (bắt buộc — đây là phần chấm điểm hiểu bài)

Bốn thành phần cộng lại: 19.6 + 0.6 + 6.4 + 2.2 = **28.8s**, đúng bằng RTO đo được ở trên.

| Thành phần | Giây | Nó đến từ đâu | Giảm được bằng cách nào |
|---|---:|---|---|
| Health-check detect floor | 19.6s | `interval_s(5.0) × threshold(3) = 15.0s` là sàn lý thuyết (`reports/health-events.jsonl:2`); thực đo 19.6s vì health checker poll xen kẽ CẢ HAI region mỗi vòng — region a có thể phải chờ hết 1 vòng poll nữa mới tới lượt được kiểm tra sau khi nó chết | Giảm `interval` (vd 2s) hoặc `threshold` (vd 2) → phát hiện nhanh hơn, nhưng tăng rủi ro flap trên 1 lần fail thoáng qua (§4 Anti-Patterns) |
| Snapshot restore + scale pool | 0.6s | `2_restore_snapshot` (`reports/failover-events.jsonl:2`) đến `3_scale_pool` (`reports/failover-events.jsonl:3`) — copy file SQLite/weights qua `state/_replica` (backend `fs`) rất nhanh vì chỉ vài trăm KB | Backend MinIO/S3 thật sẽ chậm hơn (network I/O); có thể giảm bằng cách nén/giảm kích thước snapshot |
| GPU pool warm-up | 6.4s | `waited_s=6.37` ở `4_wait_ready` (`reports/failover-events.jsonl:4`), do `WARMUP_SECONDS=6` mô phỏng thời gian pool chuyển `warm→full` | Giảm `WARMUP_SECONDS` = pool chưa thật sự "nóng" khi nhận traffic → tăng latency/lỗi request đầu tiên, đánh đổi RTO lấy chất lượng phục vụ |
| DNS/LB TTL cache | 2.2s | `t_recovered(28.8) − t_cutover(26.6)` — edge cache `active_region` tối đa `EDGE_TTL_SECONDS=5s` trước khi đọc lại file | Giảm TTL xuống 1-2s → cutover nhanh hơn, nhưng tăng số lần đọc file/DNS lookup mỗi request (chi phí ở scale lớn) |
