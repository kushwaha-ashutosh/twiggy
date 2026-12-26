from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, select

from app.agent.lease import acquire_turn_lease
from app.agent.orchestrator import (
    TurnOutcome,
    _classify_failure,
    _extract_tool_artifacts,
    _failure_content,
)
from app.api.chat import _stream_turn
from app.db import SessionFactory
from app.errors import AppError
from app.models import (
    Cart,
    CartItem,
    ChatMessage,
    ChatSession,
    ChatTurnLease,
    Order,
    OrderConfirmation,
    OrderItem,
    Profile,
    User,
)
from app.security import decode_access_token


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def eval_token(client) -> str:
    response = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 800},
    )
    assert response.status_code == 200, response.text
    return response.json()["token"]


async def cleanup_user(token: str) -> None:
    user_id = UUID(str(decode_access_token(token)["sub"]))
    async with SessionFactory() as session:
        session_ids = select(ChatSession.session_id).where(ChatSession.user_id == user_id)
        await session.execute(delete(ChatMessage).where(ChatMessage.session_id.in_(session_ids)))
        await session.execute(delete(ChatSession).where(ChatSession.user_id == user_id))
        order_ids = select(Order.order_id).where(Order.user_id == user_id)
        await session.execute(delete(OrderItem).where(OrderItem.order_id.in_(order_ids)))
        await session.execute(delete(Order).where(Order.user_id == user_id))
        await session.execute(delete(OrderConfirmation).where(OrderConfirmation.user_id == user_id))
        cart_ids = select(Cart.cart_id).where(Cart.user_id == user_id)
        await session.execute(delete(CartItem).where(CartItem.cart_id.in_(cart_ids)))
        await session.execute(delete(ChatTurnLease).where(ChatTurnLease.user_id == user_id))
        await session.execute(delete(Cart).where(Cart.user_id == user_id))
        await session.execute(delete(Profile).where(Profile.user_id == user_id))
        await session.execute(delete(User).where(User.user_id == user_id))
        await session.commit()


class Status429(Exception):
    status_code = 429


class Status503(Exception):
    status_code = 503


class Status413(Exception):
    status_code = 413


def test_provider_failure_is_classified_and_partial_cart_state_is_truthful():
    traces = [
        {
            "tool_name": "add_to_cart",
            "arguments": {"dish_id": "D0018", "quantity": 1},
            "result": {"structuredContent": {"cart_id": "cart-1", "total": 343}},
            "duration_ms": 12,
        }
    ]
    _, cart, confirmation, order = _extract_tool_artifacts(traces)
    content = _failure_content(
        "The Genie provider connection failed. Please try again.",
        cart=cart,
        confirmation=confirmation,
        order=order,
    )
    assert cart == {"cart_id": "cart-1", "total": 343}
    assert "cart state was saved" in content
    assert "No order placement was confirmed" in content
    assert "No order action was taken" not in content
    assert _classify_failure(Status429())[0] == "PROVIDER_RATE_LIMITED"
    assert _classify_failure(Status503())[0] == "PROVIDER_UNAVAILABLE"
    assert _classify_failure(Status413())[0] == "PROVIDER_REQUEST_TOO_LARGE"


async def test_turn_lease_rejects_concurrent_turn_and_releases(client):
    token = eval_token(client)
    user_id = UUID(str(decode_access_token(token)["sub"]))
    first = None
    try:
        first = await acquire_turn_lease(user_id)
        with pytest.raises(AppError, match="Another conversation turn") as caught:
            await acquire_turn_lease(user_id)
        assert caught.value.code == "TURN_IN_PROGRESS"
        await first.release()
        first = None
        second = await acquire_turn_lease(user_id)
        await second.release()
    finally:
        if first is not None:
            await first.release()
        await cleanup_user(token)


async def test_expired_turn_lease_is_recovered(client):
    token = eval_token(client)
    user_id = UUID(str(decode_access_token(token)["sub"]))
    try:
        now = datetime.now(timezone.utc)
        async with SessionFactory() as session:
            async with session.begin():
                await session.execute(delete(ChatTurnLease).where(ChatTurnLease.user_id == user_id))
                session.add(
                    ChatTurnLease(
                        user_id=user_id,
                        lease_id=uuid4(),
                        acquired_at=now - timedelta(minutes=5),
                        expires_at=now - timedelta(seconds=1),
                    )
                )
        lease = await acquire_turn_lease(user_id)
        await lease.release()
    finally:
        await cleanup_user(token)


async def test_stream_error_releases_lease_and_emits_authoritative_cart(monkeypatch):
    class FakeLease:
        released = False

        async def release(self):
            self.released = True

    fake_lease = FakeLease()

    async def fake_run_turn(**_kwargs):
        return TurnOutcome(
            content="The provider timed out. Your latest cart state was saved.",
            traces=[{"tool_name": "add_to_cart", "arguments": {}, "result": {}}],
            cart={"cart_id": "cart-1", "total": 343},
            error={"code": "PROVIDER_TIMEOUT", "message": "The provider timed out."},
        )

    monkeypatch.setattr("app.api.chat.run_turn", fake_run_turn)
    frames = [
        frame
        async for frame in _stream_turn(
            lease=fake_lease,
            user_id=uuid4(),
            session_id=uuid4(),
            token="synthetic-token",
            content="286",
        )
    ]
    joined = "".join(frames)
    assert "event: error" in joined
    assert "PROVIDER_TIMEOUT" in joined
    assert "event: cart" in joined
    assert fake_lease.released is True
