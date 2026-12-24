from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.dependencies import get_current_user_id
from app.schemas.discovery import MenuResponse, RestaurantSearchRequest, RestaurantSearchResponse
from app.services.discovery import get_menu, search_restaurants

router = APIRouter(tags=["catalogue"])


@router.post("/restaurants/search", response_model=RestaurantSearchResponse)
async def restaurant_search(
    request_body: RestaurantSearchRequest,
    user_id=Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> RestaurantSearchResponse:
    return await search_restaurants(session, user_id, request_body)


@router.get("/restaurants/{restaurant_id}/menu", response_model=MenuResponse)
async def restaurant_menu(
    restaurant_id: Annotated[str, Path(pattern=r"^R\d{3}$")],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    user_id=Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> MenuResponse:
    return await get_menu(session, user_id, restaurant_id, limit=limit, offset=offset)


__all__ = ["router"]
