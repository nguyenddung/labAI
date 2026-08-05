from decimal import Decimal

import pytest

from src.agents.policy_agent import PolicyAgent
from src.schemas import DeliveryFacts, OrderSellerFacts, PaymentFacts


ORDER_ID = "order-1"
SELLER_ID = "seller-1"


def order_facts(status: str = "delivered", seller_late: bool = False):
    return OrderSellerFacts(
        order_id=ORDER_ID,
        order_status=status,
        order_delivered_carrier_date="2018-01-02 00:00:00",
        order_delivered_customer_date="2018-01-05 00:00:00",
        order_estimated_delivery_date="2018-01-04 00:00:00",
        item_ids=(f"{ORDER_ID}:1",),
        seller_ids=(SELLER_ID,),
        late_item_ids=(f"{ORDER_ID}:1",) if seller_late else (),
        late_seller_ids=(SELLER_ID,) if seller_late else (),
        item_total_brl=Decimal("100.00"),
        freight_total_brl=Decimal("15.00"),
    )


def payment_facts(split: bool = False, reconciled: bool = True):
    return PaymentFacts(
        order_id=ORDER_ID,
        payment_ids=(f"{ORDER_ID}:1", f"{ORDER_ID}:2") if split else (f"{ORDER_ID}:1",),
        payment_row_count=2 if split else 1,
        payment_total_brl=Decimal("115.00"),
        expected_total_brl=Decimal("115.00"),
        difference_brl=Decimal("0.00") if reconciled else Decimal("1.00"),
        is_reconciled=reconciled,
        is_split_payment=split,
    )


def delivery_facts(late: bool | None, seller_late: bool = False):
    return DeliveryFacts(
        order_id=ORDER_ID,
        delivered_late=late,
        delivered_within_estimate=(not late) if late is not None else None,
        seller_handoff_late=seller_late,
    )


@pytest.mark.parametrize(
    ("order", "payment", "delivery", "expected_issue", "expected_refund"),
    [
        (order_facts("canceled"), payment_facts(), delivery_facts(None), "canceled_order_paid", Decimal("115.00")),
        (order_facts("unavailable"), payment_facts(), delivery_facts(None), "unavailable_order_paid", Decimal("115.00")),
        (order_facts(seller_late=True), payment_facts(), delivery_facts(True, True), "late_delivery_seller", Decimal("15.00")),
        (order_facts(), payment_facts(), delivery_facts(True), "late_delivery_logistics", Decimal("15.00")),
        (order_facts(), payment_facts(split=True), delivery_facts(False), "valid_split_payment", Decimal("0.00")),
        (order_facts(), payment_facts(), delivery_facts(False), "unsupported_late_claim", Decimal("0.00")),
    ],
)
def test_all_policy_rules(order, payment, delivery, expected_issue, expected_refund):
    decision = PolicyAgent().decide(order, payment, delivery)
    assert decision.primary_issue == expected_issue
    assert decision.recommended_refund_brl == expected_refund


def test_priority_canceled_beats_late_delivery_and_split_payment():
    decision = PolicyAgent().decide(
        order_facts("canceled", seller_late=True),
        payment_facts(split=True),
        delivery_facts(True, True),
    )
    assert decision.primary_issue == "canceled_order_paid"

