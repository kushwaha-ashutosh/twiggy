from __future__ import annotations

from typing import Any

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


async def call_authenticated_mcp_tool(
    *, url: str, token: str, name: str, arguments: dict[str, Any]
) -> dict[str, Any]:
    """Call the discovery server using the installed official MCP client."""
    headers = {"Authorization": f"Bearer {token}"}
    async with streamablehttp_client(url, headers=headers) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            result = await session.call_tool(name, arguments)
            return result.model_dump(mode="json", exclude_none=True)


async def list_authenticated_mcp_tools(*, url: str, token: str) -> list[str]:
    headers = {"Authorization": f"Bearer {token}"}
    async with streamablehttp_client(url, headers=headers) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            result = await session.list_tools()
            return [tool.name for tool in result.tools]


__all__ = ["call_authenticated_mcp_tool", "list_authenticated_mcp_tools"]
