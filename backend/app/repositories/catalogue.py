from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.catalogue import Dish, Restaurant


class CatalogueRepository:
    @staticmethod
    async def get_restaurants(session: AsyncSession, city: str | None = None) -> list[Restaurant]:
        statement = select(Restaurant).order_by(Restaurant.restaurant_id)
        if city is not None:
            statement = statement.where(Restaurant.city == city)
        result = await session.execute(statement)
        return list(result.scalars().all())

    @staticmethod
    async def get_dishes(session: AsyncSession, restaurant_id: str | None = None) -> list[Dish]:
        statement = select(Dish).order_by(Dish.dish_id)
        if restaurant_id is not None:
            statement = statement.where(Dish.restaurant_id == restaurant_id)
        result = await session.execute(statement)
        return list(result.scalars().all())

    @staticmethod
    async def get_city_coordinates(
        session: AsyncSession, city: str
    ) -> Sequence[tuple[Decimal, Decimal]]:
        statement = select(Restaurant.lat, Restaurant.lng).where(Restaurant.city == city)
        result = await session.execute(statement)
        return list(result.all())

    @staticmethod
    async def count_catalogue(session: AsyncSession) -> tuple[int, int]:
        restaurant_count = await session.scalar(select(func.count()).select_from(Restaurant))
        dish_count = await session.scalar(select(func.count()).select_from(Dish))
        return int(restaurant_count or 0), int(dish_count or 0)
