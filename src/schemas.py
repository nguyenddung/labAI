"""Typed handoff contracts shared by the agents."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import Any
from datetime import datetime, timezone


MONEY_QUANTUM = Decimal("0.01")


def money(value: Decimal | str | int | float) -> Decimal:
    """Return a BRL amount rounded to two decimal places."""

    if not isinstance(value, Decimal):
        value = Decimal(str(value))
    return value.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def money_number(value: Decimal | str | int | float) -> float:
    """Return JSON-compatible money while retaining two-decimal rounding."""

    return float(money(value))


@dataclass(frozen=True)
class InputCase:
    case_id: str
    opened_at: str | None
    language: str
    message: str
    claimed_order_id: str
    policy_version: str

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "InputCase":
        request = raw.get("customer_request") or {}
        opened_at = raw.get("opened_at")
        required = {
            "case_id": raw.get("case_id"),
            "language": request.get("language"),
            "message": request.get("message"),
            "claimed_order_id": request.get("claimed_order_id"),
            "policy_version": raw.get("policy_version"),
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            raise ValueError(f"Input case is missing required fields: {missing}")
        return cls(opened_at=opened_at, **required)


@dataclass(frozen=True)
class OrderSellerFacts:
    order_id: str
    order_status: str
    order_delivered_carrier_date: str | None
    order_delivered_customer_date: str | None
    order_estimated_delivery_date: str | None
    item_ids: tuple[str, ...]
    seller_ids: tuple[str, ...]
    late_item_ids: tuple[str, ...]
    late_seller_ids: tuple[str, ...]
    item_total_brl: Decimal
    freight_total_brl: Decimal


@dataclass(frozen=True)
class PaymentFacts:
    order_id: str
    payment_ids: tuple[str, ...]
    payment_row_count: int
    payment_total_brl: Decimal
    expected_total_brl: Decimal
    difference_brl: Decimal
    is_reconciled: bool
    is_split_payment: bool


@dataclass(frozen=True)
class DeliveryFacts:
    order_id: str
    delivered_late: bool | None
    delivered_within_estimate: bool | None
    seller_handoff_late: bool


@dataclass(frozen=True)
class ResponsibleParty:
    party_type: str
    party_id: str

    def to_dict(self) -> dict[str, str]:
        return {"party_type": self.party_type, "party_id": self.party_id}


@dataclass(frozen=True)
class PolicyDecision:
    primary_issue: str
    case_status: str
    confidence: float
    cause_code: str
    responsible_parties: tuple[ResponsibleParty, ...]
    recommended_refund_brl: Decimal
    resolution_actions: tuple[str, ...]


@dataclass
class VerificationResult:
    valid: bool
    errors: list[str] = field(default_factory=list)

