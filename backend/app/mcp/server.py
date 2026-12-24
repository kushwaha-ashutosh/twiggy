from __future__ import annotations

import json
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import CallToolResult, TextContent
from pydantic import ValidationError

from app.errors import AppError, error_payload
from app.mcp.tools import get_menu_tool, search_restaurants_tool


class TwiggyFastMCP(FastMCP):
    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        try:
            return await super().call_tool(name, arguments)
        except ToolError as exc:
            cause = exc.__cause__
            if isinstance(cause, AppError):
                payload = error_payload(cause.code, cause.message, cause.details)
            elif isinstance(cause, ValidationError):
                payload = error_payload(
                    "VALIDATION_ERROR",
                    "The tool arguments failed validation.",
                    {
                        "errors": [
                            {
                                "loc": list(error.get("loc", ())),
                                "type": error.get("type", "validation_error"),
                                "message": error.get("msg", "The value is invalid."),
                            }
                            for error in cause.errors()
                        ]
                    },
                )
            elif isinstance(cause, ValueError):
                payload = error_payload(
                    "VALIDATION_ERROR",
                    "The tool arguments failed validation.",
                    {"errors": [{"type": "value_error", "message": str(cause)}]},
                )
            else:
                payload = error_payload("TOOL_ERROR", "The tool could not be completed.")
            return CallToolResult(
                content=[
                    TextContent(
                        type="text",
                        text=json.dumps(payload, separators=(",", ":")),
                    )
                ],
                structuredContent=payload,
                isError=True,
            )


def create_mcp_server() -> FastMCP:
    server = TwiggyFastMCP(
        "Twiggy Genie Slice 0",
        instructions="Read-only authenticated restaurant discovery tools.",
        stateless_http=True,
        json_response=True,
        streamable_http_path="/mcp",
    )
    server.tool(
        name="search_restaurants",
        description="Search the authenticated user's available restaurants and eligible dishes.",
        structured_output=True,
    )(search_restaurants_tool)
    server.tool(
        name="get_menu",
        description="Get the authenticated user's restaurant menu with eligibility details.",
        structured_output=True,
    )(get_menu_tool)
    return server


__all__ = ["create_mcp_server"]
