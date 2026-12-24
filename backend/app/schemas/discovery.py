from __future__ import annotations

from decimal import Decimal
from typing import Any

from pydantic import Field, StrictBool, StrictInt, StrictStr, field_validator, model_validator

from app.schemas.catalogue import DishProjection, RestaurantProjection
from app.schemas.common import CatalogueSchema, DietType, VegType


def _strict_json_number(value: Any) -> Any:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError("value must be a JSON number")
    return value


class RestaurantSearchRequest(CatalogueSchema):
    restaurant_id: StrictStr | None = Field(default=None, pattern=r"^R\d{3}$")
    city: StrictStr | None = Field(default=None, min_length=1, max_length=32)
    cuisine: StrictStr | None = Field(default=None, min_length=1, max_length=64)
    query: StrictStr | None = Field(default=None, min_length=1, max_length=200)
    diet: DietType | None = None
    veg_type: VegType | None = None
    jain_friendly: StrictBool | None = None
    allergens: list[StrictStr] | None = None
    min_spice_level: StrictInt | None = Field(default=None, ge=0, le=5)
    max_spice_level: StrictInt | None = Field(default=None, ge=0, le=5)
    min_price: Decimal | None = Field(default=None, max_digits=12, decimal_places=2, gt=0)
    max_price: Decimal | None = Field(default=None, max_digits=12, decimal_places=2, gt=0)
    min_rating: Decimal | None = Field(default=None, max_digits=2, decimal_places=1, ge=0, le=5)
    max_eta_minutes: StrictInt | None = Field(default=None, gt=0)
    budget: Decimal | None = Field(default=None, max_digits=12, decimal_places=2, gt=0)
    quantity: StrictInt = Field(default=1, ge=1, le=99)
    limit: StrictInt = Field(default=20, ge=1, le=100)
    offset: StrictInt = Field(default=0, ge=0)

    @field_validator("min_price", "max_price", "min_rating", "budget", mode="before")
    @classmethod
    def strict_numeric_fields(cls, value: Any) -> Any:
        if value is None:
            return value
        return _strict_json_number(value)

    @field_validator("query", "cuisine")
    @classmethod
    def nonempty_text(cls, value: str | None) -> str | None:
        return value.strip() if value is not None and value.strip() else value

    @model_validator(mode="after")
    def validate_bounds(self) -> RestaurantSearchRequest:
        pairs = (
            (self.min_spice_level, self.max_spice_level, "min_spice_level", "max_spice_level"),
            (self.min_price, self.max_price, "min_price", "max_price"),
        )
        for lower, upper, lower_name, upper_name in pairs:
            if lower is not None and upper is not None and lower > upper:
                raise ValueError(f"{lower_name} cannot exceed {upper_name}")
        return self


class DishDiscoveryProjection(DishProjection):
    eta_minutes: int = Field(ge=0)
    eligible: bool
    violations: list[str]


class RestaurantSearchProjection(RestaurantProjection):
    dishes: list[DishDiscoveryProjection]


class RestaurantSearchResponse(CatalogueSchema):
    restaurants: list[RestaurantSearchProjection]


class MenuResponse(CatalogueSchema):
    restaurant: RestaurantProjection
    dishes: list[DishDiscoveryProjection]


__all__ = [
    "DishDiscoveryProjection",
    "MenuResponse",
    "RestaurantSearchProjection",
    "RestaurantSearchRequest",
    "RestaurantSearchResponse",
]
