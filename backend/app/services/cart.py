from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.errors import AppError
from app.models import Cart, CartItem, Dish, Profile, Restaurant
from app.repositories.carts import CartRepository
from app.repositories.orders import invalidate_active_confirmations
from app.schemas.cart import (
    CartConstraints,
    CartItemResponse,
    CartMutationRequest,
    CartResponse,
)
from app.schemas.common import DietType
from app.services.discovery import (
    _effective_budget,
    _policy_violations,
)
from app.services.eta import calculate_eta_minutes
from app.services.profiles import normalize_profile_allergens

_ADDITIONAL_DIET_OPTIONS: dict[DietType, set[DietType]] = {
    DietType.VEG: {DietType.VEG, DietType.JAIN},
    DietType.JAIN: {DietType.JAIN},
    DietType.EGGETARIAN: {DietType.VEG, DietType.JAIN, DietType.EGGETARIAN},
    DietType.NONVEG: {
        DietType.VEG,
        DietType.JAIN,
        DietType.EGGETARIAN,
        DietType.NONVEG,
    },
}


def _to_paise(amount: Decimal) -> int:
    return int((amount * 100).to_integral_value())


def _from_paise(amount: int) -> Decimal:
    return (Decimal(amount) / 100).quantize(Decimal("0.01"))


def _diet_constraint_is_safe(profile: Profile, cart: Cart) -> bool:
    if cart.diet is None:
        return True
    return DietType(cart.diet) in _ADDITIONAL_DIET_OPTIONS[DietType(profile.diet)]


def _constraint_snapshot(cart: Cart) -> tuple[object, ...]:
    return (
        cart.budget,
        cart.budget_override_approved,
        cart.diet,
        tuple(cart.allergens or []),
        cart.max_eta_minutes,
        cart.min_spice_level,
        cart.max_spice_level,
        cart.cuisine,
    )


def _raise_constraint_error(message: str) -> None:
    raise AppError(409, "REQUEST_CONSTRAINT_VIOLATION", message)


def _apply_constraints(
    cart: Cart, profile: Profile, patch: CartConstraints | None
) -> bool:
    if patch is None:
        return False

    fields = patch.model_fields_set
    before = _constraint_snapshot(cart)
    for field in fields:
        value = getattr(patch, field)
        if field == "allergens":
            value = normalize_profile_allergens(list(value))
        if field == "cuisine" and value is not None:
            value = value.strip()
        setattr(cart, field, value)

    budget_changed = "budget" in fields
    approval_supplied = "budget_override_approved" in fields
    if budget_changed:
        if cart.budget is None or cart.budget <= profile.budget:
            # A lower or reset cap never retains an old override approval.
            cart.budget_override_approved = False
        elif not (approval_supplied and patch.budget_override_approved):
            raise AppError(
                409,
                "BUDGET_OVERRIDE_REQUIRED",
                "An explicit budget override is required above the profile budget.",
                {"budget": str(cart.budget), "profile_budget": str(profile.budget)},
            )
        else:
            cart.budget_override_approved = True
    elif approval_supplied:
        if cart.budget is None and patch.budget_override_approved:
            raise AppError(
                409,
                "BUDGET_OVERRIDE_REQUIRED",
                "A budget is required before approving a budget override.",
            )
        if (
            not patch.budget_override_approved
            and cart.budget is not None
            and cart.budget > profile.budget
        ):
            raise AppError(
                409,
                "BUDGET_OVERRIDE_REQUIRED",
                "The explicit budget override is required for this cap.",
            )

    if not _diet_constraint_is_safe(profile, cart):
        _raise_constraint_error("Cart diet constraints cannot relax the saved profile diet.")
    if (
        cart.min_spice_level is not None
        and cart.max_spice_level is not None
        and cart.min_spice_level > cart.max_spice_level
    ):
        raise AppError(422, "VALIDATION_ERROR", "min_spice_level cannot exceed max_spice_level.")
    return before != _constraint_snapshot(cart)


async def _identity_bundle_for_update(
    session: AsyncSession, user_id: UUID
) -> tuple[Profile, Cart]:
    # Keep this order stable for all cart/profile mutations. It is row-level locking,
    # not an advisory or session lock, and therefore remains compatible with Neon
    # transaction pooling.
    profile = await session.scalar(
        select(Profile).where(Profile.user_id == user_id).with_for_update()
    )
    cart = await CartRepository.get_by_user_id(session, user_id, for_update=True)
    if profile is None or cart is None:
        raise AppError(404, "NOT_FOUND", "The requested cart was not found.")
    return profile, cart


async def _identity_bundle(session: AsyncSession, user_id: UUID) -> tuple[Profile, Cart]:
    profile = await session.get(Profile, user_id)
    cart = await session.scalar(select(Cart).where(Cart.user_id == user_id))
    if profile is None or cart is None:
        raise AppError(404, "NOT_FOUND", "The requested cart was not found.")
    return profile, cart


async def _cart_items_and_dishes(
    session: AsyncSession, cart: Cart
) -> tuple[list[CartItem], dict[str, Dish]]:
    items = list(
        (
            await session.scalars(
                select(CartItem).where(CartItem.cart_id == cart.cart_id).order_by(CartItem.dish_id)
            )
        ).all()
    )
    dish_ids = [item.dish_id for item in items]
    if not dish_ids:
        return items, {}
    dishes = list(
        (
            await session.scalars(
                select(Dish)
                .options(selectinload(Dish.restaurant))
                .where(Dish.dish_id.in_(dish_ids))
            )
        ).all()
    )
    return items, {dish.dish_id: dish for dish in dishes}


async def _load_dish(session: AsyncSession, dish_id: str) -> Dish:
    dish = await session.scalar(
        select(Dish).options(selectinload(Dish.restaurant)).where(Dish.dish_id == dish_id)
    )
    if dish is None:
        raise AppError(404, "NOT_FOUND", "The requested dish was not found.")
    return dish


def _line_violations(
    profile: Profile,
    cart: Cart,
    dish: Dish,
    restaurant: Restaurant,
    quantity: int,
    budget: Decimal,
) -> list[str]:
    violations: list[str] = []
    if restaurant.city != profile.city:
        violations.append("REQUEST_CONSTRAINT_VIOLATION")
    if not _diet_constraint_is_safe(profile, cart):
        violations.append("REQUEST_CONSTRAINT_VIOLATION")
    violations.extend(
        _policy_violations(
            profile=profile,
            cart=cart,
            dish=dish,
            restaurant=restaurant,
            budget=budget,
            quantity=quantity,
        )
    )
    return list(dict.fromkeys(violations))


def _validate_proposed_lines(
    profile: Profile,
    cart: Cart,
    quantities: dict[str, int],
    dishes: dict[str, Dish],
) -> tuple[str | None, Decimal, int | None, list[str]]:
    if not quantities:
        return None, Decimal("0.00"), None, []
    restaurant_ids = {dishes[dish_id].restaurant_id for dish_id in quantities}
    if len(restaurant_ids) != 1:
        _raise_constraint_error("A cart can contain dishes from only one restaurant.")
    restaurant_id = next(iter(restaurant_ids))
    restaurant = dishes[next(iter(quantities))].restaurant
    if restaurant is None or restaurant.restaurant_id != restaurant_id:
        raise AppError(404, "NOT_FOUND", "The requested restaurant was not found.")

    effective_budget = _effective_budget(profile, cart)
    violations: list[str] = []
    if (
        cart.budget is not None
        and cart.budget > profile.budget
        and not cart.budget_override_approved
    ):
        violations.append("BUDGET_OVERRIDE_REQUIRED")

    total_paise = 0
    eta_minutes: int | None = None
    for dish_id, quantity in quantities.items():
        dish = dishes[dish_id]
        line_violations = _line_violations(
            profile, cart, dish, restaurant, quantity, effective_budget
        )
        violations.extend(line_violations)
        total_paise += _to_paise(Decimal(dish.price)) * quantity
        eta = calculate_eta_minutes(
            restaurant.lat, restaurant.lng, profile.lat, profile.lng, dish.prep_minutes
        )
        eta_minutes = eta if eta_minutes is None else max(eta_minutes, eta)
    if total_paise > _to_paise(Decimal(effective_budget)):
        violations.append("BUDGET_EXCEEDED")
    if (
        cart.max_eta_minutes is not None
        and eta_minutes is not None
        and eta_minutes > cart.max_eta_minutes
    ):
        violations.append("ETA_EXCEEDED")
    return restaurant_id, _from_paise(total_paise), eta_minutes, list(dict.fromkeys(violations))


def _raise_mutation_violations(violations: list[str], total: Decimal, budget: Decimal) -> None:
    if not violations:
        return
    status = (
        403
        if any(code in violations for code in ("DIET_VIOLATION", "ALLERGEN_VIOLATION"))
        else 409
    )
    priority = (
        "REQUEST_CONSTRAINT_VIOLATION",
        "BUDGET_OVERRIDE_REQUIRED",
        "BUDGET_EXCEEDED",
        "ETA_EXCEEDED",
        "RESTAURANT_CLOSED",
        "SPICE_LEVEL_VIOLATION",
        "DIET_VIOLATION",
        "ALLERGEN_VIOLATION",
    )
    code = next((candidate for candidate in priority if candidate in violations), violations[0])
    raise AppError(
        status,
        code,
        "The cart mutation violates a saved or requested cart policy.",
        {"violations": violations, "total": str(total), "budget": str(budget)},
    )


def _cart_response(
    profile: Profile, cart: Cart, quantities: dict[str, int], dishes: dict[str, Dish]
) -> CartResponse:
    effective_budget = _effective_budget(profile, cart)
    items: list[CartItemResponse] = []
    violations: list[str] = []
    total_paise = 0
    eta_minutes: int | None = None

    if (
        cart.budget is not None
        and cart.budget > profile.budget
        and not cart.budget_override_approved
    ):
        violations.append("BUDGET_OVERRIDE_REQUIRED")
    for dish_id in sorted(quantities):
        dish = dishes[dish_id]
        restaurant = dish.restaurant
        if restaurant is None:
            violations.append("NOT_FOUND")
            continue
        quantity = quantities[dish_id]
        line_total = _from_paise(_to_paise(Decimal(dish.price)) * quantity)
        total_paise += _to_paise(Decimal(dish.price)) * quantity
        items.append(
            CartItemResponse(
                dish_id=dish.dish_id,
                name=dish.name,
                quantity=quantity,
                price=dish.price,
                line_total=line_total,
            )
        )
        violations.extend(
            _line_violations(profile, cart, dish, restaurant, quantity, effective_budget)
        )
        eta = calculate_eta_minutes(
            restaurant.lat, restaurant.lng, profile.lat, profile.lng, dish.prep_minutes
        )
        eta_minutes = eta if eta_minutes is None else max(eta_minutes, eta)
    if total_paise > _to_paise(Decimal(effective_budget)):
        violations.append("BUDGET_EXCEEDED")
    if (
        cart.max_eta_minutes is not None
        and eta_minutes is not None
        and eta_minutes > cart.max_eta_minutes
    ):
        violations.append("ETA_EXCEEDED")
    violations = list(dict.fromkeys(violations))
    return CartResponse(
        cart_id=cart.cart_id,
        user_id=cart.user_id,
        restaurant_id=cart.restaurant_id if quantities else None,
        cart_version=cart.cart_version,
        constraints=CartConstraints(
            budget=cart.budget,
            budget_override_approved=cart.budget_override_approved,
            diet=cart.diet,
            allergens=list(cart.allergens or []),
            max_eta_minutes=cart.max_eta_minutes,
            min_spice_level=cart.min_spice_level,
            max_spice_level=cart.max_spice_level,
            cuisine=cart.cuisine,
        ),
        effective_budget=effective_budget,
        items=items,
        total=_from_paise(total_paise),
        eta_minutes=eta_minutes,
        violations=violations,
        updated_at=cart.updated_at,
    )


async def get_cart(session: AsyncSession, user_id: UUID) -> CartResponse:
    profile, cart = await _identity_bundle(session, user_id)
    items, dishes = await _cart_items_and_dishes(session, cart)
    quantities = {item.dish_id: item.quantity for item in items}
    return _cart_response(profile, cart, quantities, dishes)


async def mutate_cart(
    session: AsyncSession, user_id: UUID, request: CartMutationRequest
) -> CartResponse:
    response: CartResponse | None = None
    try:
        async with session.begin():
            profile, cart = await _identity_bundle_for_update(session, user_id)
            items, dishes = await _cart_items_and_dishes(session, cart)
            original_quantities = {item.dish_id: item.quantity for item in items}
            quantities = dict(original_quantities)
            original_constraints = _constraint_snapshot(cart)
            original_restaurant_id = cart.restaurant_id
            _apply_constraints(cart, profile, request.constraints)

            if request.operation == "constraints":
                pass
            elif request.operation == "remove":
                if request.dish_id not in quantities:
                    raise AppError(404, "NOT_FOUND", "The requested cart line was not found.")
                del quantities[request.dish_id]
            else:
                if request.operation == "replace":
                    if request.replace_dish_id not in quantities:
                        raise AppError(
                            404, "NOT_FOUND", "The requested cart line was not found."
                        )
                    new_dish = await _load_dish(session, request.dish_id)
                    dishes[new_dish.dish_id] = new_dish
                    del quantities[request.replace_dish_id]
                    quantities[request.dish_id] = (
                        quantities.get(request.dish_id, 0) + request.quantity
                    )
                else:
                    if request.dish_id not in dishes:
                        dishes[request.dish_id] = await _load_dish(session, request.dish_id)
                    if request.operation == "set":
                        if request.quantity == 0:
                            if request.dish_id not in quantities:
                                raise AppError(
                                    404, "NOT_FOUND", "The requested cart line was not found."
                                )
                            del quantities[request.dish_id]
                        else:
                            if request.dish_id not in quantities:
                                raise AppError(
                                    404, "NOT_FOUND", "The requested cart line was not found."
                                )
                            quantities[request.dish_id] = request.quantity
                    else:
                        quantities[request.dish_id] = (
                            quantities.get(request.dish_id, 0) + (request.quantity or 1)
                        )
                if any(quantity > 99 for quantity in quantities.values()):
                    raise AppError(422, "VALIDATION_ERROR", "Cart quantities cannot exceed 99.")

                required_ids = set(quantities) | set(original_quantities)
                missing_ids = required_ids - set(dishes)
                for dish_id in missing_ids:
                    dishes[dish_id] = await _load_dish(session, dish_id)
                if quantities:
                    restaurant_ids = {dishes[dish_id].restaurant_id for dish_id in quantities}
                    if len(restaurant_ids) != 1:
                        raise AppError(
                            409,
                            "CROSS_RESTAURANT_CART",
                            "A cart cannot contain dishes from multiple restaurants.",
                        )
                    if cart.restaurant_id is not None and cart.restaurant_id not in restaurant_ids:
                        raise AppError(
                            409,
                            "CROSS_RESTAURANT_CART",
                            "Use clear before starting a cart for another restaurant.",
                        )
                    if request.operation in {"add", "replace"} or (
                        request.operation == "set" and request.quantity != 0
                    ):
                        restaurant_id, total, _, violations = _validate_proposed_lines(
                            profile, cart, quantities, dishes
                        )
                        _raise_mutation_violations(
                            violations, total, _effective_budget(profile, cart)
                        )
                        cart.restaurant_id = restaurant_id
                elif request.operation != "constraints":
                    cart.restaurant_id = None

            changed = (
                original_quantities != quantities
                or original_constraints != _constraint_snapshot(cart)
                or original_restaurant_id != cart.restaurant_id
            )
            if changed:
                now = datetime.now(timezone.utc)
                current_items = {item.dish_id: item for item in items}
                for dish_id, item in current_items.items():
                    if dish_id not in quantities:
                        await session.delete(item)
                    elif item.quantity != quantities[dish_id]:
                        item.quantity = quantities[dish_id]
                        item.updated_at = now
                for dish_id, quantity in quantities.items():
                    if dish_id not in current_items:
                        session.add(
                            CartItem(cart_id=cart.cart_id, dish_id=dish_id, quantity=quantity)
                        )
                cart.cart_version += 1
                cart.updated_at = now
                await invalidate_active_confirmations(session, cart.cart_id, now)
                await session.flush()
            response = _cart_response(profile, cart, quantities, dishes)
    except AppError:
        raise
    except SQLAlchemyError as exc:
        raise AppError(
            503, "SERVICE_UNAVAILABLE", "The cart mutation could not be completed."
        ) from exc
    assert response is not None
    return response


async def clear_cart(session: AsyncSession, user_id: UUID) -> CartResponse:
    response: CartResponse | None = None
    try:
        async with session.begin():
            profile, cart = await _identity_bundle_for_update(session, user_id)
            items, dishes = await _cart_items_and_dishes(session, cart)
            changed = bool(items) or cart.restaurant_id is not None or any(
                (
                    cart.budget is not None,
                    cart.budget_override_approved,
                    cart.diet is not None,
                    bool(cart.allergens),
                    cart.max_eta_minutes is not None,
                    cart.min_spice_level is not None,
                    cart.max_spice_level is not None,
                    cart.cuisine is not None,
                )
            )
            if changed:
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
                cart.updated_at = datetime.now(timezone.utc)
                await invalidate_active_confirmations(session, cart.cart_id, cart.updated_at)
                await session.flush()
            response = _cart_response(profile, cart, {}, {})
    except AppError:
        raise
    except SQLAlchemyError as exc:
        raise AppError(503, "SERVICE_UNAVAILABLE", "The cart could not be cleared.") from exc
    assert response is not None
    return response


__all__ = ["clear_cart", "get_cart", "mutate_cart"]
