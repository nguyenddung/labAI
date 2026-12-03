from decimal import Decimal

import pytest

from src.agents.delivery_agent import CrossCheckError
from src.agents.payment_agent import PaymentAgent


class PaymentRepository:
    def __init__(self, values: list[str], items: list[tuple[str, str]] | None = None):
        self.values = values
        # Default item rows reconcile with the 100.00 + 15.00 totals the tests
        # hand off, so the agent's independent re-derivation agrees.
        self.items = items if items is not None else [("100.00", "15.00")]

    def get_order_payments(self, order_id: str):
        return [
            {
                "order_id": order_id,
                "payment_sequential": str(index),
                "payment_value": value,
            }
            for index, value in enumerate(self.values, start=1)
        ]

    def get_order_items(self, order_id: str):
        return [
            {
                "order_id": order_id,
                "order_item_id": str(index),
                "price": price,
                "freight_value": freight,
            }
            for index, (price, freight) in enumerate(self.items, start=1)
        ]


@pytest.mark.parametrize(
    ("payment_value", "expected"),
    [("115.10", True), ("115.11", False)],
)
def test_payment_tolerance_boundary(payment_value, expected):
    facts = PaymentAgent(PaymentRepository([payment_value])).analyze(
        "order-1", Decimal("100.00"), Decimal("15.00")
    )
    assert facts.is_reconciled is expected


def test_payment_value_is_not_multiplied_by_installments():
    repository = PaymentRepository(["60.00", "55.00"])
    facts = PaymentAgent(repository).analyze(
        "order-1", Decimal("100.00"), Decimal("15.00")
    )
    assert facts.payment_total_brl == Decimal("115.00")
    assert facts.is_split_payment is True


def test_payment_agent_rejects_totals_it_cannot_reproduce():
    # The handed-off item total claims 100.00 but the item rows say 90.00, so
    # the two agents disagree and the case must stop instead of resolving.
    repository = PaymentRepository(["115.00"], items=[("90.00", "15.00")])
    with pytest.raises(CrossCheckError, match="item_total_brl"):
        repository_agent = PaymentAgent(repository)
        repository_agent.analyze("order-1", Decimal("100.00"), Decimal("15.00"))
