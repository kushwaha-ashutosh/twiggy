from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


from app.models.catalogue import Dish, Restaurant  # noqa: E402

__all__ = ["Base", "Dish", "Restaurant"]
