# Báo cáo LAB 17 — Data Pipeline Engineering

**Họ tên:** Nguyen Duc Dung  **Lớp:** AICB-P2T2  **Ngày:** 2026-08-17

---

## 0 · Kết quả `make verify`

<details>
<summary>Dán nguyên output ba lần chạy vào đây</summary>

```

  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  LAB 17 · make verify
  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  run 1/3 … 26.6s
  run 2/3 … 26.6s
  run 3/3 … 26.7s

  BẢNG                  ỔN ĐỊNH          SỐ HÀNG     KỲ VỌNG   GHI CHÚ
  ──────────────────────────────────────────────────────────────────────────
  gold_training_set     ✓ ok              12,480      12,480   ✓
  gold_feature_daily    ✓ ok               9,100       9,100   ✓
  gold_doc_chunks       ✓ ok              31,200      31,200   ✓
  quarantine_tickets    ✓ ok                 312         312   ✓

  CHECKSUM từng lượt
  ──────────────────────────────────────────────────────────────────────────
  gold_training_set     8dd7c98653    8dd7c98653    8dd7c98653   ✓
  gold_feature_daily    3db448685c    3db448685c    3db448685c   ✓
  gold_doc_chunks       92d8e50131    92d8e50131    92d8e50131   ✓
  quarantine_tickets    ebb89036fb    ebb89036fb    ebb89036fb   ✓

  KIỂM TRA KHÁC
  ──────────────────────────────────────────────────────────────────────────
  dbt test                                    ✓ 11/11 pass
  silver_tickets.priority ∈ 1..4, không NULL  ✓ sạch
  quarantine_tickets đúng số bản ghi lỗi      ✓ 312 / 312
  gold_training_set: 1 hàng / 1 ticket        ✓ không lặp
  dashboard rows scanned                      ✓ 5,000,000 → 9,324 (536.3×, cần ≥ 10×)
    số file parquet                           ✓ 5,000 → 14
    kết quả truy vấn không đổi                ✓
  DAG: catchup / max_active_runs              ✓ False / 1

  TỔNG KẾT
  ──────────────────────────────────────────────────────────────────────────
  ✓  1 · gold_training_set idempotent & đúng số hàng
  ✓  2 · gold_feature_daily đủ hàng (dữ liệu về muộn)
  ✓  3 · contract + quarantine + dbt test
  ✓  4 · gold_doc_chunks vẫn ổn định (đối chứng)
  ──────────────────────────────────────────────────────────────────────────
  4/4 tiêu chí đạt

```

</details>

Tổng kết: **4 / 4 tiêu chí đạt**

---

## 1 · Kích thước bảng training tăng sau mỗi lần chạy

| | |
|---|---|
| **Triệu chứng** | `gold_training_set` tăng đều sau mỗi lần chạy `make pipeline`: đo trực tiếp cho ra 13.790 hàng sau lượt 1, 26.270 hàng sau lượt 2 (tăng đúng 12.480 — bằng số ticket sống — ở mỗi lượt lặp lại). |
| **Nguyên nhân** | Model khai báo `materialized = 'incremental'` nhưng thiếu `unique_key`. Khi không có `unique_key`, dbt sinh câu lệnh **INSERT** thuần cho phần incremental (không phải MERGE/DELETE+INSERT), nên mỗi lượt chạy chỉ **ghi thêm** dữ liệu của khối thời gian hiện tại vào bảng đích thay vì thay thế. Vấn đề trầm trọng hơn vì nguồn CDC có bản ghi `op='u'` (1.310 hàng update trong tổng 14.300 CDC): một ticket tạo ngày D1 và bị sửa ngày D2 sinh ra hai dòng trong Silver ở hai `_ingested_at` khác nhau, nên chỉ riêng một lượt chạy `make pipeline` (14 ngày) đã tạo dư hàng chứ không cần chạy lại — và chạy lại (Clear Task) nhân đôi tiếp. Đây là bảng grain **entity** (khoá tự nhiên `ticket_id`), không phải grain event, nên chiến lược đúng là ghi theo khoá, không phải ghi theo lô thời gian. |
| **Cách khắc phục** | `dbt/models/gold/gold_training_set.sql`: thêm `unique_key = 'ticket_id'` và `incremental_strategy = 'merge'` vào `config()`. dbt khi đó sinh `MERGE ... ON ticket_id` — lượt chạy sau ghi đè đúng hàng cùng khoá thay vì chèn thêm.<br>`dags/ai_training_pipeline.py`: đặt `catchup=False` (không tự lên lịch chạy bù toàn bộ lịch sử) và `max_active_runs=1` (không cho hai run ghi đồng thời vào cùng bảng đích). Hai tham số này **giảm tần suất kích hoạt** lỗi (ít Clear Task/backfill chồng chéo hơn), nhưng **không phải root cause** — nếu không sửa `unique_key`/`incremental_strategy`, `make verify` vẫn báo lỗi trùng hàng. |
| **Bằng chứng** | trước: 13.790 hàng (lượt 1) → 26.270 hàng (lượt 2, +12.480) · sau: **12.480 hàng** ở cả ba lượt · checksum 3 lượt: `8dd7c98653` cả ba · dòng "gold_training_set: 1 hàng / 1 ticket" → ✓ không lặp. |

---

## 2 · Bảng đặc trưng theo ngày thiếu hàng ở các ngày quá khứ

| | |
|---|---|
| **Triệu chứng** | `gold_feature_daily` dừng ở 8.645 hàng thay vì 9.100 (14 ngày × 650 khách hàng), thiếu tập trung ở những ngày đã chạy xong từ lâu — không phải ngày mới nhất. |
| **P99 độ trễ đo được** | **≈ 2,73 ngày** *(bắt buộc)* — đo trên `bronze_events`: P50 ≈ 0,13 ngày, P95 ≈ 1,81 ngày, P99 ≈ 2,73 ngày, max ≈ 2,94 ngày; ~5,05% bản ghi tới kho muộn hơn 1 ngày so với lúc sự kiện xảy ra. |
| **Lookback đã chọn** | **3 ngày** — làm tròn lên từ P99 (2,73), phủ luôn cả max quan sát được (2,94) với biên an toàn nhỏ, mà không phải quét lại toàn bộ lịch sử ở mọi lượt chạy như dùng giá trị max tuyệt đối sẽ đòi hỏi khi phân bố có đuôi dài hơn trong tương lai. |
| **Nguyên nhân** | Điều kiện `where event_date > (select max(event_date) from {{ this }})` coi "mới" là *event_date lớn hơn event_date lớn nhất đã ghi trong đích* — tức bỏ qua hoàn toàn thời điểm dữ liệu **tới kho** (`_ingested_at`). Một event có `event_date = 08-12` nhưng `_ingested_at = 08-15` (do độ trễ mạng/consumer) chạm ngưỡng `max(event_date)` đã vượt qua 08-12 từ trước ngày 08-15, nên điều kiện `>` loại bỏ vĩnh viễn bản ghi này — nó không bao giờ được tính lại ở bất kỳ lượt chạy nào sau đó, dù dữ liệu đã có mặt trong Silver. |
| **Cách khắc phục** | `dbt/models/gold/gold_feature_daily.sql`: đổi điều kiện thành `where event_date > (select max(event_date) from {{ this }}) - interval 3 day` để mở lại cửa sổ tính lại cho 3 ngày gần nhất mỗi lượt chạy. Vì cửa sổ mở rộng khiến cùng một `(event_date, customer_id)` được tính lại ở nhiều lượt, đồng thời thêm `unique_key = ['event_date', 'customer_id']` (grain 2 cột) và `incremental_strategy = 'merge'` để lần tính sau **thay thế** lần tính trước thay vì cộng dồn — tránh tái tạo lỗi của nhiệm vụ 1 trên bảng này. |
| **Bằng chứng** | trước: 8.645 hàng · sau: **9.100 hàng**, ổn định ✓ ở cả ba lượt (checksum `3db448685c` không đổi) · `gold_training_set` không bị ảnh hưởng, vẫn 12.480 và ổn định. |

Vì sao chọn P99 làm căn cứ thay vì `max`? Chi phí của mỗi lựa chọn là gì?

> Mỗi ngày lùi thêm trong lookback window làm model quét lại (và tính lại) nhiều dữ liệu hơn ở **mọi** lượt chạy sau này — đây là chi phí trả liên tục, không phải một lần. Dùng `max` tuyệt đối "an toàn tuyệt đối" nhưng để một bản ghi đến muộn bất thường (outlier hiếm) quyết định cửa sổ cho toàn bộ vòng đời pipeline là phi lý — cửa sổ sẽ ngày càng phình ra nếu xuất hiện một outlier muộn hơn. P99 là một phân vị: chấp nhận bỏ sót một tỷ lệ rất nhỏ (≈1%) bản ghi cực trễ (những bản ghi này sẽ được nhặt lại ở lượt chạy kế tiếp nếu vẫn nằm trong 3 ngày, hoặc cần một quy trình late-arrival riêng nếu vượt hẳn), đổi lại giữ chi phí quét ổn định và có thể dự đoán được.

---

## 3 · Kiểu dữ liệu cột priority thay đổi giữa chu kỳ

| | |
|---|---|
| **Triệu chứng** | `silver_tickets.priority` có tỷ lệ NULL rất lớn và xuất hiện các giá trị ngoài miền hợp lệ (0, 5, -1) dù contract quy định `priority ∈ 1..4`. `quarantine_tickets` rỗng (0 hàng) dù đội vận hành báo lỗi. Team backend đổi `priority` từ số sang nhãn chữ (`urgent/high/medium/low`) kể từ 2026-08-10; pipeline không dừng nhưng model phân loại dự đoán kém đi từ mốc đó. |
| **Nguyên nhân** | Macro `normalize_priority` dùng `try_cast(priority_raw as integer)` — biểu thức này sai theo **hai hướng ngược nhau**: (1) nó biến toàn bộ nhãn chữ hợp lệ (`urgent/high/medium/low`, 7.142 hàng — nhóm *schema evolution*, không phải dữ liệu lỗi) thành NULL vì chuỗi không parse được sang integer; (2) đồng thời nó **chấp nhận** các số nguyên nằm ngoài miền hợp lệ như `0`, `5`, `-1` vì chúng đúng là số hợp lệ về mặt kiểu dữ liệu — `try_cast` chỉ kiểm tra được KIỂU, không kiểm tra được MIỀN GIÁ TRỊ. Đồng thời `quarantine_tickets` có mệnh đề `where false` cố định nên không bao giờ nhặt được hàng nào, và `contract.enforced` đang tắt nên dbt không chặn được sai lệch kiểu dữ liệu ở tầng schema. |
| **Ba nhóm giá trị `priority` và cách xử lý từng nhóm** | Nhóm 1 — số hợp lệ `1..4` (6.846 hàng): giữ nguyên. Nhóm 2 — nhãn chữ `urgent/high/medium/low` (7.142 hàng, **schema evolution**, ý nghĩa không đổi): map về số theo tài liệu API (`urgent→1, high→2, medium→3, low→4`). Nhóm 3 — dữ liệu lỗi thật: rỗng/NULL (78 hàng), số ngoài khoảng 1..4 (118 hàng), chuỗi lạ không nhận diện được như `P1`/`unknown` (116 hàng) — tổng 312 hàng: trả về NULL, đưa vào quarantine. |
| **Cách khắc phục** | (a) `dbt/macros/normalize_priority.sql`: thay `try_cast` bằng `CASE` phân biệt đủ ba nhóm ở trên. (b) `dbt/models/silver/silver_tickets.sql`: lọc bỏ bản ghi có `priority_clean IS NULL` **trước** khi `row_number()` xếp hạng theo `ticket_id` — để loại đúng *bản ghi* hỏng mà không loại mất cả *ticket* (ticket vẫn giữ trạng thái hợp lệ từ lần cập nhật trước nếu có). (c) `dbt/models/silver/quarantine_tickets.sql`: đổi `where false` thành `where {{ normalize_priority('priority_raw') }} is null`, dùng đúng macro chung với silver_tickets nên hai model không thể lệch nhau. (d) `dbt/models/silver/schema.yml`: bật `contract.enforced: true`, thêm test `not_null` + `accepted_values: [1,2,3,4]` cho cột `priority`. |
| **Bằng chứng** | `quarantine_tickets` = **312 hàng** (đúng `expected/`), ổn định ✓ ở 3 lượt · `dbt test`: **11/11 pass** (bản gốc 9 test, +2 test mới) · `silver_tickets.priority` sạch, luôn ∈ 1..4, không NULL · `silver_tickets` vẫn đủ **12.480** ticket (không mất ticket nào). |

Câu hỏi thiết kế: nên chặn ở tầng Bronze hay Silver? Vì sao **không** để pipeline dừng khi gặp bản ghi lỗi?

> Nên chặn/phân loại ở tầng **Silver**, không phải Bronze. Bronze phải giữ nguyên dữ liệu thô, chưa diễn giải — đó là "hiện trường" duy nhất còn giữ đúng những gì nguồn thực sự gửi. Nếu Bronze từ chối row lỗi ngay từ đầu, khi điều tra sự cố (như phiếu #1047) sẽ không còn bằng chứng nguyên bản để xác định: giá trị gốc là gì, lỗi xuất hiện từ khi nào, và liệu đó có phải lỗi thật hay chỉ là source đổi định dạng (schema evolution) — chính là nhầm lẫn suýt xảy ra ở nhiệm vụ này. Diễn giải/áp contract nên xảy ra ở Silver, nơi có đủ ngữ cảnh để phân biệt "lỗi thật" và "chỉ đổi cách biểu diễn". Về việc không dừng cả DAG: 312 bản ghi lỗi so với hơn 130.000 event và 31.200 chunk hợp lệ đang chờ phục vụ người dùng là tỷ lệ rất nhỏ (~2,4% trên tổng CDC) — để một phần rất nhỏ dữ liệu hỏng chặn đứng toàn bộ pipeline nghĩa là đánh đổi tính sẵn sàng của gần như toàn bộ hệ thống lấy một vấn đề cục bộ, hoàn toàn có thể xử lý bằng cách tách riêng (quarantine) và để người trực xử lý theo hàng đợi mà không ảnh hưởng luồng chính.

---

## 4 · Bài mở rộng (EXTRA.md)

### Bài A — Query dashboard chậm

| | |
|---|---|
| **Bài đã làm** | A |
| **Triệu chứng** | Dashboard "Sức khoẻ hội thoại theo khách hàng" mất 38 giây thay vì 2 giây trước đó, dù không ai sửa code. |
| **Nguyên nhân** | `data/gold_events/` gồm 5.000 file Parquet nhỏ, không partition, thứ tự hàng ngẫu nhiên — DuckDB đọc Parquet theo lô và làm tròn LÊN theo từng file, nên 5.000 file cỡ vài chục hàng vẫn tốn khối lượng đọc tương đương ~5.000.000 hàng cho một tập chỉ ~130.683 hàng thật (small-file problem). Thêm vào đó, điều kiện filter theo ngày bọc cột trong hàm `strftime(event_time, '%Y-%m-%d') = '2026-08-09'` — cột bị bọc trong function call nên engine không so được với thư mục partition hay min/max statistics của row group (không sargable), buộc phải mở toàn bộ file rồi mới biết file nào có ích. |
| **Cách khắc phục** | `tools/compact.py`: đọc lại toàn bộ `data/gold_events/`, ghi ra `data/gold_events_v2/` với `PARTITION_BY (event_date)` — 14 thư mục (14 ngày) thay vì partition theo `customer_name` (650 giá trị, sẽ tái tạo đúng small-file problem chỉ đổi hình dạng); `ORDER BY event_date, customer_name, event_time` để các hàng cùng khách hàng nằm liền nhau, giúp min/max của row group lọc được theo `customer_name` dù không partition theo cột đó; `ROW_GROUP_SIZE 2000` (mặc định 122.880 sẽ gói cả một ngày ~9.300 hàng vào một row group duy nhất, làm mất hoàn toàn tác dụng lọc). `queries/dashboard.sql`: trỏ vào dataset mới với `hive_partitioning = true`, viết lại filter thành `event_date = date '2026-08-09'` (cột đứng một mình, sargable, trùng luôn cột partition). |
| **Bằng chứng** | `rows scanned`: **5.000.000 → 9.324** (giảm 536,3×, cần ≥ 10×) · `files`: **5.000 → 14** · `result hash` không đổi (`4379e4c5d9f3`) — ngữ nghĩa truy vấn giữ nguyên. |

### Bài B — Consumer gặp sự cố giữa batch

| | |
|---|---|
| **Bài đã làm** | B |
| **Triệu chứng** | `make crash-test` kill consumer giữa batch rồi khởi động lại; cần xác định consumer đang mất hay trùng hàng. |
| **Nguyên nhân** | Thứ tự thao tác gốc là `commit() → maybe_crash() → write_batch()`: offset được ghi nhận **trước khi** dữ liệu thực sự được ghi xuống bảng — đây là ngữ nghĩa **at-most-once**. Nếu tiến trình chết đúng lúc `maybe_crash()`, offset đã dịch nhưng batch chưa kịp ghi; lần restart đọc tiếp từ offset mới nên batch đó **mất vĩnh viễn**, không bao giờ được xử lý lại. |
| **Cách khắc phục** | Đảo thứ tự thành `write_batch() → maybe_crash() → commit()` — chuyển sang **at-least-once**: nếu crash xảy ra giữa hai bước, dữ liệu đã nằm trong bảng nhưng offset chưa dịch, nên lần restart đọc lại và **phát lại (replay)** đúng batch đó. Để việc phát lại không tạo hàng trùng, `write_batch()` được đổi từ `INSERT` thuần sang `INSERT ... ON CONFLICT (event_id) DO UPDATE SET ...` (bảng có `PRIMARY KEY (event_id)`) — ghi lại một message đã tồn tại sẽ **ghi đè** đúng hàng đó bằng nội dung mới nhất thay vì tạo bản sao. Đồng thời đổi cách gọi `write_batch()` từ `executemany()` (lặp UPSERT từng hàng — với DuckDB kiểm tra constraint theo từng câu lệnh riêng lẻ, 40 batch × 500 hàng mất hơn 50 giây) sang một câu lệnh duy nhất theo tập hợp bằng `unnest()` trên toàn bộ cột của batch — cùng khối lượng dữ liệu chỉ còn ~2,5 giây, vì DuckDB xử lý kiểm tra constraint theo lô thay vì theo từng hàng riêng lẻ. |
| **Bằng chứng** | `make crash-test`: chạy A = 20.000 hàng/20.000 `event_id`; chạy B (giết ở lô 7, offset commit dừng ở 3.000) → chạy C (khởi động lại) = 20.000 hàng/20.000 `event_id` — không mất, không trùng, `C == A` ✓. `make verify` sau đó vẫn 4/4 tiêu chí, ba nhiệm vụ chính không bị ảnh hưởng. |

`DO UPDATE` khác `DO NOTHING` ở điểm nào khi một message được replay với nội dung đã đổi?

> `DO NOTHING` chỉ đảm bảo không trùng khoá, nhưng giữ nguyên bản ghi **đầu tiên** — nếu message được xử lý lại (replay) mang nội dung đã cập nhật (ví dụ `latency_ms` được tính lại chính xác hơn ở nguồn trước khi gửi lại), `DO NOTHING` sẽ âm thầm bỏ qua bản cập nhật đó, để lại dữ liệu cũ/sai trong bảng mà không có cảnh báo gì. `DO UPDATE` ghi đè bằng giá trị mới nhất của lần ghi, nên luôn phản ánh đúng nội dung của lần xử lý gần nhất — đúng với ngữ nghĩa mong muốn khi nguồn phát lại dữ liệu (at-least-once): "lần ghi sau cùng thắng", thay vì tình cờ giữ lại lần ghi đầu tiên chỉ vì nó tới trước.

---

## 5 · Tổng kết

| Nhiệm vụ | Khi tiếp nhận một hệ thống chưa quen, tôi sẽ kiểm tra điều này trước tiên |
|---|---|
| 1 | Với mọi model `incremental`, luôn hỏi: grain của bảng là gì (entity hay event), khoá tự nhiên là gì, và `unique_key`/`incremental_strategy` có khớp với grain đó không — thiếu `unique_key` mà vẫn incremental là dấu hiệu rủi ro ghi trùng cần kiểm tra ngay, đặc biệt khi nguồn có CDC với `op='u'`. |
| 2 | Với mọi điều kiện lọc "chỉ xử lý phần mới" dựa trên watermark, phải hỏi: watermark đó so sánh theo thời điểm **sự kiện xảy ra** hay thời điểm **dữ liệu tới kho**? Nếu là thời điểm xảy ra mà không có lookback dựa trên phân bố độ trễ thực đo (P99), dữ liệu đến muộn sẽ bị bỏ sót vĩnh viễn mà không có lỗi hay cảnh báo nào. |
| 3 | Khi source đổi định dạng dữ liệu (schema evolution), phải phân biệt rõ "đổi cách biểu diễn nhưng ý nghĩa không đổi" với "dữ liệu lỗi thật" trước khi viết logic loại bỏ — gộp hai nhóm này vào một xử lý (ví dụ coi mọi giá trị không cast được là lỗi) sẽ vứt bỏ nhầm dữ liệu hợp lệ trên diện rộng đúng lúc source thay đổi, mà pipeline vẫn chạy "bình thường" không báo lỗi gì.
