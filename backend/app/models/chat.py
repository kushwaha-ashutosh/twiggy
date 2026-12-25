from __future__ import annotations

from datetime import datetime
from enum import Enum
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import ENUM as PGEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models import Base
from app.models.order import OrderConfirmation
from app.models.user import User


class ApprovalStage(str, Enum):
    NONE = "NONE"
    AWAITING_BUDGET_APPROVAL = "AWAITING_BUDGET_APPROVAL"
    AWAITING_ORDER_APPROVAL = "AWAITING_ORDER_APPROVAL"
    AWAITING_HIGH_VALUE_APPROVAL = "AWAITING_HIGH_VALUE_APPROVAL"


class ChatRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"


def approval_stage_enum() -> PGEnum:
    return PGEnum(
        ApprovalStage,
        name="approval_stage",
        create_type=False,
        values_callable=lambda enum: [item.value for item in enum],
    )


def chat_role_enum() -> PGEnum:
    return PGEnum(
        ChatRole,
        name="chat_role",
        create_type=False,
        values_callable=lambda enum: [item.value for item in enum],
    )


class ChatSession(Base):
    __tablename__ = "chat_sessions"
    __table_args__ = (
        CheckConstraint(
            "pending_budget IS NULL OR pending_budget > 0",
            name="ck_chat_sessions_pending_budget",
        ),
        CheckConstraint(
            "approval_stage != 'AWAITING_ORDER_APPROVAL' OR pending_confirmation_id IS NOT NULL",
            name="ck_chat_sessions_order_confirmation_required",
        ),
        CheckConstraint(
            "approval_stage != 'AWAITING_HIGH_VALUE_APPROVAL' OR "
            "pending_confirmation_id IS NOT NULL",
            name="ck_chat_sessions_high_value_confirmation_required",
        ),
        CheckConstraint(
            "approval_stage != 'AWAITING_BUDGET_APPROVAL' OR "
            "(pending_budget IS NOT NULL AND pending_action IS NOT NULL)",
            name="ck_chat_sessions_budget_pending_data",
        ),
        CheckConstraint(
            "approval_stage != 'NONE' OR "
            "(pending_confirmation_id IS NULL AND pending_budget IS NULL "
            "AND pending_action IS NULL)",
            name="ck_chat_sessions_none_clears_pending",
        ),
        ForeignKeyConstraint(
            ["pending_confirmation_id", "user_id"],
            ["order_confirmations.confirmation_id", "order_confirmations.user_id"],
            name="fk_chat_sessions_pending_confirmation_user",
        ),
        Index("ix_chat_sessions_user_updated", "user_id", "updated_at"),
    )

    session_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.user_id"), nullable=False
    )
    approval_stage: Mapped[ApprovalStage] = mapped_column(
        approval_stage_enum(), nullable=False, server_default=ApprovalStage.NONE.value
    )
    pending_confirmation_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    pending_budget: Mapped[object | None] = mapped_column(Numeric(12, 2), nullable=True)
    pending_action: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    user: Mapped[User] = relationship()
    pending_confirmation: Mapped[OrderConfirmation | None] = relationship(
        foreign_keys=[pending_confirmation_id],
        primaryjoin=(
            "and_(ChatSession.pending_confirmation_id == OrderConfirmation.confirmation_id, "
            "ChatSession.user_id == OrderConfirmation.user_id)"
        ),
        viewonly=True,
    )
    messages: Mapped[list[ChatMessage]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="ChatMessage.created_at"
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        Index("ix_chat_messages_session_created", "session_id", "created_at", "message_id"),
    )

    message_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    session_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("chat_sessions.session_id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[ChatRole] = mapped_column(chat_role_enum(), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    tool_calls: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    session: Mapped[ChatSession] = relationship(back_populates="messages")


class ChatTurnLease(Base):
    """Short-lived cross-worker lease for one user's active conversation turn."""

    __tablename__ = "chat_turn_leases"
    __table_args__ = (
        CheckConstraint(
            "expires_at > acquired_at",
            name="ck_chat_turn_leases_expiry_after_acquired",
        ),
        Index("ix_chat_turn_leases_expires_at", "expires_at"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    lease_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        nullable=False,
        server_default=text("gen_random_uuid()"),
    )
    acquired_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


__all__ = [
    "ApprovalStage",
    "ChatMessage",
    "ChatRole",
    "ChatSession",
    "ChatTurnLease",
    "approval_stage_enum",
    "chat_role_enum",
]
