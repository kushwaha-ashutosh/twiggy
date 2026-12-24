from __future__ import annotations

from decimal import Decimal
from enum import Enum
from typing import Final, Iterable, Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer


class DietType(str, Enum):
    VEG = "veg"
    JAIN = "jain"
    EGGETARIAN = "eggetarian"
    NONVEG = "nonveg"


class VegType(str, Enum):
    VEG = "veg"
    EGG = "egg"
    NONVEG = "nonveg"


City = Literal["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"]
CanonicalAllergen = Literal[
    "dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"
]

SUPPORTED_CITIES: Final[tuple[str, ...]] = (
    "Bengaluru",
    "Mumbai",
    "Delhi",
    "Hyderabad",
    "Pune",
    "Chennai",
)
CANONICAL_ALLERGENS: Final[frozenset[str]] = frozenset(
    {"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"}
)
ALLERGEN_ALIASES: Final[dict[str, str]] = {
    "milk": "dairy",
    "milk products": "dairy",
    "eggs": "egg",
    "wheat": "gluten",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "soya": "soy",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "treenut": "tree_nut",
}


def normalize_allergen(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Allergen values must be strings")
    normalized = " ".join(value.strip().lower().replace("_", " ").split())
    canonical = normalized.replace(" ", "_")
    if canonical in CANONICAL_ALLERGENS:
        return canonical
    if normalized in ALLERGEN_ALIASES:
        return ALLERGEN_ALIASES[normalized]
    raise ValueError(f"Unsupported allergen: {value}")


def normalize_allergens(values: Iterable[str]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for value in values:
        allergen = normalize_allergen(value)
        if allergen not in seen:
            normalized.append(allergen)
            seen.add(allergen)
    return normalized


class CatalogueSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    @field_serializer("*", when_used="json")
    def serialize_json_values(self, value: object) -> object:
        return float(value) if isinstance(value, Decimal) else value


class CityCentreCoordinates(CatalogueSchema):
    city: City
    lat: Decimal = Field(max_digits=9, decimal_places=6, ge=-90, le=90)
    lng: Decimal = Field(max_digits=9, decimal_places=6, ge=-180, le=180)
    is_estimated: bool = True
