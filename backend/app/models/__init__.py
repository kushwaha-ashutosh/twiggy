# ruff: noqa: E402, I001

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


from app.models.catalogue import Dish, Restaurant  # noqa: E402
from app.models.user import Profile, User  # noqa: E402
from app.models.cart import Cart, CartItem  # noqa: E402

__all__ = ["Base", "Cart", "CartItem", "Dish", "Profile", "Restaurant", "User"]
