import pytest

from app.schemas.common import DietType, VegType
from app.services.eta import calculate_eta_minutes, calculate_multi_item_eta, haversine_distance_km
from app.services.policy import (
    allergens_are_safe,
    evaluate_dish_policy,
    is_diet_compatible,
    spice_is_compatible,
)


@pytest.mark.parametrize(
    ("diet", "veg_type", "jain_friendly", "expected"),
    [
        (DietType.VEG, VegType.VEG, False, True),
        (DietType.VEG, VegType.EGG, False, False),
        (DietType.JAIN, VegType.VEG, True, True),
        (DietType.JAIN, VegType.VEG, False, False),
        (DietType.EGGETARIAN, VegType.EGG, False, True),
        (DietType.NONVEG, VegType.NONVEG, False, True),
    ],
)
def test_diet_and_jain_policy(diet, veg_type, jain_friendly, expected):
    assert is_diet_compatible(diet, veg_type, jain_friendly) is expected


def test_allergen_normalization_and_fail_closed_behavior():
    assert allergens_are_safe(["milk", "tree nuts"], ["dairy"]) is False
    assert allergens_are_safe(["soya"], ["soy"]) is False
    assert allergens_are_safe(["gluten"], ["peanut"]) is True
    assert allergens_are_safe(["unknown-allergen"], []) is False


def test_spice_range_closed_restaurant_and_combined_policy():
    assert spice_is_compatible(3, min_spice_level=2, max_spice_level=4) is True
    assert spice_is_compatible(5, max_spice_level=4) is False
    decision = evaluate_dish_policy(
        diet=DietType.JAIN,
        veg_type=VegType.VEG,
        jain_friendly=True,
        dish_allergens=[],
        excluded_allergens=[],
        spice_level=2,
        restaurant_is_open=False,
    )
    assert decision.eligible is False
    assert decision.violations == ("RESTAURANT_CLOSED",)
    with pytest.raises(ValueError):
        spice_is_compatible(2, min_spice_level=4, max_spice_level=1)


def test_haversine_eta_uses_city_coordinates_and_max_item_prep():
    distance = haversine_distance_km(12.971600, 77.594600, 12.971600, 77.594600)
    assert distance == 0
    assert calculate_eta_minutes(12.971600, 77.594600, 12.971600, 77.594600, 14) == 14
    assert calculate_multi_item_eta(
        12.971600, 77.594600, 12.971600, 77.594600, [10, 14, 12]
    ) == 14
