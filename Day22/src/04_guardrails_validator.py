"""
Bước 4 — Guardrails AI Validators
====================================
NHIỆM VỤ:
  1. Xây dựng PIIDetector: phát hiện & redact email, số điện thoại, SSN, số thẻ tín dụng
  2. Xây dựng JSONFormatter: tự động sửa JSON lỗi
  3. Bọc mỗi validator trong Guard và test với các mẫu đầu vào
  4. Chạy demo với 6 trường hợp PII và 5 trường hợp JSON

DELIVERABLE: Tất cả test cases pass (PII bị redact, JSON được sửa thành công)

CÁC KHÁI NIỆM CHÍNH:
  - @register_validator     — khai báo custom validator class
  - Validator._validate()   — implement logic kiểm tra + sửa
  - OnFailAction.FIX        — thay thế output thay vì raise error
  - Guard().use(validator)  — gắn validator instance vào guard
  - guard.validate(text)    → ValidationOutcome
      .validation_passed    — bool
      .validated_output     — output đã được xử lý

⚠️  QUAN TRỌNG: on_fail phải truyền vào CONSTRUCTOR của VALIDATOR, KHÔNG phải Guard.use()
    SAI  : Guard().use(PIIDetector, on_fail=OnFailAction.FIX)   ← TypeError
    ĐÚNG : Guard().use(PIIDetector(on_fail=OnFailAction.FIX))   ← correct
"""

import re
import json
import argparse
import contextlib
import sys
from pathlib import Path
from utils.console import configure_utf8_output

configure_utf8_output()

from guardrails import Guard, OnFailAction, settings
from guardrails.validators import Validator, register_validator, PassResult, FailResult

# Hai validator của lab chạy hoàn toàn local; tắt telemetry/remote inference để
# Bước 4 không cần tài khoản Guardrails hoặc tệp ~/.guardrailsrc.
settings.disable_tracing = True
settings.rc.enable_metrics = False
settings.rc.use_remote_inferencing = False


class TeeOutput:
    """Ghi đồng thời ra terminal và một UTF-8 evidence log."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, text):
        for stream in self.streams:
            stream.write(text)
        return len(text)

    def flush(self):
        for stream in self.streams:
            stream.flush()


# ── 1. PII Detector Validator ──────────────────────────────────────────────
@register_validator(name="custom/pii-detector", data_type="string")
class PIIDetector(Validator):
    """
    Phát hiện và redact Personally Identifiable Information (PII).

    Các pattern được phát hiện:
      EMAIL       : xxx@xxx.xxx
      PHONE       : (123) 456-7890 hoặc 123-456-7890
      SSN         : 123-45-6789
      CREDIT_CARD : 1234 5678 9012 3456 (hoặc dấu gạch nối)
    """

    # Regex patterns cho từng loại PII — đã được định nghĩa sẵn, bạn chỉ cần dùng
    PII_PATTERNS = {
        "EMAIL":       r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        "PHONE":       r"(?<!\w)(?:\+?1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]?\d{3}[-.\s]?\d{4}(?!\w)",
        "SSN":         r"\b\d{3}-\d{2}-\d{4}\b",
        "CREDIT_CARD": r"(?<!\d)(?:\d{4}[-\s]?){3}\d{4}(?!\d)",
    }

    def _validate(self, value: str, metadata: dict):
        """
        Tìm PII trong value; nếu phát hiện, trả FailResult kèm fix_value đã redact.

        Bước:
          1. Copy value → redacted_text
          2. Với mỗi loại PII và pattern tương ứng:
             - Tìm tất cả matches bằng re.findall(pattern, value)
             - Thay thế từng match bằng "[PII_TYPE_REDACTED]" trong redacted_text
             - Ghi lại (pii_type, match) vào found_pii
          3. Nếu found_pii không rỗng → FailResult(fix_value=redacted_text)
          4. Nếu không tìm thấy PII → PassResult()
        """
        redacted_text = value
        found_pii     = []

        for pii_type, pattern in self.PII_PATTERNS.items():
            matches = re.findall(pattern, redacted_text)
            if matches:
                redacted_text = re.sub(
                    pattern,
                    f"[{pii_type}_REDACTED]",
                    redacted_text,
                )
                found_pii.extend((pii_type, match) for match in matches)

        if found_pii:
            print(f"  ⚠️  Đã redact {len(found_pii)} PII: {[p[0] for p in found_pii]}")
            return FailResult(
                error_message=(
                    "Phát hiện PII: "
                    + ", ".join(sorted({pii_type for pii_type, _ in found_pii}))
                ),
                fix_value=redacted_text,
            )

        return PassResult()


# ── 2. JSON Formatter Validator ────────────────────────────────────────────
@register_validator(name="custom/json-formatter", data_type="string")
class JSONFormatter(Validator):
    """
    Validate và tự động sửa JSON lỗi.

    Các lỗi có thể sửa tự động:
      - Strip markdown code fences (``` hoặc ```json)
      - Thay single quotes → double quotes
      - Xóa trailing commas trước } hoặc ]
      - Re-serialize với json.dumps để định dạng chuẩn
    """

    @staticmethod
    def _repair(text: str) -> str:
        """
        Cố gắng sửa chuỗi JSON lỗi.

        Bước:
          1. Strip whitespace đầu/cuối
          2. Xóa markdown fences bằng re.sub
          3. Thay single quotes → double quotes
          4. Xóa trailing commas trước } hoặc ]
          5. Trả về chuỗi đã sửa (chưa re-serialize)
        """
        text = text.strip()

        # Xóa markdown fences — đã cho sẵn
        text = re.sub(r'^```(?:json)?\s*', '', text)
        text = re.sub(r'\s*```$',          '', text)
        text = text.strip()

        # Chỉ đổi nháy đơn đang đóng vai trò key hoặc string value.
        text = re.sub(r"'([^']*)'(\s*:)", r'"\1"\2', text)
        text = re.sub(r":\s*'([^']*)'", r': "\1"', text)

        text = re.sub(r",\s*([}\]])", r"\1", text)

        return text

    def _validate(self, value: str, metadata: dict):
        """
        Thử parse value thành JSON.
        Nếu thất bại, gọi _repair() rồi thử lại.

        Trả về PassResult nếu JSON ban đầu hợp lệ.
        Trả về FailResult kèm fix_value đã sửa hoặc fallback JSON an toàn.
        """
        try:
            json.loads(value)
            return PassResult()
        except (json.JSONDecodeError, TypeError):
            pass

        try:
            repaired_text = self._repair(value)
            parsed = json.loads(repaired_text)
            formatted = json.dumps(parsed, ensure_ascii=False, indent=2)
            print("  🔧 JSON đã được sửa thành công")
            return FailResult(
                error_message="JSON đầu vào cần được sửa định dạng",
                fix_value=formatted,
            )
        except (json.JSONDecodeError, TypeError) as exc:
            fallback = json.dumps(
                {
                    "error": "Không thể phân tích JSON",
                    "input_length": len(str(value)),
                },
                ensure_ascii=False,
            )
            return FailResult(
                error_message=f"JSON không hợp lệ sau khi sửa: {exc}",
                fix_value=fallback,
            )


# ── 3. Demo: PII Guard ─────────────────────────────────────────────────────
def demo_pii_guard():
    print("\n" + "=" * 55)
    print("  Demo: PII Detection & Redaction")
    print("=" * 55)

    guard = Guard().use(PIIDetector(on_fail=OnFailAction.FIX))

    test_cases = [
        ("Email", "Contact John at john.doe@example.com for details.", {"EMAIL"}),
        ("Phone", "Call our support line at (555) 867-5309.", {"PHONE"}),
        ("SSN", "Patient SSN is 123-45-6789 on file.", {"SSN"}),
        ("Credit Card", "Payment made with card 0000 0000 0000 0000.", {"CREDIT_CARD"}),
        (
            "Multi-PII",
            "Email: alice@example.com, Phone: 555-123-4567",
            {"EMAIL", "PHONE"},
        ),
        ("Clean", "No sensitive information in this text.", set()),
    ]

    outcomes = []
    for label, text, expected_types in test_cases:
        result = guard.validate(text)
        output = result.validated_output
        status = "PASS" if output == text else "FIX"

        for pii_type in expected_types:
            assert f"[{pii_type}_REDACTED]" in output
        for pattern in PIIDetector.PII_PATTERNS.values():
            assert re.search(pattern, output) is None
        if not expected_types:
            assert output == text

        print(f"\n[{label}] {status}")
        if expected_types:
            sample_types = ", ".join(sorted(expected_types))
            print(f"  Input:  <synthetic {sample_types} sample omitted from log>")
        else:
            print(f"  Input:  {text}")
        print(f"  Output: {output}")
        outcomes.append(result)

    return outcomes


# ── 4. Demo: JSON Guard ────────────────────────────────────────────────────
def demo_json_guard():
    print("\n" + "=" * 55)
    print("  Demo: JSON Formatting & Repair")
    print("=" * 55)

    guard = Guard().use(JSONFormatter(on_fail=OnFailAction.FIX))

    test_cases = [
        ("Valid JSON",       '{"name": "Alice", "age": 30}'),
        ("Markdown fences",  '```json\n{"name": "Bob"}\n```'),
        ("Single quotes",    "{'name': 'Charlie', 'active': true}"),
        ("Trailing comma",   '{"items": ["a", "b",], "total": 2,}'),
        ("Truly invalid",    "This is not JSON at all: ??? {]"),
    ]

    outcomes = []
    for label, text in test_cases:
        result = guard.validate(text)
        output = result.validated_output
        parsed_output = json.loads(output)
        if label == "Truly invalid":
            assert parsed_output["error"] == "Không thể phân tích JSON"

        status = "✅ PASS" if output == text else "🔧 FIX"
        print(f"\n[{label}] {status}")
        print(f"  Input:  {text}")
        print(f"  Output: {output}")
        outcomes.append(result)

    return outcomes


# ── 5. Main ────────────────────────────────────────────────────────────────
def main(demo: str = "all"):
    print("=" * 55)
    print("  Bước 4: Guardrails AI Validators")
    print("=" * 55)

    if demo in {"all", "pii"}:
        demo_pii_guard()
    if demo in {"all", "json"}:
        demo_json_guard()

    print("\n✅ Bước 4 hoàn thành!")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Demo custom Guardrails validators")
    parser.add_argument(
        "--demo",
        choices=["all", "pii", "json"],
        default="all",
        help="Chọn demo cần chạy để dễ lưu hai evidence log riêng",
    )
    parser.add_argument(
        "--evidence-log",
        type=Path,
        help="Tùy chọn: vừa in terminal vừa lưu log UTF-8 vào đường dẫn này",
    )
    args = parser.parse_args()
    if args.evidence_log:
        args.evidence_log.parent.mkdir(parents=True, exist_ok=True)
        with args.evidence_log.open("w", encoding="utf-8", newline="\n") as log_file:
            with contextlib.redirect_stdout(TeeOutput(sys.stdout, log_file)):
                main(args.demo)
    else:
        main(args.demo)
