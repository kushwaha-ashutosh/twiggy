from __future__ import annotations

from decimal import Decimal

from sqlalchemy import (
    ARRAY,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import ENUM as PGEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models import Base
from app.schemas.common import VegType


def veg_type_enum() -> PGEnum:
    return PGEnum(
        VegType,
        name="veg_type",
        create_type=False,
        values_callable=lambda enum: [item.value for item in enum],
    )


class Restaurant(Base):
    __tablename__ = "restaurants"
    __table_args__ = (
        CheckConstraint("restaurant_id ~ '^R[0-9]{3}$'", name="ck_restaurants_id_format"),
        CheckConstraint("length(btrim(name)) > 0", name="ck_restaurants_name_nonempty"),
        CheckConstraint(
            "city IN ('Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Pune', 'Chennai')",
            name="ck_restaurants_city_supported",
        ),
        CheckConstraint("length(btrim(cuisine)) > 0", name="ck_restaurants_cuisine_nonempty"),
        CheckConstraint("lat >= -90 AND lat <= 90", name="ck_restaurants_lat_range"),
        CheckConstraint("lng >= -180 AND lng <= 180", name="ck_restaurants_lng_range"),
        CheckConstraint("rating >= 0 AND rating <= 5", name="ck_restaurants_rating_range"),
        CheckConstraint(
            "open_hours ~ '^(0[0-9]|1[0-9]|2[0-3]):[0-5][0-9]-(0[0-9]|1[0-9]|2[0-3]):[0-5][0-9]$'",
            name="ck_restaurants_open_hours_format",
        ),
        CheckConstraint(
            "price_band >= 1 AND price_band <= 4", name="ck_restaurants_price_band_range"
        ),
        Index(
            "ix_restaurants_city_open_cuisine_rating",
            "city",
            "is_open",
            "cuisine",
            "rating",
        ),
    )

    restaurant_id: Mapped[str] = mapped_column(String(4), primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str] = mapped_column(String(32), nullable=False)
    cuisine: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    lat: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    lng: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    rating: Mapped[Decimal] = mapped_column(Numeric(2, 1), nullable=False)
    open_hours: Mapped[str] = mapped_column(String(11), nullable=False)
    is_open: Mapped[bool] = mapped_column(Boolean, nullable=False)
    price_band: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    dishes: Mapped[list[Dish]] = relationship(back_populates="restaurant")


class Dish(Base):
    __tablename__ = "dishes"
    __table_args__ = (
        CheckConstraint("dish_id ~ '^D[0-9]{4}$'", name="ck_dishes_id_format"),
        CheckConstraint("length(btrim(name)) > 0", name="ck_dishes_name_nonempty"),
        CheckConstraint("spice_level >= 0 AND spice_level <= 5", name="ck_dishes_spice_range"),
        CheckConstraint("price > 0", name="ck_dishes_price_positive"),
        CheckConstraint("prep_minutes > 0", name="ck_dishes_prep_positive"),
        CheckConstraint("rating >= 0 AND rating <= 5", name="ck_dishes_rating_range"),
        CheckConstraint(
            "jain_friendly = false OR veg_type = 'veg'",
            name="ck_dishes_jain_requires_veg",
        ),
        Index("ix_dishes_restaurant_veg_price", "restaurant_id", "veg_type", "price"),
    )

    dish_id: Mapped[str] = mapped_column(String(5), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(
        String(4), ForeignKey("restaurants.restaurant_id"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    veg_type: Mapped[VegType] = mapped_column(veg_type_enum(), nullable=False)
    jain_friendly: Mapped[bool] = mapped_column(Boolean, nullable=False)
    spice_level: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    allergens: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    prep_minutes: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    rating: Mapped[Decimal] = mapped_column(Numeric(2, 1), nullable=False)

    restaurant: Mapped[Restaurant] = relationship(back_populates="dishes")
