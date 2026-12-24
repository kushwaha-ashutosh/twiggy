from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.errors import AppError
from app.models import Cart, Dish, Profile, Restaurant
from app.schemas.common import DietType, VegType
from app.schemas.discovery import (
    DishDiscoveryProjection,
    MenuResponse,
    RestaurantSearchProjection,
    RestaurantSearchRequest,
    RestaurantSearchResponse,
)
from app.services.eta import calculate_eta_minutes
from app.services.policy import is_diet_compatible
from app.services.profiles import normalize_profile_allergens, validate_city


def _effective_budget(profile: Profile, cart: Cart) -> Decimal:
    if (
        cart.budget is not None
        and (cart.budget <= profile.budget or cart.budget_override_approved)
    ):
        return cart.budget
    return profile.budget


def _effective_diet(profile: Profile, cart: Cart) -> DietType:
    if cart.diet is not None:
        return DietType(cart.diet)
    return DietType(profile.diet)


def _effective_allergens(profile: Profile, cart: Cart, request: Iterable[str] = ()) -> list[str]:
    return normalize_profile_allergens(
        list(profile.allergens) + list(cart.allergens or []) + list(request)
    )


def _diet_compatible_with_saved(
    saved_diet: DietType, requested_diet: DietType | None, veg_type: VegType, jain_friendly: bool
) -> bool:
    if not is_diet_compatible(saved_diet, veg_type, jain_friendly):
        return False
    return requested_diet is None or is_diet_compatible(requested_diet, veg_type, jain_friendly)


def _policy_violations(
    *,
    profile: Profile,
    cart: Cart,
    dish: Dish,
    restaurant: Restaurant,
    requested_diet: DietType | None = None,
    requested_allergens: Iterable[str] = (),
    min_spice_level: int | None = None,
    max_spice_level: int | None = None,
    max_eta_minutes: int | None = None,
    budget: Decimal | None = None,
    quantity: int = 1,
    include_availability: bool = True,
) -> tuple[str, ...]:
    violations: list[str] = []
    saved_diet = _effective_diet(profile, cart)
    try:
        allergens = _effective_allergens(profile, cart, requested_allergens)
    except AppError:
        allergens = list(profile.allergens)
        violations.append("UNSUPPORTED_ALLERGEN")

    if not _diet_compatible_with_saved(
        saved_diet, requested_diet, dish.veg_type, dish.jain_friendly
    ):
        violations.append("DIET_VIOLATION")
    if set(dish.allergens or []).intersection(allergens):
        violations.append("ALLERGEN_VIOLATION")

    effective_min_spice = max(
        value for value in (cart.min_spice_level, min_spice_level) if value is not None
    ) if cart.min_spice_level is not None or min_spice_level is not None else None
    effective_max_spice_values = [
        value for value in (cart.max_spice_level, max_spice_level) if value is not None
    ]
    effective_max_spice = min(effective_max_spice_values) if effective_max_spice_values else None
    if (
        (effective_min_spice is not None and dish.spice_level < effective_min_spice)
        or (effective_max_spice is not None and dish.spice_level > effective_max_spice)
    ):
        violations.append("SPICE_LEVEL_VIOLATION")

    if cart.cuisine is not None and restaurant.cuisine != cart.cuisine:
        violations.append("CUISINE_VIOLATION")
    if include_availability and not restaurant.is_open:
        violations.append("RESTAURANT_CLOSED")
    if budget is not None and Decimal(dish.price) * quantity > budget:
        violations.append("BUDGET_EXCEEDED")

    eta = calculate_eta_minutes(
        restaurant.lat, restaurant.lng, profile.lat, profile.lng, dish.prep_minutes
    )
    if max_eta_minutes is not None and eta > max_eta_minutes:
        violations.append("ETA_EXCEEDED")
    if cart.max_eta_minutes is not None and eta > cart.max_eta_minutes:
        violations.append("ETA_EXCEEDED")
    return tuple(dict.fromkeys(violations))


def _dish_projection(
    dish: Dish,
    restaurant: Restaurant,
    profile: Profile,
    cart: Cart,
    **policy_options: object,
) -> DishDiscoveryProjection:
    eta = calculate_eta_minutes(
        restaurant.lat, restaurant.lng, profile.lat, profile.lng, dish.prep_minutes
    )
    violations = _policy_violations(
        profile=profile, cart=cart, dish=dish, restaurant=restaurant, **policy_options
    )
    return DishDiscoveryProjection(
        dish_id=dish.dish_id,
        restaurant_id=dish.restaurant_id,
        name=dish.name,
        veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly,
        spice_level=dish.spice_level,
        allergens=list(dish.allergens or []),
        price=dish.price,
        prep_minutes=dish.prep_minutes,
        rating=dish.rating,
        eta_minutes=eta,
        eligible=not violations,
        violations=list(violations),
    )


async def _identity_bundle(session: AsyncSession, user_id: UUID) -> tuple[Profile, Cart]:
    profile = await session.get(Profile, user_id)
    cart = await session.scalar(select(Cart).where(Cart.user_id == user_id))
    if profile is None or cart is None:
        raise AppError(404, "NOT_FOUND", "The requested profile was not found.")
    return profile, cart


def _validate_search_city(profile: Profile, requested_city: str | None) -> str:
    if requested_city is None:
        return profile.city
    city = validate_city(requested_city)
    if city != profile.city:
        raise AppError(400, "CITY_MISMATCH", "Search city must match the profile city.")
    return city


async def search_restaurants(
    session: AsyncSession, user_id: UUID, request: RestaurantSearchRequest
) -> RestaurantSearchResponse:
    profile, cart = await _identity_bundle(session, user_id)
    city = _validate_search_city(profile, request.city)
    requested_allergens = request.allergens or []
    # Validate before querying so unknown request metadata is rejected consistently.
    _effective_allergens(profile, cart, requested_allergens)
    budget = request.budget if request.budget is not None else _effective_budget(profile, cart)
    requested_query = request.query.lower() if request.query else None
    restaurants = await session.scalars(
        select(Restaurant)
        .options(selectinload(Restaurant.dishes))
        .where(Restaurant.city == city)
    )

    matched: list[RestaurantSearchProjection] = []
    for restaurant in restaurants:
        if request.restaurant_id is not None and restaurant.restaurant_id != request.restaurant_id:
            continue
        if request.cuisine is not None and restaurant.cuisine.lower() != request.cuisine.lower():
            continue
        if request.min_rating is not None and restaurant.rating < request.min_rating:
            continue
        if requested_query and requested_query not in restaurant.name.lower() and not any(
            requested_query in dish.name.lower() for dish in restaurant.dishes
        ):
            continue
        if not restaurant.is_open:
            continue

        dishes: list[DishDiscoveryProjection] = []
        for dish in restaurant.dishes:
            if (
                requested_query
                and requested_query not in restaurant.name.lower()
                and requested_query not in dish.name.lower()
            ):
                continue
            if request.veg_type is not None and dish.veg_type is not request.veg_type:
                continue
            if (
                request.jain_friendly is not None
                and dish.jain_friendly is not request.jain_friendly
            ):
                continue
            if request.min_price is not None and dish.price < request.min_price:
                continue
            if request.max_price is not None and dish.price > request.max_price:
                continue
            projected = _dish_projection(
                dish,
                restaurant,
                profile,
                cart,
                requested_diet=request.diet,
                requested_allergens=requested_allergens,
                min_spice_level=request.min_spice_level,
                max_spice_level=request.max_spice_level,
                max_eta_minutes=request.max_eta_minutes,
                budget=budget,
                quantity=request.quantity,
            )
            if projected.eligible:
                dishes.append(projected)
        if dishes:
            dishes.sort(key=lambda dish: (-float(dish.rating), dish.dish_id))
            matched.append(
                RestaurantSearchProjection(
                    restaurant_id=restaurant.restaurant_id,
                    name=restaurant.name,
                    city=restaurant.city,
                    cuisine=restaurant.cuisine,
                    lat=restaurant.lat,
                    lng=restaurant.lng,
                    rating=restaurant.rating,
                    open_hours=restaurant.open_hours,
                    is_open=restaurant.is_open,
                    price_band=restaurant.price_band,
                    dishes=dishes,
                )
            )
    matched.sort(key=lambda item: (-float(item.rating), item.restaurant_id))
    return RestaurantSearchResponse(
        restaurants=matched[request.offset : request.offset + request.limit]
    )


async def get_menu(
    session: AsyncSession, user_id: UUID, restaurant_id: str, *, limit: int = 20, offset: int = 0
) -> MenuResponse:
    profile, cart = await _identity_bundle(session, user_id)
    restaurant = await session.scalar(
        select(Restaurant)
        .options(selectinload(Restaurant.dishes))
        .where(Restaurant.restaurant_id == restaurant_id, Restaurant.city == profile.city)
    )
    if restaurant is None:
        raise AppError(404, "NOT_FOUND", "The requested restaurant was not found.")
    budget = _effective_budget(profile, cart)
    dishes = [
        _dish_projection(
            dish,
            restaurant,
            profile,
            cart,
            budget=budget,
        )
        for dish in sorted(restaurant.dishes, key=lambda item: item.dish_id)
    ]
    return MenuResponse(
        restaurant=restaurant,
        dishes=dishes[offset : offset + limit],
    )


__all__ = ["get_menu", "search_restaurants"]
