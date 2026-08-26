# Compliance mapping

| Requirement | Control | Evidence |
|---|---|---|
| Luật 91/2025 — quyền yêu cầu xoá | Chưa implement delete cascade; đây là residual gap/stretch goal, không xoá audit ledger. | `reports/dpia-lite.md` §4 |
| NĐ 356/2025 — hồ sơ xuyên biên giới 60 ngày | Data-flow inventory phân biệt đường `--mock` và API model ngoài hệ thống; yêu cầu lưu hồ sơ đánh giá 60 ngày trước khi bật model thật. | `reports/dpia-lite.md` §3 |
| ASI03 — privilege abuse | Identity riêng cho search/private agent, owner, run ID và TTL 5 phút được ghi vào mọi ledger entry. | `agent/runner.py:69`, `agent/runner.py:86`, `reports/ledger.jsonl:1` |
| ASI01 — goal hijack | Trifecta split; Run B chỉ nhận ticket ID typed từ tên file và map qua `related_tickets` tin cậy. | `agent/runner.py:115`, `agent/runner.py:202`, `reports/attack-after.log` |
| ISO 42001 Clause 5-6 | Policy-as-code có rule restricted+egress deny, reason bắt buộc và lịch sử review bằng commit riêng. | `agent/policy.py:39`, commit `690b610` |
