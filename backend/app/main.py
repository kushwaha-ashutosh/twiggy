from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from mcp.server.fastmcp import FastMCP
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.router import api_router
from app.config import Settings, get_settings
from app.db import dispose_engine
from app.errors import (
    AppError,
    app_error_handler,
    http_error_handler,
    unexpected_error_handler,
    validation_error_handler,
)


def create_app(settings: Settings | None = None) -> FastAPI:
    current_settings = settings or get_settings()
    # Slice 0 intentionally exposes no business tools. This app only verifies
    # the official Streamable HTTP transport and exact /mcp mount before Slice 1.
    mcp_server = FastMCP("Twiggy Genie Slice 0", stateless_http=True, json_response=True)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        async with mcp_server.session_manager.run():
            yield
        await dispose_engine()

    app = FastAPI(
        title=current_settings.app_name,
        docs_url="/docs" if current_settings.docs_enabled else None,
        redoc_url="/redoc" if current_settings.docs_enabled else None,
        openapi_url="/openapi.json" if current_settings.docs_enabled else None,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[current_settings.frontend_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "MCP-Protocol-Version"],
    )
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(Exception, unexpected_error_handler)
    app.include_router(api_router, prefix="/api")
    # The SDK app already owns the configured streamable HTTP path (`/mcp`).
    # Add it as a direct route instead of mounting it at `/mcp`; mounting would
    # prefix the SDK route and expose `/mcp/mcp`.
    app.add_route(
        current_settings.mcp_path,
        mcp_server.streamable_http_app(),
        methods=["POST"],
    )
    return app


app = create_app()
