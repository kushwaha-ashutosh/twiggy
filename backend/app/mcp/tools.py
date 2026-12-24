from __future__ import annotations

from decimal import Decimal
from typing import Literal

from mcp.server.fastmcp import Context

from app.db import SessionFactory
from app.mcp.auth import get_mcp_user_id
from app.schemas.cart import CartConstraints, CartMutationRequest, CartResponse
from app.schemas.common import DietType, VegType
from app.schemas.discovery import MenuResponse, RestaurantSearchRequest, RestaurantSearchResponse
from app.services.cart import get_cart as get_cart_service
from app.services.cart import mutate_cart as mutate_cart_service
from app.services.discovery import get_menu as get_menu_service
from app.services.discovery import search_restaurants as search_restaurants_service


async def search_restaurants_tool(
    restaurant_id: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    diet: DietType | None = None,
    veg_type: VegType | None = None,
    jain_friendly: bool | None = None,
    allergens: list[str] | None = None,
    min_spice_level: int | None = None,
    max_spice_level: int | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    min_rating: Decimal | None = None,
    max_eta_minutes: int | None = None,
    budget: Decimal | None = None,
    quantity: int = 1,
    limit: int = 20,
    offset: int = 0,
    ctx: Context | None = None,
) -> RestaurantSearchResponse:
    del ctx
    request = RestaurantSearchRequest(
        restaurant_id=restaurant_id,
        city=city,
        cuisine=cuisine,
        query=query,
        diet=diet,
        veg_type=veg_type,
        jain_friendly=jain_friendly,
        allergens=allergens,
        min_spice_level=min_spice_level,
        max_spice_level=max_spice_level,
        min_price=min_price,
        max_price=max_price,
        min_rating=min_rating,
        max_eta_minutes=max_eta_minutes,
        budget=budget,
        quantity=quantity,
        limit=limit,
        offset=offset,
    )
    async with SessionFactory() as session:
        return await search_restaurants_service(session, get_mcp_user_id(), request)


async def get_menu_tool(
    restaurant_id: str,
    limit: int = 20,
    offset: int = 0,
    ctx: Context | None = None,
) -> MenuResponse:
    del ctx
    if not isinstance(restaurant_id, str) or not restaurant_id:
        raise ValueError("restaurant_id is required")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise ValueError("offset must be non-negative")
    async with SessionFactory() as session:
        return await get_menu_service(
            session, get_mcp_user_id(), restaurant_id, limit=limit, offset=offset
        )


async def add_to_cart_tool(
    operation: Literal["add", "set", "remove", "replace", "constraints"] = "add",
    dish_id: str | None = None,
    quantity: int | None = None,
    replace_dish_id: str | None = None,
    constraints: CartConstraints | None = None,
    ctx: Context | None = None,
) -> CartResponse:
    del ctx
    request = CartMutationRequest(
        operation=operation,
        dish_id=dish_id,
        quantity=quantity,
        replace_dish_id=replace_dish_id,
        constraints=constraints,
    )
    async with SessionFactory() as session:
        return await mutate_cart_service(session, get_mcp_user_id(), request)


async def view_cart_tool(ctx: Context | None = None) -> CartResponse:
    del ctx
    async with SessionFactory() as session:
        return await get_cart_service(session, get_mcp_user_id())


__all__ = [
    "add_to_cart_tool",
    "get_menu_tool",
    "search_restaurants_tool",
    "view_cart_tool",
]
