from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.lease import TurnLease, acquire_turn_lease
from app.agent.orchestrator import reconcile_pending_state, run_turn
from app.agent.streaming import split_deltas, sse_frame
from app.config import get_settings
from app.db import SessionFactory, get_db
from app.dependencies import bearer_scheme, get_current_user_id
from app.errors import AppError, error_payload
from app.repositories.chat import (
    create_session,
    get_owned_session,
    list_messages,
    list_owned_sessions,
)
from app.schemas.chat import (
    ChatMessageRequest,
    ChatSessionDetailResponse,
    ChatSessionListResponse,
    ChatSessionResponse,
)
from app.security import enforce_rate_limit

router = APIRouter(tags=["chat"])


def _session_response(chat_session) -> ChatSessionResponse:
    return ChatSessionResponse.model_validate(chat_session)


@router.post("/chat/sessions", response_model=ChatSessionResponse, status_code=201)
async def create_chat_session(
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> ChatSessionResponse:
    async with session.begin():
        chat_session = await create_session(session, user_id)
    return _session_response(chat_session)


@router.get("/chat/sessions", response_model=ChatSessionListResponse)
async def read_chat_sessions(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> ChatSessionListResponse:
    sessions = await list_owned_sessions(session, user_id, limit=limit, offset=offset)
    return ChatSessionListResponse(sessions=[_session_response(item) for item in sessions])


@router.get("/chat/sessions/{session_id}", response_model=ChatSessionDetailResponse)
async def read_chat_session(
    session_id: UUID,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> ChatSessionDetailResponse:
    async with session.begin():
        chat_session = await get_owned_session(session, user_id, session_id, for_update=True)
        if chat_session is None:
            raise AppError(404, "NOT_FOUND", "The requested conversation was not found.")
        await reconcile_pending_state(session, chat_session)
        messages = await list_messages(session, session_id, limit=limit, offset=offset)
        response = _session_response(chat_session)
    return ChatSessionDetailResponse(
        **response.model_dump(),
        messages=[
            {
                "message_id": message.message_id,
                "session_id": message.session_id,
                "role": message.role,
                "content": message.content,
                "tool_calls": message.tool_calls,
                "created_at": message.created_at,
            }
            for message in messages
        ],
    )


async def _stream_turn(
    *,
    lease: TurnLease,
    user_id: UUID,
    session_id: UUID,
    token: str,
    content: str,
) -> AsyncIterator[str]:
    try:
        yield sse_frame("message", {"role": "user", "content": content})
        outcome = await run_turn(
            user_id=user_id,
            session_id=session_id,
            token=token,
            content=content,
            settings=get_settings(),
        )
        for trace in outcome.traces:
            if trace.get("trace_type") == "provider":
                yield sse_frame(
                    "provider",
                    {
                        "provider": trace.get("provider"),
                        "model": trace.get("model"),
                        "latency_ms": trace.get("latency_ms", 0),
                        "fallback_reason": trace.get("fallback_reason"),
                        "outcome": trace.get("outcome"),
                        "error_code": trace.get("error_code"),
                        "status_code": trace.get("status_code"),
                    },
                )
                continue
            yield sse_frame(
                "tool_call",
                {"tool_name": trace.get("tool_name"), "arguments": trace.get("arguments", {})},
            )
            yield sse_frame(
                "tool_result",
                {
                    "tool_name": trace.get("tool_name"),
                    "result": trace.get("result"),
                    "duration_ms": trace.get("duration_ms", 0),
                },
            )
        if outcome.error is not None:
            yield sse_frame(
                "error",
                {
                    "error": {
                        "code": outcome.error.get("code", "SERVICE_UNAVAILABLE"),
                        "message": outcome.error.get(
                            "message", "The conversation could not be completed."
                        ),
                    }
                },
            )
        if outcome.cart is not None:
            yield sse_frame("cart", outcome.cart)
        if outcome.confirmation is not None:
            yield sse_frame("confirmation", outcome.confirmation)
        if outcome.order is not None:
            yield sse_frame("order", outcome.order)
        for delta in split_deltas(outcome.content):
            yield sse_frame("delta", {"content": delta})
        yield sse_frame(
            "done",
            {
                "status": "error" if outcome.error else "complete",
                "error": outcome.error,
            },
        )
    except AppError as exc:
        yield sse_frame("error", error_payload(exc.code, exc.message, exc.details))
    except Exception:
        yield sse_frame(
            "error",
            error_payload("SERVICE_UNAVAILABLE", "The conversation could not be completed."),
        )
    finally:
        try:
            await asyncio.shield(lease.release())
        except asyncio.CancelledError:
            # The shielded release continues after client cancellation. The
            # database lease also has a bounded expiry as a final recovery path.
            raise
        except Exception:
            # TurnLease.release is already best-effort; never mask the stream's
            # original failure with cleanup noise.
            pass


@router.post("/chat/sessions/{session_id}/messages")
async def create_chat_message(
    session_id: UUID,
    request_body: ChatMessageRequest,
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    user_id: UUID = Depends(get_current_user_id),
) -> StreamingResponse:
    enforce_rate_limit(request, "chat-turn", limit=20)
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(401, "UNAUTHORIZED", "Authentication credentials are required.")
    async with SessionFactory() as session:
        chat_session = await get_owned_session(session, user_id, session_id)
        if chat_session is None:
            raise AppError(404, "NOT_FOUND", "The requested conversation was not found.")
    lease = await acquire_turn_lease(user_id)
    return StreamingResponse(
        _stream_turn(
            lease=lease,
            user_id=user_id,
            session_id=session_id,
            token=credentials.credentials,
            content=request_body.content,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


__all__ = ["router"]
