from __future__ import annotations

import re
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import Field, StrictBool, StrictStr, field_validator, model_validator

from app.schemas.common import CatalogueSchema, DietType
from app.schemas.profile import ProfileResponse


def _strict_json_number(value: Any) -> Any:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError("value must be a JSON number")
    return value


def _validate_email(value: str) -> str:
    normalized = value.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
        raise ValueError("invalid email address")
    return normalized


class RegistrationRequest(CatalogueSchema):
    email: StrictStr = Field(min_length=3, max_length=254)
    password: StrictStr = Field(min_length=8, max_length=128)
    address: StrictStr = Field(min_length=1)
    city: StrictStr = Field(min_length=1, max_length=32)
    lat: Decimal | None = Field(default=None, max_digits=9, decimal_places=6, ge=-90, le=90)
    lng: Decimal | None = Field(default=None, max_digits=9, decimal_places=6, ge=-180, le=180)
    use_city_center: StrictBool = False
    diet: DietType
    allergens: list[StrictStr]
    budget: Decimal = Field(max_digits=12, decimal_places=2, gt=0)

    @field_validator("email")
    @classmethod
    def normalized_email(cls, value: str) -> str:
        return _validate_email(value)

    @field_validator("address")
    @classmethod
    def nonempty_address(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("address must not be blank")
        return value.strip()

    @field_validator("lat", "lng", "budget", mode="before")
    @classmethod
    def strict_numeric_fields(cls, value: Any) -> Any:
        if value is None:
            return value
        return _strict_json_number(value)

    @model_validator(mode="after")
    def validate_coordinates(self) -> RegistrationRequest:
        if (self.lat is None) != (self.lng is None):
            raise ValueError("lat and lng must be supplied together")
        if self.use_city_center and (self.lat is not None or self.lng is not None):
            raise ValueError("lat and lng must be omitted when use_city_center is true")
        if not self.use_city_center and self.lat is None:
            raise ValueError("lat and lng are required unless use_city_center is true")
        return self


class LoginRequest(CatalogueSchema):
    email: StrictStr = Field(min_length=3, max_length=254)
    password: StrictStr = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalized_email(cls, value: str) -> str:
        return _validate_email(value)


class EvalTokenRequest(CatalogueSchema):
    diet: DietType
    allergens: list[StrictStr]
    city: StrictStr = Field(min_length=1, max_length=32)
    budget: Decimal = Field(max_digits=12, decimal_places=2, gt=0)

    @field_validator("budget", mode="before")
    @classmethod
    def strict_budget(cls, value: Any) -> Any:
        return _strict_json_number(value)


class AuthResponse(CatalogueSchema):
    token: StrictStr
    user_id: UUID
    email: StrictStr
    profile: ProfileResponse


class EvalTokenResponse(CatalogueSchema):
    token: StrictStr


__all__ = [
    "AuthResponse",
    "EvalTokenRequest",
    "EvalTokenResponse",
    "LoginRequest",
    "RegistrationRequest",
]
