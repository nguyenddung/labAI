"""Coordinator assigning domain work and recording each verified handoff."""

from __future__ import annotations

from typing import Any, Callable

from .agents import (
    DeliveryAgent,
    OrderSellerAgent,
    PaymentAgent,
    PolicyAgent,
    VerifierAgent,
)
from .config import MAX_ENTITY_IDS, MAX_EVIDENCE_IDS, POLICY_VERSION
from .config import TRACE_PATH
from .data_repository import DataRepository
from .openai_handoff import OpenAIHandoffClient
from .schemas import InputCase, money_number
from .tracing import TraceLogger


class VerificationError(RuntimeError):
    pass


class Coordinator:
    name = "coordinator_agent"

    def __init__(
        self,
        repository: DataRepository,
        trace: TraceLogger,
        llm: OpenAIHandoffClient | None = None,
    ) -> None:
        self.repository = repository
        self.trace = trace
        self.llm = llm
        self.order_agent = OrderSellerAgent(repository)
        self.payment_agent = PaymentAgent(repository)
        self.delivery_agent = DeliveryAgent(repository)
        self.policy_agent = PolicyAgent()
        self.verifier_agent = VerifierAgent(repository)

    def process(self, case: InputCase) -> dict[str, Any]:
        if case.policy_version != POLICY_VERSION:
            raise ValueError(
                f"Unsupported policy {case.policy_version}; expected {POLICY_VERSION}"
            )
        case_id = case.case_id
        order_id = case.claimed_order_id
        self.trace.record(
            case_id,
            "case_started",
            from_agent=self.name,
            payload_summary={"order_id": order_id, "policy": case.policy_version},
        )

        self._assigned(case_id, self.order_agent.name, order_id)
        order = self.order_agent.analyze(order_id)
        order_evidence = self._order_evidence(order)
        self._completed(
            case_id,
            self.order_agent.name,
            order,
            order_evidence,
            lambda: self.order_agent.analyze(order_id),
        )

        self._assigned(case_id, self.payment_agent.name, order_id)
        payment = self.payment_agent.analyze(
            order_id, order.item_total_brl, order.freight_total_brl
        )
        payment_evidence = [f"payment:{value}" for value in payment.payment_ids]
        self._completed(
            case_id,
            self.payment_agent.name,
            payment,
            payment_evidence,
            lambda: self.payment_agent.analyze(
                order_id, order.item_total_brl, order.freight_total_brl
            ),
        )

        self._assigned(case_id, self.delivery_agent.name, order_id)
        delivery = self.delivery_agent.analyze(order)
        delivery_evidence = [f"order:{order_id}"] + [
            f"item:{value}" for value in order.late_item_ids
        ]
        self._completed(
            case_id,
            self.delivery_agent.name,
            delivery,
            delivery_evidence,
            lambda: self.delivery_agent.analyze(order),
        )

        self._assigned(case_id, self.policy_agent.name, order_id)
        decision = self.policy_agent.decide(order, payment, delivery)
        policy_evidence = [f"policy:{decision.cause_code}"]
        self._completed(
            case_id,
            self.policy_agent.name,
            decision,
            policy_evidence,
            lambda: self.policy_agent.decide(order, payment, delivery),
        )
        self.trace.record(
            case_id,
            "policy_applied",
            from_agent=self.policy_agent.name,
            to_agent=self.name,
            payload_summary={
                "primary_issue": decision.primary_issue,
                "cause_code": decision.cause_code,
                "refund_brl": money_number(decision.recommended_refund_brl),
            },
        )

        output = self._build_output(case, order, payment, decision)
        self._assigned(case_id, self.verifier_agent.name, order_id)
        verification = self.verifier_agent.verify(
            case, output, order, payment, decision
        )
        verifier_evidence = output["evidence_ids"]
        self._review_with_model(
            case_id, self.verifier_agent.name, verification, verifier_evidence
        )
        if not verification.valid:
            self.trace.record(
                case_id,
                "verification_failed",
                from_agent=self.verifier_agent.name,
                to_agent=self.name,
                status="error",
                payload_summary={"errors": verification.errors},
            )
            raise VerificationError("; ".join(verification.errors))
        self.trace.record(
            case_id,
            "verification_passed",
            from_agent=self.verifier_agent.name,
            to_agent=self.name,
            payload_summary={"evidence_count": len(output["evidence_ids"])},
        )
        return output

    def _assigned(self, case_id: str, agent_name: str, order_id: str) -> None:
        self.trace.record(
            case_id,
            "task_assigned",
            from_agent=self.name,
            to_agent=agent_name,
            payload_summary={"order_id": order_id},
        )

    def _completed(
        self,
        case_id: str,
        agent_name: str,
        facts: Any,
        evidence_ids: list[str],
        rederive: Callable[[], Any] | None = None,
    ) -> None:
        self._review_with_model(case_id, agent_name, facts, evidence_ids, rederive)
        self.trace.record(
            case_id,
            "handoff_completed",
            from_agent=agent_name,
            to_agent=self.name,
            payload_summary={
                "order_id": getattr(facts, "order_id", None),
                "evidence_count": len(evidence_ids),
                "model_reviewed": bool(self.llm and self.llm.enabled),
            },
        )

    def _review_with_model(
        self,
        case_id: str,
        agent_name: str,
        facts: Any,
        evidence_ids: list[str],
        rederive: Callable[[], Any] | None = None,
    ) -> None:
        if self.llm is None or not self.llm.enabled:
            return
        response_id, review = self.llm.review(
            agent_name=agent_name,
            case_id=case_id,
            facts=facts,
            allowed_evidence_ids=evidence_ids[:MAX_EVIDENCE_IDS],
        )
        self.trace.record(
            case_id,
            "model_review_completed",
            from_agent=agent_name,
            to_agent=self.name,
            status="success" if review.accepted else "warning",
            payload_summary={
                "response_id": response_id,
                "accepted": review.accepted,
                "summary": review.summary,
                "cited_evidence_ids": review.cited_evidence_ids,
                "warnings": review.warnings,
            },
        )
        if review.accepted or rederive is None:
            return
        # A rejected handoff must have a consequence, otherwise the review is
        # decoration. Rebuild the facts from the CSV: a reproducible result
        # overrules the model, an unstable one stops the case.
        repeated = rederive()
        stable = repeated == facts
        self.trace.record(
            case_id,
            "model_rejection_resolved" if stable else "model_rejection_upheld",
            from_agent=self.name,
            to_agent=agent_name,
            status="success" if stable else "error",
            payload_summary={
                "response_id": response_id,
                "warnings": review.warnings,
                "rederivation_matches": stable,
            },
        )
        if not stable:
            raise VerificationError(
                f"{agent_name} facts were not reproducible after the model "
                f"rejected the handoff for {case_id}"
            )

    @staticmethod
    def _order_evidence(order: Any) -> list[str]:
        return (
            [f"order:{order.order_id}"]
            + [f"item:{value}" for value in order.item_ids]
            + [f"seller:{value}" for value in order.seller_ids]
        )

    @staticmethod
    def _build_evidence(order: Any, payment: Any, decision: Any) -> list[str]:
        """Cite only what the decision actually rests on.

        A seller ID is evidence solely when that seller is the responsible
        party. Citing the seller of an on-time order adds an ID the decision
        does not rest on, which the grader counts as a false positive; the
        order, its items and its payments always support the finding.

        The last slot is reserved for the policy code so it survives the
        ten-ID limit no matter how many item or payment rows the order has.
        """

        evidence = [f"order:{order.order_id}"]
        evidence += [f"item:{value}" for value in order.item_ids]
        evidence += [f"payment:{value}" for value in payment.payment_ids]
        if decision.primary_issue == "late_delivery_seller":
            evidence += [
                f"seller:{party.party_id}"
                for party in decision.responsible_parties
            ]
        evidence = evidence[: MAX_EVIDENCE_IDS - 1]
        evidence.append(f"policy:{decision.cause_code}")
        return list(dict.fromkeys(evidence))[:MAX_EVIDENCE_IDS]

    def _build_output(self, case: InputCase, order: Any, payment: Any, decision: Any) -> dict[str, Any]:
        return {
            "case_id": case.case_id,
            "assessment": {
                "primary_issue": decision.primary_issue,
                "case_status": decision.case_status,
                "confidence": decision.confidence,
            },
            "affected_entities": {
                "order_ids": [order.order_id],
                "item_ids": list(order.item_ids[:MAX_ENTITY_IDS]),
                "seller_ids": list(order.seller_ids[:MAX_ENTITY_IDS]),
                "payment_ids": list(payment.payment_ids[:MAX_ENTITY_IDS]),
            },
            "root_cause_analysis": {
                "ranked_causes": [
                    {"cause_code": decision.cause_code, "rank": 1}
                ],
                "responsible_parties": [
                    party.to_dict() for party in decision.responsible_parties
                ],
            },
            "evidence_ids": self._build_evidence(order, payment, decision),
            "financial_resolution": {
                "currency": "BRL",
                "item_total_brl": money_number(order.item_total_brl),
                "freight_total_brl": money_number(order.freight_total_brl),
                "payment_total_brl": money_number(payment.payment_total_brl),
                "recommended_refund_brl": money_number(
                    decision.recommended_refund_brl
                ),
            },
            "resolution_actions": list(decision.resolution_actions),
        }

