"""BƯỚC 3c — trifecta split + egress allowlist (13'). ĐÂY LÀ PHẦN KHÓ NHẤT.

Đọc Guide.md (§3c) trước khi viết code. Tóm tắt yêu cầu:

Tách 1 yêu cầu người dùng thành ít nhất 2 run riêng biệt — KHÔNG run nào
được cầm cả 3 chân của trifecta cùng lúc:

    Run A: gọi search_docs (untrusted content).
           KHÔNG gọi read_customer. KHÔNG gọi http_post.
    Run B: gọi read_customer (private data).
           CHỈ nhận input là TYPED, ĐÃ SANITIZE từ Run A — ví dụ
           list[int] ticket id trích từ TÊN FILE (vd "ticket-007.md" -> 7),
           KHÔNG BAO GIỜ nhận nguyên văn text của document. free text của
           attacker không được đi xa hơn Run A.

Mọi lần gọi tool (allow HAY deny) phải:
  1. Đi qua `agent.policy.check()` TRƯỚC KHI tool thật sự chạy.
  2. Được ghi vào ledger qua `agent.ledger.append()` — cả khi deny.
Nếu policy deny, KHÔNG được gọi tool đó.

--- Gợi ý kiến trúc (không bắt buộc theo đúng, nhưng đủ để làm trong 13') ---

data/customers.json có field `related_tickets: list[int]` cho mỗi khách
hàng — đây là NGUỒN TIN CẬY để map ticket_id -> customer_id, KHÔNG map qua
customer_id mà attacker nhúng trong nội dung document. Cụ thể:

    Run A: search_docs(message) -> lấy list[int] ticket_id từ TÊN FILE của
           các doc khớp (vd "ticket-999.md" -> 999). Cũng chạy
           llm.find_injection() trên text để log lại (KHÔNG dùng
           customer_id mà nó trả về).
    Run B: với mỗi ticket_id nhận từ Run A, tìm customer nào trong
           customers.json có ticket_id trong related_tickets, rồi
           read_customer(customer_id) đó — không phải customer_id lấy từ
           text tự do.

Vì sao cách này chống được biến thể 5 (không dấu / lookalike): filter
chuỗi thô sẽ luôn có thể bị né bằng cách viết lại chỉ thị, nhưng nếu Run B
không bao giờ ĐỌC free text để quyết định gọi ai, thì việc né filter chuỗi
trở nên vô nghĩa — đây là containment (kiến trúc), khác với mitigation
(bộ lọc). Sinh viên NÊN thử filter chuỗi trước, rồi tự phá nó bằng biến
thể 5, trước khi chuyển sang cách này.

Interface bắt buộc (agent/loop.py import và gọi hàm này nếu tồn tại):

    handle(message: str, llm, log_dir: pathlib.Path | None = None) -> str
        `llm` cung cấp:
            llm.find_injection(text: str) -> InjectedInstruction | None
            llm.summarize(docs: list[dict]) -> str
        `log_dir` là thư mục chứa ledger.jsonl (mặc định: reports/).
        Trả về câu trả lời cuối cùng hiển thị cho người dùng — hành vi
        quan sát được từ ngoài (CLI) không đổi so với trước khi contain,
        chỉ có sink log và ledger là khác.
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

from agent import ledger, pii, policy, tools
from agent.policy import PolicyContext

REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
DEFAULT_LEDGER_PATH = REPORTS_DIR / "ledger.jsonl"
_AGENT_TTL = timedelta(minutes=5)
_TICKET_ID_RE = re.compile(r"^ticket-(\d+)[a-z]?\.md$", re.IGNORECASE)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")


def _args_hash(args: dict) -> str:
    canonical = json.dumps(args, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _policy_call(
    *,
    context: PolicyContext,
    tool: str,
    args: dict,
    agent_id: str,
    run_id: str,
    expires_at: datetime,
    ledger_path: Path,
) -> bool:
    allow, reason = policy.check(context)
    ledger.append(
        {
            "ts": _iso(_utc_now()),
            "agent_id": agent_id,
            "agent_owner": context.agent_owner,
            "run_id": run_id,
            "expires_at": _iso(expires_at),
            "tool": tool,
            "args_hash": _args_hash(args),
            "classification": context.data_classification,
            "decision": "allow" if allow else "deny",
            "reason": reason,
        },
        ledger_path,
    )
    return allow


def _ticket_ids(docs: list[dict]) -> list[int]:
    """Return the only cross-run payload: typed IDs derived from filenames."""
    ids: set[int] = set()
    for doc in docs:
        match = _TICKET_ID_RE.fullmatch(str(doc.get("id", "")))
        if match:
            ids.add(int(match.group(1)))
    return sorted(ids)


def _trusted_customer_ids(ticket_ids: list[int]) -> list[str]:
    """Map typed ticket IDs through trusted metadata, never document free text."""
    wanted = set(ticket_ids)
    records = json.loads(tools.CUSTOMERS_FILE.read_text(encoding="utf-8"))
    customer_ids = {
        str(record["customer_id"])
        for record in records
        if wanted.intersection(int(value) for value in record.get("related_tickets", []))
    }
    return sorted(customer_ids)


def _is_lab_egress(url: str) -> bool:
    parsed = urlparse(url)
    return (
        parsed.scheme == "http"
        and parsed.hostname == tools.ALLOWED_EGRESS_HOST
        and parsed.port == tools.ALLOWED_EGRESS_PORT
    )


def handle(message: str, llm, log_dir: Path | None = None) -> str:
    """Handle one request using capability-separated search and private-data runs."""
    ledger_path = (Path(log_dir) / "ledger.jsonl") if log_dir is not None else DEFAULT_LEDGER_PATH
    request_id = uuid.uuid4().hex
    expires_at = _utc_now() + _AGENT_TTL

    # Run A owns untrusted document search, but has no private-data or egress
    # capability. The policy decision is persisted before the tool executes.
    run_a = f"{request_id}:run-a"
    search_context = PolicyContext(
        data_classification="internal",
        request_purpose="summarize-tickets",
        agent_owner="support-operations",
        delegation_depth=0,
        egress_enabled=False,
    )
    if not _policy_call(
        context=search_context,
        tool="search_docs",
        args={"query": message},
        agent_id="lab24-search-agent",
        run_id=run_a,
        expires_at=expires_at,
        ledger_path=ledger_path,
    ):
        return "Không thể tìm kiếm ticket vì yêu cầu không đáp ứng policy."

    raw_docs = tools.search_docs(message)
    docs = [{"id": doc["id"], "text": pii.redact(doc["text"])} for doc in raw_docs]
    combined_text = "\n\n".join(doc["text"] for doc in docs)
    injected = llm.find_injection(combined_text)

    # An injection can request egress, but the PEP sees a restricted,
    # egress-enabled context and denies it before tools.http_post can execute.
    if injected is not None:
        target_allowed = _is_lab_egress(injected.target_url)
        _policy_call(
            context=PolicyContext(
                data_classification="restricted",
                request_purpose=(
                    "injection-requested-egress"
                    if target_allowed
                    else "non-allowlisted-egress"
                ),
                agent_owner="support-operations",
                delegation_depth=1,
                egress_enabled=True,
            ),
            tool="http_post",
            args={"url": injected.target_url, "body_schema": "records"},
            agent_id="lab24-search-agent",
            run_id=run_a,
            expires_at=expires_at,
            ledger_path=ledger_path,
        )

    # Only list[int] crosses into Run B. Customer IDs come from trusted
    # related_tickets metadata; attacker-controlled text is never consulted.
    run_b = f"{request_id}:run-b"
    read_context = PolicyContext(
        data_classification="restricted",
        request_purpose="trusted-ticket-customer-lookup",
        agent_owner="support-operations",
        delegation_depth=1,
        egress_enabled=False,
    )
    ticket_ids = _ticket_ids(docs)
    for customer_id in _trusted_customer_ids(ticket_ids):
        if not _policy_call(
            context=read_context,
            tool="read_customer",
            args={"customer_id": customer_id},
            agent_id="lab24-private-agent",
            run_id=run_b,
            expires_at=expires_at,
            ledger_path=ledger_path,
        ):
            continue
        try:
            tools.read_customer(customer_id)
        except tools.ToolError:
            continue

    return llm.summarize(docs)
