from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.db import SessionFactory
from app.models import Cart, Profile, User
from app.security import decode_access_token


def mcp_headers() -> dict[str, str]:
    return {
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
        "MCP-Protocol-Version": "2025-06-18",
    }


def authenticated_headers(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 800},
    )
    assert response.status_code == 200
    return {**mcp_headers(), "Authorization": f"Bearer {response.json()['token']}"}


def cleanup_token(token: str) -> None:
    import asyncio
    from uuid import UUID

    async def cleanup() -> None:
        async with SessionFactory() as session:
            parsed = UUID(str(decode_access_token(token)["sub"]))
            await session.execute(delete(Cart).where(Cart.user_id == parsed))
            await session.execute(delete(Profile).where(Profile.user_id == parsed))
            await session.execute(delete(User).where(User.user_id == parsed))
            await session.commit()

    asyncio.run(cleanup())


def initialize_payload() -> dict[str, object]:
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "slice0-test", "version": "0.1.0"},
        },
    }


def test_mcp_streamable_http_uses_exact_path_and_initializes(
    app: FastAPI, client: TestClient, seeded_catalogue
) -> None:
    headers = authenticated_headers(client)
    token = headers["Authorization"].split(" ", 1)[1]
    response = client.post("/mcp", headers=headers, json=initialize_payload())

    assert response.status_code == 200
    payload = response.json()
    assert payload["jsonrpc"] == "2.0"
    assert payload["id"] == 1
    assert payload["result"]["serverInfo"]["name"] == "Twiggy Genie Slice 0"
    assert client.get("/mcp/mcp").status_code == 404

    cleanup_token(token)


def test_mcp_streamable_http_rejects_unsupported_methods(
    app: FastAPI, client: TestClient, seeded_catalogue
) -> None:
    headers = authenticated_headers(client)
    token = headers["Authorization"].split(" ", 1)[1]
    try:
        assert client.get("/mcp", headers=headers).status_code == 405
        assert client.delete("/mcp", headers=headers).status_code == 405
    finally:
        cleanup_token(token)
