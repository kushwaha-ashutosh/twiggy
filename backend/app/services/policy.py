from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from app.schemas.common import DietType, VegType, normalize_allergens


@dataclass(frozen=True)
class PolicyDecision:
    eligible: bool
    violations: tuple[str, ...]


def is_diet_compatible(diet: DietType | str, veg_type: VegType | str, jain_friendly: bool) -> bool:
    resolved_diet = DietType(diet)
    resolved_veg_type = VegType(veg_type)
    if resolved_diet is DietType.VEG:
        return resolved_veg_type is VegType.VEG
    if resolved_diet is DietType.JAIN:
        return resolved_veg_type is VegType.VEG and jain_friendly
    if resolved_diet is DietType.EGGETARIAN:
        return resolved_veg_type in {VegType.VEG, VegType.EGG}
    return True


def allergens_are_safe(dish_allergens: Iterable[str], excluded_allergens: Iterable[str]) -> bool:
    try:
        dish = set(normalize_allergens(dish_allergens))
        excluded = set(normalize_allergens(excluded_allergens))
    except ValueError:
        return False
    return not dish.intersection(excluded)


def spice_is_compatible(
    spice_level: int, min_spice_level: int | None = None, max_spice_level: int | None = None
) -> bool:
    if not 0 <= spice_level <= 5:
        return False
    if min_spice_level is not None and not 0 <= min_spice_level <= 5:
        raise ValueError("min_spice_level must be between 0 and 5")
    if max_spice_level is not None and not 0 <= max_spice_level <= 5:
        raise ValueError("max_spice_level must be between 0 and 5")
    if (
        min_spice_level is not None
        and max_spice_level is not None
        and min_spice_level > max_spice_level
    ):
        raise ValueError("min_spice_level cannot exceed max_spice_level")
    return (min_spice_level is None or spice_level >= min_spice_level) and (
        max_spice_level is None or spice_level <= max_spice_level
    )


def evaluate_dish_policy(
    *,
    diet: DietType | str,
    veg_type: VegType | str,
    jain_friendly: bool,
    dish_allergens: Iterable[str],
    excluded_allergens: Iterable[str],
    spice_level: int,
    min_spice_level: int | None = None,
    max_spice_level: int | None = None,
    restaurant_is_open: bool = True,
) -> PolicyDecision:
    violations: list[str] = []
    try:
        diet_ok = is_diet_compatible(diet, veg_type, jain_friendly)
    except ValueError:
        diet_ok = False
    if not diet_ok:
        violations.append("DIET_VIOLATION")
    if not allergens_are_safe(dish_allergens, excluded_allergens):
        violations.append("ALLERGEN_VIOLATION")
    if not spice_is_compatible(spice_level, min_spice_level, max_spice_level):
        violations.append("SPICE_LEVEL_VIOLATION")
    if not restaurant_is_open:
        violations.append("RESTAURANT_CLOSED")
    return PolicyDecision(eligible=not violations, violations=tuple(violations))
