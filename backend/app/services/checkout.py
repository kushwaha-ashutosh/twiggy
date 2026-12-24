from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import delete
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import AppError
from app.models import CartItem, Order, OrderConfirmation, OrderItem, OrderStatus, Profile
from app.repositories.orders import (
    get_confirmation,
    get_order_by_confirmation,
    invalidate_active_confirmations,
)
from app.schemas.order import OrderItemSnapshot, OrderResponse, PreviewResponse
from app.services.cart import (
    _cart_items_and_dishes,
    _effective_budget,
    _identity_bundle_for_update,
    _raise_mutation_violations,
    _validate_proposed_lines,
)
from app.services.simulator import reconcile_order

CONFIRMATION_TTL = timedelta(minutes=5)


def _json_number(value: Decimal) -> int | float:
    decimal_value = Decimal(value)
    if decimal_value == decimal_value.to_integral_value():
        return int(decimal_value)
    return float(decimal_value)


def _snapshot_items(items: list[CartItem], dishes: dict[str, object]) -> list[dict[str, object]]:
    return [
        {
            "dish_id": item.dish_id,
            "name": dishes[item.dish_id].name,
            "quantity": item.quantity,
            "price": _json_number(dishes[item.dish_id].price),
        }
        for item in sorted(items, key=lambda value: value.dish_id)
    ]


def _canonical_items(items: object) -> list[tuple[str, str, int, Decimal]]:
    if not isinstance(items, list):
        return []
    result: list[tuple[str, str, int, Decimal]] = []
    for item in items:
        if not isinstance(item, dict):
            return []
        try:
            result.append(
                (
                    str(item["dish_id"]),
                    str(item["name"]),
                    int(item["quantity"]),
                    Decimal(str(item["price"])),
                )
            )
        except (KeyError, TypeError, ValueError, ArithmeticError):
            return []
    return result


async def _load_current_snapshot(
    session: AsyncSession, profile: Profile, cart: object
) -> tuple[list[CartItem], dict[str, object], str, Decimal, Decimal, int, list[dict[str, object]]]:
    items, dishes = await _cart_items_and_dishes(session, cart)
    quantities = {item.dish_id: item.quantity for item in items}
    if not quantities:
        raise AppError(409, "EMPTY_CART", "The cart must contain at least one item.")
    restaurant_id, total, eta_minutes, violations = _validate_proposed_lines(
        profile, cart, quantities, dishes
    )
    _raise_mutation_violations(violations, total, _effective_budget(profile, cart))
    if restaurant_id is None or eta_minutes is None:
        raise AppError(409, "EMPTY_CART", "The cart must contain at least one item.")
    effective_budget = _effective_budget(profile, cart)
    return (
        items,
        dishes,
        restaurant_id,
        total,
        effective_budget,
        eta_minutes,
        _snapshot_items(items, dishes),
    )


def _preview_response(confirmation: OrderConfirmation) -> PreviewResponse:
    return PreviewResponse(
        confirmation_id=confirmation.confirmation_id,
        cart_id=confirmation.cart_id,
        cart_version=confirmation.cart_version,
        profile_version=confirmation.profile_version,
        restaurant_id=confirmation.restaurant_id,
        items=[OrderItemSnapshot.model_validate(item) for item in confirmation.items],
        budget=confirmation.budget,
        total=confirmation.total,
        eta_minutes=confirmation.eta_minutes,
        address=confirmation.address,
        city=confirmation.city,
        lat=confirmation.lat,
        lng=confirmation.lng,
        is_estimated=confirmation.is_estimated,
        created_at=confirmation.created_at,
        expires_at=confirmation.expires_at,
        high_value_required=confirmation.total > Decimal("2000"),
    )


def _order_response(order: Order) -> OrderResponse:
    return OrderResponse(
        order_id=order.order_id,
        user_id=order.user_id,
        confirmation_id=order.confirmation_id,
        restaurant_id=order.restaurant_id,
        status=order.status,
        budget=order.budget,
        total=order.total,
        eta_minutes=order.eta_minutes,
        address=order.address,
        city=order.city,
        lat=order.lat,
        lng=order.lng,
        is_estimated=order.is_estimated,
        items=[
            OrderItemSnapshot(
                dish_id=item.dish_id,
                name=item.name,
                quantity=item.quantity,
                price=item.price,
            )
            for item in sorted(order.items, key=lambda value: value.dish_id)
        ],
        placed_at=order.placed_at,
        accepted_at=order.accepted_at,
        preparing_at=order.preparing_at,
        out_for_delivery_at=order.out_for_delivery_at,
        delivered_at=order.delivered_at,
        cancelled_at=order.cancelled_at,
    )


async def preview_order(session: AsyncSession, user_id: UUID) -> PreviewResponse:
    try:
        async with session.begin():
            profile, cart = await _identity_bundle_for_update(session, user_id)
            (
                items,
                dishes,
                restaurant_id,
                total,
                budget,
                eta_minutes,
                snapshot,
            ) = await _load_current_snapshot(session, profile, cart)
            now = datetime.now(timezone.utc)
            await invalidate_active_confirmations(session, cart.cart_id, now)
            confirmation = OrderConfirmation(
                confirmation_id=uuid4(),
                user_id=user_id,
                cart_id=cart.cart_id,
                cart_version=cart.cart_version,
                profile_version=profile.profile_version,
                restaurant_id=restaurant_id,
                items=snapshot,
                budget=budget,
                total=total,
                eta_minutes=eta_minutes,
                address=profile.address,
                city=profile.city,
                lat=profile.lat,
                lng=profile.lng,
                is_estimated=profile.is_estimated,
                created_at=now,
                expires_at=now + CONFIRMATION_TTL,
            )
            session.add(confirmation)
            await session.flush()
            del items, dishes
    except AppError:
        raise
    except SQLAlchemyError as exc:
        raise AppError(
            503, "SERVICE_UNAVAILABLE", "The order preview could not be created."
        ) from exc
    return _preview_response(confirmation)


def _confirmation_matches_current(
    confirmation: OrderConfirmation,
    profile: Profile,
    cart: object,
    restaurant_id: str,
    total: Decimal,
    budget: Decimal,
    eta_minutes: int,
    snapshot: list[dict[str, object]],
) -> bool:
    return (
        confirmation.cart_id == cart.cart_id
        and confirmation.cart_version == cart.cart_version
        and confirmation.profile_version == profile.profile_version
        and confirmation.restaurant_id == restaurant_id
        and Decimal(confirmation.total) == total
        and Decimal(confirmation.budget) == budget
        and confirmation.eta_minutes == eta_minutes
        and confirmation.address == profile.address
        and confirmation.city == profile.city
        and Decimal(confirmation.lat) == Decimal(profile.lat)
        and Decimal(confirmation.lng) == Decimal(profile.lng)
        and confirmation.is_estimated == profile.is_estimated
        and _canonical_items(confirmation.items) == _canonical_items(snapshot)
    )


async def _persist_order(
    session: AsyncSession,
    confirmation: OrderConfirmation,
    user_id: UUID,
    items: list[CartItem],
    dishes: dict[str, object],
) -> Order:
    order = Order(
        user_id=user_id,
        confirmation_id=confirmation.confirmation_id,
        restaurant_id=confirmation.restaurant_id,
        status=OrderStatus.PLACED,
        budget=confirmation.budget,
        total=confirmation.total,
        eta_minutes=confirmation.eta_minutes,
        address=confirmation.address,
        city=confirmation.city,
        lat=confirmation.lat,
        lng=confirmation.lng,
        is_estimated=confirmation.is_estimated,
    )
    order.items = [
        OrderItem(
            dish_id=item.dish_id,
            name=dishes[item.dish_id].name,
            quantity=item.quantity,
            price=dishes[item.dish_id].price,
        )
        for item in sorted(items, key=lambda value: value.dish_id)
    ]
    session.add(order)
    confirmation.consumed_at = datetime.now(timezone.utc)
    return order


async def place_order(
    session: AsyncSession,
    user_id: UUID,
    confirmation_id: UUID,
    *,
    high_value_approved: bool = False,
) -> tuple[OrderResponse, bool]:
    pending_high_value: tuple[UUID, Decimal] | None = None
    response: OrderResponse | None = None
    created = False
    try:
        async with session.begin():
            profile, cart = await _identity_bundle_for_update(session, user_id)
            confirmation = await get_confirmation(
                session, user_id, confirmation_id, for_update=True
            )
            if confirmation is None:
                raise AppError(404, "NOT_FOUND", "The requested confirmation was not found.")

            if confirmation.consumed_at is not None:
                existing = await get_order_by_confirmation(session, user_id, confirmation_id)
                if existing is None:
                    raise AppError(409, "INVALID_CONFIRMATION", "The confirmation is not usable.")
                reconcile_order(existing)
                response = _order_response(existing)
            else:
                now = datetime.now(timezone.utc)
                if confirmation.invalidated_at is not None:
                    raise AppError(
                        409, "INVALID_CONFIRMATION", "The confirmation is no longer valid."
                    )
                if confirmation.expires_at <= now:
                    raise AppError(409, "CONFIRMATION_EXPIRED", "The confirmation has expired.")
                if (
                    confirmation.cart_id != cart.cart_id
                    or confirmation.profile_version != profile.profile_version
                ):
                    raise AppError(
                        409,
                        "CONFIRMATION_STALE",
                        "The confirmation no longer matches the current profile or cart.",
                    )
                (
                    items,
                    dishes,
                    restaurant_id,
                    total,
                    budget,
                    eta_minutes,
                    snapshot,
                ) = await _load_current_snapshot(session, profile, cart)
                if not _confirmation_matches_current(
                    confirmation, profile, cart, restaurant_id, total, budget, eta_minutes, snapshot
                ):
                    raise AppError(
                        409,
                        "CONFIRMATION_STALE",
                        "The confirmation no longer matches the current cart.",
                    )
                if total <= Decimal("2000") and high_value_approved:
                    raise AppError(
                        422,
                        "VALIDATION_ERROR",
                        "High-value approval is not required for this order.",
                    )
                if total > Decimal("2000") and confirmation.standard_approved_at is None:
                    if high_value_approved:
                        raise AppError(
                            409,
                            "HIGH_VALUE_CONFIRMATION_REQUIRED",
                            "The standard confirmation must be completed before "
                            "high-value approval.",
                            {
                                "confirmation_id": str(confirmation.confirmation_id),
                                "total": _json_number(total),
                            },
                        )
                    confirmation.standard_approved_at = now
                    pending_high_value = (confirmation.confirmation_id, total)
                elif total > Decimal("2000") and not high_value_approved:
                    raise AppError(
                        409,
                        "HIGH_VALUE_CONFIRMATION_REQUIRED",
                        "Total exceeds ₹2,000. Please confirm again.",
                        {
                            "confirmation_id": str(confirmation.confirmation_id),
                            "total": _json_number(total),
                        },
                    )
                else:
                    if total > Decimal("2000"):
                        confirmation.high_value_approved_at = now
                    order = await _persist_order(session, confirmation, user_id, items, dishes)
                    await session.execute(delete(CartItem).where(CartItem.cart_id == cart.cart_id))
                    cart.restaurant_id = None
                    cart.budget = None
                    cart.budget_override_approved = False
                    cart.diet = None
                    cart.allergens = []
                    cart.max_eta_minutes = None
                    cart.min_spice_level = None
                    cart.max_spice_level = None
                    cart.cuisine = None
                    cart.cart_version += 1
                    cart.updated_at = now
                    await session.flush()
                    await session.refresh(order, attribute_names=["items"])
                    response = _order_response(order)
                    created = True
    except AppError:
        raise
    except SQLAlchemyError as exc:
        raise AppError(503, "SERVICE_UNAVAILABLE", "The order could not be placed.") from exc
    if pending_high_value is not None:
        raise AppError(
            409,
            "HIGH_VALUE_CONFIRMATION_REQUIRED",
            "Total exceeds ₹2,000. Please confirm again.",
            {
                "confirmation_id": str(pending_high_value[0]),
                "total": _json_number(pending_high_value[1]),
            },
        )
    assert response is not None
    return response, created


__all__ = ["CONFIRMATION_TTL", "_order_response", "place_order", "preview_order"]
