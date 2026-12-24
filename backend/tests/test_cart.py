from __future__ import annotations

import asyncio
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db import SessionFactory
from app.models import Cart, CartItem, Profile, User
from app.schemas.cart import CartMutationRequest
from app.security import decode_access_token
from app.services.cart import mutate_cart


def eval_token(client: TestClient, *, budget: int = 800, allergens: list[str] | None = None) -> str:
    response = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": allergens or [],
            "city": "Bengaluru",
            "budget": budget,
        },
    )
    assert response.status_code == 200
    return response.json()["token"]


async def remove_user(token: str) -> None:
    user_id = UUID(str(decode_access_token(token)["sub"]))
    async with SessionFactory() as session:
        await session.execute(
            delete(CartItem).where(
                CartItem.cart_id.in_(select(Cart.cart_id).where(Cart.user_id == user_id))
            )
        )
        await session.execute(delete(Cart).where(Cart.user_id == user_id))
        await session.execute(delete(Profile).where(Profile.user_id == user_id))
        await session.execute(delete(User).where(User.user_id == user_id))
        await session.commit()


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_cart_read_mutate_version_clear_and_replace(client: TestClient, seeded_catalogue) -> None:
    token = eval_token(client)
    headers = auth_headers(token)
    try:
        empty = client.get("/api/cart", headers=headers)
        assert empty.status_code == 200
        assert empty.json()["items"] == []
        assert empty.json()["restaurant_id"] is None
        assert empty.json()["cart_version"] == 1

        added = client.post(
            "/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1}
        )
        assert added.status_code == 200
        assert added.json()["items"][0]["dish_id"] == "D0001"
        assert added.json()["items"][0]["line_total"] == 343
        assert added.json()["total"] == 343
        assert added.json()["cart_version"] == 2

        unchanged = client.post(
            "/api/cart/items",
            headers=headers,
            json={"operation": "set", "dish_id": "D0001", "quantity": 1},
        )
        assert unchanged.status_code == 200
        assert unchanged.json()["cart_version"] == 2

        replaced = client.post(
            "/api/cart/items",
            headers=headers,
            json={
                "operation": "replace",
                "replace_dish_id": "D0001",
                "dish_id": "D0003",
                "quantity": 2,
            },
        )
        assert replaced.status_code == 200
        assert replaced.json()["items"][0]["dish_id"] == "D0003"
        assert replaced.json()["items"][0]["quantity"] == 2
        assert replaced.json()["cart_version"] == 3

        zero = client.post(
            "/api/cart/items",
            headers=headers,
            json={"operation": "set", "dish_id": "D0003", "quantity": 0},
        )
        assert zero.status_code == 200
        assert zero.json()["items"] == []
        assert zero.json()["restaurant_id"] is None
        assert zero.json()["cart_version"] == 4

        no_op_clear = client.delete("/api/cart", headers=headers)
        assert no_op_clear.status_code == 200
        assert no_op_clear.json()["cart_version"] == 4
    finally:
        asyncio.run(remove_user(token))


def test_cart_policy_cross_restaurant_and_failed_mutations_are_atomic(
    client: TestClient, seeded_catalogue
) -> None:
    token = eval_token(client)
    headers = auth_headers(token)
    try:
        added = client.post(
            "/api/cart/items", headers=headers, json={"dish_id": "D0001"}
        )
        assert added.status_code == 200
        before = client.get("/api/cart", headers=headers).json()

        diet_violation = client.post(
            "/api/cart/items", headers=headers, json={"dish_id": "D0002"}
        )
        assert diet_violation.status_code == 403
        assert diet_violation.json()["error"]["code"] == "DIET_VIOLATION"

        cross_restaurant = client.post(
            "/api/cart/items", headers=headers, json={"dish_id": "D0031"}
        )
        assert cross_restaurant.status_code == 409
        assert cross_restaurant.json()["error"]["code"] == "CROSS_RESTAURANT_CART"

        invalid_quantity = client.post(
            "/api/cart/items",
            headers=headers,
            json={"operation": "set", "dish_id": "D0001", "quantity": 100},
        )
        assert invalid_quantity.status_code == 422
        after_invalid = client.get("/api/cart", headers=headers).json()
        assert after_invalid["items"] == before["items"]
        assert after_invalid["cart_version"] == before["cart_version"]

        cleared = client.delete("/api/cart", headers=headers)
        assert cleared.status_code == 200
        closed = client.post(
            "/api/cart/items", headers=headers, json={"dish_id": "D0301"}
        )
        assert closed.status_code == 409
        assert closed.json()["error"]["code"] == "RESTAURANT_CLOSED"
    finally:
        asyncio.run(remove_user(token))


def test_cart_allergen_budget_override_and_profile_intersection(
    client: TestClient, seeded_catalogue
) -> None:
    token = eval_token(client, budget=500, allergens=["peanut"])
    headers = auth_headers(token)
    try:
        allergen = client.post(
            "/api/cart/items", headers=headers, json={"dish_id": "D0010"}
        )
        assert allergen.status_code == 403
        assert allergen.json()["error"]["code"] == "ALLERGEN_VIOLATION"

        no_approval = client.post(
            "/api/cart/items",
            headers=headers,
            json={"dish_id": "D0001", "quantity": 2},
        )
        assert no_approval.status_code == 409
        assert no_approval.json()["error"]["code"] == "BUDGET_EXCEEDED"

        unsafe_constraint = client.post(
            "/api/cart/items",
            headers=headers,
            json={"operation": "constraints", "constraints": {"diet": "nonveg"}},
        )
        assert unsafe_constraint.status_code == 409
        assert unsafe_constraint.json()["error"]["code"] == "REQUEST_CONSTRAINT_VIOLATION"

        approved = client.post(
            "/api/cart/items",
            headers=headers,
            json={
                "dish_id": "D0001",
                "quantity": 2,
                "constraints": {"budget": 900, "budget_override_approved": True},
            },
        )
        assert approved.status_code == 200
        assert approved.json()["total"] == 686
        assert approved.json()["constraints"]["budget_override_approved"] is True
    finally:
        asyncio.run(remove_user(token))


def test_cart_owner_isolation_and_mcp_rest_parity(client: TestClient, seeded_catalogue) -> None:
    first = eval_token(client)
    second = eval_token(client)
    first_headers = auth_headers(first)
    second_headers = auth_headers(second)
    mcp_headers = {
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
        "MCP-Protocol-Version": "2025-06-18",
        **first_headers,
    }
    try:
        added = client.post(
            "/api/cart/items", headers=first_headers, json={"dish_id": "D0001"}
        )
        assert added.status_code == 200
        assert client.get("/api/cart", headers=second_headers).json()["items"] == []

        init = client.post(
            "/mcp",
            headers=mcp_headers,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "cart-test", "version": "1"},
                },
            },
        )
        assert init.status_code == 200
        view = client.post(
            "/mcp",
            headers=mcp_headers,
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "view_cart", "arguments": {}},
            },
        )
        assert view.status_code == 200
        rest = client.get("/api/cart", headers=first_headers)
        assert view.json()["result"]["structuredContent"] == rest.json()
    finally:
        asyncio.run(remove_user(first))
        asyncio.run(remove_user(second))


def test_concurrent_cart_mutations_serialize_and_preserve_both_lines(
    client: TestClient, seeded_catalogue
) -> None:
    token = eval_token(client)
    user_id = UUID(str(decode_access_token(token)["sub"]))

    async def mutate(dish_id: str) -> None:
        async with SessionFactory() as session:
            await mutate_cart(
                session,
                user_id,
                CartMutationRequest(operation="add", dish_id=dish_id),
            )

    async def mutate_both() -> None:
        await asyncio.gather(mutate("D0001"), mutate("D0003"))

    try:
        asyncio.run(mutate_both())
        response = client.get("/api/cart", headers=auth_headers(token))
        assert response.status_code == 200
        assert {item["dish_id"] for item in response.json()["items"]} == {"D0001", "D0003"}
        assert response.json()["cart_version"] == 3
    finally:
        asyncio.run(remove_user(token))
