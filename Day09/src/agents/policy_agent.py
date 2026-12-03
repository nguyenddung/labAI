"""Agent applying EC_POLICY_V1 in its required priority order."""

from __future__ import annotations

from decimal import Decimal

from ..schemas import (
    DeliveryFacts,
    OrderSellerFacts,
    PaymentFacts,
    PolicyDecision,
    ResponsibleParty,
    money,
)


class UnsupportedCaseError(RuntimeError):
    """Raised when verified data matches none of the declared policy rules."""


class PolicyAgent:
    name = "policy_agent"

    def decide(
        self,
        order: OrderSellerFacts,
        payment: PaymentFacts,
        delivery: DeliveryFacts,
    ) -> PolicyDecision:
        if order.order_id != payment.order_id or order.order_id != delivery.order_id:
            raise ValueError("Agent handoff order IDs do not match")

        issue: str
        cause: str
        parties: tuple[ResponsibleParty, ...]
        refund: Decimal
        action: str

        # Priority 1: canceled order with a positive captured payment.
        if order.order_status == "canceled" and payment.payment_total_brl > 0:
            issue = "canceled_order_paid"
            cause = "ORDER_CANCELED_AFTER_PAYMENT"
            parties = (ResponsibleParty("platform", "OLIST_PLATFORM"),)
            refund = payment.payment_total_brl
            action = "issue_full_refund"

        # Priority 2: unavailable order with a positive captured payment.
        elif order.order_status == "unavailable" and payment.payment_total_brl > 0:
            issue = "unavailable_order_paid"
            cause = "ORDER_UNAVAILABLE_AFTER_PAYMENT"
            parties = (ResponsibleParty("platform", "OLIST_PLATFORM"),)
            refund = payment.payment_total_brl
            action = "issue_full_refund"

        # Priority 3: late delivery caused by one or more late seller handoffs.
        elif delivery.delivered_late is True and delivery.seller_handoff_late:
            issue = "late_delivery_seller"
            cause = "SELLER_HANDOFF_AFTER_LIMIT"
            parties = tuple(
                ResponsibleParty("seller", seller_id)
                for seller_id in order.late_seller_ids[:3]
            )
            refund = order.freight_total_brl
            action = "refund_freight"

        # Priority 4: seller handoff was on time, so logistics owns the delay.
        elif delivery.delivered_late is True:
            issue = "late_delivery_logistics"
            cause = "CARRIER_DELIVERED_AFTER_ESTIMATE"
            parties = (
                ResponsibleParty("logistics_provider", "LOGISTICS_PROVIDER"),
            )
            refund = order.freight_total_brl
            action = "refund_freight"
        # Priority 5: multiple payment rows reconcile to item plus freight.
        elif payment.is_split_payment and payment.is_reconciled:
            issue = "valid_split_payment"
            cause = "MULTIPLE_PAYMENTS_RECONCILED"
            parties = ()
            refund = Decimal("0")
            action = "explain_valid_split_payment"

        # Priority 6: delivery met the estimate and payment reconciles.
        elif delivery.delivered_within_estimate is True and payment.is_reconciled:
            issue = "unsupported_late_claim"
            cause = "DELIVERY_WITHIN_ESTIMATE"
            parties = ()
            refund = Decimal("0")
            action = "reject_late_refund"

        else:
            raise UnsupportedCaseError(
                f"Order {order.order_id} matches no EC_POLICY_V1 rule"
            )

        refund = money(refund)
        status = "action_required" if refund > 0 else "no_action"
        return PolicyDecision(
            primary_issue=issue,
            case_status=status,
            confidence=1.0,
            cause_code=cause,
            responsible_parties=parties,
            recommended_refund_brl=refund,
            resolution_actions=(action,),
        )

