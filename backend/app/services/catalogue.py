from __future__ import annotations

from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.catalogue import CatalogueRepository
from app.schemas.common import SUPPORTED_CITIES, CityCentreCoordinates


class UnsupportedCityError(ValueError):
    pass


class CityNotSeededError(ValueError):
    pass


def _six_decimal(value: Decimal) -> Decimal:
    rounded = value.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    return rounded


def calculate_city_centre(
    restaurants: Iterable[object], city: str
) -> CityCentreCoordinates:
    if city not in SUPPORTED_CITIES:
        raise UnsupportedCityError(f"Unsupported city: {city}")

    selected: list[tuple[Decimal, Decimal]] = []
    for restaurant in restaurants:
        restaurant_city = getattr(restaurant, "city", None)
        if restaurant_city is None and isinstance(restaurant, dict):
            restaurant_city = restaurant.get("city")
        if restaurant_city != city:
            continue
        lat = getattr(restaurant, "lat", None)
        lng = getattr(restaurant, "lng", None)
        if isinstance(restaurant, dict):
            lat = restaurant.get("lat", lat)
            lng = restaurant.get("lng", lng)
        if lat is None or lng is None:
            raise ValueError("Seeded restaurant coordinates are required")
        selected.append((Decimal(str(lat)), Decimal(str(lng))))

    if not selected:
        raise CityNotSeededError(f"No seeded restaurants found for city: {city}")

    lat_mean = sum((lat for lat, _ in selected), Decimal(0)) / len(selected)
    lng_mean = sum((lng for _, lng in selected), Decimal(0)) / len(selected)
    return CityCentreCoordinates(
        city=city,
        lat=_six_decimal(lat_mean),
        lng=_six_decimal(lng_mean),
        is_estimated=True,
    )


async def resolve_city_centre(session: AsyncSession, city: str) -> CityCentreCoordinates:
    if city not in SUPPORTED_CITIES:
        raise UnsupportedCityError(f"Unsupported city: {city}")
    coordinates = await CatalogueRepository.get_city_coordinates(session, city)
    return calculate_city_centre(
        ({"city": city, "lat": lat, "lng": lng} for lat, lng in coordinates), city
    )
