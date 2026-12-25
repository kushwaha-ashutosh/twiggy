from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.db import engine
from app.errors import AppError


def _advisory_key(user_id: UUID) -> int:
    return int.from_bytes(user_id.bytes[:8], byteorder="big", signed=True)


@dataclass
class TurnLease:
    connection: AsyncConnection
    key: int

    async def release(self) -> None:
        try:
            await self.connection.execute(
                text("SELECT pg_advisory_unlock(:key)"), {"key": self.key}
            )
            await self.connection.commit()
        finally:
            await self.connection.close()


async def acquire_turn_lease(user_id: UUID) -> TurnLease:
    connection = await engine.connect()
    key = _advisory_key(user_id)
    try:
        result = await connection.execute(
            text("SELECT pg_try_advisory_lock(:key)"), {"key": key}
        )
        acquired = bool(result.scalar())
        await connection.commit()
        if not acquired:
            await connection.close()
            raise AppError(409, "TURN_IN_PROGRESS", "Another conversation turn is in progress.")
        return TurnLease(connection=connection, key=key)
    except AppError:
        raise
    except Exception:
        await connection.close()
        raise


__all__ = ["TurnLease", "acquire_turn_lease"]
