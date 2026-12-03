"""Agent responsible for promised-versus-actual delivery analysis."""

from __future__ import annotations

from datetime import datetime

from ..data_repository import DataRepository
from ..schemas import DeliveryFacts, OrderSellerFacts


class CrossCheckError(RuntimeError):
    """Raised when two agents read the same CSV field differently."""


def _timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value)


class DeliveryAgent:
    name = "delivery_agent"

    def __init__(self, repository: DataRepository) -> None:
        self.repository = repository

    def analyze(self, order: OrderSellerFacts) -> DeliveryFacts:
        # Read the order row independently instead of trusting the handoff, so a
        # misread timestamp upstream surfaces as a disagreement rather than
        # propagating silently into the policy decision.
        row = self.repository.get_order(order.order_id)
        delivered_raw = row.get("order_delivered_customer_date") or None
        estimated_raw = row.get("order_estimated_delivery_date") or None
        disagreements = [
            f"{field}: order_seller_agent={handed!r} delivery_agent={own!r}"
            for field, handed, own in (
                (
                    "order_delivered_customer_date",
                    order.order_delivered_customer_date,
                    delivered_raw,
                ),
                (
                    "order_estimated_delivery_date",
                    order.order_estimated_delivery_date,
                    estimated_raw,
                ),
            )
            if handed != own
        ]
        if disagreements:
            raise CrossCheckError(
                f"Order {order.order_id} delivery timestamps disagree: "
                + "; ".join(disagreements)
            )

        delivered = _timestamp(delivered_raw)
        estimated = _timestamp(estimated_raw)
        if delivered is None or estimated is None:
            delivered_late = None
            delivered_within_estimate = None
        else:
            delivered_late = delivered > estimated
            delivered_within_estimate = delivered <= estimated

        return DeliveryFacts(
            order_id=order.order_id,
            delivered_late=delivered_late,
            delivered_within_estimate=delivered_within_estimate,
            seller_handoff_late=bool(order.late_item_ids),
        )
