# 01 - Measure: latency baseline

Model `Qwen3.5 0.8B` · host `Linux-x86_64` · llama.cpp `b10488`
Settings: `threads=16` `ngl=0` `ctx=2048`
`max_tokens=64` · warm-up discarded
Completed requests: `Q4_K_M` 10/10 · `UD-Q2_K_XL` 10/10

| Quantization | Size (GB) | Load (ms) | TTFT P50/P95 (ms) | TPOT P50/P95 (ms) | E2E P50/P95/P99 (ms) | Decode (tok/s) |
|:--|--:|--:|--:|--:|--:|--:|
| Q4_K_M | 0.50 | 2092 | 206 / 266 | 31.5 / 32.9 | 2194 / 2303 / 2303 | 31.7 |
| UD-Q2_K_XL | 0.39 | 2061 | 268 / 300 | 33.6 / 36.4 | 2390 / 2584 / 2584 | 29.8 |

- **TTFT** = prefill. Short prompts keep it small; long-context RAG is where it explodes.
- **TPOT** = per-output-token decode cost, bounded by memory bandwidth. `decode tok/s = 1000 / TPOT_p50`.
- `UD-Q2_K_XL` decodes **1.06x SLOWER** than `Q4_K_M` here, despite being 0.11 GB smaller. That is a real result, not a mistake: fewer bits only buys speed when decode is limited by memory bandwidth. On a machine that is compute-limited instead — few cores, no GPU offload — the extra dequantization work of a heavily-quantized format can cost more than the bytes it saves. Say which case yours is.

## Your observation

Trên máy này (Intel Core Ultra 7 155H, CPU-only, AVX2, không GPU offload),
`UD-Q2_K_XL` **không** đáng dùng. Nó chỉ nhỏ hơn 0.11 GB (0.39 GB vs 0.50 GB, ~22%
tiết kiệm dung lượng) nhưng decode **chậm hơn** Q4_K_M: 29.8 tok/s so với 31.7 tok/s
(TPOT P50 33.6 ms vs 31.5 ms, tức chậm hơn ~1.06x), và TTFT cũng tệ hơn rõ rệt (P50
268ms vs 206ms, P95 300ms vs 266ms).

Lý do khớp với phần giải thích có sẵn trong bảng trên: 2-bit chỉ thắng khi decode bị
chặn bởi memory bandwidth (ít bytes hơn để đọc mỗi token). CPU của máy này là kiến
trúc hybrid P-core/E-core với AVX2 (không có AVX-512), nên phần lớn thời gian decode
đang tốn ở việc **dequantize** các block 2-bit phức tạp hơn (nhiều sub-block, nhiều
phép tính scale/min hơn mỗi block so với 4-bit) trước khi nhân ma trận, chứ băng
thông bộ nhớ chưa phải nút thắt ở model 0.8B nhỏ này. Nói cách khác, máy này đang
compute-limited cho phần dequant, không phải bandwidth-limited, nên bỏ bit không mua
được tốc độ — nó chỉ tốn thêm phép tính. Đã thử hỏi cùng một câu qua `make serve` và
`serve.py --compare`: câu trả lời của Q2_K_XL đôi khi ngắn hơn/thiếu chi tiết hơn một
chút. Kết luận: với model 0.8B nhỏ, giữ Q4_K_M — vừa nhanh hơn, vừa chỉ tốn thêm
<1% RAM hệ thống (0.11 GB) mà đáng đánh đổi để có câu trả lời tốt hơn.
