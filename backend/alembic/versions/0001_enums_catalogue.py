"""Create catalogue enums, restaurants and dishes.

Revision ID: 0001_enums_catalogue
Revises: 0000_slice0_baseline
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0001_enums_catalogue"
down_revision: Union[str, None] = "0000_slice0_baseline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


SUPPORTED_CITIES = "'Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Pune', 'Chennai'"


def upgrade() -> None:
    bind = op.get_bind()
    postgresql.ENUM(
        "veg", "jain", "eggetarian", "nonveg", name="diet_type"
    ).create(bind, checkfirst=True)
    postgresql.ENUM("veg", "egg", "nonveg", name="veg_type").create(bind, checkfirst=True)

    op.create_table(
        "restaurants",
        sa.Column("restaurant_id", sa.String(length=4), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("city", sa.String(length=32), nullable=False),
        sa.Column("cuisine", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.Column("lat", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("lng", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("rating", sa.Numeric(precision=2, scale=1), nullable=False),
        sa.Column("open_hours", sa.String(length=11), nullable=False),
        sa.Column("is_open", sa.Boolean(), nullable=False),
        sa.Column("price_band", sa.SmallInteger(), nullable=False),
        sa.CheckConstraint("restaurant_id ~ '^R[0-9]{3}$'", name="ck_restaurants_id_format"),
        sa.CheckConstraint("length(btrim(name)) > 0", name="ck_restaurants_name_nonempty"),
        sa.CheckConstraint(
            f"city IN ({SUPPORTED_CITIES})", name="ck_restaurants_city_supported"
        ),
        sa.CheckConstraint("length(btrim(cuisine)) > 0", name="ck_restaurants_cuisine_nonempty"),
        sa.CheckConstraint("lat >= -90 AND lat <= 90", name="ck_restaurants_lat_range"),
        sa.CheckConstraint("lng >= -180 AND lng <= 180", name="ck_restaurants_lng_range"),
        sa.CheckConstraint("rating >= 0 AND rating <= 5", name="ck_restaurants_rating_range"),
        sa.CheckConstraint(
            "open_hours ~ '^(0[0-9]|1[0-9]|2[0-3]):[0-5][0-9]-(0[0-9]|1[0-9]|2[0-3]):[0-5][0-9]$'",
            name="ck_restaurants_open_hours_format",
        ),
        sa.CheckConstraint(
            "price_band >= 1 AND price_band <= 4", name="ck_restaurants_price_band_range"
        ),
        sa.PrimaryKeyConstraint("restaurant_id"),
    )
    op.create_index(
        "ix_restaurants_city_open_cuisine_rating",
        "restaurants",
        ["city", "is_open", "cuisine", "rating"],
        unique=False,
    )

    op.create_table(
        "dishes",
        sa.Column("dish_id", sa.String(length=5), nullable=False),
        sa.Column("restaurant_id", sa.String(length=4), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column(
            "veg_type",
            postgresql.ENUM("veg", "egg", "nonveg", name="veg_type", create_type=False),
            nullable=False,
        ),
        sa.Column("jain_friendly", sa.Boolean(), nullable=False),
        sa.Column("spice_level", sa.SmallInteger(), nullable=False),
        sa.Column("allergens", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("prep_minutes", sa.SmallInteger(), nullable=False),
        sa.Column("rating", sa.Numeric(precision=2, scale=1), nullable=False),
        sa.CheckConstraint("dish_id ~ '^D[0-9]{4}$'", name="ck_dishes_id_format"),
        sa.CheckConstraint("length(btrim(name)) > 0", name="ck_dishes_name_nonempty"),
        sa.CheckConstraint("spice_level >= 0 AND spice_level <= 5", name="ck_dishes_spice_range"),
        sa.CheckConstraint("price > 0", name="ck_dishes_price_positive"),
        sa.CheckConstraint("prep_minutes > 0", name="ck_dishes_prep_positive"),
        sa.CheckConstraint("rating >= 0 AND rating <= 5", name="ck_dishes_rating_range"),
        sa.CheckConstraint(
            "jain_friendly = false OR veg_type = 'veg'",
            name="ck_dishes_jain_requires_veg",
        ),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurants.restaurant_id"]),
        sa.PrimaryKeyConstraint("dish_id"),
    )
    op.create_index(
        "ix_dishes_restaurant_veg_price",
        "dishes",
        ["restaurant_id", "veg_type", "price"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_dishes_restaurant_veg_price", table_name="dishes")
    op.drop_table("dishes")
    op.drop_index("ix_restaurants_city_open_cuisine_rating", table_name="restaurants")
    op.drop_table("restaurants")
    bind = op.get_bind()
    postgresql.ENUM("veg", "egg", "nonveg", name="veg_type").drop(bind, checkfirst=True)
    postgresql.ENUM(
        "veg", "jain", "eggetarian", "nonveg", name="diet_type"
    ).drop(bind, checkfirst=True)
