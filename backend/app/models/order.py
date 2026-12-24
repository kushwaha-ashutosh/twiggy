from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ENUM as PGEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models import Base

if TYPE_CHECKING:
    from app.models.cart import Cart
    from app.models.catalogue import Dish, Restaurant
    from app.models.user import User


class OrderStatus(str):
    PLACED = "PLACED"
    ACCEPTED = "ACCEPTED"
    PREPARING = "PREPARING"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


def order_status_enum() -> PGEnum:
    return PGEnum(
        OrderStatus.PLACED,
        OrderStatus.ACCEPTED,
        OrderStatus.PREPARING,
        OrderStatus.OUT_FOR_DELIVERY,
        OrderStatus.DELIVERED,
        OrderStatus.CANCELLED,
        name="order_status",
        create_type=False,
    )


class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"
    __table_args__ = (
        CheckConstraint("cart_version >= 1", name="ck_order_confirmations_cart_version"),
        CheckConstraint("profile_version >= 1", name="ck_order_confirmations_profile_version"),
        CheckConstraint("budget > 0", name="ck_order_confirmations_budget_positive"),
        CheckConstraint(
            "total > 0 AND total <= budget", name="ck_order_confirmations_total_bounds"
        ),
        CheckConstraint("eta_minutes > 0", name="ck_order_confirmations_eta_positive"),
        CheckConstraint(
            "length(btrim(address)) > 0", name="ck_order_confirmations_address_nonempty"
        ),
        CheckConstraint(
            "city IN ('Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Pune', 'Chennai')",
            name="ck_order_confirmations_city_supported",
        ),
        CheckConstraint("lat >= -90 AND lat <= 90", name="ck_order_confirmations_lat_range"),
        CheckConstraint("lng >= -180 AND lng <= 180", name="ck_order_confirmations_lng_range"),
        CheckConstraint(
            "jsonb_typeof(items) = 'array' AND jsonb_array_length(items) > 0",
            name="ck_order_confirmations_items_nonempty",
        ),
        CheckConstraint(
            "expires_at > created_at", name="ck_order_confirmations_expiry_after_create"
        ),
        CheckConstraint(
            "NOT (consumed_at IS NOT NULL AND invalidated_at IS NOT NULL)",
            name="ck_order_confirmations_terminal_exclusive",
        ),
        CheckConstraint(
            "standard_approved_at IS NULL OR standard_approved_at >= created_at",
            name="ck_order_confirmations_standard_approval_time",
        ),
        CheckConstraint(
            "high_value_approved_at IS NULL OR (standard_approved_at IS NOT NULL AND total > 2000)",
            name="ck_order_confirmations_high_value_approval_policy",
        ),
        ForeignKeyConstraint(
            ["cart_id", "user_id"],
            ["carts.cart_id", "carts.user_id"],
            name="fk_order_confirmations_cart_user",
        ),
        Index("ix_order_confirmations_user_created", "user_id", "created_at"),
        Index("ix_order_confirmations_cart_expires", "cart_id", "expires_at"),
        Index(
            "uq_order_confirmations_active_cart",
            "cart_id",
            unique=True,
            postgresql_where=text("consumed_at IS NULL AND invalidated_at IS NULL"),
        ),
        UniqueConstraint("confirmation_id", "user_id", name="uq_order_confirmations_id_user"),
    )

    confirmation_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.user_id"), nullable=False
    )
    cart_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    cart_version: Mapped[int] = mapped_column(BigInteger, nullable=False)
    profile_version: Mapped[int] = mapped_column(BigInteger, nullable=False)
    restaurant_id: Mapped[str] = mapped_column(
        String(4), ForeignKey("restaurants.restaurant_id"), nullable=False
    )
    items: Mapped[list[dict[str, object]]] = mapped_column(JSONB, nullable=False)
    budget: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    eta_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str] = mapped_column(String(32), nullable=False)
    lat: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    lng: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    is_estimated: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    standard_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    high_value_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    invalidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship()
    cart: Mapped[Cart] = relationship(
        primaryjoin=(
            "and_(OrderConfirmation.cart_id == Cart.cart_id, "
            "OrderConfirmation.user_id == Cart.user_id)"
        ),
        foreign_keys="[OrderConfirmation.cart_id, OrderConfirmation.user_id]",
        overlaps="user",
    )
    restaurant: Mapped[Restaurant] = relationship()
    order: Mapped[Order | None] = relationship(
        back_populates="confirmation",
        uselist=False,
        foreign_keys="Order.confirmation_id",
    )


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("budget > 0", name="ck_orders_budget_positive"),
        CheckConstraint("total > 0 AND total <= budget", name="ck_orders_total_bounds"),
        CheckConstraint("eta_minutes > 0", name="ck_orders_eta_positive"),
        CheckConstraint("length(btrim(address)) > 0", name="ck_orders_address_nonempty"),
        CheckConstraint(
            "city IN ('Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Pune', 'Chennai')",
            name="ck_orders_city_supported",
        ),
        CheckConstraint("lat >= -90 AND lat <= 90", name="ck_orders_lat_range"),
        CheckConstraint("lng >= -180 AND lng <= 180", name="ck_orders_lng_range"),
        CheckConstraint(
            "accepted_at IS NULL OR accepted_at >= placed_at", name="ck_orders_accepted_time"
        ),
        CheckConstraint(
            "preparing_at IS NULL OR (accepted_at IS NOT NULL AND preparing_at >= accepted_at)",
            name="ck_orders_preparing_time",
        ),
        CheckConstraint(
            "out_for_delivery_at IS NULL OR (preparing_at IS NOT NULL AND "
            "out_for_delivery_at >= preparing_at)",
            name="ck_orders_dispatch_time",
        ),
        CheckConstraint(
            "delivered_at IS NULL OR (out_for_delivery_at IS NOT NULL AND "
            "delivered_at >= out_for_delivery_at)",
            name="ck_orders_delivery_time",
        ),
        CheckConstraint(
            "cancelled_at IS NULL OR cancelled_at >= placed_at", name="ck_orders_cancel_time"
        ),
        CheckConstraint(
            "NOT (delivered_at IS NOT NULL AND cancelled_at IS NOT NULL)",
            name="ck_orders_delivered_cancelled_exclusive",
        ),
        ForeignKeyConstraint(
            ["confirmation_id", "user_id"],
            ["order_confirmations.confirmation_id", "order_confirmations.user_id"],
            name="fk_orders_confirmation_user",
        ),
        Index("ix_orders_user_placed", "user_id", "placed_at"),
        Index("ix_orders_status_placed", "status", "placed_at"),
    )

    order_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.user_id"), nullable=False
    )
    confirmation_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("order_confirmations.confirmation_id"),
        nullable=False,
        unique=True,
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(4), ForeignKey("restaurants.restaurant_id"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        order_status_enum(), nullable=False, server_default="PLACED"
    )
    budget: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    eta_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str] = mapped_column(String(32), nullable=False)
    lat: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    lng: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    is_estimated: Mapped[bool] = mapped_column(Boolean, nullable=False)
    placed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    preparing_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    out_for_delivery_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship()
    confirmation: Mapped[OrderConfirmation] = relationship(
        back_populates="order", foreign_keys="Order.confirmation_id"
    )
    restaurant: Mapped[Restaurant] = relationship()
    items: Mapped[list[OrderItem]] = relationship(back_populates="order")


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("length(btrim(name)) > 0", name="ck_order_items_name_nonempty"),
        CheckConstraint("quantity >= 1 AND quantity <= 99", name="ck_order_items_quantity_range"),
        CheckConstraint("price > 0", name="ck_order_items_price_positive"),
        ForeignKeyConstraint(["order_id"], ["orders.order_id"]),
    )

    order_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    dish_id: Mapped[str] = mapped_column(String(5), ForeignKey("dishes.dish_id"), primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    order: Mapped[Order] = relationship(back_populates="items")
    dish: Mapped[Dish] = relationship()


__all__ = ["Order", "OrderConfirmation", "OrderItem", "OrderStatus", "order_status_enum"]
