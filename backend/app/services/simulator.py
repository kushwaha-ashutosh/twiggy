from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.models import Order, OrderStatus

ACCEPTED_AFTER = timedelta(seconds=5)
PREPARING_AFTER = timedelta(seconds=15)
DISPATCH_AFTER = timedelta(seconds=45)
DELIVERED_AFTER = timedelta(seconds=90)


def reconcile_order(order: Order, now: datetime | None = None) -> bool:
    """Advance the deterministic lifecycle from persisted placement time.

    The service only writes forward transitions and leaves CANCELLED terminal. It
    therefore remains deterministic across process restarts and does not require
    a scheduler or a session-level lock.
    """
    if order.status == OrderStatus.CANCELLED:
        return False
    current = now or datetime.now(timezone.utc)
    placed_at = order.placed_at
    if placed_at.tzinfo is None:
        placed_at = placed_at.replace(tzinfo=timezone.utc)
    elapsed = current - placed_at
    changed = False
    if elapsed >= DELIVERED_AFTER and order.status != OrderStatus.DELIVERED:
        order.accepted_at = placed_at + ACCEPTED_AFTER
        order.preparing_at = placed_at + PREPARING_AFTER
        order.out_for_delivery_at = placed_at + DISPATCH_AFTER
        order.delivered_at = placed_at + DELIVERED_AFTER
        order.status = OrderStatus.DELIVERED
        changed = True
    elif elapsed >= DISPATCH_AFTER and order.status not in {
        OrderStatus.OUT_FOR_DELIVERY,
        OrderStatus.DELIVERED,
    }:
        order.accepted_at = placed_at + ACCEPTED_AFTER
        order.preparing_at = placed_at + PREPARING_AFTER
        order.out_for_delivery_at = placed_at + DISPATCH_AFTER
        order.status = OrderStatus.OUT_FOR_DELIVERY
        changed = True
    elif elapsed >= PREPARING_AFTER and order.status not in {
        OrderStatus.PREPARING,
        OrderStatus.OUT_FOR_DELIVERY,
        OrderStatus.DELIVERED,
    }:
        order.accepted_at = placed_at + ACCEPTED_AFTER
        order.preparing_at = placed_at + PREPARING_AFTER
        order.status = OrderStatus.PREPARING
        changed = True
    elif elapsed >= ACCEPTED_AFTER and order.status == OrderStatus.PLACED:
        order.accepted_at = placed_at + ACCEPTED_AFTER
        order.status = OrderStatus.ACCEPTED
        changed = True
    return changed


__all__ = [
    "ACCEPTED_AFTER",
    "DELIVERED_AFTER",
    "DISPATCH_AFTER",
    "PREPARING_AFTER",
    "reconcile_order",
]
