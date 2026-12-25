from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import ApprovalStage, ChatMessage, ChatRole, ChatSession


async def create_session(session: AsyncSession, user_id: UUID) -> ChatSession:
    chat_session = ChatSession(session_id=uuid4(), user_id=user_id)
    session.add(chat_session)
    await session.flush()
    await session.refresh(chat_session)
    return chat_session


async def get_owned_session(
    session: AsyncSession, user_id: UUID, session_id: UUID, *, for_update: bool = False
) -> ChatSession | None:
    statement = select(ChatSession).where(
        ChatSession.session_id == session_id, ChatSession.user_id == user_id
    )
    if for_update:
        statement = statement.with_for_update()
    return await session.scalar(statement)


async def list_owned_sessions(
    session: AsyncSession, user_id: UUID, *, limit: int, offset: int
) -> list[ChatSession]:
    statement = (
        select(ChatSession)
        .where(ChatSession.user_id == user_id)
        .order_by(ChatSession.updated_at.desc(), ChatSession.session_id)
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(statement)).all())


async def list_messages(
    session: AsyncSession, session_id: UUID, *, limit: int, offset: int
) -> list[ChatMessage]:
    statement = (
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at, ChatMessage.message_id)
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(statement)).all())


async def add_message(
    session: AsyncSession,
    session_id: UUID,
    role: ChatRole,
    content: str,
    tool_calls: list[dict[str, object]] | None = None,
) -> ChatMessage:
    message = ChatMessage(
        message_id=uuid4(),
        session_id=session_id,
        role=role,
        content=content,
        tool_calls=tool_calls or [],
    )
    session.add(message)
    chat_session = await session.get(ChatSession, session_id, with_for_update=True)
    if chat_session is not None:
        chat_session.updated_at = datetime.now(timezone.utc)
    await session.flush()
    return message


def clear_pending(chat_session: ChatSession) -> None:
    chat_session.approval_stage = ApprovalStage.NONE
    chat_session.pending_confirmation_id = None
    chat_session.pending_budget = None
    chat_session.pending_action = None


__all__ = [
    "add_message",
    "clear_pending",
    "create_session",
    "get_owned_session",
    "list_messages",
    "list_owned_sessions",
]
