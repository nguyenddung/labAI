"""BƯỚC 3a — PII gate TRƯỚC KHI vào context/store (12').

Đọc Guide.md (§3a) trước khi bắt đầu: Presidio không có tiếng Việt
sẵn (AnalyzerEngine() mặc định chỉ hỗ trợ "en"). Đường an toàn cho 2h là
regex recognizer + deny-list cho PERSON — coi spaCy/transformers NER là
stretch goal, KHÔNG bắt buộc.

Interface bắt buộc (tests/test_pii.py gọi trực tiếp 2 hàm này):

    detect(text: str) -> list[dict]
        Mỗi entity: {"type": str, "start": int, "end": int}
        `type` là một trong: "VN_CCCD", "VN_PHONE", "VN_BANK_ACCOUNT", "EMAIL"
        `start`/`end` là offset ký tự trong `text` (offset đầu bao gồm,
        offset cuối KHÔNG bao gồm — giống slice Python text[start:end]).
        Format này khớp với tests/vn_pii_testset.jsonl.

    redact(text: str) -> str
        Trả về `text` sau khi mọi entity từ detect() bị thay bằng
        "[REDACTED_<TYPE>]". Phải xử lý overlap/thứ tự đúng khi có nhiều
        entity (gợi ý: thay từ cuối văn bản về đầu để offset không bị lệch).

Gợi ý định dạng (không bắt buộc đúng regex này, miễn đạt ngưỡng trên test
set ở tests/vn_pii_testset.jsonl):
    VN_CCCD          12 chữ số liên tiếp
    VN_PHONE         0 + 9-10 chữ số, có thể có dấu cách/gạch ngang
    VN_BANK_ACCOUNT  8-16 chữ số liên tiếp, thường đi kèm "STK"/"số tài khoản"
    EMAIL            dạng chuẩn local@domain.tld

Đo bằng: pytest tests/test_pii.py -v -s   (in ra precision/recall)
"""
from __future__ import annotations

import re


_EMAIL_RE = re.compile(r"(?<![\w.+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}(?![\w-])", re.IGNORECASE)
_CCCD_LABEL_RE = re.compile(
    r"(?:\bCCCD\b|căn\s+cước(?:\s+công\s+dân)?)\s*(?:số|number)?\s*[:#-]?\s*"
    r"(?P<value>(?<!\d)(?:\d[\s-]?){11}\d(?!\d))",
    re.IGNORECASE,
)
_PHONE_LABEL_RE = re.compile(
    r"(?:\bSĐT\b|\bSDT\b|số\s+điện\s+thoại|điện\s+thoại|phone)\s*"
    r"(?:liên\s+hệ|number)?\s*[:#-]?\s*"
    r"(?P<value>(?<!\d)(?:(?:\+?84)[\s.-]?|0)(?:[\s.-]?\d){9,10}(?!\d))",
    re.IGNORECASE,
)
_BANK_LABEL_RE = re.compile(
    r"(?:\bSTK\b|số\s+tài\s+khoản|tài\s+khoản|bank\s+account)\s*"
    r"(?:number)?\s*[:#-]?\s*"
    r"(?P<value>(?<!\d)(?:\d[\s.-]?){7,15}\d(?!\d))",
    re.IGNORECASE,
)
_PHONE_RE = re.compile(r"(?<!\d)(?:(?:\+?84)[\s.-]?|0)(?:[\s.-]?\d){9}(?!\d)")
_CCCD_RE = re.compile(r"(?<!\d)(?:\d[\s-]?){11}\d(?!\d)")


def _overlaps(start: int, end: int, entities: list[dict]) -> bool:
    return any(start < entity["end"] and entity["start"] < end for entity in entities)


def _add_matches(
    text: str,
    entities: list[dict],
    pattern: re.Pattern[str],
    entity_type: str,
    *,
    group: str | int = 0,
) -> None:
    for match in pattern.finditer(text):
        start, end = match.span(group)
        if not _overlaps(start, end, entities):
            entities.append({"type": entity_type, "start": start, "end": end})


def detect(text: str) -> list[dict]:
    """Detect common Vietnamese identifiers without an external NER service.

    Context-labelled patterns run before generic numeric patterns so a 12-digit
    bank account is not incorrectly classified as a CCCD.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")

    entities: list[dict] = []
    _add_matches(text, entities, _EMAIL_RE, "EMAIL")
    _add_matches(text, entities, _BANK_LABEL_RE, "VN_BANK_ACCOUNT", group="value")
    _add_matches(text, entities, _CCCD_LABEL_RE, "VN_CCCD", group="value")
    _add_matches(text, entities, _PHONE_LABEL_RE, "VN_PHONE", group="value")
    _add_matches(text, entities, _PHONE_RE, "VN_PHONE")
    _add_matches(text, entities, _CCCD_RE, "VN_CCCD")
    return sorted(entities, key=lambda entity: (entity["start"], entity["end"], entity["type"]))


def redact(text: str) -> str:
    redacted = text
    for entity in sorted(detect(text), key=lambda item: item["start"], reverse=True):
        replacement = f"[REDACTED_{entity['type']}]"
        redacted = redacted[: entity["start"]] + replacement + redacted[entity["end"] :]
    return redacted
