# Reflection — Day 20 Lab (Personal Report)

> **Đây là báo cáo cá nhân.** Số liệu của bạn **không** so sánh được với bạn cùng lớp
> — chỉ so **before vs after trên chính máy bạn**. Rubric chấm độ rõ ràng của setup,
> đo lường và **lập luận**, không chấm tốc độ tuyệt đối.
>
> `make verify` sẽ fail nếu còn placeholder chưa điền. Đó là cố ý.

**Họ Tên:** Nguyễn Đức Dũng
**Cohort:** A20-2A202601096
**Ngày submit:** 2026-08-21

---

## 1. Hardware & runtime  *(rubric 1, 2 — 10 điểm)*

> Từ `make probe`. Paste output hoặc điền tay.

- **OS:** Ubuntu 24.04.4 LTS (kernel 7.0.0-28-generic)
- **CPU:** Intel(R) Core(TM) Ultra 7 155H
- **Cores:** 16 physical / 22 logical
- **CPU extensions:** AVX2 (không AVX-512)
- **RAM:** 15.1 GB
- **Accelerator:** CPU only (không có GPU/Vulkan/Metal)
- **llama.cpp asset đã tải:** llama-b10488-bin-ubuntu-x64.tar.gz
- **Model đã dùng:** Qwen3.5 0.8B (`LAB_MODEL=qwen35-0.8b`)
- **Quantization:** Q4_K_M (primary) + UD-Q2_K_XL (compare) (từ `models/active.json`)

**Chạy ở đâu:** laptop của tôi (Dell Inspiron 16 7640 2-in-1, Ubuntu 24.04)

**Setup story** (≤ 80 chữ): Máy đủ 15 GB RAM cho Gemma 4 E2B mặc định, nhưng tôi chủ
động chọn Qwen3.5 0.8B (`LAB_MODEL=qwen35-0.8b`) để tải nhanh hơn và load test cho
nhiều mẫu hơn trong 60s. `make setup` chạy trót lọt không cần workaround; port 8080
không bị chiếm nên không cần đổi `LAB_SERVER_PORT`.

---

## 2. Đo lường  *(rubric 3, 4, 5 — 20 điểm)*

> Paste bảng từ `benchmarks/01-quickstart-results.md` (`make bench` tự sinh).

| Quantization | Size (GB) | Load (ms) | TTFT P50/P95 (ms) | TPOT P50/P95 (ms) | E2E P50/P95/P99 (ms) | Decode (tok/s) |
|---|--:|--:|--:|--:|--:|--:|
| Q4_K_M | 0.50 | 2092 | 206 / 266 | 31.5 / 32.9 | 2194 / 2303 / 2303 | 31.7 |
| UD-Q2_K_XL | 0.39 | 2061 | 268 / 300 | 33.6 / 36.4 | 2390 / 2584 / 2584 | 29.8 |

**Quan sát** (≤ 60 chữ): 2-bit **chậm hơn** 4-bit ~1.06x trên máy này (29.8 vs 31.7
tok/s), dù nhỏ hơn 0.11 GB. Không đáng dùng: CPU-only + dequant 2-bit tốn compute hơn
bandwidth tiết kiệm được. Đã test `--compare`: câu trả lời Q2 đôi khi ngắn/thiếu chi
tiết hơn. Giữ Q4_K_M.

---

## 3. Serving under load  *(rubric 8, 9, 10 — 20 điểm)*

> Từ `benchmarks/02-server-results.md` (`make load-report`).

| Users | RPS | P50 (ms) | P95 (ms) | P99 (ms) | Eff. concurrency | Failures |
|--:|--:|--:|--:|--:|--:|--:|
| 10 | 0.78 | 10000 | 18000 | 22000 | 8.4 | 0.0% |
| 50 | 0.75 | 35000 | 55000 | 57000 | 22.4 | 0.0% |

- **Offered load tăng 5×, throughput thực tăng:** _0.96×_
- **P95 tăng:** _3.06×_
- **Effective concurrency ở 50 users:** _22.4_ so với `--parallel` = _4_ slots

**Peak `llamacpp:n_busy_slots_per_decode`** (từ `make metrics` khi `make load-50` đang
chạy): _3.90_ / _4_ slots

**Saturation reading** (≤ 80 chữ): Bão hoà ở/trước 50 users. Bằng chứng: throughput
chỉ tăng 0.96× cho 5× offered load, `n_busy_slots_per_decode` đạt đỉnh 3.90/4 (97%),
`requests_deferred`=46. Latency thêm là **queue time** (compute/request không đổi
giữa 2 lần chạy, nên chênh lệch P95 3.06× chỉ có thể đến từ chờ hàng đợi — khớp với
deferred>0). Đổi knob **trước**: giảm `LAB_MAX_TOKENS`/admission control để giảm chi
phí mỗi request, chưa vội tăng `--parallel` vì CPU đã gần bão hoà bandwidth.

---

## 4. Integration  *(rubric 12, 13 — 15 điểm)*

> Từ `make pipeline`. Nói thật cái nào real, cái nào stub — stub **không** mất điểm.

| Day | Piece | Real hay stub? |
|---|---|---|
| N16 Cloud/IaC | không dùng trong pipeline này | n/a |
| N17 Data pipeline | `TOY_DOCS` — 6 doc viết tay trong Python | stub |
| N18 Lakehouse | không có store nào, docs nằm trong list Python | stub |
| N19 Vector + features | keyword overlap, không dùng embedding thật | stub |
| N20 Serving | `llama-server` | real |

**Latency split** (mean của 3 query, từ output của `pipeline.py`):

- embed: _0.0 ms_
- retrieve: _0.0 ms_
- llm: _4544.0 ms_
- **stage chiếm nhiều nhất:** _llm_ (_100%_ của total)

**Reflection** (≤ 60 chữ): Bottleneck 100% ở llm, đúng như kỳ vọng vì retrieve chỉ là
so khớp từ khoá trên 6 câu văn bản tĩnh trong RAM (gần 0 ms), không phải embedding/
vector search thật. Để giảm 2×: hạ `max_tokens` và dùng `-t 8` (từ `make tune`) thay
vì `-t 16` mặc định — đây cũng là "single change" ở §5.

---

## 5. The single change that mattered most  *(rubric 11 — 10 điểm)*

> **Phần quan trọng nhất của report.** Không cần bonus track: `make tune` đã cho bạn
> một before/after thật (`benchmarks/01-tuning-tg128.md`). Đổi quantization,
> `LAB_N_CTX`, hay `--parallel` rồi đo lại cũng được.

**Change:** hạ `-t` (số thread decode) từ 16 (physical core count mặc định) xuống 8
(`make tune` sweep [1, 8, 16, 22, 44])

```
before:  35.0 tok/s  (-t 16, physical core count)
after:   39.4 tok/s  (-t 8, best trong sweep)
speedup: 1.13×
```

**Tại sao nó work:**

Kết quả này **khác với kỳ vọng từ deck** — deck nói peak nên nằm ở đúng physical core
count (16 ở đây), nhưng knee thực đo lại ở `-t 8`, đúng một nửa. Lý do là CPU của tôi
(Intel Core Ultra 7 155H) là kiến trúc **hybrid**: khoảng 6 P-core (hyperthread, 12
thread) + 8 E-core + 2 LP E-core, cộng lại thành 16 physical / 22 logical mà
`hardware.json` báo — không phải 16 core đồng nhất như deck giả định. Decode
(token-generation) là workload bị chặn bởi **memory bandwidth**, và llama.cpp chia
đều công việc cho threadpool mà không biết thread nào rơi vào P-core (nhanh) hay
E-core/LP-core (chậm hơn nhiều, tối ưu cho tiết kiệm điện chứ không phải throughput).

Ở `-t 8`, threadpool nhiều khả năng vẫn còn nằm gọn trong cụm P-core nhanh nhất nên
mỗi decode step hoàn thành nhanh và đồng đều. Khi tăng lên `-t 16`, threadpool buộc
phải tràn sang E-core/LP-core chậm hơn; vì mỗi bước decode là một **barrier đồng bộ**
(tất cả thread phải xong mới sang token tiếp theo), toàn bộ pipeline bị kéo chậm lại
theo core chậm nhất trong nhóm — kết quả là hiệu năng tụt xuống 89% dù có nhiều thread
"vật lý" hơn. Đây không phải oversubscription theo nghĩa logical > physical
(`-t 44` mới là trường hợp đó, tệ nhất ở 43%, do context-switch overhead cộng dồn) —
mà là hậu quả trực tiếp của việc trộn lẫn hai loại core tốc độ khác nhau vào cùng một
threadpool đồng bộ cho một workload vốn đã bị giới hạn bởi bandwidth chứ không phải
số luồng compute. Bài học rút ra: trên CPU hybrid, "physical core count" không phải
con số mặc định đáng tin cho `-t` — phải sweep thật để tìm đúng số P-core hiệu quả.

---

## 6. Bonus  *(optional — tối đa 20 điểm)*

> Bỏ trống nếu không làm. Xem `bonus/README.md`. Đừng làm hết — **một** finding sâu
> ăn điểm hơn năm bảng nông.

**Đã làm:** _<B1 build-compare / B2 sweep nào / B4 challenge nào / B5 lựa chọn nào>_

**Numbers:**

```
before:  <số>
after:   <số>
speedup: <X.Y>×
```

**Điều này nói lên gì mà deck chưa nói:**

_(để trống nếu bạn không làm phần này)_

---

## 7. Điều làm bạn ngạc nhiên nhất  *(optional)*

Ngạc nhiên nhất là thread-count knee nằm ở `-t 8` chứ không phải `-t 16` (physical
core count) — tôi luôn nghĩ "physical core count" là mặc định an toàn cho `-t`, nhưng
trên CPU hybrid P/E-core thì con số đó sai, và chỉ đo thật mới lộ ra.

---

## 8. Self-check trước khi push

- [ ] `hardware.json` committed
- [ ] `models/active.json` committed
- [ ] `benchmarks/01-quickstart-results.md` committed (`make bench`)
- [ ] `benchmarks/01-tuning-tg128.md` committed (`make tune`)
- [ ] `benchmarks/02-server-results.md` committed (`make load-report`)
- [ ] `benchmarks/02-server-batching-u50.md` hoặc `-metrics-u50.csv` committed (`make metrics`)
- [ ] `benchmarks/locust-10_stats.csv` + `locust-50_stats.csv` committed (`make load-10` / `load-50`)
- [ ] `benchmarks/03-integration-results.md` committed (`make pipeline`)
- [ ] Mọi section **"required — replace this line"** trong các file `benchmarks/*.md`
      đã được thay bằng nhận xét của bạn
- [ ] 5 screenshots trong `submission/screenshots/`
- [ ] `make verify` → **exit 0**
- [ ] Repo GitHub ở chế độ **public**
- [ ] Đã paste public URL vào VinUni LMS
- [ ] **Không** commit `models/*.gguf` hay `runtime/` (đã có trong `.gitignore`)

**Quan trọng:** repo phải **public** đến khi điểm được công bố. Private → grader không
xem được → 0 điểm.
