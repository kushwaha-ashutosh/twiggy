import csv
import json
from collections import Counter
from pathlib import Path

import pytest
from sqlalchemy import select

from app.models import Dish, Restaurant
from scripts.seed import (
    CatalogueData,
    SeedValidationError,
    load_catalogue_files,
    seed_catalogue,
    validate_catalogue,
)

DATA_ROOT = Path(__file__).resolve().parents[2] / "data"


def test_json_fixture_has_exact_catalogue_shape():
    restaurants = json.loads((DATA_ROOT / "restaurants.json").read_text(encoding="utf-8"))
    dishes = json.loads((DATA_ROOT / "dishes.json").read_text(encoding="utf-8"))

    assert len(restaurants) == 120
    assert len(dishes) == 3000
    assert len({row["id"] for row in restaurants}) == 120
    assert len({row["id"] for row in dishes}) == 3000
    assert set(Counter(row["restaurant_id"] for row in dishes).values()) == {25}


def test_json_and_csv_fixtures_agree_on_original_ids_and_counts():
    restaurants_json = json.loads((DATA_ROOT / "restaurants.json").read_text(encoding="utf-8"))
    dishes_json = json.loads((DATA_ROOT / "dishes.json").read_text(encoding="utf-8"))
    with (DATA_ROOT / "restaurants.csv").open(newline="", encoding="utf-8") as handle:
        restaurants_csv = list(csv.DictReader(handle))
    with (DATA_ROOT / "dishes.csv").open(newline="", encoding="utf-8") as handle:
        dishes_csv = list(csv.DictReader(handle))

    assert [row["id"] for row in restaurants_json] == [row["id"] for row in restaurants_csv]
    assert [row["id"] for row in dishes_json] == [row["id"] for row in dishes_csv]
    assert len(restaurants_csv) == 120
    assert len(dishes_csv) == 3000


def test_malformed_catalogue_data_is_rejected():
    restaurants = [
        {
            "id": "R001",
            "name": "Valid Name",
            "city": "Bengaluru",
            "cuisine": "South Indian",
            "description": "",
            "lat": "12.9",
            "lng": 77.5,
            "rating": 4.2,
            "open_hours": "10:00-22:00",
            "is_open": True,
            "price_band": 2,
        }
    ]
    dishes = []

    with pytest.raises(SeedValidationError, match="JSON number"):
        validate_catalogue(restaurants, dishes, require_exact_counts=False)


async def test_seed_is_idempotent_and_preserves_integrity(seeded_catalogue):
    first = await seed_catalogue(seeded_catalogue, load_catalogue_files())
    second = await seed_catalogue(seeded_catalogue, load_catalogue_files())
    assert first == second
    assert first.restaurant_count == 120
    assert first.dish_count == 3000

    restaurants = (await seeded_catalogue.scalars(select(Restaurant))).all()
    dishes = (await seeded_catalogue.scalars(select(Dish))).all()
    assert len(restaurants) == 120
    assert len(dishes) == 3000
    assert len({restaurant.restaurant_id for restaurant in restaurants}) == 120
    assert len({dish.dish_id for dish in dishes}) == 3000
    assert set(Counter(dish.restaurant_id for dish in dishes).values()) == {25}
    assert {dish.restaurant_id for dish in dishes} == {
        restaurant.restaurant_id for restaurant in restaurants
    }


def test_parsed_seed_data_has_expected_types_and_foreign_keys():
    data: CatalogueData = load_catalogue_files()
    restaurant_ids = {row.id for row in data.restaurants}

    assert all(row.is_open in {True, False} for row in data.restaurants)
    assert all(row.price_band in {1, 2, 3, 4} for row in data.restaurants)
    assert all(0 <= row.spice_level <= 5 for row in data.dishes)
    assert all(row.restaurant_id in restaurant_ids for row in data.dishes)
    assert all(row.jain_friendly is False or row.veg_type.value == "veg" for row in data.dishes)
