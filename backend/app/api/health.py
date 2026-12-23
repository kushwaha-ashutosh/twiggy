import asyncio
import logging
import re
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_db
from app.errors import AppError

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"]


def _safe_database_target(database_url: str) -> str:
    parsed = urlsplit(database_url)
    database = parsed.path.lstrip("/") or "<default>"
    host = parsed.hostname or "<unset>"
    port = parsed.port or "<default>"
    return f"scheme={parsed.scheme} host={host} port={port} database={database}"


def _safe_exception_message(message: str) -> str:
    message = re.sub(r"(?i)(://)[^@\s]+@", r"\1[REDACTED]@", message)
    return re.sub(r"(?i)(password|passwd)=\S+", r"\1=[REDACTED]", message)


@router.get("/health", response_model=HealthResponse)
async def health(session: AsyncSession = Depends(get_db)) -> HealthResponse:
    loop_name = type(asyncio.get_running_loop()).__name__
    database_target = _safe_database_target(get_settings().database_url)
    logger.info("Health database check loop=%s target=%s", loop_name, database_target)
    try:
        await session.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        logger.error(
            "Health database check failed loop=%s target=%s exception=%s: %s",
            loop_name,
            database_target,
            type(exc).__name__,
            _safe_exception_message(str(exc)),
        )
        raise AppError(
            status_code=503,
            code="SERVICE_UNAVAILABLE",
            message="The database is unavailable.",
        ) from exc
    return HealthResponse(status="ok")
