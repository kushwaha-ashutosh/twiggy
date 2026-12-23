from __future__ import annotations

from decimal import Decimal
from typing import Any

from pydantic import Field, StrictBool, StrictInt, StrictStr, field_validator

from app.schemas.common import CatalogueSchema, City, VegType, normalize_allergens


def _strict_json_number(value: Any) -> Any:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError("value must be a JSON number")
    return value


class RestaurantSeed(CatalogueSchema):
    id: StrictStr = Field(pattern=r"^R\d{3}$")
    name: StrictStr = Field(min_length=1)
    city: City
    cuisine: StrictStr = Field(min_length=1, max_length=64)
    description: StrictStr = ""
    lat: Decimal = Field(max_digits=9, decimal_places=6, ge=-90, le=90)
    lng: Decimal = Field(max_digits=9, decimal_places=6, ge=-180, le=180)
    rating: Decimal = Field(max_digits=2, decimal_places=1, ge=0, le=5)
    open_hours: StrictStr = Field(
        pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d-(?:[01]\d|2[0-3]):[0-5]\d$"
    )
    is_open: StrictBool
    price_band: StrictInt = Field(ge=1, le=4)

    @field_validator("lat", "lng", "rating", mode="before")
    @classmethod
    def strict_numeric_fields(cls, value: Any) -> Any:
        return _strict_json_number(value)

    @field_validator("name", "cuisine")
    @classmethod
    def nonempty_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("value must not be blank")
        return value


class DishSeed(CatalogueSchema):
    id: StrictStr = Field(pattern=r"^D\d{4}$")
    restaurant_id: StrictStr = Field(pattern=r"^R\d{3}$")
    name: StrictStr = Field(min_length=1)
    veg_type: VegType
    jain_friendly: StrictBool
    spice_level: StrictInt = Field(ge=0, le=5)
    allergens: list[StrictStr]
    price: Decimal = Field(max_digits=12, decimal_places=2, gt=0)
    prep_minutes: StrictInt = Field(gt=0)
    rating: Decimal = Field(max_digits=2, decimal_places=1, ge=0, le=5)
    @field_validator("price", "rating", mode="before")
    @classmethod
    def strict_numeric_fields(cls, value: Any) -> Any:
        return _strict_json_number(value)

    @field_validator("name")
    @classmethod
    def nonempty_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("name must not be blank")
        return value

    @field_validator("allergens")
    @classmethod
    def canonical_allergens(cls, value: list[str]) -> list[str]:
        return normalize_allergens(value)

    @field_validator("jain_friendly")
    @classmethod
    def jain_requires_vegetarian_dish(cls, value: bool, info) -> bool:
        if value and info.data.get("veg_type") is not None and info.data["veg_type"] != VegType.VEG:
            raise ValueError("jain_friendly dishes must have veg_type=veg")
        return value


class RestaurantProjection(CatalogueSchema):
    """Model-bound restaurant projection; raw descriptions are deliberately absent."""

    restaurant_id: str = Field(pattern=r"^R\d{3}$")
    name: str = Field(min_length=1)
    city: City
    cuisine: str = Field(min_length=1, max_length=64)
    lat: Decimal = Field(max_digits=9, decimal_places=6, ge=-90, le=90)
    lng: Decimal = Field(max_digits=9, decimal_places=6, ge=-180, le=180)
    rating: Decimal = Field(max_digits=2, decimal_places=1, ge=0, le=5)
    open_hours: str
    is_open: bool
    price_band: int = Field(ge=1, le=4)


class DishProjection(CatalogueSchema):
    dish_id: str = Field(pattern=r"^D\d{4}$")
    restaurant_id: str = Field(pattern=r"^R\d{3}$")
    name: str = Field(min_length=1)
    veg_type: VegType
    jain_friendly: bool
    spice_level: int = Field(ge=0, le=5)
    allergens: list[str]
    price: Decimal = Field(max_digits=12, decimal_places=2, gt=0)
    prep_minutes: int = Field(gt=0)
    rating: Decimal = Field(max_digits=2, decimal_places=1, ge=0, le=5)
