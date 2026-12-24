from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models import Base
from app.models.user import diet_type_enum
from app.schemas.common import DietType

if TYPE_CHECKING:
    from app.models.catalogue import Dish, Restaurant
    from app.models.user import User


class Cart(Base):
    __tablename__ = "carts"
    __table_args__ = (
        CheckConstraint(
            "budget IS NULL OR budget > 0", name="ck_carts_budget_positive_if_present"
        ),
        CheckConstraint("cart_version >= 1", name="ck_carts_version_positive"),
        CheckConstraint(
            "budget_override_approved = false OR budget IS NOT NULL",
            name="ck_carts_budget_override_requires_budget",
        ),
        CheckConstraint(
            "max_eta_minutes IS NULL OR max_eta_minutes > 0",
            name="ck_carts_max_eta_positive_if_present",
        ),
        CheckConstraint(
            "min_spice_level IS NULL OR (min_spice_level >= 0 AND min_spice_level <= 5)",
            name="ck_carts_min_spice_range",
        ),
        CheckConstraint(
            "max_spice_level IS NULL OR (max_spice_level >= 0 AND max_spice_level <= 5)",
            name="ck_carts_max_spice_range",
        ),
        CheckConstraint(
            "min_spice_level IS NULL OR max_spice_level IS NULL OR "
            "min_spice_level <= max_spice_level",
            name="ck_carts_spice_bounds",
        ),
        UniqueConstraint("cart_id", "user_id", name="uq_carts_cart_id_user_id"),
    )

    cart_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.user_id"), nullable=False, unique=True
    )
    restaurant_id: Mapped[str | None] = mapped_column(
        String(4), ForeignKey("restaurants.restaurant_id"), nullable=True
    )
    cart_version: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default=text("1")
    )
    budget: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    budget_override_approved: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    diet: Mapped[DietType | None] = mapped_column(diet_type_enum(), nullable=True)
    allergens: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")
    )
    max_eta_minutes: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    min_spice_level: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    max_spice_level: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    cuisine: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()"), onupdate=func.now()
    )

    user: Mapped[User] = relationship(back_populates="cart")
    restaurant: Mapped[Restaurant | None] = relationship()
    items: Mapped[list[CartItem]] = relationship(
        back_populates="cart", cascade="all, delete-orphan"
    )


class CartItem(Base):
    __tablename__ = "cart_items"
    __table_args__ = (
        CheckConstraint(
            "quantity >= 1 AND quantity <= 99", name="ck_cart_items_quantity_range"
        ),
    )

    cart_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("carts.cart_id", ondelete="CASCADE"),
        primary_key=True,
    )
    dish_id: Mapped[str] = mapped_column(
        String(5), ForeignKey("dishes.dish_id"), primary_key=True
    )
    quantity: Mapped[int] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()"), onupdate=func.now()
    )

    cart: Mapped[Cart] = relationship(back_populates="items")
    dish: Mapped[Dish] = relationship()


__all__ = ["Cart", "CartItem"]
