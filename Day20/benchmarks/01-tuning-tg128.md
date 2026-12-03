# 01 - Tune: thread-count sweep

Model `Qwen3.5-0.8B-Q4_K_M.gguf` · host `Linux-x86_64` · llama.cpp `b10488`
CPU: **16 physical · 22 logical** cores · `ngl=0` · metric `tg128`

| threads (-t) | tg128 (tok/s) | vs best |
|:--|--:|--:|
| 1 | 17.9 | 45% |
| 8 | 39.4 | 100% |
| 16 | 35.0 | 89% |
| 22 | 26.2 | 67% |
| 44 | 16.9 | 43% |

**Best**: `-t 8` at 39.4 tok/s
**Slowest tested**: `-t 44` at 16.9 tok/s (2.33x spread)
**Against the physical-core default** (`-t 16`, 35.0 tok/s): 1.13x

Use this in your run:

```bash
LAB_N_THREADS=8 make bench
```

## Your explanation

Knee nằm ở **`-t 8`**, tức là chỉ **một nửa** số physical core (16) — không khớp với
kỳ vọng "peak ở đúng physical core count" trong deck. Đây là kết quả bất ngờ đáng giải
thích chứ không phải lỗi đo.

Intel Core Ultra 7 155H là kiến trúc **hybrid** (P-core + E-core + LP E-core), không
phải 16 core đồng nhất: khoảng 6 P-core (hyperthread, 12 thread) + 8 E-core (8 thread)
+ 2 LP E-core tiết kiệm điện, cộng lại ra 16 physical / 22 logical mà `hardware.json`
báo. Decode token-generation là workload **memory-bandwidth-bound** và mỗi thread gần
như bão hoà băng thông bộ nhớ khi chạy trên core nhanh; llama.cpp lại chia công việc
đều cho tất cả thread trong threadpool mà **không biết** core nào là P-core, core nào
là E-core/LP-core chậm hơn nhiều. Ở `-t 8`, threadpool nhiều khả năng vẫn còn nằm gọn
trong các P-core (nhanh nhất, chia sẻ băng thông L2/ring hiệu quả) nên tận dụng tốt.
Từ `-t 16` trở lên, threadpool buộc phải trải sang E-core/LP-core chậm hơn: các thread
nhanh trên P-core phải chờ đồng bộ (barrier) với thread chậm trên E-core mỗi bước
decode, nên toàn bộ pipeline bị kéo xuống theo core chậm nhất — đúng như số liệu cho
thấy `-t 16` chỉ còn 89% so với đỉnh, và `-t 44` (2x logical) tệ nhất (43%) vì
oversubscription cộng thêm chi phí context-switch/scheduling trên một workload vốn đã
bị chặn bởi bandwidth chứ không phải bởi số luồng tính toán. Bài học: trên CPU hybrid,
"physical core count" không phải là con số đúng để mặc định — phải đo, và số P-core
thực tế mới là knee đáng tin.
