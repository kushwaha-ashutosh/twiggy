"""Add immutable checkout confirmations and order snapshots."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0004_confirmations_orders"
down_revision: Union[str, None] = "0003_cart_items"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


ORDER_STATUS = postgresql.ENUM(
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
    "CANCELLED",
    name="order_status",
    create_type=False,
)


def upgrade() -> None:
    op.create_unique_constraint("uq_carts_cart_id_user_id", "carts", ["cart_id", "user_id"])
    bind = op.get_bind()
    ORDER_STATUS.create(bind, checkfirst=True)

    op.create_table(
        "order_confirmations",
        sa.Column(
            "confirmation_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("cart_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("cart_version", sa.BigInteger(), nullable=False),
        sa.Column("profile_version", sa.BigInteger(), nullable=False),
        sa.Column("restaurant_id", sa.String(length=4), nullable=False),
        sa.Column("items", postgresql.JSONB(), nullable=False),
        sa.Column("budget", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("eta_minutes", sa.Integer(), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("city", sa.String(length=32), nullable=False),
        sa.Column("lat", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("lng", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("is_estimated", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("standard_approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("high_value_approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("cart_version >= 1", name="ck_order_confirmations_cart_version"),
        sa.CheckConstraint("profile_version >= 1", name="ck_order_confirmations_profile_version"),
        sa.CheckConstraint("budget > 0", name="ck_order_confirmations_budget_positive"),
        sa.CheckConstraint("total > 0 AND total <= budget", name="ck_order_confirmations_total_bounds"),
        sa.CheckConstraint("eta_minutes > 0", name="ck_order_confirmations_eta_positive"),
        sa.CheckConstraint("length(btrim(address)) > 0", name="ck_order_confirmations_address_nonempty"),
        sa.CheckConstraint(
            "city IN ('Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Pune', 'Chennai')",
            name="ck_order_confirmations_city_supported",
        ),
        sa.CheckConstraint("lat >= -90 AND lat <= 90", name="ck_order_confirmations_lat_range"),
        sa.CheckConstraint("lng >= -180 AND lng <= 180", name="ck_order_confirmations_lng_range"),
        sa.CheckConstraint(
            "jsonb_typeof(items) = 'array' AND jsonb_array_length(items) > 0",
            name="ck_order_confirmations_items_nonempty",
        ),
        sa.CheckConstraint("expires_at > created_at", name="ck_order_confirmations_expiry_after_create"),
        sa.CheckConstraint(
            "NOT (consumed_at IS NOT NULL AND invalidated_at IS NOT NULL)",
            name="ck_order_confirmations_terminal_exclusive",
        ),
        sa.CheckConstraint(
            "standard_approved_at IS NULL OR standard_approved_at >= created_at",
            name="ck_order_confirmations_standard_approval_time",
        ),
        sa.CheckConstraint(
            "high_value_approved_at IS NULL OR (standard_approved_at IS NOT NULL AND total > 2000)",
            name="ck_order_confirmations_high_value_approval_policy",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"]),
        sa.ForeignKeyConstraint(
            ["cart_id", "user_id"], ["carts.cart_id", "carts.user_id"], name="fk_order_confirmations_cart_user"
        ),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurants.restaurant_id"]),
        sa.PrimaryKeyConstraint("confirmation_id"),
        sa.UniqueConstraint("confirmation_id", "user_id", name="uq_order_confirmations_id_user"),
    )
    op.create_index(
        "ix_order_confirmations_user_created",
        "order_confirmations",
        ["user_id", "created_at"],
    )
    op.create_index(
        "ix_order_confirmations_cart_expires",
        "order_confirmations",
        ["cart_id", "expires_at"],
    )
    op.create_index(
        "uq_order_confirmations_active_cart",
        "order_confirmations",
        ["cart_id"],
        unique=True,
        postgresql_where=sa.text("consumed_at IS NULL AND invalidated_at IS NULL"),
    )

    op.create_table(
        "orders",
        sa.Column(
            "order_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("confirmation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("restaurant_id", sa.String(length=4), nullable=False),
        sa.Column("status", ORDER_STATUS, server_default="PLACED", nullable=False),
        sa.Column("budget", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("eta_minutes", sa.Integer(), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("city", sa.String(length=32), nullable=False),
        sa.Column("lat", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("lng", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("is_estimated", sa.Boolean(), nullable=False),
        sa.Column("placed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("preparing_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("out_for_delivery_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("budget > 0", name="ck_orders_budget_positive"),
        sa.CheckConstraint("total > 0 AND total <= budget", name="ck_orders_total_bounds"),
        sa.CheckConstraint("eta_minutes > 0", name="ck_orders_eta_positive"),
        sa.CheckConstraint("length(btrim(address)) > 0", name="ck_orders_address_nonempty"),
        sa.CheckConstraint(
            "city IN ('Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Pune', 'Chennai')",
            name="ck_orders_city_supported",
        ),
        sa.CheckConstraint("lat >= -90 AND lat <= 90", name="ck_orders_lat_range"),
        sa.CheckConstraint("lng >= -180 AND lng <= 180", name="ck_orders_lng_range"),
        sa.CheckConstraint("accepted_at IS NULL OR accepted_at >= placed_at", name="ck_orders_accepted_time"),
        sa.CheckConstraint(
            "preparing_at IS NULL OR (accepted_at IS NOT NULL AND preparing_at >= accepted_at)",
            name="ck_orders_preparing_time",
        ),
        sa.CheckConstraint(
            "out_for_delivery_at IS NULL OR (preparing_at IS NOT NULL AND out_for_delivery_at >= preparing_at)",
            name="ck_orders_dispatch_time",
        ),
        sa.CheckConstraint(
            "delivered_at IS NULL OR (out_for_delivery_at IS NOT NULL AND delivered_at >= out_for_delivery_at)",
            name="ck_orders_delivery_time",
        ),
        sa.CheckConstraint("cancelled_at IS NULL OR cancelled_at >= placed_at", name="ck_orders_cancel_time"),
        sa.CheckConstraint(
            "NOT (delivered_at IS NOT NULL AND cancelled_at IS NOT NULL)",
            name="ck_orders_delivered_cancelled_exclusive",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"]),
        sa.ForeignKeyConstraint(["confirmation_id"], ["order_confirmations.confirmation_id"]),
        sa.ForeignKeyConstraint(
            ["confirmation_id", "user_id"],
            ["order_confirmations.confirmation_id", "order_confirmations.user_id"],
            name="fk_orders_confirmation_user",
        ),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurants.restaurant_id"]),
        sa.PrimaryKeyConstraint("order_id"),
        sa.UniqueConstraint("confirmation_id", name="uq_orders_confirmation_id"),
    )
    op.create_index("ix_orders_user_placed", "orders", ["user_id", "placed_at"])
    op.create_index("ix_orders_status_placed", "orders", ["status", "placed_at"])

    op.create_table(
        "order_items",
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dish_id", sa.String(length=5), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.CheckConstraint("length(btrim(name)) > 0", name="ck_order_items_name_nonempty"),
        sa.CheckConstraint("quantity >= 1 AND quantity <= 99", name="ck_order_items_quantity_range"),
        sa.CheckConstraint("price > 0", name="ck_order_items_price_positive"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.order_id"]),
        sa.ForeignKeyConstraint(["dish_id"], ["dishes.dish_id"]),
        sa.PrimaryKeyConstraint("order_id", "dish_id"),
    )


def downgrade() -> None:
    op.drop_table("order_items")
    op.drop_index("ix_orders_status_placed", table_name="orders")
    op.drop_index("ix_orders_user_placed", table_name="orders")
    op.drop_table("orders")
    op.drop_index("uq_order_confirmations_active_cart", table_name="order_confirmations")
    op.drop_index("ix_order_confirmations_cart_expires", table_name="order_confirmations")
    op.drop_index("ix_order_confirmations_user_created", table_name="order_confirmations")
    op.drop_table("order_confirmations")
    bind = op.get_bind()
    ORDER_STATUS.drop(bind, checkfirst=True)
    op.drop_constraint("uq_carts_cart_id_user_id", "carts", type_="unique")
