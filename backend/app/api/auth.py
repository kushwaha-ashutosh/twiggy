from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.schemas.auth import AuthResponse, LoginRequest, RegistrationRequest
from app.security import enforce_rate_limit
from app.services.auth import login_user, register_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def signup(
    request_body: RegistrationRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> AuthResponse:
    enforce_rate_limit(request, "signup", limit=10)
    user, profile, token = await register_user(session, request_body)
    return AuthResponse(
        token=token,
        user_id=user.user_id,
        email=user.email,
        profile=profile,
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    request_body: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> AuthResponse:
    enforce_rate_limit(request, "login", limit=10)
    user, profile, token = await login_user(session, request_body)
    return AuthResponse(
        token=token,
        user_id=user.user_id,
        email=user.email,
        profile=profile,
    )


__all__ = ["router"]
