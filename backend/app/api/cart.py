from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.dependencies import get_current_user_id
from app.schemas.cart import CartMutationRequest, CartResponse
from app.schemas.order import PreviewResponse
from app.services.cart import clear_cart, get_cart, mutate_cart
from app.services.checkout import preview_order

router = APIRouter(tags=["cart"])


@router.get("/cart", response_model=CartResponse)
async def read_cart(
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> CartResponse:
    return await get_cart(session, user_id)


@router.post("/cart/items", response_model=CartResponse)
async def mutate_cart_items(
    request_body: CartMutationRequest,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> CartResponse:
    return await mutate_cart(session, user_id, request_body)


@router.delete("/cart", response_model=CartResponse)
async def delete_cart(
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> CartResponse:
    return await clear_cart(session, user_id)


@router.post("/cart/preview", response_model=PreviewResponse)
async def preview_cart_order(
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> PreviewResponse:
    return await preview_order(session, user_id)


__all__ = ["router"]
