from __future__ import annotations

from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import AppError
from app.models import Profile, User
from app.repositories.users import UserRepository
from app.schemas.auth import EvalTokenRequest, LoginRequest, RegistrationRequest
from app.security import create_access_token
from app.services.catalogue import resolve_city_centre
from app.services.profiles import (
    create_profile_and_cart,
    normalize_profile_allergens,
    validate_city,
)

password_hasher = PasswordHasher()


def _password_hash(password: str) -> str:
    return password_hasher.hash(password)


def _verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def _invalid_credentials() -> AppError:
    return AppError(
        status_code=401,
        code="INVALID_CREDENTIALS",
        message="The email or password is incorrect.",
    )


async def register_user(session: AsyncSession, request: RegistrationRequest):
    city = validate_city(request.city)
    allergens = normalize_profile_allergens(request.allergens)
    try:
        async with session.begin():
            if await UserRepository.get_by_email(session, request.email):
                raise AppError(
                    status_code=409,
                    code="EMAIL_EXISTS",
                    message="An account with this email already exists.",
                )
            if request.use_city_center:
                centre = await resolve_city_centre(session, city)
                lat, lng, is_estimated = centre.lat, centre.lng, True
            else:
                lat, lng, is_estimated = request.lat, request.lng, False
                assert lat is not None and lng is not None
            user = User(
                email=request.email,
                password_hash=_password_hash(request.password),
                is_eval=False,
            )
            session.add(user)
            await session.flush()
            profile, _ = await create_profile_and_cart(
                session,
                user.user_id,
                address=request.address,
                city=city,
                lat=lat,
                lng=lng,
                is_estimated=is_estimated,
                diet=request.diet.value,
                allergens=allergens,
                budget=request.budget,
            )
    except AppError:
        raise
    except IntegrityError as exc:
        raise AppError(
            status_code=409,
            code="EMAIL_EXISTS",
            message="An account with this email already exists.",
        ) from exc
    except SQLAlchemyError as exc:
        raise AppError(
            status_code=503,
            code="SERVICE_UNAVAILABLE",
            message="The account could not be created.",
        ) from exc
    return user, profile, create_access_token(user.user_id, is_eval=False)


async def login_user(session: AsyncSession, request: LoginRequest):
    user = await UserRepository.get_by_email(session, request.email)
    if user is None or user.is_eval or not user.password_hash:
        raise _invalid_credentials()
    if not _verify_password(request.password, user.password_hash):
        raise _invalid_credentials()
    profile = await session.get(Profile, user.user_id)
    if profile is None:
        raise _invalid_credentials()
    return user, profile, create_access_token(user.user_id, is_eval=False)


async def create_eval_token(session: AsyncSession, request: EvalTokenRequest) -> str:
    city = validate_city(request.city)
    allergens = normalize_profile_allergens(request.allergens)
    try:
        async with session.begin():
            centre = await resolve_city_centre(session, city)
            user = User(
                email=f"eval-{uuid4().hex}@eval.twiggy.local",
                password_hash=None,
                is_eval=True,
            )
            session.add(user)
            await session.flush()
            await create_profile_and_cart(
                session,
                user.user_id,
                address=f"Evaluation city-centre profile, {city}",
                city=city,
                lat=centre.lat,
                lng=centre.lng,
                is_estimated=True,
                diet=request.diet.value,
                allergens=allergens,
                budget=request.budget,
            )
    except AppError:
        raise
    except SQLAlchemyError as exc:
        raise AppError(
            status_code=503,
            code="SERVICE_UNAVAILABLE",
            message="The evaluation identity could not be created.",
        ) from exc
    return create_access_token(user.user_id, is_eval=True)


__all__ = ["create_eval_token", "login_user", "password_hasher", "register_user"]
