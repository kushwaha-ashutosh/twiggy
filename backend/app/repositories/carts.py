from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Cart


class CartRepository:
    @staticmethod
    async def get_by_user_id(
        session: AsyncSession, user_id: UUID, *, for_update: bool = False
    ) -> Cart | None:
        statement = select(Cart).where(Cart.user_id == user_id)
        if for_update:
            statement = statement.with_for_update()
        return await session.scalar(statement)


__all__ = ["CartRepository"]
