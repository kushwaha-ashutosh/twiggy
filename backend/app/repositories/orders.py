from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Order, OrderConfirmation


async def invalidate_active_confirmations(
    session: AsyncSession, cart_id: UUID, when: datetime
) -> None:
    await session.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.cart_id == cart_id,
            OrderConfirmation.consumed_at.is_(None),
            OrderConfirmation.invalidated_at.is_(None),
        )
        .values(invalidated_at=when)
    )


async def get_confirmation(
    session: AsyncSession,
    user_id: UUID,
    confirmation_id: UUID,
    *,
    for_update: bool = False,
) -> OrderConfirmation | None:
    statement = select(OrderConfirmation).where(
        OrderConfirmation.confirmation_id == confirmation_id,
        OrderConfirmation.user_id == user_id,
    )
    if for_update:
        statement = statement.with_for_update()
    return await session.scalar(statement)


async def get_order_by_confirmation(
    session: AsyncSession,
    user_id: UUID,
    confirmation_id: UUID,
    *,
    for_update: bool = False,
) -> Order | None:
    statement = (
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.confirmation_id == confirmation_id, Order.user_id == user_id)
    )
    if for_update:
        statement = statement.with_for_update()
    return await session.scalar(statement)


async def get_owned_order(
    session: AsyncSession,
    user_id: UUID,
    order_id: UUID,
    *,
    for_update: bool = False,
) -> Order | None:
    statement = (
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.order_id == order_id, Order.user_id == user_id)
    )
    if for_update:
        statement = statement.with_for_update()
    return await session.scalar(statement)


__all__ = [
    "get_confirmation",
    "get_order_by_confirmation",
    "get_owned_order",
    "invalidate_active_confirmations",
]
