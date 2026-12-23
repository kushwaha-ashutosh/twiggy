from __future__ import annotations

import math
from collections.abc import Iterable
from decimal import Decimal

EARTH_RADIUS_KM = 6371.0
TRAVEL_SPEED_KMH = 20.0


def _coordinate(value: Decimal | float | int) -> float:
    return float(value)


def haversine_distance_km(
    origin_lat: Decimal | float | int,
    origin_lng: Decimal | float | int,
    destination_lat: Decimal | float | int,
    destination_lng: Decimal | float | int,
) -> float:
    lat1 = math.radians(_coordinate(origin_lat))
    lat2 = math.radians(_coordinate(destination_lat))
    delta_lat = math.radians(_coordinate(destination_lat) - _coordinate(origin_lat))
    delta_lng = math.radians(_coordinate(destination_lng) - _coordinate(origin_lng))
    haversine = math.sin(delta_lat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * (
        math.sin(delta_lng / 2) ** 2
    )
    return EARTH_RADIUS_KM * 2 * math.atan2(math.sqrt(haversine), math.sqrt(1 - haversine))


def travel_minutes(
    origin_lat: Decimal | float | int,
    origin_lng: Decimal | float | int,
    destination_lat: Decimal | float | int,
    destination_lng: Decimal | float | int,
) -> int:
    distance = haversine_distance_km(origin_lat, origin_lng, destination_lat, destination_lng)
    return math.ceil(distance / TRAVEL_SPEED_KMH * 60)


def calculate_eta_minutes(
    restaurant_lat: Decimal | float | int,
    restaurant_lng: Decimal | float | int,
    address_lat: Decimal | float | int,
    address_lng: Decimal | float | int,
    prep_minutes: int,
) -> int:
    if prep_minutes <= 0:
        raise ValueError("prep_minutes must be positive")
    return travel_minutes(restaurant_lat, restaurant_lng, address_lat, address_lng) + prep_minutes


def calculate_multi_item_eta(
    restaurant_lat: Decimal | float | int,
    restaurant_lng: Decimal | float | int,
    address_lat: Decimal | float | int,
    address_lng: Decimal | float | int,
    prep_minutes: Iterable[int],
) -> int:
    preparation = list(prep_minutes)
    if not preparation or any(minutes <= 0 for minutes in preparation):
        raise ValueError("prep_minutes must contain positive values")
    return calculate_eta_minutes(
        restaurant_lat,
        restaurant_lng,
        address_lat,
        address_lng,
        max(preparation),
    )
