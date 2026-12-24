from __future__ import annotations

from datetime import timedelta
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.exc import SQLAlchemyError

from app.db import SessionFactory
from app.errors import AppError
from app.models import Cart, Profile, User
from app.schemas.auth import RegistrationRequest
from app.security import create_access_token, decode_access_token, rate_limiter
from app.services.auth import register_user


def registration_payload(email: str, *, use_city_center: bool = False) -> dict[str, object]:
    payload: dict[str, object] = {
        "email": email,
        "password": "ExamplePassword123!",
        "address": "14 Demo Road, Bengaluru",
        "city": "Bengaluru",
        "diet": "veg",
        "allergens": ["peanuts", "soy"],
        "budget": 800,
        "use_city_center": use_city_center,
    }
    if not use_city_center:
        payload.update({"lat": 13.03221, "lng": 77.61355})
    return payload


async def remove_user(user_id: str | UUID) -> None:
    parsed_id = UUID(str(user_id))
    async with SessionFactory() as session:
        await session.execute(delete(Cart).where(Cart.user_id == parsed_id))
        await session.execute(delete(Profile).where(Profile.user_id == parsed_id))
        await session.execute(delete(User).where(User.user_id == parsed_id))
        await session.commit()


def test_registration_login_duplicate_and_invalid_password(client: TestClient):
    email = f"stage2-{uuid4().hex}@example.com"
    response = client.post("/api/auth/signup", json=registration_payload(email))
    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"token", "user_id", "email", "profile"}
    assert body["email"] == email
    assert "password_hash" not in body["profile"]
    assert body["profile"]["allergens"] == ["peanut", "soy"]

    async def read_password_hash() -> str:
        async with SessionFactory() as session:
            user = await session.get(User, UUID(body["user_id"]))
            assert user is not None and user.password_hash is not None
            return user.password_hash

    import asyncio

    assert asyncio.run(read_password_hash()).startswith("$argon2id$")

    try:
        duplicate = client.post("/api/auth/signup", json=registration_payload(email))
        assert duplicate.status_code == 409
        assert duplicate.json()["error"]["code"] == "EMAIL_EXISTS"

        wrong_password = client.post(
            "/api/auth/login", json={"email": email, "password": "WrongPassword!"}
        )
        assert wrong_password.status_code == 401
        assert wrong_password.json()["error"]["code"] == "INVALID_CREDENTIALS"

        login = client.post(
            "/api/auth/login",
            json={"email": email.upper(), "password": "ExamplePassword123!"},
        )
        assert login.status_code == 200
        assert login.json()["user_id"] == body["user_id"]
    finally:
        asyncio.run(remove_user(body["user_id"]))


async def test_eval_token_is_fresh_exact_shape_and_isolated(
    client: TestClient, seeded_catalogue
):
    request_body = {"diet": "jain", "allergens": [], "city": "Pune", "budget": 500}
    first = client.post("/api/eval/token", json=request_body)
    second = client.post("/api/eval/token", json=request_body)
    assert first.status_code == 200
    assert second.status_code == 200
    assert set(first.json()) == {"token"}
    assert set(second.json()) == {"token"}
    assert first.json()["token"] != second.json()["token"]

    first_claims = decode_access_token(first.json()["token"])
    second_claims = decode_access_token(second.json()["token"])
    assert first_claims["sub"] != second_claims["sub"]
    assert first_claims["scope"] == "eval"

    first_profile = client.get(
        "/api/profile", headers={"Authorization": f"Bearer {first.json()['token']}"}
    )
    second_profile = client.get(
        "/api/profile", headers={"Authorization": f"Bearer {second.json()['token']}"}
    )
    assert first_profile.status_code == second_profile.status_code == 200
    assert first_profile.json()["user_id"] != second_profile.json()["user_id"]
    assert first_profile.json()["is_estimated"] is True

    async with SessionFactory() as session:
        carts = (
            await session.scalars(
                select(Cart).where(
                    Cart.user_id.in_([UUID(first_claims["sub"]), UUID(second_claims["sub"])])
                )
            )
        ).all()
        assert len(carts) == 2
        assert all(cart.restaurant_id is None and cart.cart_version == 1 for cart in carts)
    await remove_user(first_claims["sub"])
    await remove_user(second_claims["sub"])


def test_invalid_forged_and_expired_tokens_are_rejected(client: TestClient):
    email = f"jwt-{uuid4().hex}@example.com"
    signup = client.post("/api/auth/signup", json=registration_payload(email))
    user_id = signup.json()["user_id"]
    try:
        missing = client.get("/api/profile")
        assert missing.status_code == 401

        forged = jwt.encode(
            {"sub": user_id, "iss": "twiggy-genie", "aud": "twiggy-genie-client"},
            "not-the-signing-key-with-at-least-32-bytes",
            algorithm="HS256",
        )
        assert client.get(
            "/api/profile", headers={"Authorization": f"Bearer {forged}"}
        ).status_code == 401

        expired = create_access_token(
            user_id, is_eval=False, expires_delta=timedelta(seconds=-1)
        )
        expired_response = client.get(
            "/api/profile", headers={"Authorization": f"Bearer {expired}"}
        )
        assert expired_response.status_code == 401
    finally:
        import asyncio

        asyncio.run(remove_user(user_id))


async def test_profile_update_validation_version_and_owner_isolation(client: TestClient):
    first_email = f"profile-a-{uuid4().hex}@example.com"
    second_email = f"profile-b-{uuid4().hex}@example.com"
    first = client.post("/api/auth/signup", json=registration_payload(first_email))
    second = client.post("/api/auth/signup", json=registration_payload(second_email))
    first_id, second_id = first.json()["user_id"], second.json()["user_id"]
    first_token, second_token = first.json()["token"], second.json()["token"]
    try:
        update = client.patch(
            "/api/profile",
            headers={"Authorization": f"Bearer {first_token}"},
            json={"budget": 900, "allergens": ["soya"]},
        )
        assert update.status_code == 200
        assert update.json()["profile_version"] == 2
        assert update.json()["allergens"] == ["soy"]

        async with SessionFactory() as session:
            cart = await session.scalar(select(Cart).where(Cart.user_id == UUID(first_id)))
            assert cart is not None
            assert cart.cart_version == 2
            assert cart.budget_override_approved is False

        unchanged = client.get(
            "/api/profile", headers={"Authorization": f"Bearer {second_token}"}
        )
        assert unchanged.status_code == 200
        assert unchanged.json()["user_id"] == second_id
        assert unchanged.json()["budget"] == 800

        partial_coordinates = client.patch(
            "/api/profile",
            headers={"Authorization": f"Bearer {first_token}"},
            json={"lat": 12.9},
        )
        assert partial_coordinates.status_code == 422

        unsupported_city = client.patch(
            "/api/profile",
            headers={"Authorization": f"Bearer {first_token}"},
            json={"city": "Kolkata", "lat": 22.5, "lng": 88.3},
        )
        assert unsupported_city.status_code == 400
        assert unsupported_city.json()["error"]["code"] == "UNSUPPORTED_CITY"
    finally:
        await remove_user(first_id)
        await remove_user(second_id)


def test_eval_accounts_cannot_password_login_and_rate_limit_is_enforced(
    client: TestClient, seeded_catalogue
):
    response = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Delhi", "budget": 600},
    )
    token = response.json()["token"]
    claims = decode_access_token(token)
    try:
        import asyncio

        async def get_email() -> str:
            async with SessionFactory() as session:
                user = await session.get(User, UUID(claims["sub"]))
                assert user is not None
                return user.email

        email = asyncio.run(get_email())
        rejected = client.post(
            "/api/auth/login", json={"email": email, "password": "Anything123!"}
        )
        assert rejected.status_code == 401
        assert rejected.json()["error"]["code"] == "INVALID_CREDENTIALS"
    finally:
        import asyncio

        asyncio.run(remove_user(claims["sub"]))

    rate_limiter.reset()
    attempts = [
        client.post(
            "/api/auth/login",
            json={"email": "missing@example.com", "password": "Anything123!"},
        )
        for _ in range(11)
    ]
    assert [attempt.status_code for attempt in attempts[-2:]] == [401, 429]


async def test_identity_transaction_rolls_back_when_profile_cart_creation_fails(
    monkeypatch: pytest.MonkeyPatch,
):
    email = f"rollback-{uuid4().hex}@example.com"
    request = RegistrationRequest.model_validate(registration_payload(email))

    async def fail_create(*_args, **_kwargs):
        raise SQLAlchemyError("forced identity bundle failure")

    monkeypatch.setattr("app.services.auth.create_profile_and_cart", fail_create)
    async with SessionFactory() as session:
        with pytest.raises(AppError) as failure:
            await register_user(session, request)
        assert failure.value.code == "SERVICE_UNAVAILABLE"

    async with SessionFactory() as session:
        assert await session.scalar(select(func.count()).where(User.email == email)) == 0
