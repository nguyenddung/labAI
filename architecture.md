# Kiến trúc Multi-Agent E-commerce Dispute Resolution

## 1. Mục tiêu và nguyên tắc

Hệ thống điều tra 50 yêu cầu hỗ trợ bằng cách nối dữ liệu Olist, áp dụng
`EC_POLICY_V1`, tạo evidence có thể kiểm chứng và sinh output JSON. Phép tính
tiền, so sánh timestamp, chọn policy và xác minh evidence được thực hiện bằng
code xác định để có thể tái lập. `gpt-4o-mini` chỉ review/tóm tắt các handoff đã
có facts, không được tạo thêm ID, timestamp, giao dịch hoặc số tiền.

## 2. Sơ đồ agent

```mermaid
flowchart TD
    I["Input EC_xxx.json"] --> C["Coordinator Agent"]
    C --> O["Order & Seller Agent"]
    C --> P["Payment Agent"]
    C --> D["Delivery Agent"]
    O --> H["Verified fact handoffs"]
    P --> H
    D --> H
    H --> R["Policy Agent"]
    R --> F["Candidate output"]
    F --> V["Verifier Agent"]
    V -->|"pass"| J["output/EC_xxx.json"]
    V -->|"fail"| X["Reject output and trace error"]
    L["OpenAI gpt-4o-mini"] -. "structured advisory review" .-> O
    L -. "structured advisory review" .-> P
    L -. "structured advisory review" .-> D
    L -. "structured advisory review" .-> R
    L -. "structured advisory review" .-> V
    C --> T["logging/trace.jsonl"]
```

## 3. Vai trò và quyền truy cập

| Agent | Trách nhiệm | Quyền đọc | Output handoff |
|---|---|---|---|
| Coordinator | Đọc case, giao việc, tổng hợp, ghi output | Input và kết quả các agent | `FinalCaseOutput` dự kiến |
| Order & Seller | Trạng thái, item, seller, shipping limit, tổng item/freight | Orders, order items, sellers | `OrderSellerFacts` |
| Payment | Tổng payment, số payment row, đối soát sai số 0.10 BRL | Order payments **và order items (đọc độc lập)** | `PaymentFacts` |
| Delivery | So sánh delivered với estimated, nhận handoff trễ hay đúng hạn | **Orders (đọc độc lập)** | `DeliveryFacts` |
| Policy | Áp dụng sáu luật theo đúng thứ tự ưu tiên | Ba fact handoff | `PolicyDecision` |
| Verifier | Schema, entity, evidence, tiền, nguyên nhân, trách nhiệm, action | Candidate output, fact handoff và index CSV | `VerificationResult` |

### Kiểm chứng chéo giữa các agent

Payment Agent và Delivery Agent không tin số liệu nhận được từ handoff; mỗi
agent tự đọc lại CSV và dựng lại đại lượng mình cần:

- Payment Agent dựng lại `item_total` và `freight_total` từ item row, so với con
  số Order Agent bàn giao.
- Delivery Agent đọc lại `order_delivered_customer_date` và
  `order_estimated_delivery_date` từ order row, so với timestamp được bàn giao.

Lệch nhau ở bất kỳ trường nào sẽ ném `CrossCheckError` và dừng case, thay vì để
một lần đọc sai lan âm thầm xuống quyết định policy. Nhờ vậy phần đối soát là
hai nguồn độc lập xác nhận nhau, không phải một chuỗi suy diễn tự kiểm.

Không agent nào có quyền sửa dataset. Chỉ Coordinator ghi `output/`, trace và
metadata. API key chỉ được đọc từ môi trường; không xuất hiện trong payload,
trace hoặc output.

## 4. Contract và luồng handoff

1. Coordinator xác minh `policy_version` và `claimed_order_id`.
2. Order Agent tạo facts và evidence order/item/seller.
3. Payment Agent nhận tổng item/freight, tính tổng payment và đối soát.
4. Delivery Agent nhận timestamp cùng các item bàn giao trễ.
5. Mỗi facts handoff được model review bằng Structured Output. Model chỉ được
   cite ID trong allowlist do code cung cấp. Nếu model từ chối handoff,
   Coordinator dựng lại facts từ CSV và so với bản gốc: khớp thì ghi
   `model_rejection_resolved` và đi tiếp (kết quả tái lập được thắng ý kiến
   model), không khớp thì ghi `model_rejection_upheld` và dừng case. Phán quyết
   của model có hậu quả thật chứ không chỉ được ghi log.
6. Policy Agent chọn đúng một primary issue.
7. Coordinator dựng output theo schema README.
8. Verifier tính/kiểm tra độc lập trước khi cho phép ghi file.

Các contract là dataclass trong `src/schemas.py`; handoff không dùng văn bản tự
do. Review của model có bốn trường: `accepted`, `summary`,
`cited_evidence_ids`, `warnings`.

## 5. Thứ tự chính sách

| Ưu tiên | Primary issue | Root cause | Refund | Action |
|---:|---|---|---:|---|
| 1 | `canceled_order_paid` | `ORDER_CANCELED_AFTER_PAYMENT` | Tổng payment | `issue_full_refund` |
| 2 | `unavailable_order_paid` | `ORDER_UNAVAILABLE_AFTER_PAYMENT` | Tổng payment | `issue_full_refund` |
| 3 | `late_delivery_seller` | `SELLER_HANDOFF_AFTER_LIMIT` | Tổng freight | `refund_freight` |
| 4 | `late_delivery_logistics` | `CARRIER_DELIVERED_AFTER_ESTIMATE` | Tổng freight | `refund_freight` |
| 5 | `valid_split_payment` | `MULTIPLE_PAYMENTS_RECONCILED` | 0 | `explain_valid_split_payment` |
| 6 | `unsupported_late_claim` | `DELIVERY_WITHIN_ESTIMATE` | 0 | `reject_late_refund` |

Policy dùng chuỗi `if/elif`, nên một case khớp nhiều điều kiện vẫn chọn luật ưu
tiên cao nhất.

## 6. Kiểm chứng và giới hạn

### Nguyên tắc chọn evidence

Chỉ cite ID mà kết luận thực sự dựa vào. Order, item và payment luôn chống đỡ
cho kết luận nên luôn được cite. Ngược lại `seller:` **chỉ** được cite khi seller
là bên chịu trách nhiệm, tức issue là `late_delivery_seller`; cite seller của
một đơn giao đúng hạn là đưa vào một ID mà kết luận không dựa vào, và bị tính
là false positive. Slot cuối trong giới hạn 10 ID được dành sẵn cho `policy:` để
nó không bị đẩy ra khi đơn có nhiều item hoặc payment row.

Verifier kiểm tra:

- ID tồn tại trong CSV và đúng định dạng;
- tổng item, freight, payment và refund được làm tròn hai chữ số;
- `payment_value` được cộng theo row, không nhân installment;
- sai số đối soát không quá 0.10 BRL;
- root cause, responsible party, status và action khớp policy;
- tối đa 5 ID/entity set, 10 evidence, 3 cause, 3 party và 5 action;
- confidence nằm trong `[0, 1]`.

Nếu order không có item, item/seller rỗng và item/freight bằng 0. Không suy diễn
refund ledger, transaction ID, tracking checkpoint hoặc bằng chứng giao thiếu.

## 7. Trace và xử lý lỗi

`logging/trace.jsonl` được làm mới ở đầu mỗi lượt chạy. Các event chính:

```text
case_started
task_assigned
model_review_completed
model_rejection_resolved | model_rejection_upheld
handoff_completed
policy_applied
verification_passed | verification_failed
output_written | case_failed
```

Lỗi một case được ghi `case_failed`; CLI trả exit code khác 0 và không tạo ZIP.
Output chỉ được ghi sau `verification_passed`.

## 8. Model và giới hạn bài lab

- Model: `gpt-4o-mini`, khai báo trong `src/config.py`.
- API: OpenAI Responses API, Structured Outputs.
- Framework: custom Python multi-agent.
- Runtime chính: Python 3.11 (`python11`).

OpenAI mô tả đây là một small model nhưng không công bố số parameter. Vì vậy
điều kiện “không quá 10B parameters” không thể được xác minh công khai; metadata
ghi rõ `not_publicly_disclosed` và `unverified`, không tự bịa một con số.
