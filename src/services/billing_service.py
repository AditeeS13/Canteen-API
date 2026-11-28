"""Decimal-based billing service for CanteenFlow."""

from decimal import Decimal, ROUND_HALF_UP

from src.config import Settings
from src.models import BillLineItem, BillResponse, Order


def quantize_money(value: Decimal) -> Decimal:
    """Round a Decimal monetary value to 2 decimal places using ROUND_HALF_UP."""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def generate_bill(order: Order, settings: Settings) -> BillResponse:
    """Compute an itemised bill from an order's historical snapshots."""
    line_items: list[BillLineItem] = []
    for item in order.items:
        line_total = quantize_money(item.unit_price * item.quantity)
        line_items.append(
            BillLineItem(
                item_id=item.item_id,
                item_name=item.item_name,
                unit_price=item.unit_price,
                quantity=item.quantity,
                line_total=line_total,
            )
        )

    subtotal = sum((li.line_total for li in line_items), Decimal("0.00"))

    if subtotal >= order.discount_threshold:
        applied_discount_rate = order.discount_rate
        discount_amount = quantize_money(subtotal * applied_discount_rate)
    else:
        applied_discount_rate = Decimal("0.00")
        discount_amount = Decimal("0.00")

    discounted_subtotal = subtotal - discount_amount
    tax_amount = quantize_money(discounted_subtotal * order.simulated_tax_rate)
    final_total = discounted_subtotal + tax_amount

    return BillResponse(
        order_id=order.order_id,
        created_at=order.created_at,
        status=order.status,
        currency=settings.currency,
        items=line_items,
        subtotal=subtotal,
        discount_rate=applied_discount_rate,
        discount_amount=discount_amount,
        discounted_subtotal=discounted_subtotal,
        tax_rate=order.simulated_tax_rate,
        tax_amount=tax_amount,
        final_total=final_total,
        rounding_policy=settings.rounding_policy,
        disclaimer=settings.tax_disclaimer,
    )
