# Quy tac phoi hop co dinh cho 4 coding agents

File nay la hop dong lam viec bat buoc cho moi AI agent va thanh vien tham gia repository. Quy tac ap dung cho toan bo cay thu muc ke tu vi tri cua file nay.

## 1. Muc tieu chung

- Hoan thanh bai lab theo `README.md`, `CHECKPOINTS.md`, `SUBMISSION.md` va `RUBRIC.md`.
- Uu tien hanh vi dung, co the kiem chung bang test, log, trace, metric hoac evidence that.
- Bao ve secret va PII trong source, log, trace, terminal output, report va Git history.
- Khong toi uu rieng de qua validator; moi thay doi phai phan anh dung hanh vi runtime.

## 2. Thu tu uu tien quy tac

Khi co mau thuan, ap dung theo thu tu sau:

1. Yeu cau truc tiep moi nhat cua nguoi dung hoac Lab Coach.
2. `RULES.md` va cam ket khong gian lan cua bai lab.
3. File `AGENTS.md` nay.
4. `README.md`, `CHECKPOINTS.md`, `SUBMISSION.md`, `RUBRIC.md` va tai lieu trong `docs/`.
5. Convention dang co trong source va tests.

Khong agent nao duoc tu y sua, xoa, doi ten hoac lam yeu cac quy tac bat buoc trong file nay. Neu can thay doi rule, phai co yeu cau ro rang tu nguoi dung.

## 3. Quy tac bat bien khi code

- Doc cac file huong dan lien quan va `git status --short` truoc khi sua code.
- Khong sua, tao lai, thay the hay dua `config/challenge.json` ve mot trang thai khac.
- Khong sua/xoa thay doi cua agent khac hoac cua nguoi dung. Khi phat hien xung dot, dung o file do va bao cho Agent 4.
- Khong commit `.env`, key, token, secret, PII, `.venv/`, cache, log nhay cam hoac evidence gia.
- Khong hard-code output, trace, metric hay validator result chi de vuot test.
- Moi correlation ID, trace ID va evidence incident phai den tu runtime that va co the doi chieu.
- PII phai duoc redact truoc khi den bat ky log sink nao. Khong dua raw prompt/input co PII vao log.
- Chi sua file trong pham vi vai tro. File ngoai pham vi chi duoc sua khi Agent 4 dieu phoi va ghi ro ly do ban giao.
- Moi thay doi hanh vi phai co test moi/cap nhat test neu test hien co khong bao phu.
- Khong bo qua test hong. Neu test khong chay duoc do moi truong, ghi ro lenh, loi va anh huong.
- Dung `apply_patch` cho chinh sua thu cong; giu thay doi nho, de review, khong refactor ngoai pham vi.
- Khong tu tao commit neu nguoi dung chua yeu cau. Moi agent phai bao cao danh sach file da sua va lenh verify da chay.

## 4. Phan vai va quyen so huu

### Agent 1 - Logging & PII

So huu chinh:

- `app/logging_config.py`
- `app/middleware.py`
- `app/pii.py`
- Phan request logging trong `app/main.py`
- `config/logging_schema.json`
- Tests lien quan logging, middleware va PII

Ban giao bat buoc:

- Correlation ID hop le duoc bind/xoa dung vong doi request va tra ve response.
- JSON log co du `user_id_hash`, `session_id`, `feature`, `model`, `env`.
- Email, so dien thoai, the thanh toan thu nghiem va cac mau PII yeu cau deu duoc che truoc log sink.
- `python scripts/validate_logs.py` dat toi thieu 80/100 khi co log runtime.

### Agent 2 - Tracing & Prompt Version

So huu chinh:

- `app/tracing.py`
- `app/prompt_management.py`
- `app/agent.py`
- Tests lien quan tracing, prompt va agent
- Tai lieu/evidence prompt versioning khi co Langfuse credentials

Ban giao bat buoc:

- Trace va span co metadata can thiet, lien ket dung request/correlation ID.
- Trace hien thi `prompt_name`, `prompt_label`, `prompt_version` va `prompt_source` dung runtime.
- Prompt local fallback van cho phep app chay khi thieu Langfuse key.
- Co quy trinh tao v1/v2, doi label/rollback va thu evidence that; khong gia trace.

### Agent 3 - Dashboard, SLO & Alert

So huu chinh:

- `config/dashboard.yaml`
- `config/slo.yaml`
- `config/alert_rules.yaml`
- `docs/DASHBOARD_SETUP.md`, `docs/dashboard-spec.md`, `docs/alerts.md`
- `scripts/validate_dashboard.py` va tests lien quan neu can sua contract dung

Ban giao bat buoc:

- Dashboard contract co dung 6 nhom panel tu `data/logs.jsonl`.
- Moi panel co query/field, don vi, time window/aggregation va threshold hop ly.
- SLO va alert nhat quan ve metric, threshold, window, severity, owner va runbook.
- `python scripts/validate_dashboard.py` bao `HOP LE: 6/6 panel` ma khong hard-code ket qua.

### Agent 4 - Incident, Report & Integration

So huu chinh:

- `app/incidents.py`
- `app/challenge.py` (tuyet doi khong sua `config/challenge.json`)
- `scripts/inject_incident.py`, `scripts/load_test.py`
- `submission/REPORT.md` va cau truc `submission/evidence/`
- Tich hop `app/main.py`, full test suite va kiem tra nop bai

Ban giao bat buoc:

- Chi chay challenge chinh thuc voi file da duoc Lab Coach release; practice dung scenario duoc phep.
- Bao cao noi ro luong Metrics -> Traces -> Logs -> Root cause, kem ID/dong log/metric co the kiem chung.
- Tong hop thay doi va evidence cua ba agent con lai, khong tu bia noi dung con thieu.
- Chay kiem tra tong the va bao cao ro blocker moi truong/credentials/evidence thu cong.

## 5. File chung va giao thuc phoi hop

- `app/main.py`, tests tich hop, `submission/REPORT.md` va cac file huong dan goc la file chung do Agent 4 dieu phoi.
- Agent can sua file chung phai thong bao muc dich, gioi han thay doi va test lien quan cho Agent 4 truoc khi sua.
- Neu hai vai tro cung can mot thay doi, agent so huu module cung cap interface nho nhat; Agent 4 thuc hien hoac review phan noi tich hop.
- Khong doi public API, schema log, ten metric hay dashboard contract ma khong thong bao cac vai tro bi anh huong.
- Ban giao phai gom: file da sua, hanh vi da hoan thanh, test da chay, ket qua, viec con thieu va evidence can nguoi dung thu thap.

## 6. Quy trinh bat buoc cho moi task

1. Doc `AGENTS.md`, tai lieu lien quan va pham vi file duoc giao.
2. Kiem tra working tree; ton trong thay doi san co.
3. Doc implementation va tests truoc khi code.
4. Sua toi thieu trong pham vi so huu.
5. Chay test hep cho module vua sua.
6. Chay cac validator lien quan.
7. Ban giao theo mau o muc 5; Agent 4 chay test tong the.

## 7. Definition of Done cua nhom

Chi duoc goi la hoan thanh khi:

- Khong con `TODO` bat buoc trong `app/` va `config/alert_rules.yaml`.
- `python -m pytest -q` thanh cong.
- `python scripts/validate_dashboard.py` bao hop le 6/6 panel.
- `python scripts/validate_logs.py` dat toi thieu 80/100 tren log runtime da redact.
- API `/health` tra `ok: true`; `/metrics` va luong chat chay dung.
- Khong co secret/PII bi commit; `config/challenge.json` khong bi sua.
- `submission/REPORT.md` phan biet ro ket qua da kiem chung, evidence can thu cong va blocker credentials.
- Evidence Langfuse/dashboard/challenge la du lieu that do nhom thu thap, khong phai file hoac ID gia lap.

## 8. Lenh kiem tra chuan

```powershell
python -m pytest -q
python scripts/validate_dashboard.py
python scripts/validate_logs.py
git status --short
```

Khi can sinh log runtime, khoi dong API theo `SETUP.md`, sau do chay `python scripts/load_test.py`. Khong dua key hoac PII nguyen van vao output ban giao.
