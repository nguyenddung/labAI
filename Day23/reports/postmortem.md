# Postmortem — DR Drill Lab 23

Theo đúng template §4 "Sau Failover: Blameless Postmortem". Blameless: câu hỏi là
"hệ thống/process nào cho phép chuyện này", không phải "ai làm sai".

## 1. Timeline (mọi dòng phải có evidence path:line)

| ISO time | Sự kiện | Evidence |
|---|---|---|
| 2026-08-25T18:07:37 | outage bắt đầu (region a bị `netblock`) | `chaos/chaos-events.jsonl:3` |
| +0.5s | user đầu tiên bị ảnh hưởng (`ok:false`, `ConnectTimeout`) | `reports/drill-2-withdr.jsonl:26` |
| +19.6s | health check alert (`to:UNHEALTHY, region:a`) | `reports/health-events.jsonl:2` |
| +26.6s | operator/runbook confirm cutover (`step:5_dns_cutover`) | `reports/failover-events.jsonl:5` |
| +28.8s | resolved (request đầu tiên OK từ region phụ b) | `reports/drill-2-withdr.jsonl:40` |

## 2. RTO/RPO đo được vs mục tiêu — gap ở bước nào?

- RTO mục tiêu: 300s · đo được: `28.8s` · gap: `-271.2s` (dư 271.2s dưới mục tiêu — PASS thoải mái)
- RPO mục tiêu: 300s · đo được: `8.0s` (`4` doc bị mất) · gap: `-292s` (PASS thoải mái)
- **Bước tốn nhiều giây nhất:** `Health-check detect floor` (19.6s / 28.8s = 68% RTO) —
  vì health checker poll xen kẽ cả hai region mỗi `interval=5s`, và chỉ đổi trạng thái
  sau `threshold=3` lần fail liên tiếp — sàn lý thuyết đã là `5×3=15s`, cộng thêm tối đa
  gần 1 chu kỳ poll do xen kẽ hai region. Đây là đánh đổi có chủ đích chống flapping
  (§4 Anti-Patterns), không phải lỗi.

## 3. Root cause (5 whys)

Không phải "vì tôi chạy chaos script". Câu hỏi: *nếu đây là outage thật, bước nào
trong runbook của tôi sẽ thất bại?*

1. Tại sao user thấy lỗi? → Vì region a ngừng trả lời (`netblock` = TCP drop, request
   treo tới timeout) và edge không tự route sang region khác.
2. Tại sao edge không tự route? → Vì "DNS" (`edge/active_region`) là static cho tới khi
   có ai/cái gì đó ghi đè nó — không có cơ chế tự phát hiện outage ở tầng edge.
3. Tại sao phải mất 19.6s mới phát hiện? → Vì health checker cố tình chờ `threshold=3`
   lần fail liên tiếp để tránh flap trên 1 lần fail thoáng qua — đây là đánh đổi
   detection-speed vs. false-positive-rate, không phải bug.
4. Tại sao mất thêm 6.4s sau khi restore xong? → Vì region b ở trạng thái `warm`, cần
   `WARMUP_SECONDS=6` để pool chuyển sang `full` trước khi nhận traffic thật — nếu bỏ
   qua bước này, request đầu tiên vào region b sẽ chậm/lỗi vì pool chưa sẵn sàng.
5. Tại sao mất 4 document (RPO=8s)? → Vì `state/replicate.py` chạy mỗi 30s, và ingest
   liên tục ghi document mới ở region a; document ghi ra SAU lần replicate cuối cùng
   nhưng TRƯỚC lúc outage sẽ không có trong snapshot được restore. Đây là RPO cấu trúc
   của lịch backup, không phải lỗi vận hành — nếu cần RPO thấp hơn, phải rút ngắn chu kỳ
   replicate (đánh đổi chi phí I/O/network).

**Kết luận:** nếu đây là outage thật, KHÔNG bước nào trong runbook thất bại — cả 3
thành phần (health_checker, failover, runbook) chạy đúng thứ tự, cutover chỉ xảy ra
SAU khi target thật sự ready (`4_wait_ready` → `5_dns_cutover`), và RTO/RPO đều nằm
trong mục tiêu 300s. Rủi ro lớn nhất không nằm ở lần chạy này mà ở vận hành lâu dài:
runbook mặc định bán tự động (hỏi `y/N`) — nếu ai đó luôn trả lời `--auto` theo thói
quen mà không thật sự xác nhận outage, hệ thống mất tác dụng chống flapping.

## 4. Action items (có owner + deadline)

| # | Action | Owner | Deadline | Giảm RTO/RPO bao nhiêu giây |
|---|---|---|---|---|
| 1 | Giảm `interval` health check từ 5s xuống 2s cho region chính (giữ `threshold=3`) để giảm sàn phát hiện từ 15s xuống 6s | on-call/SRE | +1 tuần | ~giảm RTO ~9-13s, đổi lại tăng nguy cơ false-positive trên mạng chập chờn |
| 2 | Rút chu kỳ `state/replicate.py` từ 30s xuống 10s cho vector DB chính | data platform | +2 tuần | Giảm RPO trần lý thuyết từ ~30s xuống ~10s |
| 3 | Thêm circuit breaker/cooldown chống flap khi failover lặp lại 2 chiều trong thời gian ngắn (§4 Anti-Patterns) trước khi bật `--auto` mặc định cho production | SRE lead | +3 tuần | Không đổi RTO/RPO đo được, nhưng giảm rủi ro double-failover khi outage không ổn định |

## 5. Ba câu hỏi bắt buộc trả lời

1. `interval × threshold` = `5s × 3 = 15s`. Nó là sàn lý thuyết của detect floor, chiếm
   **~52%** của target đo được (15/28.8) và detect floor thực đo (19.6s) chiếm **~68%**
   của RTO thực (19.6/28.8) — thành phần lớn nhất trong 4 thành phần của RTO.
2. Nếu hạ `interval` xuống 1s (giữ `threshold=3`): sàn phát hiện giảm còn 3s, RTO ước
   tính giảm khoảng 12-16s (còn ~13-17s). Cái giá phải trả: health checker gọi `/readyz`
   thường xuyên gấp 5 lần → tải thêm lên cả hai region, và cửa sổ "1 lần fail thoáng
   qua = outage" hẹp lại (3 lần fail trong 3s thay vì 15s) → dễ trigger failover trên
   một đợt jitter mạng ngắn thay vì outage thật (§4 Anti-Patterns: flapping).
3. Nếu outage kéo dài 6 giờ và region chính mất dữ liệu vĩnh viễn: `docs_lost` không
   còn là "4 tài liệu trong 8 giây" nữa mà là toàn bộ document được ghi vào region a
   kể từ lần `replicate` cuối cùng trước khi mất dữ liệu vĩnh viễn — với ingest liên
   tục 0.5 doc/s trong 6 giờ, đó có thể là hàng nghìn ticket/khách hàng bị mất thật sự,
   không phục hồi được. Con số này là lý do RPO phải được đo bằng "document lost", không
   chỉ bằng giây — giây không nói lên được thiệt hại thật với khách hàng.
