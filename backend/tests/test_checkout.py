from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update
from sqlalchemy.exc import SQLAlchemyError

from app.db import SessionFactory
from app.models import (
    Cart,
    CartItem,
    Order,
    OrderConfirmation,
    OrderItem,
    Profile,
    User,
)
from app.security import decode_access_token
from app.services.checkout import place_order


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def eval_token(client: TestClient, *, budget: int = 800) -> str:
    response = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": budget},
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


def test_preview_place_and_same_owner_retry_are_atomic(
    client: TestClient, seeded_catalogue
) -> None:
    token = eval_token(client)
    headers = auth_headers(token)
    try:
        added = client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001"})
        assert added.status_code == 200

        preview = client.post("/api/cart/preview", headers=headers, json={})
        assert preview.status_code == 200, preview.text
        preview_body = preview.json()
        assert preview_body["items"] == [
            {"dish_id": "D0001", "name": "Mysore Masala Dosa", "quantity": 1, "price": 343}
        ]
        assert preview_body["high_value_required"] is False
        assert client.get("/api/orders", headers=headers).json()["orders"] == []

        placed = client.post(
            "/api/orders",
            headers=headers,
            json={"confirmation_id": preview_body["confirmation_id"]},
        )
        assert placed.status_code == 201, placed.text
        order = placed.json()
        assert order["total"] == 343
        assert order["items"][0]["price"] == 343
        assert client.get("/api/cart", headers=headers).json()["items"] == []

        retry = client.post(
            "/api/orders",
            headers=headers,
            json={"confirmation_id": preview_body["confirmation_id"]},
        )
        assert retry.status_code == 200
        assert retry.json()["order_id"] == order["order_id"]
        assert len(client.get("/api/orders", headers=headers).json()["orders"]) == 1
    finally:
        asyncio.run(cleanup_user(token))


def test_confirmation_invalidation_expiry_and_owner_isolation(
    client: TestClient, seeded_catalogue
) -> None:
    first = eval_token(client)
    second = eval_token(client)
    first_headers = auth_headers(first)
    try:
        assert (
            client.post(
                "/api/cart/items", headers=first_headers, json={"dish_id": "D0001"}
            ).status_code
            == 200
        )
        preview = client.post("/api/cart/preview", headers=first_headers, json={}).json()
        assert (
            client.post(
                "/api/cart/items", headers=first_headers, json={"dish_id": "D0001", "quantity": 1}
            ).status_code
            == 200
        )
        stale = client.post(
            "/api/orders",
            headers=first_headers,
            json={"confirmation_id": preview["confirmation_id"]},
        )
        assert stale.status_code == 409
        assert stale.json()["error"]["code"] == "INVALID_CONFIRMATION"

        fresh = client.post("/api/cart/preview", headers=first_headers, json={}).json()
        foreign = client.post(
            "/api/orders",
            headers=auth_headers(second),
            json={"confirmation_id": fresh["confirmation_id"]},
        )
        assert foreign.status_code == 404
        assert (
            client.post(
                "/api/orders", headers=first_headers, json={"confirmation_id": "bad"}
            ).status_code
            == 422
        )

        user_id = UUID(str(decode_access_token(first)["sub"]))

        async def expire() -> None:
            async with SessionFactory() as session:
                await session.execute(
                    update(OrderConfirmation)
                    .where(
                        OrderConfirmation.user_id == user_id,
                        OrderConfirmation.confirmation_id == UUID(fresh["confirmation_id"]),
                    )
                    .values(
                        created_at=datetime.now(timezone.utc) - timedelta(minutes=2),
                        expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
                    )
                )
                await session.commit()

        asyncio.run(expire())
        expired = client.post(
            "/api/orders", headers=first_headers, json={"confirmation_id": fresh["confirmation_id"]}
        )
        assert expired.status_code == 409
        assert expired.json()["error"]["code"] == "CONFIRMATION_EXPIRED"
    finally:
        asyncio.run(cleanup_user(first))
        asyncio.run(cleanup_user(second))


def test_high_value_requires_two_distinct_approval_calls(
    client: TestClient, seeded_catalogue
) -> None:
    token = eval_token(client)
    headers = auth_headers(token)
    try:
        added = client.post(
            "/api/cart/items",
            headers=headers,
            json={
                "dish_id": "D0001",
                "quantity": 7,
                "constraints": {"budget": 3000, "budget_override_approved": True},
            },
        )
        assert added.status_code == 200, added.text
        preview = client.post("/api/cart/preview", headers=headers, json={}).json()
        assert preview["total"] == 2401
        first = client.post(
            "/api/orders", headers=headers, json={"confirmation_id": preview["confirmation_id"]}
        )
        assert first.status_code == 409
        assert first.json()["error"]["code"] == "HIGH_VALUE_CONFIRMATION_REQUIRED"
        second_without_flag = client.post(
            "/api/orders", headers=headers, json={"confirmation_id": preview["confirmation_id"]}
        )
        assert second_without_flag.status_code == 409
        second = client.post(
            "/api/orders",
            headers=headers,
            json={"confirmation_id": preview["confirmation_id"], "high_value_approved": True},
        )
        assert second.status_code == 201, second.text
        assert second.json()["total"] == 2401
    finally:
        asyncio.run(cleanup_user(token))


def test_simulated_persistence_failure_leaves_confirmation_and_cart_unchanged(
    client: TestClient, seeded_catalogue, monkeypatch: pytest.MonkeyPatch
) -> None:
    token = eval_token(client)
    headers = auth_headers(token)
    try:
        assert (
            client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001"}).status_code
            == 200
        )
        preview = client.post("/api/cart/preview", headers=headers, json={}).json()

        async def fail_persist(*args: object, **kwargs: object) -> object:
            raise SQLAlchemyError("simulated order write failure")

        monkeypatch.setattr("app.services.checkout._persist_order", fail_persist)
        response = client.post(
            "/api/orders", headers=headers, json={"confirmation_id": preview["confirmation_id"]}
        )
        assert response.status_code == 503
        assert client.get("/api/cart", headers=headers).json()["items"][0]["dish_id"] == "D0001"
        assert client.get("/api/orders", headers=headers).json()["orders"] == []
    finally:
        asyncio.run(cleanup_user(token))


def test_concurrent_place_attempts_create_one_order(client: TestClient, seeded_catalogue) -> None:
    token = eval_token(client)
    headers = auth_headers(token)
    try:
        assert (
            client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001"}).status_code
            == 200
        )
        preview = client.post("/api/cart/preview", headers=headers, json={}).json()
        user_id = UUID(str(decode_access_token(token)["sub"]))

        async def place() -> tuple[str, bool]:
            async with SessionFactory() as session:
                result, created = await place_order(
                    session, user_id, UUID(preview["confirmation_id"])
                )
                return str(result.order_id), created

        async def place_both() -> list[tuple[str, bool]]:
            return list(await asyncio.gather(place(), place()))

        results = asyncio.run(place_both())
        assert len({item[0] for item in results}) == 1
        assert sorted(item[1] for item in results) == [False, True]
        assert len(client.get("/api/orders", headers=headers).json()["orders"]) == 1
    finally:
        asyncio.run(cleanup_user(token))
