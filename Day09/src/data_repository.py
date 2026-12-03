"""Read-only, indexed access to the Olist CSV evidence."""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path
from typing import Iterable


class DataRepository:
    """Load the four policy-relevant Olist tables once per run."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self.orders = self._index_unique(
            "olist_orders_dataset.csv", "order_id"
        )
        self.items_by_order = self._index_many(
            "olist_order_items_dataset.csv", "order_id"
        )
        self.payments_by_order = self._index_many(
            "olist_order_payments_dataset.csv", "order_id"
        )
        self.sellers = self._index_unique(
            "olist_sellers_dataset.csv", "seller_id"
        )

    def _rows(self, filename: str) -> Iterable[dict[str, str]]:
        path = self.data_dir / filename
        if not path.is_file():
            raise FileNotFoundError(f"Missing required dataset: {path}")
        with path.open("r", encoding="utf-8", newline="") as handle:
            yield from csv.DictReader(handle)

    def _index_unique(self, filename: str, key: str) -> dict[str, dict[str, str]]:
        return {row[key]: row for row in self._rows(filename)}

    def _index_many(
        self, filename: str, key: str
    ) -> dict[str, list[dict[str, str]]]:
        result: dict[str, list[dict[str, str]]] = defaultdict(list)
        for row in self._rows(filename):
            result[row[key]].append(row)
        return dict(result)

    def get_order(self, order_id: str) -> dict[str, str]:
        try:
            return self.orders[order_id]
        except KeyError as exc:
            raise KeyError(f"Order does not exist: {order_id}") from exc

    def get_order_items(self, order_id: str) -> list[dict[str, str]]:
        return list(self.items_by_order.get(order_id, ()))

    def get_order_payments(self, order_id: str) -> list[dict[str, str]]:
        return list(self.payments_by_order.get(order_id, ()))

    def order_exists(self, order_id: str) -> bool:
        return order_id in self.orders

    def item_exists(self, order_id: str, item_id: str) -> bool:
        return any(
            row["order_item_id"] == item_id
            for row in self.items_by_order.get(order_id, ())
        )

    def payment_exists(self, order_id: str, sequence: str) -> bool:
        return any(
            row["payment_sequential"] == sequence
            for row in self.payments_by_order.get(order_id, ())
        )

    def seller_exists(self, seller_id: str) -> bool:
        return seller_id in self.sellers

