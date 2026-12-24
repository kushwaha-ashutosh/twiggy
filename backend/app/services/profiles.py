from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import AppError
from app.models import Cart, Profile
from app.repositories.carts import CartRepository
from app.repositories.orders import invalidate_active_confirmations
from app.schemas.common import SUPPORTED_CITIES, normalize_allergens
from app.schemas.profile import ProfilePatchRequest, ProfileResponse
from app.services.catalogue import resolve_city_centre


def validate_city(city: str) -> str:
    if city not in SUPPORTED_CITIES:
        raise AppError(
            status_code=400,
            code="UNSUPPORTED_CITY",
            message="The requested city is not supported.",
        )
    return city


def normalize_profile_allergens(values: list[str]) -> list[str]:
    try:
        return normalize_allergens(values)
    except ValueError as exc:
        raise AppError(
            status_code=400,
            code="UNSUPPORTED_ALLERGEN",
            message="The profile contains an unsupported allergen.",
        ) from exc


async def create_profile_and_cart(
    session: AsyncSession,
    user_id: UUID,
    *,
    address: str,
    city: str,
    lat: Decimal,
    lng: Decimal,
    is_estimated: bool,
    diet: str,
    allergens: list[str],
    budget: Decimal,
) -> tuple[Profile, Cart]:
    profile = Profile(
        user_id=user_id,
        address=address,
        city=city,
        lat=lat,
        lng=lng,
        is_estimated=is_estimated,
        diet=diet,
        allergens=allergens,
        budget=budget,
    )
    cart = Cart(user_id=user_id)
    session.add_all([profile, cart])
    await session.flush()
    return profile, cart


async def get_profile(session: AsyncSession, user_id: UUID) -> ProfileResponse:
    profile = await session.get(Profile, user_id)
    if profile is None:
        raise AppError(
            status_code=404,
            code="NOT_FOUND",
            message="The requested profile was not found.",
        )
    return ProfileResponse.model_validate(profile)


async def update_profile(
    session: AsyncSession, user_id: UUID, request: ProfilePatchRequest
) -> ProfileResponse:
    try:
        async with session.begin():
            profile = await session.scalar(
                select(Profile).where(Profile.user_id == user_id).with_for_update()
            )
            cart = await CartRepository.get_by_user_id(session, user_id, for_update=True)
            if profile is None or cart is None:
                raise AppError(
                    status_code=404,
                    code="NOT_FOUND",
                    message="The requested profile was not found.",
                )

            fields = request.model_fields_set
            city = validate_city(request.city) if request.city is not None else profile.city
            allergens = (
                normalize_profile_allergens(request.allergens)
                if request.allergens is not None
                else list(profile.allergens)
            )
            address = request.address if request.address is not None else profile.address
            location_changed = address != profile.address or city != profile.city
            coordinates_supplied = "lat" in fields or "lng" in fields

            if request.use_city_center:
                centre = await resolve_city_centre(session, city)
                lat, lng, is_estimated = centre.lat, centre.lng, True
            elif coordinates_supplied:
                if request.lat is None or request.lng is None:
                    raise AppError(
                        status_code=422,
                        code="VALIDATION_ERROR",
                        message="lat and lng must be supplied together.",
                    )
                lat, lng, is_estimated = request.lat, request.lng, False
            elif location_changed:
                raise AppError(
                    status_code=422,
                    code="VALIDATION_ERROR",
                    message="Address or city changes require coordinates or use_city_center.",
                )
            else:
                lat, lng, is_estimated = profile.lat, profile.lng, profile.is_estimated

            values = {
                "address": address,
                "city": city,
                "lat": lat,
                "lng": lng,
                "is_estimated": is_estimated,
                "diet": request.diet if request.diet is not None else profile.diet,
                "allergens": allergens,
                "budget": request.budget if request.budget is not None else profile.budget,
            }
            changed = any(getattr(profile, key) != value for key, value in values.items())
            if changed:
                for key, value in values.items():
                    setattr(profile, key, value)
                profile.profile_version += 1
                profile.updated_at = datetime.now(timezone.utc)
                cart.cart_version += 1
                cart.budget_override_approved = False
                cart.updated_at = datetime.now(timezone.utc)
                await invalidate_active_confirmations(session, cart.cart_id, cart.updated_at)
                await session.flush()
    except AppError:
        raise
    except SQLAlchemyError as exc:
        raise AppError(
            status_code=503,
            code="SERVICE_UNAVAILABLE",
            message="The profile could not be updated.",
        ) from exc
    return ProfileResponse.model_validate(profile)


__all__ = [
    "create_profile_and_cart",
    "get_profile",
    "normalize_profile_allergens",
    "update_profile",
    "validate_city",
]
