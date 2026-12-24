from __future__ import annotations

import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID

import jwt
from fastapi import Request

from app.config import get_settings
from app.errors import AppError


@lru_cache(maxsize=1)
def _jwt_signing_secret() -> str:
    settings = get_settings()
    configured = settings.jwt_secret.get_secret_value().strip() if settings.jwt_secret else ""
    if configured:
        return configured
    if settings.app_env == "production":
        raise RuntimeError("JWT_SECRET must be configured in production")
    return secrets.token_urlsafe(32)


def create_access_token(
    user_id: UUID | str,
    *,
    is_eval: bool,
    expires_delta: timedelta | None = None,
    now: datetime | None = None,
) -> str:
    settings = get_settings()
    issued_at = now or datetime.now(timezone.utc)
    lifetime = expires_delta or timedelta(minutes=settings.jwt_ttl_minutes)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": issued_at,
        "exp": issued_at + lifetime,
        "scope": "eval" if is_eval else "user",
    }
    return jwt.encode(payload, _jwt_signing_secret(), algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        claims = jwt.decode(
            token,
            _jwt_signing_secret(),
            algorithms=["HS256"],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            options={"require": ["sub", "iss", "aud", "iat", "exp", "scope"]},
        )
    except (jwt.PyJWTError, ValueError, RuntimeError) as exc:
        raise AppError(
            status_code=401,
            code="UNAUTHORIZED",
            message="Authentication credentials are invalid or expired.",
        ) from exc
    if claims.get("scope") not in {"user", "eval"}:
        raise AppError(
            status_code=401,
            code="UNAUTHORIZED",
            message="Authentication credentials are invalid or expired.",
        )
    try:
        UUID(str(claims["sub"]))
    except (KeyError, ValueError, TypeError) as exc:
        raise AppError(
            status_code=401,
            code="UNAUTHORIZED",
            message="Authentication credentials are invalid or expired.",
        ) from exc
    return claims


class InMemoryRateLimiter:
    """Single-process limiter; shared deployments need a shared limiter later."""

    def __init__(self) -> None:
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, *, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            events = self._events[key]
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= limit:
                retry_after = max(1, int(events[0] + window_seconds - now))
                raise AppError(
                    status_code=429,
                    code="RATE_LIMITED",
                    message="Too many requests. Please try again later.",
                    details={"retry_after_seconds": retry_after},
                )
            events.append(now)

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


rate_limiter = InMemoryRateLimiter()


def request_rate_key(request: Request, scope: str) -> str:
    host = request.client.host if request.client else "unknown"
    return f"{scope}:{host}"


def enforce_rate_limit(request: Request, scope: str, *, limit: int) -> None:
    rate_limiter.check(request_rate_key(request, scope), limit=limit, window_seconds=60)


__all__ = [
    "create_access_token",
    "decode_access_token",
    "enforce_rate_limit",
    "rate_limiter",
]
