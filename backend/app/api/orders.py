from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.dependencies import get_current_user_id
from app.schemas.order import OrderListResponse, OrderResponse, PlaceOrderRequest
from app.services.checkout import place_order
from app.services.orders import cancel_order, get_order, list_orders

router = APIRouter(tags=["orders"])


@router.post("/orders", response_model=OrderResponse)
async def create_order(
    request_body: PlaceOrderRequest,
    response: Response,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> OrderResponse:
    result, created = await place_order(
        session,
        user_id,
        request_body.confirmation_id,
        high_value_approved=request_body.high_value_approved,
    )
    response.status_code = 201 if created else 200
    return result


@router.get("/orders", response_model=OrderListResponse)
async def read_orders(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> OrderListResponse:
    return await list_orders(session, user_id, limit=limit, offset=offset)


@router.get("/orders/{order_id}", response_model=OrderResponse)
async def read_order(
    order_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> OrderResponse:
    return await get_order(session, user_id, order_id)


@router.post("/orders/{order_id}/cancel", response_model=OrderResponse)
async def cancel_existing_order(
    order_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> OrderResponse:
    return await cancel_order(session, user_id, order_id)


__all__ = ["router"]
