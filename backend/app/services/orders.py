from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.errors import AppError
from app.models import Order, OrderStatus
from app.repositories.orders import get_owned_order
from app.schemas.order import OrderListResponse, OrderResponse
from app.services.checkout import _order_response
from app.services.simulator import reconcile_order


async def list_orders(
    session: AsyncSession, user_id: UUID, *, limit: int = 20, offset: int = 0
) -> OrderListResponse:
    try:
        async with session.begin():
            statement = (
                select(Order)
                .options(selectinload(Order.items))
                .where(Order.user_id == user_id)
                .order_by(Order.placed_at.desc(), Order.order_id)
                .limit(limit)
                .offset(offset)
                .with_for_update()
            )
            orders = list((await session.scalars(statement)).all())
            for order in orders:
                reconcile_order(order)
            await session.flush()
            return OrderListResponse(orders=[_order_response(order) for order in orders])
    except AppError:
        raise
    except SQLAlchemyError as exc:
        raise AppError(503, "SERVICE_UNAVAILABLE", "Orders could not be loaded.") from exc


async def get_order(session: AsyncSession, user_id: UUID, order_id: UUID) -> OrderResponse:
    try:
        async with session.begin():
            order = await get_owned_order(session, user_id, order_id, for_update=True)
            if order is None:
                raise AppError(404, "NOT_FOUND", "The requested order was not found.")
            reconcile_order(order)
            await session.flush()
            return _order_response(order)
    except AppError:
        raise
    except SQLAlchemyError as exc:
        raise AppError(503, "SERVICE_UNAVAILABLE", "The order could not be loaded.") from exc


async def cancel_order(session: AsyncSession, user_id: UUID, order_id: UUID) -> OrderResponse:
    try:
        async with session.begin():
            order = await get_owned_order(session, user_id, order_id, for_update=True)
            if order is None:
                raise AppError(404, "NOT_FOUND", "The requested order was not found.")
            if order.status == OrderStatus.CANCELLED:
                return _order_response(order)
            reconcile_order(order)
            if order.status in {
                OrderStatus.OUT_FOR_DELIVERY,
                OrderStatus.DELIVERED,
            }:
                raise AppError(
                    409,
                    "CANCELLATION_NOT_ALLOWED",
                    "The order can no longer be cancelled after dispatch.",
                )
            from datetime import datetime, timezone

            order.status = OrderStatus.CANCELLED
            order.cancelled_at = max(datetime.now(timezone.utc), order.placed_at)
            await session.flush()
            return _order_response(order)
    except AppError:
        raise
    except SQLAlchemyError as exc:
        raise AppError(503, "SERVICE_UNAVAILABLE", "The order could not be cancelled.") from exc


__all__ = ["cancel_order", "get_order", "list_orders"]
