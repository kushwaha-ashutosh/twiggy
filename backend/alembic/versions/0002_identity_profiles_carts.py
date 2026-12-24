"""Create users, profiles and one empty cart per user."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0002_identity_profiles_carts"
down_revision: Union[str, None] = "0001_enums_catalogue"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


DIET_TYPE = postgresql.ENUM(
    "veg", "jain", "eggetarian", "nonveg", name="diet_type", create_type=False
)


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=True),
        sa.Column("is_eval", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(is_eval AND password_hash IS NULL) OR "
            "(NOT is_eval AND password_hash IS NOT NULL)",
            name="ck_users_eval_password_policy",
        ),
        sa.PrimaryKeyConstraint("user_id"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )

    op.create_table(
        "profiles",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("city", sa.String(length=32), nullable=False),
        sa.Column("lat", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("lng", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("is_estimated", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("diet", DIET_TYPE, nullable=False),
        sa.Column(
            "allergens",
            postgresql.ARRAY(sa.Text()),
            server_default=sa.text("'{}'::text[]"),
            nullable=False,
        ),
        sa.Column("budget", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("profile_version", sa.BigInteger(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("length(btrim(address)) > 0", name="ck_profiles_address_nonempty"),
        sa.CheckConstraint(
            "city IN ('Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Pune', 'Chennai')",
            name="ck_profiles_city_supported",
        ),
        sa.CheckConstraint("lat >= -90 AND lat <= 90", name="ck_profiles_lat_range"),
        sa.CheckConstraint("lng >= -180 AND lng <= 180", name="ck_profiles_lng_range"),
        sa.CheckConstraint("budget > 0", name="ck_profiles_budget_positive"),
        sa.CheckConstraint("profile_version >= 1", name="ck_profiles_version_positive"),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"]),
        sa.PrimaryKeyConstraint("user_id"),
    )

    op.create_table(
        "carts",
        sa.Column(
            "cart_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("restaurant_id", sa.String(length=4), nullable=True),
        sa.Column("cart_version", sa.BigInteger(), server_default=sa.text("1"), nullable=False),
        sa.Column("budget", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column(
            "budget_override_approved", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("diet", DIET_TYPE, nullable=True),
        sa.Column(
            "allergens",
            postgresql.ARRAY(sa.Text()),
            server_default=sa.text("'{}'::text[]"),
            nullable=False,
        ),
        sa.Column("max_eta_minutes", sa.SmallInteger(), nullable=True),
        sa.Column("min_spice_level", sa.SmallInteger(), nullable=True),
        sa.Column("max_spice_level", sa.SmallInteger(), nullable=True),
        sa.Column("cuisine", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "budget IS NULL OR budget > 0", name="ck_carts_budget_positive_if_present"
        ),
        sa.CheckConstraint("cart_version >= 1", name="ck_carts_version_positive"),
        sa.CheckConstraint(
            "budget_override_approved = false OR budget IS NOT NULL",
            name="ck_carts_budget_override_requires_budget",
        ),
        sa.CheckConstraint(
            "max_eta_minutes IS NULL OR max_eta_minutes > 0",
            name="ck_carts_max_eta_positive_if_present",
        ),
        sa.CheckConstraint(
            "min_spice_level IS NULL OR (min_spice_level >= 0 AND min_spice_level <= 5)",
            name="ck_carts_min_spice_range",
        ),
        sa.CheckConstraint(
            "max_spice_level IS NULL OR (max_spice_level >= 0 AND max_spice_level <= 5)",
            name="ck_carts_max_spice_range",
        ),
        sa.CheckConstraint(
            "min_spice_level IS NULL OR max_spice_level IS NULL OR "
            "min_spice_level <= max_spice_level",
            name="ck_carts_spice_bounds",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"]),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurants.restaurant_id"]),
        sa.PrimaryKeyConstraint("cart_id"),
        sa.UniqueConstraint("user_id", name="uq_carts_user_id"),
    )


def downgrade() -> None:
    op.drop_table("carts")
    op.drop_table("profiles")
    op.drop_table("users")
