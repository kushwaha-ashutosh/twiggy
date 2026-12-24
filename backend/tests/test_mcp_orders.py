from __future__ import annotations

import asyncio
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db import SessionFactory
from app.models import Cart, CartItem, Order, OrderConfirmation, OrderItem, Profile, User
from app.security import decode_access_token


def create_token(client: TestClient) -> str:
    response = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 800},
    )
    assert response.status_code == 200
    return response.json()["token"]


async def cleanup(token: str) -> None:
    user_id = UUID(str(decode_access_token(token)["sub"]))
    async with SessionFactory() as session:
        order_ids = select(Order.order_id).where(Order.user_id == user_id)
        await session.execute(delete(OrderItem).where(OrderItem.order_id.in_(order_ids)))
        await session.execute(delete(Order).where(Order.user_id == user_id))
        await session.execute(delete(OrderConfirmation).where(OrderConfirmation.user_id == user_id))
        cart_ids = select(Cart.cart_id).where(Cart.user_id == user_id)
        await session.execute(delete(CartItem).where(CartItem.cart_id.in_(cart_ids)))
        await session.execute(delete(Cart).where(Cart.user_id == user_id))
        await session.execute(delete(Profile).where(Profile.user_id == user_id))
        await session.execute(delete(User).where(User.user_id == user_id))
        await session.commit()


def mcp_headers(token: str) -> dict[str, str]:
    return {
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
        "MCP-Protocol-Version": "2025-06-18",
        "Authorization": f"Bearer {token}",
    }


def call(name: str, arguments: dict[str, object]) -> dict[str, object]:
    return {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    }


def test_mcp_checkout_tools_match_rest_and_cancel_flow(
    client: TestClient, seeded_catalogue
) -> None:
    token = create_token(client)
    headers = mcp_headers(token)
    rest_headers = {"Authorization": f"Bearer {token}"}
    try:
        initialized = client.post(
            "/mcp",
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "checkout-test", "version": "1"},
                },
            },
        )
        assert initialized.status_code == 200
        added = client.post("/mcp", headers=headers, json=call("add_to_cart", {"dish_id": "D0001"}))
        assert (
            added.json()["result"]["structuredContent"]
            == client.get("/api/cart", headers=rest_headers).json()
        )
        viewed = client.post("/mcp", headers=headers, json=call("view_cart", {}))
        assert (
            viewed.json()["result"]["structuredContent"]
            == client.get("/api/cart", headers=rest_headers).json()
        )

        rest_preview = client.post("/api/cart/preview", headers=rest_headers, json={})
        assert rest_preview.status_code == 200
        preview = client.post("/mcp", headers=headers, json=call("preview_order", {}))
        assert preview.status_code == 200
        preview_body = preview.json()["result"]["structuredContent"]
        confirmation_id = preview_body["confirmation_id"]
        rest_preview_body = rest_preview.json()
        for key in ("confirmation_id", "created_at", "expires_at"):
            preview_body.pop(key)
            rest_preview_body.pop(key)
        assert preview_body == rest_preview_body

        placed = client.post(
            "/mcp",
            headers=headers,
            json=call("place_order", {"confirmation_id": confirmation_id}),
        )
        assert placed.status_code == 200
        order = placed.json()["result"]["structuredContent"]
        assert order["status"] == "PLACED"
        tracked = client.post(
            "/mcp", headers=headers, json=call("track_order", {"order_id": order["order_id"]})
        )
        assert (
            tracked.json()["result"]["structuredContent"]
            == client.get(f"/api/orders/{order['order_id']}", headers=rest_headers).json()
        )

        added_again = client.post(
            "/mcp", headers=headers, json=call("add_to_cart", {"dish_id": "D0001"})
        )
        assert added_again.status_code == 200
        cancellation_preview = client.post("/mcp", headers=headers, json=call("preview_order", {}))
        cancellation_confirmation = cancellation_preview.json()["result"]["structuredContent"][
            "confirmation_id"
        ]
        cancellation_place = client.post(
            "/mcp",
            headers=headers,
            json=call("place_order", {"confirmation_id": cancellation_confirmation}),
        )
        cancellation_order = cancellation_place.json()["result"]["structuredContent"]["order_id"]
        cancelled = client.post(
            "/mcp", headers=headers, json=call("cancel_order", {"order_id": cancellation_order})
        )
        assert cancelled.json()["result"]["structuredContent"]["status"] == "CANCELLED"
    finally:
        asyncio.run(cleanup(token))


def test_mcp_invalid_order_arguments_are_rejected(client: TestClient, seeded_catalogue) -> None:
    token = create_token(client)
    headers = mcp_headers(token)
    try:
        client.post(
            "/mcp",
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "invalid-test", "version": "1"},
                },
            },
        )
        invalid = client.post(
            "/mcp", headers=headers, json=call("track_order", {"order_id": "bad"})
        )
        assert invalid.status_code == 200
        assert invalid.json()["result"]["isError"] is True
    finally:
        asyncio.run(cleanup(token))
