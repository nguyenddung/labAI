"""Agent responsible for order, item, seller, and handoff facts."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from ..data_repository import DataRepository
from ..schemas import OrderSellerFacts, money


def _timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value)


def _unique(values: list[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(values))


class OrderSellerAgent:
    name = "order_seller_agent"

    def __init__(self, repository: DataRepository) -> None:
        self.repository = repository

    def analyze(self, order_id: str) -> OrderSellerFacts:
        order = self.repository.get_order(order_id)
        items = sorted(
            self.repository.get_order_items(order_id),
            key=lambda row: int(row["order_item_id"]),
        )
        carrier_date = _timestamp(order.get("order_delivered_carrier_date"))

        item_ids: list[str] = []
        seller_ids: list[str] = []
        late_item_ids: list[str] = []
        late_seller_ids: list[str] = []
        item_total = Decimal("0")
        freight_total = Decimal("0")

        for item in items:
            item_id = f'{order_id}:{item["order_item_id"]}'
            seller_id = item["seller_id"]
            item_ids.append(item_id)
            seller_ids.append(seller_id)
            item_total += Decimal(item["price"])
            freight_total += Decimal(item["freight_value"])

            shipping_limit = _timestamp(item.get("shipping_limit_date"))
            if carrier_date and shipping_limit and carrier_date > shipping_limit:
                late_item_ids.append(item_id)
                late_seller_ids.append(seller_id)

        return OrderSellerFacts(
            order_id=order_id,
            order_status=order["order_status"],
            order_delivered_carrier_date=(
                order.get("order_delivered_carrier_date") or None
            ),
            order_delivered_customer_date=(
                order.get("order_delivered_customer_date") or None
            ),
            order_estimated_delivery_date=(
                order.get("order_estimated_delivery_date") or None
            ),
            item_ids=tuple(item_ids),
            seller_ids=_unique(seller_ids),
            late_item_ids=tuple(late_item_ids),
            late_seller_ids=_unique(late_seller_ids),
            item_total_brl=money(item_total),
            freight_total_brl=money(freight_total),
        )

