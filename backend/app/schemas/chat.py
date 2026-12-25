from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field, StrictStr, field_validator

from app.models.chat import ApprovalStage, ChatRole
from app.schemas.common import CatalogueSchema


class ChatMessageRequest(CatalogueSchema):
    content: StrictStr = Field(min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("content must not be blank")
        return value.strip()


class ChatSessionResponse(CatalogueSchema):
    session_id: UUID
    user_id: UUID
    approval_stage: ApprovalStage
    pending_confirmation_id: UUID | None
    created_at: datetime
    updated_at: datetime


class ChatSessionListResponse(CatalogueSchema):
    sessions: list[ChatSessionResponse]


class ChatMessageResponse(CatalogueSchema):
    message_id: UUID
    session_id: UUID
    role: ChatRole
    content: str
    tool_calls: list[dict[str, object]]
    created_at: datetime


class ChatSessionDetailResponse(ChatSessionResponse):
    messages: list[ChatMessageResponse]


__all__ = [
    "ChatMessageRequest",
    "ChatMessageResponse",
    "ChatSessionDetailResponse",
    "ChatSessionListResponse",
    "ChatSessionResponse",
]
