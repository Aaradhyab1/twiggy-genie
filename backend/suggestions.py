import logging
import random
import time
from collections import Counter
from datetime import datetime
from itertools import islice
from zoneinfo import ZoneInfo

import httpx2
from pydantic import BaseModel

from backend import catalog, orders
from backend.accounts import User
from backend.catalog import City, ClosestDish, Cuisine, SearchFilters
from backend.order_status import OrderStatus

logger = logging.getLogger(__name__)

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
WEATHER_TIMEOUT_SECONDS = 2
WEATHER_KEPT_SECONDS = 1800
HOT_FROM_CELSIUS = 33
HOW_MANY = 3
PICKS_SHOWN = 6
# One order of something doesn't make it a habit.
USUAL_AFTER_ORDERS = 2

# The hour each part of the day starts, with dishes that suit it.
PARTS_OF_DAY = [
    (5, "breakfast", ["Idli Sambar", "Masala Dosa", "Aloo Paratha", "Rava Upma", "Medu Vada"]),
    (11, "lunch", ["Veg Thali", "Hyderabadi Chicken Biryani", "Paneer Butter Masala"]),
    (16, "an evening snack", ["Vada Pav", "Chicken Kathi Roll", "Pav Bhaji", "Bhel Puri"]),
    (19, "dinner", ["Dal Makhani", "Butter Chicken", "Paneer Butter Masala"]),
    (23, "a late bite", ["Chicken Kathi Roll", "Masala Dosa", "Rasmalai"]),
]
RAINY_DAY = ["Medu Vada", "Pav Bhaji", "Chilli Paneer"]
HOT_DAY = ["Fruit Custard", "Quinoa Salad", "Paneer Tikka Salad"]
# Fills the gaps when a diet, an allergy or the budget rules out the rest.
ANY_TIME = ["Masala Dosa", "Idli Sambar", "Jeera Rice", "Millet Khichdi", "Veg Hakka Noodles"]


class Weather(BaseModel):
    celsius: float
    raining: bool


class SuggestedDish(ClosestDish):
    """A dish the user can have, along with where it's from."""


class Suggestions(BaseModel):
    title: str
    weather: Weather | None
    usual: SuggestedDish | None
    dishes: list[SuggestedDish]


class Picks(BaseModel):
    exact: bool
    """False when nothing fitted, and these only come close."""
    dishes: list[SuggestedDish]


_weather: dict[City, tuple[float, Weather | None]] = {}


def current_weather(city: City) -> Weather | None:
    """None when the weather service doesn't answer. Suggestions then go by the time alone."""
    checked_at, weather = _weather.get(city, (0, None))
    if checked_at and time.monotonic() - checked_at < WEATHER_KEPT_SECONDS:
        return weather
    centre = catalog.CITY_CENTRES[city]
    try:
        response = httpx2.get(
            WEATHER_URL,
            params={
                "latitude": centre.lat,
                "longitude": centre.lng,
                "current": "temperature_2m,precipitation",
            },
            timeout=WEATHER_TIMEOUT_SECONDS,
        )
        now = response.raise_for_status().json()["current"]
        weather = Weather(celsius=now["temperature_2m"], raining=now["precipitation"] > 0)
    except (httpx2.HTTPError, ValueError, KeyError, TypeError) as error:
        logger.warning("No weather for %s: %r", city, error)
        weather = None
    _weather[city] = (time.monotonic(), weather)
    return weather


def _find(name: str, user: User) -> SuggestedDish | None:
    """The best rated one nearby that fits the user's diet, allergies and budget."""
    results = catalog.search(
        SearchFilters(
            city=user.city,
            query=name,
            diet=user.diet,
            exclude_allergens=user.allergens,
            max_price=user.budget,
            limit=20,
        ),
        user.location,
    )
    for restaurant in results.restaurants:
        for dish in restaurant.top_dishes:
            # Searching for a masala dosa also finds Mysore masala dosas.
            if dish.name.partition(" (")[0] == name:
                return SuggestedDish(
                    **dish.model_dump(),
                    restaurant_id=restaurant.id,
                    restaurant_name=restaurant.name,
                )
    return None


def cuisines(user: User) -> list[Cuisine]:
    """The ones with something open in the user's city that they can eat."""
    return [cuisine for cuisine in Cuisine if pick(user, cuisine).exact]


def pick(
    user: User,
    cuisine: Cuisine | None = None,
    max_price: int | None = None,
    max_eta_minutes: int | None = None,
    min_spice: int = 0,
    max_spice: int = 5,
) -> Picks:
    """One dish from each of the best restaurants that fit what the user tapped."""
    results = catalog.search(
        SearchFilters(
            city=user.city,
            cuisine=cuisine,
            diet=user.diet,
            exclude_allergens=user.allergens,
            max_price=max_price,
            max_eta_minutes=max_eta_minutes,
            min_spice=min_spice,
            max_spice=max_spice,
            limit=PICKS_SHOWN,
        ),
        user.location,
    )
    if not results.restaurants:
        close = [SuggestedDish(**dish.model_dump()) for dish in results.closest_dishes]
        return Picks(exact=False, dishes=close)
    dishes = [
        SuggestedDish(
            **restaurant.top_dishes[0].model_dump(),
            restaurant_id=restaurant.id,
            restaurant_name=restaurant.name,
        )
        for restaurant in results.restaurants
    ]
    return Picks(exact=True, dishes=dishes)


def surprise(user: User) -> SuggestedDish | None:
    """Something random the user can have, from a well-rated restaurant and within budget."""
    results = catalog.search(
        SearchFilters(
            city=user.city,
            diet=user.diet,
            exclude_allergens=user.allergens,
            max_price=user.budget,
            limit=20,
        ),
        user.location,
    )
    if not results.restaurants:
        return None
    restaurant = random.choice(results.restaurants)
    return SuggestedDish(
        **random.choice(restaurant.top_dishes).model_dump(),
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
    )


def usual_dish(user: User) -> SuggestedDish | None:
    """What the user orders most, if they can still have it."""
    counts = Counter(
        item.dish_id
        for order in orders.list_orders(user.id)
        if order.status != OrderStatus.CANCELLED
        for item in order.items
    )
    for dish_id, count in counts.most_common():
        if count < USUAL_AFTER_ORDERS:
            return None
        restaurant = catalog.RESTAURANTS[catalog.DISHES[dish_id].restaurant_id]
        if restaurant.city != user.city or not restaurant.is_open:
            continue
        menu = catalog.get_menu(restaurant.id, user.location, user.diet, user.allergens)
        dish = next(dish for dish in menu.dishes if dish.id == dish_id)
        if not dish.conflicts:
            return SuggestedDish(
                **dish.model_dump(exclude={"conflicts"}),
                restaurant_id=restaurant.id,
                restaurant_name=restaurant.name,
            )
    return None


def suggest(user: User, now: datetime | None = None) -> Suggestions:
    now = now or datetime.now(ZoneInfo("Asia/Kolkata"))
    # Before 5 am still counts as last night.
    _, meal, names = next(
        (part for part in reversed(PARTS_OF_DAY) if now.hour >= part[0]), PARTS_OF_DAY[-1]
    )
    weather = current_weather(user.city)
    title = f"Good for {meal}"
    if weather and weather.raining:
        title, names = f"It's raining, so something hot for {meal}?", RAINY_DAY + names
    elif weather and weather.celsius >= HOT_FROM_CELSIUS:
        title, names = (
            f"It's {weather.celsius:.0f}°C, so something cool for {meal}?",
            HOT_DAY + names,
        )

    found = (_find(name, user) for name in dict.fromkeys(names + ANY_TIME))
    dishes = list(islice((dish for dish in found if dish), HOW_MANY))
    return Suggestions(title=title, weather=weather, usual=usual_dish(user), dishes=dishes)
