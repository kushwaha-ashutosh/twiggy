from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import ENUM as PGEnum
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models import Base
from app.schemas.common import DietType


def diet_type_enum() -> PGEnum:
    return PGEnum(
        DietType,
        name="diet_type",
        create_type=False,
        values_callable=lambda enum: [item.value for item in enum],
    )


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "(is_eval AND password_hash IS NULL) OR "
            "(NOT is_eval AND password_hash IS NOT NULL)",
            name="ck_users_eval_password_policy",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    email: Mapped[str] = mapped_column(String(254), nullable=False, unique=True)
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_eval: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    profile: Mapped[Profile] = relationship(back_populates="user", uselist=False)
    cart: Mapped[Cart] = relationship(back_populates="user", uselist=False)


class Profile(Base):
    __tablename__ = "profiles"
    __table_args__ = (
        CheckConstraint("length(btrim(address)) > 0", name="ck_profiles_address_nonempty"),
        CheckConstraint(
            "city IN ('Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Pune', 'Chennai')",
            name="ck_profiles_city_supported",
        ),
        CheckConstraint("lat >= -90 AND lat <= 90", name="ck_profiles_lat_range"),
        CheckConstraint("lng >= -180 AND lng <= 180", name="ck_profiles_lng_range"),
        CheckConstraint("budget > 0", name="ck_profiles_budget_positive"),
        CheckConstraint("profile_version >= 1", name="ck_profiles_version_positive"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.user_id"), primary_key=True
    )
    address: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str] = mapped_column(String(32), nullable=False)
    lat: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    lng: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    is_estimated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    diet: Mapped[DietType] = mapped_column(diet_type_enum(), nullable=False)
    allergens: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")
    )
    budget: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    profile_version: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default=text("1")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    user: Mapped[User] = relationship(back_populates="profile")


from app.models.cart import Cart  # noqa: E402

__all__ = ["Profile", "User", "diet_type_enum"]
