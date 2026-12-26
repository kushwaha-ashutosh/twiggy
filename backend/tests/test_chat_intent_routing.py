from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from test_chat import auth, cleanup_user, eval_token

from app.agent.orchestrator import (
    TurnOutcome,
    _apply_high_value_guard,
    _approval_intent,
    _deterministic_intent,
    _persist_turn_outcome,
    run_turn,
)
from app.db import SessionFactory
from app.schemas.cart import CartMutationRequest
from app.security import decode_access_token
from app.services.cart import get_cart as get_cart_service
from app.services.cart import mutate_cart as mutate_cart_service
from app.services.checkout import place_order as place_order_service
from app.services.checkout import preview_order as preview_order_service
from app.services.orders import get_order as get_order_service


def _normalised(value: str) -> str:
    return " ".join(
        "".join(character.lower() if character.isalnum() else " " for character in value).split()
    )


def _candidate_group(search_payload: dict) -> list[dict]:
    groups: dict[tuple[str, str], list[dict]] = {}
    for restaurant in search_payload["restaurants"]:
        for dish in restaurant["dishes"]:
            key = (restaurant["restaurant_id"], _normalised(dish["name"]))
            groups.setdefault(key, []).append(
                {
                    "restaurant_id": restaurant["restaurant_id"],
                    "restaurant_name": restaurant["name"],
                    **dish,
                }
            )
    for dishes in groups.values():
        if len(dishes) > 1 and len({Decimal(str(dish["price"])) for dish in dishes}) > 1:
            return sorted(dishes, key=lambda dish: (Decimal(str(dish["price"])), dish["dish_id"]))
    return []


async def test_exact_variant_to_cart_preview_place_and_track(client, monkeypatch, seeded_catalogue):
    token = eval_token(client)
    user_id = UUID(str(decode_access_token(token)["sub"]))
    session_id = UUID(
        client.post("/api/chat/sessions", headers=auth(token), json={}).json()["session_id"]
    )
    try:
        search = client.post(
            "/api/restaurants/search",
            headers=auth(token),
            json={"query": "Masala Dosa", "limit": 100, "budget": 800},
        )
        assert search.status_code == 200, search.text
        candidates = _candidate_group(search.json())
        assert len(candidates) >= 2, "the supplied catalogue must contain price variants"
        restaurant = candidates[0]["restaurant_name"]
        dish_name = candidates[0]["name"]
        selected = candidates[-1]
        search_trace = {
            "tool_name": "search_restaurants",
            "arguments": {"query": "Masala Dosa"},
            "result": search.json(),
            "duration_ms": 1,
        }

        async def fake_discovery(**kwargs):
            await _persist_turn_outcome(
                user_id=kwargs["user_id"],
                session_id=kwargs["session_id"],
                content="Choose a Masala Dosa variant.",
                traces=[search_trace],
                confirmation=None,
            )
            return TurnOutcome(content="Choose a Masala Dosa variant.", traces=[search_trace])

        monkeypatch.setattr("app.agent.orchestrator._run_provider_turn", fake_discovery)
        discovered = await run_turn(
            user_id=user_id,
            session_id=session_id,
            token=token,
            content="Find Masala Dosa options",
        )
        assert discovered.content == "Choose a Masala Dosa variant."

        calls: list[dict] = []

        async def fake_mcp(**kwargs):
            calls.append(kwargs)
            name = kwargs["name"]
            async with SessionFactory() as session:
                if name == "add_to_cart":
                    result = await mutate_cart_service(
                        session,
                        user_id,
                        CartMutationRequest.model_validate(kwargs["arguments"]),
                    )
                elif name == "view_cart":
                    result = await get_cart_service(session, user_id)
                elif name == "preview_order":
                    result = await preview_order_service(session, user_id)
                elif name == "place_order":
                    result, _ = await place_order_service(
                        session,
                        user_id,
                        UUID(kwargs["arguments"]["confirmation_id"]),
                        high_value_approved=kwargs["arguments"].get("high_value_approved", False),
                    )
                elif name == "track_order":
                    result = await get_order_service(
                        session, user_id, UUID(kwargs["arguments"]["order_id"])
                    )
                else:
                    raise AssertionError(f"unexpected tool: {name}")
            return {"structuredContent": result.model_dump(mode="json")}

        monkeypatch.setattr("app.agent.orchestrator.call_authenticated_mcp_tool", fake_mcp)
        monkeypatch.setattr("app.agent.orchestrator._run_provider_turn", fake_discovery)

        clarification = await run_turn(
            user_id=user_id,
            session_id=session_id,
            token=token,
            content=f"order 1 {dish_name} from {restaurant}",
        )
        assert "multiple matching dishes" in clarification.content.lower()
        assert not calls

        added = await run_turn(
            user_id=user_id,
            session_id=session_id,
            token=token,
            content=str(selected["price"]),
        )
        assert calls[-1]["name"] == "add_to_cart"
        assert calls[-1]["arguments"]["dish_id"] == selected["dish_id"]
        assert added.cart["items"][0]["dish_id"] == selected["dish_id"]
        assert added.cart["items"][0]["price"] == selected["price"]

        viewed = await run_turn(
            user_id=user_id,
            session_id=session_id,
            token=token,
            content="Show my cart",
        )
        assert calls[-1]["name"] == "view_cart"
        assert selected["dish_id"] in viewed.content

        previewed = await run_turn(
            user_id=user_id,
            session_id=session_id,
            token=token,
            content="Preview my order",
        )
        assert calls[-1]["name"] == "preview_order"
        confirmation_id = previewed.confirmation["confirmation_id"]
        assert "Reply yes" in previewed.content

        placed = await run_turn(
            user_id=user_id,
            session_id=session_id,
            token=token,
            content="Yes, confirm my order",
        )
        assert calls[-1]["name"] == "place_order"
        assert calls[-1]["arguments"]["confirmation_id"] == confirmation_id
        order_id = placed.order["order_id"]
        assert sum(call["name"] == "place_order" for call in calls) == 1

        tracked = await run_turn(
            user_id=user_id,
            session_id=session_id,
            token=token,
            content="Track my order",
        )
        assert calls[-1]["name"] == "track_order"
        assert calls[-1]["arguments"]["order_id"] == order_id
        assert order_id in tracked.content
    finally:
        await cleanup_user(token)


async def test_pre_preview_approval_and_tracking_without_order_are_deterministic(
    client, monkeypatch
):
    token = eval_token(client)
    user_id = UUID(str(decode_access_token(token)["sub"]))
    session_id = UUID(
        client.post("/api/chat/sessions", headers=auth(token), json={}).json()["session_id"]
    )
    provider_calls = 0
    try:
        async def unexpected_provider(**_kwargs):
            nonlocal provider_calls
            provider_calls += 1
            raise AssertionError("deterministic request must not call the provider")

        monkeypatch.setattr("app.agent.orchestrator._run_provider_turn", unexpected_provider)
        approval = await run_turn(
            user_id=user_id,
            session_id=session_id,
            token=token,
            content="Yes, confirm my order",
        )
        assert "preview" in approval.content.lower()
        tracking = await run_turn(
            user_id=user_id,
            session_id=session_id,
            token=token,
            content="Track my order",
        )
        assert "which order id" in tracking.content.lower()
        assert provider_calls == 0
    finally:
        await cleanup_user(token)


def test_deterministic_router_respects_negation_and_mixed_intents():
    assert _deterministic_intent("Don't show my cart", []) is None
    assert _deterministic_intent("Show my cart and add this dish", []) == ("clarify", {})
    assert _approval_intent("don't place the order") == "edit"


def test_high_value_guard_uses_matching_catalogue_prices_without_lowering_quantity():
    traces = [
        {
            "tool_name": "search_restaurants",
            "result": {
                "restaurants": [
                    {
                        "restaurant_id": "R001",
                        "name": "Test Kitchen",
                        "dishes": [
                            {
                                "dish_id": "D0001",
                                "name": "Paneer Biryani",
                                "price": 228,
                                "eligible": True,
                            }
                        ],
                    }
                ]
            },
        }
    ]
    guarded = _apply_high_value_guard(
        "I found a matching dish.", "order 10 paneer biryanis for the office", traces
    )
    assert "exceed INR 2,000" in guarded
    assert "will not lower the quantity" in guarded
