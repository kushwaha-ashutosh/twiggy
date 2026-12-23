"""Validate and idempotently seed the canonical JSON catalogue."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import SessionFactory, dispose_engine
from app.models.catalogue import Dish, Restaurant
from app.schemas.catalogue import DishSeed, RestaurantSeed
from app.schemas.common import SUPPORTED_CITIES

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RESTAURANTS_PATH = ROOT / "data" / "restaurants.json"
DEFAULT_DISHES_PATH = ROOT / "data" / "dishes.json"


class SeedValidationError(ValueError):
    pass


@dataclass(frozen=True)
class CatalogueData:
    restaurants: tuple[RestaurantSeed, ...]
    dishes: tuple[DishSeed, ...]


@dataclass(frozen=True)
class SeedCounts:
    restaurant_count: int
    dish_count: int


def _read_json_array(path: Path) -> list[dict[str, Any]]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SeedValidationError(f"Could not read JSON fixture {path}: {exc}") from exc
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise SeedValidationError(f"{path} must contain an array of objects")
    return value


def _validate_rows(rows: list[dict[str, Any]], model: type[RestaurantSeed | DishSeed]) -> list[Any]:
    validated: list[Any] = []
    for index, row in enumerate(rows, start=1):
        try:
            validated.append(model.model_validate(row))
        except ValueError as exc:
            raise SeedValidationError(f"Invalid {model.__name__} row {index}: {exc}") from exc
    return validated


def validate_catalogue(
    restaurants: list[dict[str, Any]],
    dishes: list[dict[str, Any]],
    *,
    require_exact_counts: bool = True,
) -> CatalogueData:
    validated_restaurants = _validate_rows(restaurants, RestaurantSeed)
    validated_dishes = _validate_rows(dishes, DishSeed)
    restaurant_ids = [restaurant.id for restaurant in validated_restaurants]
    dish_ids = [dish.id for dish in validated_dishes]

    if len(restaurant_ids) != len(set(restaurant_ids)):
        raise SeedValidationError("Restaurant IDs must be unique")
    if len(dish_ids) != len(set(dish_ids)):
        raise SeedValidationError("Dish IDs must be unique")

    restaurant_id_set = set(restaurant_ids)
    missing_foreign_keys = sorted(
        {
            dish.restaurant_id
            for dish in validated_dishes
            if dish.restaurant_id not in restaurant_id_set
        }
    )
    if missing_foreign_keys:
        raise SeedValidationError(f"Dishes reference unknown restaurants: {missing_foreign_keys}")

    dishes_per_restaurant = Counter(dish.restaurant_id for dish in validated_dishes)
    if require_exact_counts:
        if len(validated_restaurants) != 120 or len(validated_dishes) != 3000:
            raise SeedValidationError(
                "The canonical catalogue must contain 120 restaurants and 3000 dishes"
            )
        if set(restaurant_ids) != {f"R{number:03d}" for number in range(1, 121)}:
            raise SeedValidationError("Restaurant IDs must be exactly R001 through R120")
        if set(dish_ids) != {f"D{number:04d}" for number in range(1, 3001)}:
            raise SeedValidationError("Dish IDs must be exactly D0001 through D3000")
        city_counts = Counter(restaurant.city for restaurant in validated_restaurants)
        if city_counts != Counter({city: 20 for city in SUPPORTED_CITIES}):
            raise SeedValidationError(
                "The canonical catalogue must contain 20 restaurants in each supported city"
            )
        if (
            set(dishes_per_restaurant.values()) != {25}
            or set(dishes_per_restaurant) != restaurant_id_set
        ):
            raise SeedValidationError(
                "The canonical catalogue must contain exactly 25 dishes per restaurant"
            )

    return CatalogueData(tuple(validated_restaurants), tuple(validated_dishes))


def load_catalogue_files(
    restaurants_path: Path = DEFAULT_RESTAURANTS_PATH,
    dishes_path: Path = DEFAULT_DISHES_PATH,
) -> CatalogueData:
    return validate_catalogue(
        _read_json_array(restaurants_path),
        _read_json_array(dishes_path),
    )


def _restaurant_rows(data: CatalogueData) -> list[dict[str, Any]]:
    return [
        {
            "restaurant_id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
            "description": restaurant.description,
            "lat": restaurant.lat,
            "lng": restaurant.lng,
            "rating": restaurant.rating,
            "open_hours": restaurant.open_hours,
            "is_open": restaurant.is_open,
            "price_band": restaurant.price_band,
        }
        for restaurant in data.restaurants
    ]


def _dish_rows(data: CatalogueData) -> list[dict[str, Any]]:
    return [
        {
            "dish_id": dish.id,
            "restaurant_id": dish.restaurant_id,
            "name": dish.name,
            "veg_type": dish.veg_type.value,
            "jain_friendly": dish.jain_friendly,
            "spice_level": dish.spice_level,
            "allergens": dish.allergens,
            "price": dish.price,
            "prep_minutes": dish.prep_minutes,
            "rating": dish.rating,
        }
        for dish in data.dishes
    ]


async def seed_catalogue(session: AsyncSession, data: CatalogueData) -> SeedCounts:
    restaurant_rows = _restaurant_rows(data)
    restaurant_insert = pg_insert(Restaurant).values(restaurant_rows)
    restaurant_update = {
        column: getattr(restaurant_insert.excluded, column)
        for column in (
            "name",
            "city",
            "cuisine",
            "description",
            "lat",
            "lng",
            "rating",
            "open_hours",
            "is_open",
            "price_band",
        )
    }
    dish_rows = _dish_rows(data)
    dish_insert = pg_insert(Dish).values(dish_rows)
    dish_update = {
        column: getattr(dish_insert.excluded, column)
        for column in (
            "restaurant_id",
            "name",
            "veg_type",
            "jain_friendly",
            "spice_level",
            "allergens",
            "price",
            "prep_minutes",
            "rating",
        )
    }
    try:
        await session.execute(
            restaurant_insert.on_conflict_do_update(
                index_elements=[Restaurant.restaurant_id], set_=restaurant_update
            )
        )
        await session.execute(
            dish_insert.on_conflict_do_update(index_elements=[Dish.dish_id], set_=dish_update)
        )
        await session.commit()
    except Exception:
        await session.rollback()
        raise

    restaurant_count = await session.scalar(select(func.count()).select_from(Restaurant))
    dish_count = await session.scalar(select(func.count()).select_from(Dish))
    counts = SeedCounts(int(restaurant_count or 0), int(dish_count or 0))
    if counts != SeedCounts(120, 3000):
        raise SeedValidationError(
            f"Seed verification expected 120 restaurants and 3000 dishes, got {counts}"
        )
    return counts


async def _run() -> SeedCounts:
    data = load_catalogue_files()
    async with SessionFactory() as session:
        return await seed_catalogue(session, data)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        counts = asyncio.run(_run())
    finally:
        asyncio.run(dispose_engine())
    print(
        json.dumps(
            {"restaurant_count": counts.restaurant_count, "dish_count": counts.dish_count}
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
