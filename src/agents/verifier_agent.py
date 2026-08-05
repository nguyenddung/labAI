"""Final deterministic guardrail for schema, evidence, money, and policy."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from ..config import (
    MAX_ACTIONS,
    MAX_ENTITY_IDS,
    MAX_EVIDENCE_IDS,
    MAX_RESPONSIBLE_PARTIES,
    MAX_ROOT_CAUSES,
)
from ..data_repository import DataRepository
from ..schemas import (
    InputCase,
    OrderSellerFacts,
    PaymentFacts,
    PolicyDecision,
    VerificationResult,
    money,
)


ALLOWED_ISSUES = {
    "canceled_order_paid",
    "unavailable_order_paid",
    "late_delivery_seller",
    "late_delivery_logistics",
    "valid_split_payment",
    "unsupported_late_claim",
}

ALLOWED_CAUSES = {
    "SELLER_HANDOFF_AFTER_LIMIT",
    "CARRIER_DELIVERED_AFTER_ESTIMATE",
    "ORDER_CANCELED_AFTER_PAYMENT",
    "ORDER_UNAVAILABLE_AFTER_PAYMENT",
    "MULTIPLE_PAYMENTS_RECONCILED",
    "DELIVERY_WITHIN_ESTIMATE",
}


class VerifierAgent:
    name = "verifier_agent"

    def __init__(self, repository: DataRepository) -> None:
        self.repository = repository

    def verify(
        self,
        case: InputCase,
        output: dict[str, Any],
        order: OrderSellerFacts,
        payment: PaymentFacts,
        decision: PolicyDecision,
    ) -> VerificationResult:
        errors: list[str] = []
        required = {
            "case_id",
            "assessment",
            "affected_entities",
            "root_cause_analysis",
            "evidence_ids",
            "financial_resolution",
            "resolution_actions",
        }
        missing = sorted(required - output.keys())
        if missing:
            return VerificationResult(False, [f"Missing output keys: {missing}"])

        if output["case_id"] != case.case_id:
            errors.append("case_id does not match input")

        assessment = output["assessment"]
        issue = assessment.get("primary_issue")
        if issue not in ALLOWED_ISSUES:
            errors.append(f"Unknown primary_issue: {issue}")
        if issue != decision.primary_issue:
            errors.append("primary_issue does not match policy decision")
        if assessment.get("case_status") != decision.case_status:
            errors.append("case_status does not match refund policy")
        confidence = assessment.get("confidence")
        if not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
            errors.append("confidence must be a number in [0, 1]")

        entities = output["affected_entities"]
        expected_entities = {
            "order_ids": [order.order_id],
            "item_ids": list(order.item_ids[:MAX_ENTITY_IDS]),
            "seller_ids": list(order.seller_ids[:MAX_ENTITY_IDS]),
            "payment_ids": list(payment.payment_ids[:MAX_ENTITY_IDS]),
        }
        for key, expected in expected_entities.items():
            actual = entities.get(key)
            if not isinstance(actual, list):
                errors.append(f"{key} must be a list")
                continue
            if len(actual) > MAX_ENTITY_IDS:
                errors.append(f"{key} exceeds {MAX_ENTITY_IDS} IDs")
            if actual != expected:
                errors.append(f"{key} does not match verified CSV entities")

        analysis = output["root_cause_analysis"]
        causes = analysis.get("ranked_causes", [])
        parties = analysis.get("responsible_parties", [])
        if len(causes) > MAX_ROOT_CAUSES:
            errors.append("Too many root causes")
        if len(parties) > MAX_RESPONSIBLE_PARTIES:
            errors.append("Too many responsible parties")
        expected_causes = [{"cause_code": decision.cause_code, "rank": 1}]
        if causes != expected_causes:
            errors.append("ranked_causes does not match policy decision")
        expected_parties = [party.to_dict() for party in decision.responsible_parties]
        if parties != expected_parties:
            errors.append("responsible_parties does not match policy decision")

        financial = output["financial_resolution"]
        if financial.get("currency") != "BRL":
            errors.append("currency must be BRL")
        money_checks = {
            "item_total_brl": order.item_total_brl,
            "freight_total_brl": order.freight_total_brl,
            "payment_total_brl": payment.payment_total_brl,
            "recommended_refund_brl": decision.recommended_refund_brl,
        }
        for key, expected in money_checks.items():
            try:
                actual = money(Decimal(str(financial.get(key))))
            except (InvalidOperation, TypeError, ValueError):
                errors.append(f"{key} is not a valid amount")
                continue
            if actual != expected:
                errors.append(f"{key} does not match verified calculation")

        actions = output["resolution_actions"]
        if not isinstance(actions, list):
            errors.append("resolution_actions must be a list")
        else:
            if len(actions) > MAX_ACTIONS:
                errors.append("Too many resolution actions")
            if actions != list(decision.resolution_actions):
                errors.append("resolution_actions does not match policy decision")

        evidence = output["evidence_ids"]
        if not isinstance(evidence, list):
            errors.append("evidence_ids must be a list")
        else:
            if len(evidence) > MAX_EVIDENCE_IDS:
                errors.append("Too many evidence IDs")
            if len(evidence) != len(set(evidence)):
                errors.append("evidence_ids contains duplicates")
            for evidence_id in evidence:
                evidence_error = self._evidence_error(evidence_id)
                if evidence_error:
                    errors.append(evidence_error)
            if f"order:{order.order_id}" not in evidence:
                errors.append("Order evidence is required")
            if f"policy:{decision.cause_code}" not in evidence:
                errors.append("Policy evidence is required")

        return VerificationResult(valid=not errors, errors=errors)

    def _evidence_error(self, evidence_id: Any) -> str | None:
        if not isinstance(evidence_id, str):
            return "Evidence ID must be a string"
        parts = evidence_id.split(":")
        kind = parts[0] if parts else ""
        if kind == "order" and len(parts) == 2:
            valid = self.repository.order_exists(parts[1])
        elif kind == "item" and len(parts) == 3:
            valid = self.repository.item_exists(parts[1], parts[2])
        elif kind == "payment" and len(parts) == 3:
            valid = self.repository.payment_exists(parts[1], parts[2])
        elif kind == "seller" and len(parts) == 2:
            valid = self.repository.seller_exists(parts[1])
        elif kind == "policy" and len(parts) == 2:
            valid = parts[1] in ALLOWED_CAUSES
        else:
            return f"Malformed evidence ID: {evidence_id}"
        return None if valid else f"Evidence does not exist: {evidence_id}"

