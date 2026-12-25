# ruff: noqa: E402, I001

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


from app.models.catalogue import Dish, Restaurant  # noqa: E402
from app.models.user import Profile, User  # noqa: E402
from app.models.cart import Cart, CartItem  # noqa: E402
from app.models.order import Order, OrderConfirmation, OrderItem, OrderStatus  # noqa: E402
from app.models.chat import (  # noqa: E402
    ApprovalStage,
    ChatMessage,
    ChatRole,
    ChatSession,
    ChatTurnLease,
)

__all__ = [
    "Base",
    "ApprovalStage",
    "Cart",
    "CartItem",
    "ChatMessage",
    "ChatRole",
    "ChatSession",
    "ChatTurnLease",
    "Dish",
    "Order",
    "OrderConfirmation",
    "OrderItem",
    "OrderStatus",
    "Profile",
    "Restaurant",
    "User",
]
