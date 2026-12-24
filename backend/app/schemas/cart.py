from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field, StrictBool, StrictInt, StrictStr, model_validator

from app.schemas.common import CatalogueSchema, DietType


class CartConstraints(CatalogueSchema):
    budget: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    budget_override_approved: StrictBool = False
    diet: DietType | None = None
    allergens: list[StrictStr] = Field(default_factory=list)
    max_eta_minutes: StrictInt | None = Field(default=None, gt=0)
    min_spice_level: StrictInt | None = Field(default=None, ge=0, le=5)
    max_spice_level: StrictInt | None = Field(default=None, ge=0, le=5)
    cuisine: StrictStr | None = Field(default=None, min_length=1, max_length=64)

    @model_validator(mode="after")
    def validate_spice_bounds(self) -> CartConstraints:
        if (
            self.min_spice_level is not None
            and self.max_spice_level is not None
            and self.min_spice_level > self.max_spice_level
        ):
            raise ValueError("min_spice_level cannot exceed max_spice_level")
        if self.budget_override_approved and self.budget is None:
            raise ValueError("budget_override_approved requires budget")
        return self


CartOperation = Literal["add", "set", "remove", "replace", "constraints"]


class CartMutationRequest(CatalogueSchema):
    operation: CartOperation = "add"
    dish_id: StrictStr | None = Field(default=None, pattern=r"^D\d{4}$")
    quantity: StrictInt | None = None
    replace_dish_id: StrictStr | None = Field(default=None, pattern=r"^D\d{4}$")
    constraints: CartConstraints | None = None

    @model_validator(mode="after")
    def validate_operation_fields(self) -> CartMutationRequest:
        if self.operation == "add":
            if self.dish_id is None:
                raise ValueError("dish_id is required for add")
            if self.replace_dish_id is not None:
                raise ValueError("replace_dish_id is only valid for replace")
            if self.quantity is not None and not 1 <= self.quantity <= 99:
                raise ValueError("add quantity must be between 1 and 99")
        elif self.operation == "set":
            if self.dish_id is None or self.quantity is None:
                raise ValueError("dish_id and quantity are required for set")
            if not 0 <= self.quantity <= 99:
                raise ValueError("set quantity must be between 0 and 99")
            if self.replace_dish_id is not None:
                raise ValueError("replace_dish_id is only valid for replace")
        elif self.operation == "remove":
            if self.dish_id is None:
                raise ValueError("dish_id is required for remove")
            if self.quantity is not None or self.replace_dish_id is not None:
                raise ValueError("remove does not accept quantity or replace_dish_id")
        elif self.operation == "replace":
            if self.dish_id is None or self.replace_dish_id is None or self.quantity is None:
                raise ValueError("replace_dish_id, dish_id and quantity are required for replace")
            if self.dish_id == self.replace_dish_id:
                raise ValueError("replace_dish_id and dish_id must differ")
            if not 1 <= self.quantity <= 99:
                raise ValueError("replace quantity must be between 1 and 99")
        elif self.operation == "constraints":
            if self.constraints is None:
                raise ValueError("constraints are required for constraints operation")
            if (
                self.dish_id is not None
                or self.quantity is not None
                or self.replace_dish_id is not None
            ):
                raise ValueError("constraints operation does not accept dish fields")
        return self


class CartItemResponse(CatalogueSchema):
    dish_id: str = Field(pattern=r"^D\d{4}$")
    name: str = Field(min_length=1)
    quantity: int = Field(ge=1, le=99)
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    line_total: Decimal = Field(gt=0, max_digits=14, decimal_places=2)


class CartResponse(CatalogueSchema):
    cart_id: UUID
    user_id: UUID
    restaurant_id: str | None = Field(default=None, pattern=r"^R\d{3}$")
    cart_version: int = Field(ge=1)
    constraints: CartConstraints
    effective_budget: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    items: list[CartItemResponse]
    total: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    eta_minutes: int | None = Field(default=None, ge=0)
    violations: list[str]
    updated_at: datetime


__all__ = [
    "CartConstraints",
    "CartItemResponse",
    "CartMutationRequest",
    "CartResponse",
]
