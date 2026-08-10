# Phiếu Phản Ánh — K4 Ngày 12

> **Bài làm cá nhân.** Trả lời bằng lời của chính bạn, dựa trên những gì bạn
> quan sát được khi chạy code — không sao chép đáp án của người khác.
>
> Cách trả lời: thay từng dòng placeholder bên dưới bằng câu trả lời.
> `grade.py` đếm số câu đã trả lời (15 điểm cho 10 câu).
>
> Họ và tên: Nguyễn Đức Dũng  Mã học viên: 2A202601096

---

### Câu 1 — Fail fast (CP1)

Trong `Settings`, `api_token` không có giá trị mặc định nên app chết ngay khi
khởi động nếu thiếu biến môi trường. Hãy mô tả một tình huống cụ thể mà việc
"chết sớm" này cứu bạn, so với việc để mặc định `"changeme"`.

> Ví dụ tôi deploy một revision mới lên Railway nhưng quên tạo `API_TOKEN`.
> Vì trường này bắt buộc, Pydantic báo `ValidationError` ngay lúc process khởi
> động; health check không xanh nên revision lỗi không nhận traffic. Nếu có mặc
> định `"changeme"`, revision vẫn chạy và một người ngoài chỉ cần đoán giá trị
> phổ biến đó là có thể gọi `/chat`, làm tiêu ngân sách trước khi tôi phát hiện.

---

### Câu 2 — Log cho máy đọc (CP1)

Chạy service và gọi `/chat` vài lần. Dán một dòng log JSON bạn thu được, rồi
nêu **hai** việc bạn làm được với dòng log đó mà `print("đã trả lời xong")`
không làm được.

> Một dòng tôi nhận được khi gọi thật bằng TestClient là:
> `{"event": "chat_completed", "severity": "INFO", "ts": "2026-08-10T07:56:54.033945+00:00", "client_id": "sv01", "prompt_tokens": 3, "completion_tokens": 37, "usd_cost": 2.265e-05}`.
> Tôi có thể (1) lọc theo `client_id` rồi cộng `usd_cost`/token để tìm client
> dùng nhiều nhất và (2) lọc/đếm theo `severity` để dựng cảnh báo tỷ lệ lỗi.
> Chuỗi `print` tự do không có các trường ổn định để máy truy vấn hai việc đó.

---

### Câu 3 — Kích thước image (CP2)

Build cả hai phiên bản và ghi lại số đo thật:

```bash
docker build -f <Dockerfile-1-stage> -t chat:single .
docker build -t chat:multi .
docker images | grep chat
```

| Bản | Dung lượng |
|-----|-----------|
| 1 stage (bản đầu) | 1.17 GB |
| Multi-stage | 183 MB |

Giải thích: phần dung lượng chênh lệch đó là những gì?

> Đây là số đo từ job `Build Docker images` trên GitHub Actions. Bản một stage
> mang cả base `python:3.11` đầy đủ cùng các thành phần hệ điều hành và công cụ
> phát triển vào runtime. Bản multi-stage dùng `python:3.11-slim`; stage cuối
> chỉ nhận dependency đã cài ở `/install` cùng source cần chạy, còn filesystem
> trung gian của builder bị bỏ. Vì vậy image giảm gần 1 GB và đạt ngưỡng 400 MB.

---

### Câu 4 — Thứ tự lệnh trong Dockerfile (CP2)

Sửa một ký tự trong `app/main.py` rồi build lại. Với Dockerfile của bạn, những
layer nào được dùng lại từ cache, layer nào phải chạy lại? Nếu bạn đặt
`COPY . .` lên trước `RUN pip install` thì kết quả khác thế nào?

> Khi chỉ sửa `app/main.py`, các layer lấy base image, tạo user, copy
> `requirements.txt`, chạy `pip install` ở builder và copy dependency sang
> runtime vẫn dùng cache. Cache bị mất từ `COPY app ./app`; các bước đứng sau
> nó phải được xét/chạy lại nhưng đều nhẹ. Nếu đặt `COPY . .` trước `pip
> install`, mọi thay đổi source đều làm thay đổi layer COPY, kéo theo việc cài
> lại toàn bộ package dù `requirements.txt` không đổi.

---

### Câu 5 — Vì sao không chạy bằng root (CP2)

Container mặc định chạy bằng root. Mô tả chuỗi sự kiện dẫn từ "một lỗ hổng
trong code Python của bạn" tới "kẻ tấn công có quyền cao trên máy host", và
lệnh `USER` cắt đứt chuỗi đó ở chỗ nào.

> Một lỗi RCE trong code Python có thể cho kẻ tấn công chạy lệnh với đúng quyền
> của process container. Nếu process là root và container còn có host mount,
> Docker socket hoặc lỗ hổng kernel/misconfiguration, kẻ đó có thể sửa file
> được mount, điều khiển daemon hoặc leo tiếp ra host với quyền cao. `USER
> appuser` cắt chuỗi ngay sau bước RCE: lệnh chỉ chạy dưới UID 10001, không được
> sửa system path hay thực hiện thao tác cần root. Đây là giảm quyền, không thay
> thế việc vá lỗi và cấu hình isolation.

---

### Câu 6 — Bearer token (CP3)

Vì sao 401 phải kèm header `WWW-Authenticate: Bearer`? Và vì sao ta trả **cùng
một** thông báo lỗi cho cả ba trường hợp (thiếu header, sai scheme, sai token)
thay vì nói rõ sai ở đâu cho người dùng dễ sửa?

> `WWW-Authenticate: Bearer` là challenge cho client biết tài nguyên yêu cầu cơ
> chế Bearer, nhờ đó client HTTP chuẩn biết cách xác thực lại thay vì chỉ thấy
> một mã 401 mơ hồ. Trả cùng một detail cho thiếu header, sai scheme và sai token
> tránh biến API thành oracle: người đang dò không biết mình đã đoán đúng cấu
> trúc/scheme và chỉ còn sai phần token nào.

---

### Câu 7 — Token bucket (CP3)

Với `capacity=10`, `refill_per_minute=10`: một client im lặng 10 phút rồi gửi
liên tiếp. Nó gửi được bao nhiêu request trước khi bị 429? Nếu bỏ đoạn
`min(capacity, ...)` trong `available()` thì con số đó thành bao nhiêu, và tại sao?

> Có chặn `min`, client chỉ bắn được tối đa 10 request liên tiếp vì token không
> bao giờ tích cao hơn sức chứa. Nếu xô đã cạn rồi im đúng 10 phút, bỏ `min` làm
> nó tích `10 × 10 = 100` token và bắn được 100 request. Nếu xô còn token từ
> trước thì con số còn lớn hơn đúng phần dư đó (ví dụ còn 9 thì thành 109), vì
> thuật toán không còn trần capacity.

---

### Câu 8 — Ngân sách theo ngày (CP3)

So sánh hạn mức $30/tháng với hạn mức $1/ngày cho cùng một client. Giả sử có sự
cố khiến một client gọi liên tục từ 2h sáng. Với mỗi cách, thiệt hại tối đa là
bao nhiêu và service tự hồi phục khi nào?

> Với hạn mức tháng, sự cố lúc 2h có thể đốt tối đa toàn bộ $30 rồi client bị
> khóa tới đầu tháng kế tiếp. Với hạn mức ngày, thiệt hại của ngày đó tối đa $1
> (hoặc phần ngân sách còn lại) và key ngày mới khiến service tự phục hồi lúc
> 00:00 UTC hôm sau. Hạn mức ngày vì vậy thu hẹp bán kính thiệt hại khoảng 30
> lần và không bắt người vận hành mở khóa thủ công cho cả phần còn lại của tháng.

---

### Câu 9 — /healthz khác /readyz (CP4)

Nếu gộp hai endpoint làm một và cho nó kiểm tra Redis, chuyện gì xảy ra với cụm
3 container khi Redis mất kết nối 30 giây? Trả lời theo đúng thứ tự sự kiện.

> Trình tự là: Redis mất kết nối → endpoint gộp trả lỗi trên cả ba container →
> orchestrator coi cả ba process chết và đồng thời loại/restart chúng → cụm
> không còn instance phục vụ, các request đang chạy cũng bị cắt → khi Redis trở
> lại, cả ba container vẫn phải khởi động/kết nối lại nên outage dài hơn và dễ
> tạo một đợt kết nối dồn. Tách probe giúp `/healthz` vẫn 200 để không restart;
> chỉ `/readyz` 503 để tạm rút traffic, rồi tự 200 ngay khi Redis hồi phục.

---

### Câu 10 — Deploy thật (CP5)

Ghi lại **một** lỗi bạn gặp khi deploy lên cloud (build fail, health check
timeout, sai REDIS_URL, app không đọc `$PORT`...): thông báo lỗi là gì, bạn
tìm ra nguyên nhân bằng cách nào, và sửa ra sao?

> Lần CI đầu báo `Deployment skipped because RAILWAY_TOKEN is not configured.`
> Tôi kiểm tra bằng `gh secret list` và xác nhận repo chưa có secret nào, trong
> khi job test và build Docker đều xanh; nguyên nhân vì vậy là thiếu credential/
> project cloud chứ không phải code hay Dockerfile. Cách sửa là tạo project và
> Redis trên Railway, set `API_TOKEN`, `REDIS_URL`, thêm `RAILWAY_TOKEN` vào
> GitHub Actions Secrets và `PUBLIC_URL` vào Variables, rồi chạy lại workflow và
> smoke test `/healthz` trước khi ghi URL thật vào `DEPLOYMENT.md`.
