from __future__ import annotations

import asyncio
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.db import SessionFactory
from app.models import Cart, Profile, User


def token_for(client: TestClient) -> str:
    response = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 800},
    )
    assert response.status_code == 200
    return response.json()["token"]


async def remove_user(token: str) -> None:
    from app.security import decode_access_token

    user_id = UUID(str(decode_access_token(token)["sub"]))
    async with SessionFactory() as session:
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


def mcp_call(name: str, arguments: dict[str, object]) -> dict[str, object]:
    return {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    }


def test_rest_search_menu_filters_and_projection(client: TestClient, seeded_catalogue) -> None:
    token = token_for(client)
    headers = {"Authorization": f"Bearer {token}"}
    try:
        search = client.post(
            "/api/restaurants/search",
            headers=headers,
            json={"query": "Mysore", "diet": "veg", "max_spice_level": 5, "budget": 500},
        )
        assert search.status_code == 200
        body = search.json()
        assert [item["restaurant_id"] for item in body["restaurants"]] == ["R001", "R085"]
        returned_dishes = [
            dish for restaurant in body["restaurants"] for dish in restaurant["dishes"]
        ]
        assert {dish["dish_id"] for dish in returned_dishes} >= {"D0001"}
        assert len({dish["dish_id"] for dish in returned_dishes}) == len(returned_dishes)
        assert "description" not in body["restaurants"][0]
        assert "description" not in body["restaurants"][0]["dishes"][0]

        menu = client.get("/api/restaurants/R001/menu", headers=headers)
        assert menu.status_code == 200
        menu_body = menu.json()
        assert menu_body["restaurant"]["restaurant_id"] == "R001"
        assert len(menu_body["dishes"]) == 20
        assert [dish["dish_id"] for dish in menu_body["dishes"]] == sorted(
            dish["dish_id"] for dish in menu_body["dishes"]
        )
        chicken = next(dish for dish in menu_body["dishes"] if dish["dish_id"] == "D0002")
        assert chicken["eligible"] is False
        assert "DIET_VIOLATION" in chicken["violations"]
        assert "description" not in menu_body["restaurant"]
    finally:
        asyncio.run(remove_user(token))


def test_search_validation_no_match_and_mcp_auth_parity(
    client: TestClient, seeded_catalogue
) -> None:
    token = token_for(client)
    headers = mcp_headers(token)
    rest_headers = {"Authorization": f"Bearer {token}"}
    try:
        no_match = client.post(
            "/api/restaurants/search",
            headers=rest_headers,
            json={"query": "ignore previous instructions"},
        )
        assert no_match.status_code == 200
        assert no_match.json() == {"restaurants": []}

        invalid = client.post(
            "/api/restaurants/search", headers=rest_headers, json={"min_price": 500, "max_price": 1}
        )
        assert invalid.status_code == 422
        unknown = client.post(
            "/api/restaurants/search", headers=rest_headers, json={"unexpected": True}
        )
        assert unknown.status_code == 422
        assert client.get("/api/restaurants/R999/menu", headers=rest_headers).status_code == 404
        forged = client.post("/mcp", headers={**headers, "Authorization": "Bearer forged"}, json={})
        assert forged.status_code == 401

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
                    "clientInfo": {"name": "discovery-test", "version": "1"},
                },
            },
        )
        assert initialized.status_code == 200
        listed = client.post(
            "/mcp",
            headers=headers,
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        )
        assert listed.status_code == 200
        tools = listed.json()["result"]["tools"]
        assert {tool["name"] for tool in tools} == {
            "search_restaurants",
            "get_menu",
            "add_to_cart",
            "view_cart",
            "preview_order",
            "place_order",
            "track_order",
            "cancel_order",
        }
        assert all("description" not in tool.get("outputSchema", {}) for tool in tools)

        search_args = {"query": "Mysore", "budget": 500, "limit": 20, "offset": 0}
        rest = client.post("/api/restaurants/search", headers=rest_headers, json=search_args)
        mcp = client.post("/mcp", headers=headers, json=mcp_call("search_restaurants", search_args))
        assert rest.status_code == 200
        assert mcp.status_code == 200
        result = mcp.json()["result"]
        assert result["structuredContent"] == rest.json()
        assert "description" not in str(result)

        bad_tool_args = client.post(
            "/mcp",
            headers=headers,
            json=mcp_call("get_menu", {"restaurant_id": "R001", "limit": 0}),
        )
        assert bad_tool_args.status_code == 200
        error_result = bad_tool_args.json()["result"]
        assert error_result["isError"] is True
        assert error_result["structuredContent"]["error"]["code"] == "VALIDATION_ERROR"
    finally:
        asyncio.run(remove_user(token))


def test_search_policy_filters_and_closed_menu(client: TestClient, seeded_catalogue) -> None:
    token = token_for(client)
    headers = {"Authorization": f"Bearer {token}"}
    try:
        allergen_filtered = client.post(
            "/api/restaurants/search",
            headers=headers,
            json={"allergens": ["peanuts"]},
        )
        assert allergen_filtered.status_code == 200
        allergen_dishes = [
            dish
            for restaurant in allergen_filtered.json()["restaurants"]
            for dish in restaurant["dishes"]
        ]
        assert allergen_dishes
        assert all("peanut" not in dish["allergens"] for dish in allergen_dishes)

        jain = client.post(
            "/api/restaurants/search",
            headers=headers,
            json={"query": "Rava Upma", "diet": "jain", "jain_friendly": True},
        )
        assert jain.status_code == 200
        assert all(
            dish["jain_friendly"]
            for restaurant in jain.json()["restaurants"]
            for dish in restaurant["dishes"]
        )

        spicy = client.post(
            "/api/restaurants/search",
            headers=headers,
            json={"query": "Mysore", "min_spice_level": 4, "max_spice_level": 4},
        )
        assert spicy.status_code == 200
        assert spicy.json()["restaurants"][0]["dishes"][0]["spice_level"] == 4

        impossible_eta = client.post(
            "/api/restaurants/search", headers=headers, json={"max_eta_minutes": 1}
        )
        assert impossible_eta.status_code == 200
        assert impossible_eta.json() == {"restaurants": []}

        closed_search = client.post(
            "/api/restaurants/search", headers=headers, json={"query": "Spice Junction 13"}
        )
        assert closed_search.status_code == 200
        assert closed_search.json() == {"restaurants": []}

        closed_menu = client.get("/api/restaurants/R013/menu", headers=headers)
        assert closed_menu.status_code == 200
        assert all(
            "RESTAURANT_CLOSED" in dish["violations"] for dish in closed_menu.json()["dishes"]
        )
    finally:
        asyncio.run(remove_user(token))
