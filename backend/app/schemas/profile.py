from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import Field, StrictBool, StrictStr, field_validator, model_validator

from app.schemas.common import CatalogueSchema, City, DietType


def _strict_json_number(value: Any) -> Any:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError("value must be a JSON number")
    return value


class ProfileResponse(CatalogueSchema):
    user_id: UUID
    address: StrictStr = Field(min_length=1)
    city: City
    lat: Decimal = Field(max_digits=9, decimal_places=6, ge=-90, le=90)
    lng: Decimal = Field(max_digits=9, decimal_places=6, ge=-180, le=180)
    is_estimated: bool
    diet: DietType
    allergens: list[StrictStr]
    budget: Decimal = Field(max_digits=12, decimal_places=2, gt=0)
    profile_version: int = Field(ge=1)
    updated_at: datetime


class ProfilePatchRequest(CatalogueSchema):
    address: StrictStr | None = Field(default=None, min_length=1)
    city: StrictStr | None = Field(default=None, min_length=1, max_length=32)
    lat: Decimal | None = Field(default=None, max_digits=9, decimal_places=6, ge=-90, le=90)
    lng: Decimal | None = Field(default=None, max_digits=9, decimal_places=6, ge=-180, le=180)
    use_city_center: StrictBool = False
    diet: DietType | None = None
    allergens: list[StrictStr] | None = None
    budget: Decimal | None = Field(default=None, max_digits=12, decimal_places=2, gt=0)

    @field_validator("address")
    @classmethod
    def nonempty_address(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("address must not be blank")
        return value.strip() if value is not None else value

    @field_validator("lat", "lng", "budget", mode="before")
    @classmethod
    def strict_numeric_fields(cls, value: Any) -> Any:
        if value is None:
            return value
        return _strict_json_number(value)

    @model_validator(mode="after")
    def validate_patch(self) -> ProfilePatchRequest:
        fields = self.model_fields_set - {"use_city_center"}
        if not fields and not self.use_city_center:
            raise ValueError("at least one profile field is required")
        for field in fields:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        if (self.lat is None) != (self.lng is None) and ({"lat", "lng"} & fields):
            raise ValueError("lat and lng must be supplied together")
        if self.use_city_center and (self.lat is not None or self.lng is not None):
            raise ValueError("lat and lng must be omitted when use_city_center is true")
        return self


__all__ = ["ProfilePatchRequest", "ProfileResponse"]
