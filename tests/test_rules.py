import pytest

from backend.catalog import DISHES
from backend.rules import (
    Allergen,
    Diet,
    SpendingReason,
    allergen_conflicts,
    conflicts,
    parse_allergens,
    parse_diet,
    reasons_to_ask_again,
    spending_limit,
    stricter_diet,
)


@pytest.mark.parametrize(
    ("diet", "veg_types"),
    [
        (Diet.VEG, {"veg"}),
        (Diet.JAIN, {"veg"}),
        (Diet.EGGETARIAN, {"veg", "egg"}),
        (Diet.NONVEG, {"veg", "egg", "nonveg"}),
    ],
)
def test_diet_across_every_dish(diet, veg_types):
    allowed = [dish for dish in DISHES.values() if not conflicts(dish, diet, [])]
    assert {dish.veg_type for dish in allowed} == veg_types
    if diet is Diet.JAIN:
        assert all(dish.jain_friendly for dish in allowed)


@pytest.mark.parametrize("allergen", list(Allergen))
def test_allergens_across_every_dish(allergen):
    for dish in DISHES.values():
        expected = [f"contains {allergen}"] if allergen in dish.allergens else []
        assert conflicts(dish, Diet.NONVEG, [allergen]) == expected


def test_conflicts_name_the_allergen():
    lemon_rice = next(dish for dish in DISHES.values() if dish.name == "Lemon Rice")
    assert allergen_conflicts(lemon_rice, [Allergen.PEANUT, Allergen.SOY]) == [Allergen.PEANUT]


def test_diet_names_people_use():
    assert parse_diet("Vegetarian") == Diet.VEG
    assert parse_diet("non-veg") == Diet.NONVEG
    with pytest.raises(ValueError, match="keto"):
        parse_diet("keto")


def test_the_stricter_diet_wins():
    assert stricter_diet(Diet.VEG, Diet.NONVEG) == Diet.VEG
    assert stricter_diet(Diet.NONVEG, Diet.JAIN) == Diet.JAIN
    assert stricter_diet(Diet.VEG, None) == Diet.VEG


def test_allergen_names_people_use():
    assert parse_allergens(["Peanuts", "tree nuts"]) == [Allergen.PEANUT, Allergen.TREE_NUT]
    assert parse_allergens(["nuts"]) == [Allergen.PEANUT, Allergen.TREE_NUT]
    assert parse_allergens(["Milk", "dairy"]) == [Allergen.DAIRY]


def test_unknown_allergen_is_not_ignored():
    with pytest.raises(ValueError, match="sesame"):
        parse_allergens(["peanut", "sesame"])


def test_spending_limit():
    assert spending_limit(300) == 300
    assert spending_limit(300, approximate=True) == 330


@pytest.mark.parametrize(
    ("total", "limit", "budget", "expected"),
    [
        (300, 300, None, []),
        (301, 300, None, [SpendingReason.OVER_STATED_LIMIT]),
        (450, 500, 400, []),
        (450, None, 400, [SpendingReason.OVER_PROFILE_BUDGET]),
        (2000, None, None, []),
        (2001, None, None, [SpendingReason.LARGE_ORDER]),
        (2176, 300, 500, [SpendingReason.OVER_STATED_LIMIT, SpendingReason.LARGE_ORDER]),
    ],
)
def test_when_to_ask_again(total, limit, budget, expected):
    assert reasons_to_ask_again(total, limit, budget) == expected
