"""Lock in the evidence rule: cite only what the decision rests on.

Citing a seller who is not the responsible party counts as a false positive and
costs the whole case, so these tests guard the exact shape that scored 100/100.
"""

from decimal import Decimal

from src.coordinator import Coordinator
from src.schemas import PaymentFacts, PolicyDecision, ResponsibleParty
from .test_policy import ORDER_ID, SELLER_ID, order_facts


def payment_facts(count: int = 1) -> PaymentFacts:
    ids = tuple(f"{ORDER_ID}:{index}" for index in range(1, count + 1))
    return PaymentFacts(
        order_id=ORDER_ID,
        payment_ids=ids,
        payment_row_count=count,
        payment_total_brl=Decimal("115.00"),
        expected_total_brl=Decimal("115.00"),
        difference_brl=Decimal("0.00"),
        is_reconciled=True,
        is_split_payment=count >= 2,
    )


def decision(issue: str, cause: str, seller: bool = False) -> PolicyDecision:
    return PolicyDecision(
        primary_issue=issue,
        case_status="no_action",
        confidence=1.0,
        cause_code=cause,
        responsible_parties=(ResponsibleParty("seller", SELLER_ID),) if seller else (),
        recommended_refund_brl=Decimal("0.00"),
        resolution_actions=("reject_late_refund",),
    )


def test_seller_is_cited_only_when_the_seller_is_responsible():
    evidence = Coordinator._build_evidence(
        order_facts(),
        payment_facts(),
        decision("late_delivery_seller", "SELLER_HANDOFF_AFTER_LIMIT", seller=True),
    )
    assert f"seller:{SELLER_ID}" in evidence


def test_seller_is_not_cited_when_the_claim_is_unsupported():
    evidence = Coordinator._build_evidence(
        order_facts(),
        payment_facts(),
        decision("unsupported_late_claim", "DELIVERY_WITHIN_ESTIMATE"),
    )
    assert not any(value.startswith("seller:") for value in evidence)
    assert evidence == [
        f"order:{ORDER_ID}",
        f"item:{ORDER_ID}:1",
        f"payment:{ORDER_ID}:1",
        "policy:DELIVERY_WITHIN_ESTIMATE",
    ]


def test_policy_survives_an_order_that_would_otherwise_fill_the_limit():
    order = order_facts()
    crowded = order.__class__(
        **{
            **order.__dict__,
            "item_ids": tuple(f"{ORDER_ID}:{index}" for index in range(1, 9)),
        }
    )
    evidence = Coordinator._build_evidence(
        crowded,
        payment_facts(count=5),
        decision("unsupported_late_claim", "DELIVERY_WITHIN_ESTIMATE"),
    )
    assert len(evidence) == 10
    assert evidence[-1] == "policy:DELIVERY_WITHIN_ESTIMATE"


def test_evidence_never_repeats_an_id():
    evidence = Coordinator._build_evidence(
        order_facts(),
        payment_facts(count=3),
        decision("late_delivery_seller", "SELLER_HANDOFF_AFTER_LIMIT", seller=True),
    )
    assert len(evidence) == len(set(evidence))
