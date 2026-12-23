from enum import StrEnum
from typing import Protocol

CONFIRM_AGAIN_ABOVE = 2000
APPROXIMATE_MARGIN_PERCENT = 10


class Diet(StrEnum):
    VEG = "veg"
    JAIN = "jain"
    EGGETARIAN = "eggetarian"
    NONVEG = "nonveg"


class Allergen(StrEnum):
    DAIRY = "dairy"
    EGG = "egg"
    GLUTEN = "gluten"
    PEANUT = "peanut"
    SHELLFISH = "shellfish"
    SOY = "soy"
    TREE_NUT = "tree_nut"


class SpendingReason(StrEnum):
    OVER_STATED_LIMIT = "over_stated_limit"
    OVER_PROFILE_BUDGET = "over_profile_budget"
    LARGE_ORDER = "large_order"


class DishFacts(Protocol):
    veg_type: str
    jain_friendly: bool
    allergens: list[Allergen]


DIET_ALIASES = {
    "vegetarian": Diet.VEG,
    "eggitarian": Diet.EGGETARIAN,
    "non_veg": Diet.NONVEG,
    "non_vegetarian": Diet.NONVEG,
}

# Each diet allows everything the ones before it do.
STRICTEST_DIET_FIRST = [Diet.JAIN, Diet.VEG, Diet.EGGETARIAN, Diet.NONVEG]

ALLERGEN_ALIASES = {
    "milk": {Allergen.DAIRY},
    "lactose": {Allergen.DAIRY},
    "eggs": {Allergen.EGG},
    "wheat": {Allergen.GLUTEN},
    "groundnut": {Allergen.PEANUT},
    "groundnuts": {Allergen.PEANUT},
    "peanuts": {Allergen.PEANUT},
    "prawn": {Allergen.SHELLFISH},
    "prawns": {Allergen.SHELLFISH},
    "shrimp": {Allergen.SHELLFISH},
    "crab": {Allergen.SHELLFISH},
    "soya": {Allergen.SOY},
    "cashew": {Allergen.TREE_NUT},
    "almond": {Allergen.TREE_NUT},
    "tree_nuts": {Allergen.TREE_NUT},
    "nut": {Allergen.PEANUT, Allergen.TREE_NUT},
    "nuts": {Allergen.PEANUT, Allergen.TREE_NUT},
}


def _key(name: str) -> str:
    return name.strip().lower().replace(" ", "_").replace("-", "_")


def parse_diet(name: str) -> Diet:
    key = _key(name)
    if key in DIET_ALIASES:
        return DIET_ALIASES[key]
    if key in list(Diet):
        return Diet(key)
    raise ValueError(f"'{name}' isn't a diet Twiggy knows. Use one of: {', '.join(Diet)}.")


def stricter_diet(first: Diet, second: Diet | None) -> Diet:
    return min(first, second or first, key=STRICTEST_DIET_FIRST.index)


def parse_allergens(names: list[str]) -> list[Allergen]:
    """Raises ValueError for an allergen the menu data doesn't cover, so it is never ignored."""
    found: set[Allergen] = set()
    for name in names:
        key = _key(name)
        if key in ALLERGEN_ALIASES:
            found |= ALLERGEN_ALIASES[key]
        elif key in list(Allergen):
            found.add(Allergen(key))
        else:
            known = ", ".join(Allergen)
            raise ValueError(f"The menus have no information about '{name}'. Known allergens: {known}.")
    return sorted(found)


def fits_diet(dish: DishFacts, diet: Diet) -> bool:
    match diet:
        case Diet.NONVEG:
            return True
        case Diet.EGGETARIAN:
            return dish.veg_type in ("veg", "egg")
        case Diet.VEG:
            return dish.veg_type == "veg"
        case Diet.JAIN:
            return dish.veg_type == "veg" and dish.jain_friendly


def allergen_conflicts(dish: DishFacts, allergens: list[Allergen]) -> list[Allergen]:
    return sorted(set(dish.allergens) & set(allergens))


def conflicts(dish: DishFacts, diet: Diet, allergens: list[Allergen]) -> list[str]:
    """Why this person can't have the dish. Empty when they can."""
    reasons = [] if fits_diet(dish, diet) else [f"doesn't fit a {diet} diet"]
    return reasons + [f"contains {name}" for name in allergen_conflicts(dish, allergens)]


def spending_limit(amount: int, approximate: bool = False) -> int:
    """'Under 300' is exact. 'Around 300' leaves some room."""
    if approximate:
        return amount * (100 + APPROXIMATE_MARGIN_PERCENT) // 100
    return amount


def reasons_to_ask_again(
    total: int, stated_limit: int | None = None, profile_budget: int | None = None
) -> list[SpendingReason]:
    """The profile budget only counts when the user gave no limit for this order."""
    reasons = []
    if stated_limit is not None:
        if total > stated_limit:
            reasons.append(SpendingReason.OVER_STATED_LIMIT)
    elif profile_budget is not None and total > profile_budget:
        reasons.append(SpendingReason.OVER_PROFILE_BUDGET)
    if total > CONFIRM_AGAIN_ABOVE:
        reasons.append(SpendingReason.LARGE_ORDER)
    return reasons
