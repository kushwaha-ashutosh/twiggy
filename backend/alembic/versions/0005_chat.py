"""Add isolated conversational sessions and sanitized messages."""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0005_chat"
down_revision: Union[str, None] = "0004_confirmations_orders"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


APPROVAL_STAGE = postgresql.ENUM(
    "NONE",
    "AWAITING_BUDGET_APPROVAL",
    "AWAITING_ORDER_APPROVAL",
    "AWAITING_HIGH_VALUE_APPROVAL",
    name="approval_stage",
    create_type=False,
)
CHAT_ROLE = postgresql.ENUM("user", "assistant", name="chat_role", create_type=False)


def upgrade() -> None:
    bind = op.get_bind()
    APPROVAL_STAGE.create(bind, checkfirst=True)
    CHAT_ROLE.create(bind, checkfirst=True)

    op.create_table(
        "chat_sessions",
        sa.Column(
            "session_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("approval_stage", APPROVAL_STAGE, server_default="NONE", nullable=False),
        sa.Column("pending_confirmation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("pending_budget", sa.Numeric(12, 2), nullable=True),
        sa.Column("pending_action", postgresql.JSONB(), nullable=True),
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
            "pending_budget IS NULL OR pending_budget > 0",
            name="ck_chat_sessions_pending_budget",
        ),
        sa.CheckConstraint(
            "approval_stage != 'AWAITING_ORDER_APPROVAL' OR pending_confirmation_id IS NOT NULL",
            name="ck_chat_sessions_order_confirmation_required",
        ),
        sa.CheckConstraint(
            "approval_stage != 'AWAITING_HIGH_VALUE_APPROVAL' OR "
            "pending_confirmation_id IS NOT NULL",
            name="ck_chat_sessions_high_value_confirmation_required",
        ),
        sa.CheckConstraint(
            "approval_stage != 'AWAITING_BUDGET_APPROVAL' OR "
            "(pending_budget IS NOT NULL AND pending_action IS NOT NULL)",
            name="ck_chat_sessions_budget_pending_data",
        ),
        sa.CheckConstraint(
            "approval_stage != 'NONE' OR "
            "(pending_confirmation_id IS NULL AND pending_budget IS NULL "
            "AND pending_action IS NULL)",
            name="ck_chat_sessions_none_clears_pending",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"]),
        sa.ForeignKeyConstraint(
            ["pending_confirmation_id", "user_id"],
            ["order_confirmations.confirmation_id", "order_confirmations.user_id"],
            name="fk_chat_sessions_pending_confirmation_user",
        ),
        sa.PrimaryKeyConstraint("session_id"),
    )
    op.create_index("ix_chat_sessions_user_updated", "chat_sessions", ["user_id", "updated_at"])

    op.create_table(
        "chat_messages",
        sa.Column(
            "message_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", CHAT_ROLE, nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "tool_calls", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["session_id"], ["chat_sessions.session_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("message_id"),
    )
    op.create_index(
        "ix_chat_messages_session_created",
        "chat_messages",
        ["session_id", "created_at", "message_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_chat_messages_session_created", table_name="chat_messages")
    op.drop_table("chat_messages")
    op.drop_index("ix_chat_sessions_user_updated", table_name="chat_sessions")
    op.drop_table("chat_sessions")
    bind = op.get_bind()
    CHAT_ROLE.drop(bind, checkfirst=True)
    APPROVAL_STAGE.drop(bind, checkfirst=True)
