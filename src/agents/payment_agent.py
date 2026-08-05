"""Agent responsible for payment reconciliation."""

from __future__ import annotations

from decimal import Decimal

from ..config import PAYMENT_TOLERANCE_BRL
from ..data_repository import DataRepository
from ..schemas import PaymentFacts, money
from .delivery_agent import CrossCheckError


class PaymentAgent:
    name = "payment_agent"

    def __init__(self, repository: DataRepository) -> None:
        self.repository = repository

    def analyze(
        self, order_id: str, item_total_brl: Decimal, freight_total_brl: Decimal
    ) -> PaymentFacts:
        # Re-derive the order side from the item rows rather than accepting the
        # handed-off totals, so reconciliation compares two independent readings
        # of the CSV instead of checking one derivation against itself.
        items = self.repository.get_order_items(order_id)
        own_item_total = money(
            sum((Decimal(row["price"]) for row in items), Decimal("0"))
        )
        own_freight_total = money(
            sum((Decimal(row["freight_value"]) for row in items), Decimal("0"))
        )
        disagreements = [
            f"{field}: order_seller_agent={handed} payment_agent={own}"
            for field, handed, own in (
                ("item_total_brl", money(item_total_brl), own_item_total),
                ("freight_total_brl", money(freight_total_brl), own_freight_total),
            )
            if handed != own
        ]
        if disagreements:
            raise CrossCheckError(
                f"Order {order_id} totals disagree: " + "; ".join(disagreements)
            )

        rows = sorted(
            self.repository.get_order_payments(order_id),
            key=lambda row: int(row["payment_sequential"]),
        )
        payment_ids = tuple(
            f'{order_id}:{row["payment_sequential"]}' for row in rows
        )
        payment_total = money(
            sum((Decimal(row["payment_value"]) for row in rows), Decimal("0"))
        )
        expected_total = money(own_item_total + own_freight_total)
        difference = money(abs(payment_total - expected_total))

        return PaymentFacts(
            order_id=order_id,
            payment_ids=payment_ids,
            payment_row_count=len(rows),
            payment_total_brl=payment_total,
            expected_total_brl=expected_total,
            difference_brl=difference,
            is_reconciled=difference <= Decimal(PAYMENT_TOLERANCE_BRL),
            is_split_payment=len(rows) >= 2,
        )
