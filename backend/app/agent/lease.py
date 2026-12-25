from __future__ import annotations

import asyncio
import logging
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy import delete, func, update
from sqlalchemy.dialects.postgresql import insert

from app.db import SessionFactory
from app.errors import AppError
from app.models import ChatTurnLease

logger = logging.getLogger(__name__)

# The provider and MCP calls are bounded to seconds, but the lease is deliberately
# longer than a normal turn. Heartbeats keep a live turn from being reclaimed.
LEASE_TTL = timedelta(seconds=180)
HEARTBEAT_INTERVAL = timedelta(seconds=30)


def _expiry() -> datetime:
    return datetime.now(timezone.utc) + LEASE_TTL


@dataclass
class TurnLease:
    user_id: UUID
    lease_id: UUID
    _heartbeat_task: asyncio.Task[None] | None = field(default=None, repr=False)

    def start(self) -> None:
        self._heartbeat_task = asyncio.create_task(self._heartbeat())

    async def _heartbeat(self) -> None:
        while True:
            try:
                await asyncio.sleep(HEARTBEAT_INTERVAL.total_seconds())
                async with SessionFactory() as session:
                    async with session.begin():
                        result = await session.execute(
                            update(ChatTurnLease)
                            .where(
                                ChatTurnLease.user_id == self.user_id,
                                ChatTurnLease.lease_id == self.lease_id,
                                ChatTurnLease.expires_at > func.now(),
                            )
                            .values(expires_at=_expiry())
                        )
                        if result.rowcount != 1:
                            logger.warning("conversation lease was lost before heartbeat")
                            return
            except asyncio.CancelledError:
                raise
            except Exception:
                # A transient heartbeat failure must not interrupt a live turn.
                # Retry on the next interval; expiry remains the bounded recovery
                # mechanism if the process dies.
                logger.warning("conversation lease heartbeat failed", exc_info=False)

    async def release(self) -> None:
        task = self._heartbeat_task
        self._heartbeat_task = None
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
        try:
            async with SessionFactory() as session:
                async with session.begin():
                    await session.execute(
                        delete(ChatTurnLease).where(
                            ChatTurnLease.user_id == self.user_id,
                            ChatTurnLease.lease_id == self.lease_id,
                        )
                    )
        except Exception:
            # Release is best effort; expiry makes a failed cleanup recoverable.
            logger.warning("conversation lease release failed", exc_info=False)


async def acquire_turn_lease(user_id: UUID) -> TurnLease:
    lease_id = uuid4()
    now = datetime.now(timezone.utc)
    async with SessionFactory() as session:
        async with session.begin():
            # Expired rows are reclaimed in the same transaction as acquisition.
            await session.execute(
                delete(ChatTurnLease).where(
                    ChatTurnLease.user_id == user_id,
                    ChatTurnLease.expires_at <= func.now(),
                )
            )
            statement = (
                insert(ChatTurnLease)
                .values(
                    user_id=user_id,
                    lease_id=lease_id,
                    acquired_at=now,
                    expires_at=now + LEASE_TTL,
                )
                .on_conflict_do_nothing(index_elements=[ChatTurnLease.user_id])
                .returning(ChatTurnLease.lease_id)
            )
            result = await session.execute(statement)
            if result.scalar_one_or_none() is None:
                raise AppError(409, "TURN_IN_PROGRESS", "Another conversation turn is in progress.")

    lease = TurnLease(user_id=user_id, lease_id=lease_id)
    lease.start()
    return lease


__all__ = ["TurnLease", "acquire_turn_lease"]
