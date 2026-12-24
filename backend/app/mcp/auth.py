from __future__ import annotations

from contextvars import ContextVar
from uuid import UUID

from starlette.responses import JSONResponse

from app.errors import AppError, error_payload
from app.security import decode_access_token

_current_mcp_user_id: ContextVar[UUID | None] = ContextVar("current_mcp_user_id", default=None)


def get_mcp_user_id() -> UUID:
    user_id = _current_mcp_user_id.get()
    if user_id is None:
        raise AppError(401, "UNAUTHORIZED", "Authentication credentials are required.")
    return user_id


class AuthenticatedMCPApp:
    """Validate bearer tokens before handing HTTP frames to the official SDK app."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        header = next(
            (value for key, value in scope.get("headers", ()) if key.lower() == b"authorization"),
            None,
        )
        if header is None or not header.lower().startswith(b"bearer "):
            response = JSONResponse(
                error_payload("UNAUTHORIZED", "Authentication credentials are required."),
                status_code=401,
            )
            await response(scope, receive, send)
            return
        try:
            claims = decode_access_token(header[7:].decode("ascii"))
            user_id = UUID(str(claims["sub"]))
        except (AppError, UnicodeDecodeError, ValueError, KeyError):
            response = JSONResponse(
                error_payload(
                    "UNAUTHORIZED", "Authentication credentials are invalid or expired."
                ),
                status_code=401,
            )
            await response(scope, receive, send)
            return
        token = _current_mcp_user_id.set(user_id)
        try:
            await self.app(scope, receive, send)
        finally:
            _current_mcp_user_id.reset(token)


__all__ = ["AuthenticatedMCPApp", "get_mcp_user_id"]
