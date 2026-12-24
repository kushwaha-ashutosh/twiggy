from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update

from app.db import SessionFactory
from app.models import Cart, CartItem, Order, OrderConfirmation, OrderItem, Profile, User
from app.security import decode_access_token


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def eval_token(client: TestClient) -> str:
    response = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 800},
    )
    assert response.status_code == 200, response.text
    return response.json()["token"]


async def cleanup_user(token: str) -> None:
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


def place_one(client: TestClient, token: str) -> dict[str, object]:
    auth = headers(token)
    assert (
        client.post("/api/cart/items", headers=auth, json={"dish_id": "D0001"}).status_code == 200
    )
    preview = client.post("/api/cart/preview", headers=auth, json={})
    assert preview.status_code == 200, preview.text
    placed = client.post(
        "/api/orders",
        headers=auth,
        json={"confirmation_id": preview.json()["confirmation_id"]},
    )
    assert placed.status_code == 201, placed.text
    return placed.json()


def test_tracking_persists_simulator_progression_and_cancellation_rules(
    client: TestClient, seeded_catalogue
) -> None:
    token = eval_token(client)
    auth = headers(token)
    try:
        first = place_one(client, token)
        cancelled = client.post(f"/api/orders/{first['order_id']}/cancel", headers=auth)
        assert cancelled.status_code == 200
        assert cancelled.json()["status"] == "CANCELLED"
        assert (
            client.post(f"/api/orders/{first['order_id']}/cancel", headers=auth).json()["status"]
            == "CANCELLED"
        )

        second = place_one(client, token)
        user_id = UUID(str(decode_access_token(token)["sub"]))

        async def age(order_id: str, seconds: int) -> None:
            async with SessionFactory() as session:
                await session.execute(
                    update(Order)
                    .where(Order.order_id == UUID(order_id), Order.user_id == user_id)
                    .values(placed_at=datetime.now(timezone.utc) - timedelta(seconds=seconds))
                )
                await session.commit()

        asyncio.run(age(str(second["order_id"]), 16))
        preparing = client.get(f"/api/orders/{second['order_id']}", headers=auth)
        assert preparing.status_code == 200
        assert preparing.json()["status"] == "PREPARING"

        asyncio.run(age(str(second["order_id"]), 46))
        dispatched = client.get(f"/api/orders/{second['order_id']}", headers=auth)
        assert dispatched.json()["status"] == "OUT_FOR_DELIVERY"
        blocked = client.post(f"/api/orders/{second['order_id']}/cancel", headers=auth)
        assert blocked.status_code == 409
        assert blocked.json()["error"]["code"] == "CANCELLATION_NOT_ALLOWED"

        asyncio.run(age(str(second["order_id"]), 91))
        delivered = client.get(f"/api/orders/{second['order_id']}", headers=auth)
        assert delivered.json()["status"] == "DELIVERED"
    finally:
        asyncio.run(cleanup_user(token))


def test_order_owner_isolation_and_profile_mutation_invalidate_confirmation(
    client: TestClient, seeded_catalogue
) -> None:
    first = eval_token(client)
    second = eval_token(client)
    try:
        auth = headers(first)
        assert (
            client.post("/api/cart/items", headers=auth, json={"dish_id": "D0001"}).status_code
            == 200
        )
        preview = client.post("/api/cart/preview", headers=auth, json={}).json()
        profile_update = client.patch(
            "/api/profile",
            headers=auth,
            json={"address": "Updated address, Bengaluru", "use_city_center": True},
        )
        assert profile_update.status_code == 200
        stale = client.post(
            "/api/orders", headers=auth, json={"confirmation_id": preview["confirmation_id"]}
        )
        assert stale.status_code == 409
        assert stale.json()["error"]["code"] == "INVALID_CONFIRMATION"

        placed = place_one(client, first)
        foreign = client.get(f"/api/orders/{placed['order_id']}", headers=headers(second))
        assert foreign.status_code == 404
        assert client.get("/api/orders", headers=headers(second)).json()["orders"] == []
    finally:
        asyncio.run(cleanup_user(first))
        asyncio.run(cleanup_user(second))
