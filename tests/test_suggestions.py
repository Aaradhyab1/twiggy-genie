from datetime import datetime

import httpx2
import pytest

from backend import accounts, suggestions
from backend.accounts import Profile
from backend.catalog import RESTAURANTS, City, Cuisine
from backend.suggestions import Weather

MYSORE_DOSA = "D2114"


@pytest.fixture
def weather(monkeypatch):
    def set_weather(value):
        monkeypatch.setattr(suggestions, "current_weather", lambda _: value)

    set_weather(None)
    return set_weather


@pytest.fixture
def user(database):
    profile = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 300}
    return accounts.create_user(Profile(**profile))


def at(hour):
    return datetime(2026, 1, 1, hour)


@pytest.mark.parametrize(
    "hour, title",
    [(2, "a late bite"), (8, "breakfast"), (13, "lunch"), (17, "an evening snack"), (20, "dinner")],
)
def test_time_of_day(weather, user, hour, title):
    found = suggestions.suggest(user, at(hour))
    assert found.title == f"Good for {title}"
    assert len(found.dishes) == suggestions.HOW_MANY
    for dish in found.dishes:
        assert dish.veg_type == "veg" and "peanut" not in dish.allergens and dish.price <= 300


def test_weather_changes_the_suggestions(weather, user):
    weather(Weather(celsius=24, raining=True))
    rainy = suggestions.suggest(user, at(17))
    assert "raining" in rainy.title and rainy.dishes[0].name.startswith("Medu Vada")
    weather(Weather(celsius=36, raining=False))
    assert "36°C" in suggestions.suggest(user, at(17)).title


def test_weather_service_being_down(monkeypatch):
    def fail(*_, **__):
        raise httpx2.ConnectTimeout("too slow")

    monkeypatch.setattr(suggestions, "_weather", {})
    monkeypatch.setattr(suggestions.httpx2, "get", fail)
    assert suggestions.current_weather(City.PUNE) is None


def test_reading_the_weather(monkeypatch):
    body = {"current": {"temperature_2m": 23.4, "precipitation": 0.6}}
    request = httpx2.Request("GET", suggestions.WEATHER_URL)
    calls = []

    def answer(*_, **__):
        calls.append(1)
        return httpx2.Response(200, json=body, request=request)

    monkeypatch.setattr(suggestions, "_weather", {})
    monkeypatch.setattr(suggestions.httpx2, "get", answer)
    for _ in range(2):
        assert suggestions.current_weather(City.PUNE) == Weather(celsius=23.4, raining=True)
    assert len(calls) == 1


def test_the_usual_needs_a_second_order(client, weather, new_assistant):
    assistant = new_assistant(diet="veg")
    headers = {"Authorization": f"Bearer {assistant.token}"}

    def usual():
        return client.get("/api/suggestions", headers=headers).json()["usual"]

    for expected in (None, MYSORE_DOSA):
        assistant.call("add_to_cart", dish_id=MYSORE_DOSA)
        preview = assistant.call("preview_order")
        assistant.call("place_order", confirmation_id=preview["confirmation_id"])
        dish = usual()
        assert (dish and dish["id"]) == expected

    # A new diet or city rules the old favourite out.
    profile = {"diet": "jain", "allergens": [], "city": "Bengaluru"}
    assert client.put("/api/profile", json=profile, headers=headers).status_code == 200
    assert usual() is None


def test_suggestions_need_a_login(client):
    client.cookies.clear()
    assert client.get("/api/suggestions").status_code == 401


def test_picking_by_tapping(user):
    picks = suggestions.pick(user, Cuisine.SOUTH_INDIAN, max_price=300, min_spice=3)
    assert picks.exact and picks.dishes
    assert len({dish.restaurant_id for dish in picks.dishes}) == len(picks.dishes)
    for dish in picks.dishes:
        assert RESTAURANTS[dish.restaurant_id].cuisine == Cuisine.SOUTH_INDIAN
        assert dish.veg_type == "veg" and "peanut" not in dish.allergens
        assert dish.price <= 300 and dish.spice_level >= 3


def test_nothing_fitting_shows_the_closest(user):
    picks = suggestions.pick(user, max_price=1)
    assert not picks.exact and picks.dishes


def test_a_surprise_still_follows_the_rules(client, new_assistant):
    jain = new_assistant(diet="jain", allergens=["dairy", "peanut"], budget=250)
    headers = {"Authorization": f"Bearer {jain.token}"}
    names = set()
    for _ in range(30):
        dish = client.get("/api/dishes/surprise", headers=headers).json()
        assert dish["jain_friendly"] and dish["price"] <= 250
        assert not {"dairy", "peanut"} & {*dish["allergens"]}
        names.add(dish["id"])
    assert len(names) > 1

    broke = new_assistant(budget=1)
    headers = {"Authorization": f"Bearer {broke.token}"}
    assert client.get("/api/dishes/surprise", headers=headers).json() is None


def test_only_cuisines_with_something_to_eat_are_listed(client, new_assistant):
    listed = {}
    for diet in ("nonveg", "jain"):
        headers = {"Authorization": f"Bearer {new_assistant(diet=diet).token}"}
        listed[diet] = client.get("/api/cuisines", headers=headers).json()
        for cuisine in Cuisine:
            found = client.get(f"/api/dishes?cuisine={cuisine}", headers=headers).json()
            assert (cuisine in listed[diet]) == found["exact"]
    assert "South Indian" in listed["nonveg"] and "Biryani" not in listed["nonveg"]
    assert set(listed["jain"]) <= set(listed["nonveg"])


def test_picking_needs_a_login_and_valid_choices(client, new_assistant):
    client.cookies.clear()
    assert client.get("/api/dishes").status_code == 401
    headers = {"Authorization": f"Bearer {new_assistant().token}"}
    assert client.get("/api/dishes?cuisine=Thai", headers=headers).status_code == 422
