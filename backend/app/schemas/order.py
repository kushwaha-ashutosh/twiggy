from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID

from pydantic import Field, StrictBool, StrictInt

from app.schemas.common import CatalogueSchema, City


class OrderStatus(str, Enum):
    PLACED = "PLACED"
    ACCEPTED = "ACCEPTED"
    PREPARING = "PREPARING"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


class OrderItemSnapshot(CatalogueSchema):
    dish_id: str = Field(pattern=r"^D\d{4}$")
    name: str = Field(min_length=1)
    quantity: StrictInt = Field(ge=1, le=99)
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class PreviewResponse(CatalogueSchema):
    confirmation_id: UUID
    cart_id: UUID
    cart_version: int = Field(ge=1)
    profile_version: int = Field(ge=1)
    restaurant_id: str = Field(pattern=r"^R\d{3}$")
    items: list[OrderItemSnapshot] = Field(min_length=1)
    budget: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    total: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    eta_minutes: int = Field(gt=0)
    address: str = Field(min_length=1)
    city: City
    lat: Decimal = Field(max_digits=9, decimal_places=6, ge=-90, le=90)
    lng: Decimal = Field(max_digits=9, decimal_places=6, ge=-180, le=180)
    is_estimated: bool
    created_at: datetime
    expires_at: datetime
    high_value_required: bool


class PlaceOrderRequest(CatalogueSchema):
    confirmation_id: UUID
    high_value_approved: StrictBool = False


class OrderResponse(CatalogueSchema):
    order_id: UUID
    user_id: UUID
    confirmation_id: UUID
    restaurant_id: str = Field(pattern=r"^R\d{3}$")
    status: OrderStatus
    budget: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    total: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    eta_minutes: int = Field(gt=0)
    address: str = Field(min_length=1)
    city: City
    lat: Decimal = Field(max_digits=9, decimal_places=6, ge=-90, le=90)
    lng: Decimal = Field(max_digits=9, decimal_places=6, ge=-180, le=180)
    is_estimated: bool
    items: list[OrderItemSnapshot] = Field(min_length=1)
    placed_at: datetime
    accepted_at: datetime | None = None
    preparing_at: datetime | None = None
    out_for_delivery_at: datetime | None = None
    delivered_at: datetime | None = None
    cancelled_at: datetime | None = None


class OrderListResponse(CatalogueSchema):
    orders: list[OrderResponse]


__all__ = [
    "OrderItemSnapshot",
    "OrderListResponse",
    "OrderResponse",
    "OrderStatus",
    "PlaceOrderRequest",
    "PreviewResponse",
]
