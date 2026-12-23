import json
import math
import re
from collections import Counter
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.errors import RequestError
from backend.rules import Allergen, Diet, conflicts, spending_limit

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
TRAVEL_KMPH = 25
EARTH_RADIUS_KM = 6371
DISHES_PER_RESULT = 3
CLOSEST_DISHES = 3
FILLER_WORDS = {"a", "an", "and", "dish", "food", "for", "from", "in", "some", "the", "with"}


class City(StrEnum):
    BENGALURU = "Bengaluru"
    CHENNAI = "Chennai"
    DELHI = "Delhi"
    HYDERABAD = "Hyderabad"
    MUMBAI = "Mumbai"
    PUNE = "Pune"


CITY_ALIASES = {
    "bangalore": City.BENGALURU,
    "madras": City.CHENNAI,
    "new delhi": City.DELHI,
    "bombay": City.MUMBAI,
    "poona": City.PUNE,
}


def parse_city(name: str) -> City:
    key = name.strip().lower()
    if key in CITY_ALIASES:
        return CITY_ALIASES[key]
    for city in City:
        if city.lower() == key:
            return city
    raise ValueError(f"Twiggy isn't in '{name}' yet. It delivers in {', '.join(City)}.")


class Cuisine(StrEnum):
    BIRYANI = "Biryani"
    CHINESE = "Chinese"
    DESSERTS = "Desserts"
    HEALTHY = "Healthy"
    NORTH_INDIAN = "North Indian"
    SEAFOOD = "Seafood"
    SOUTH_INDIAN = "South Indian"
    STREET_FOOD = "Street Food"


class Location(BaseModel):
    lat: float
    lng: float


class Restaurant(BaseModel):
    """Leaves out the dataset's description: some of them contain planted instructions."""

    id: str
    name: str
    city: City
    cuisine: Cuisine
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int


class Dish(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int
    allergens: list[Allergen]
    price: int
    prep_minutes: int
    rating: float


class DishResult(BaseModel):
    id: str
    name: str
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int = Field(description="0 is not spicy, 5 is the hottest")
    allergens: list[Allergen]
    price: int = Field(description="Rupees")
    rating: float
    eta_minutes: int = Field(description="Preparation plus travel time")


class RestaurantInfo(BaseModel):
    id: str
    name: str
    city: City
    cuisine: Cuisine
    rating: float
    is_open: bool = Field(description="Only open restaurants take orders")
    open_hours: str


class RestaurantResult(RestaurantInfo):
    matching_dish_count: int
    top_dishes: list[DishResult]


class ClosestDish(DishResult):
    restaurant_id: str
    restaurant_name: str


class SearchResults(BaseModel):
    restaurant_count: int
    restaurants: list[RestaurantResult]
    closest_dishes: list[ClosestDish] = Field(
        description="Filled only when nothing matched. These miss the price or time limit, "
        "so offer them and wait for a yes."
    )
    left_out: dict[str, int] = Field(
        description="How many matching dishes were hidden, by reason, such as 'contains peanut'"
    )


class MenuDish(DishResult):
    conflicts: list[str] = Field(description="Why this user can't order it. Empty when they can.")


class Menu(BaseModel):
    restaurant: RestaurantInfo
    dishes: list[MenuDish]


class SearchFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: City
    query: str = Field("", max_length=100)
    cuisine: Cuisine | None = None
    diet: Diet = Diet.NONVEG
    exclude_allergens: list[Allergen] = []
    max_price: int | None = Field(None, ge=1)
    price_is_approximate: bool = False
    min_rating: float | None = Field(None, ge=0, le=5)
    max_eta_minutes: int | None = Field(None, ge=1)
    min_spice: int = Field(0, ge=0, le=5)
    max_spice: int = Field(5, ge=0, le=5)
    include_closed: bool = False
    sort_by: Literal["rating", "price", "eta"] = "rating"
    limit: int = Field(10, ge=1, le=20)


def _load(filename: str) -> list[dict]:
    return json.loads((DATA_DIR / filename).read_text(encoding="utf-8"))


RESTAURANTS = {row["id"]: Restaurant(**row) for row in _load("restaurants.json")}
DISHES = {row["id"]: Dish(**row) for row in _load("dishes.json")}
MENUS: dict[str, list[Dish]] = {restaurant_id: [] for restaurant_id in RESTAURANTS}
for _dish in DISHES.values():
    MENUS[_dish.restaurant_id].append(_dish)


def city_centre(city: City) -> Location:
    places = [r for r in RESTAURANTS.values() if r.city == city]
    return Location(
        lat=sum(r.lat for r in places) / len(places),
        lng=sum(r.lng for r in places) / len(places),
    )


CITY_CENTRES = {city: city_centre(city) for city in City}


def distance_km(a: Location | Restaurant, b: Location | Restaurant) -> float:
    lat_a, lat_b = math.radians(a.lat), math.radians(b.lat)
    d_lat, d_lng = lat_b - lat_a, math.radians(b.lng - a.lng)
    h = math.sin(d_lat / 2) ** 2 + math.cos(lat_a) * math.cos(lat_b) * math.sin(d_lng / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def eta_minutes(restaurant: Restaurant, prep_minutes: int, deliver_to: Location | None = None) -> int:
    destination = deliver_to or CITY_CENTRES[restaurant.city]
    travel = distance_km(restaurant, destination) / TRAVEL_KMPH * 60
    return math.ceil(prep_minutes + travel)


def _words(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {word.removesuffix("s") for word in words if word not in FILLER_WORDS}


DISH_WORDS = {
    dish.id: _words(f"{dish.name} {RESTAURANTS[dish.restaurant_id].cuisine}")
    for dish in DISHES.values()
}


def _names_restaurant(words: set[str], restaurant: Restaurant) -> bool:
    """True for 'Dosa Junction' or 'Dosa Junction 7', but not for 'dosa' alone."""
    *brand, number = restaurant.name.split()
    asked_numbers = {word for word in words if word.isdigit()}
    return _words(" ".join(brand)) <= words and asked_numbers <= {number}


def _dish_result(dish: Dish, restaurant: Restaurant, deliver_to: Location | None) -> DishResult:
    return DishResult(
        **dish.model_dump(exclude={"restaurant_id", "prep_minutes"}),
        eta_minutes=eta_minutes(restaurant, dish.prep_minutes, deliver_to),
    )


def restaurant_info(restaurant: Restaurant) -> RestaurantInfo:
    return RestaurantInfo(**restaurant.model_dump(include=set(RestaurantInfo.model_fields)))


def _sort_key(sort_by: str):
    if sort_by == "price":
        return lambda dish: (dish.price, -dish.rating, dish.eta_minutes)
    if sort_by == "eta":
        return lambda dish: (dish.eta_minutes, -dish.rating, dish.price)
    return lambda dish: (-dish.rating, dish.eta_minutes, dish.price)


def _matches(
    filters: SearchFilters, deliver_to: Location | None, left_out: Counter[str] | None = None
) -> list[tuple[Restaurant, list[DishResult]]]:
    words = _words(filters.query)
    price_limit = filters.max_price and spending_limit(
        filters.max_price, filters.price_is_approximate
    )
    found = []
    for restaurant in RESTAURANTS.values():
        if (
            restaurant.city != filters.city
            or (filters.cuisine and restaurant.cuisine != filters.cuisine)
            or (filters.min_rating is not None and restaurant.rating < filters.min_rating)
            or not (restaurant.is_open or filters.include_closed)
        ):
            continue

        whole_menu = _names_restaurant(words, restaurant)
        dishes = []
        for dish in MENUS[restaurant.id]:
            if not (whole_menu or words <= DISH_WORDS[dish.id]):
                continue
            if reasons := conflicts(dish, filters.diet, filters.exclude_allergens):
                if left_out is not None:
                    left_out.update(reasons)
                continue
            if (
                not filters.min_spice <= dish.spice_level <= filters.max_spice
                or (price_limit and dish.price > price_limit)
            ):
                continue
            result = _dish_result(dish, restaurant, deliver_to)
            if filters.max_eta_minutes and result.eta_minutes > filters.max_eta_minutes:
                continue
            dishes.append(result)
        if dishes:
            found.append((restaurant, sorted(dishes, key=_sort_key(filters.sort_by))))
    return found


def _closest(filters: SearchFilters, deliver_to: Location | None) -> list[ClosestDish]:
    """Drops the price limit, then the time limit, then both. Never the diet or allergens."""
    attempts = (
        ({"max_price"}, "price"),
        ({"max_eta_minutes"}, "eta"),
        ({"max_price", "max_eta_minutes"}, "price"),
    )
    for dropped, sort_by in attempts:
        if any(getattr(filters, name) is None for name in dropped):
            continue
        relaxed = filters.model_copy(update=dict.fromkeys(dropped))
        dishes = [
            ClosestDish(
                **dish.model_dump(), restaurant_id=restaurant.id, restaurant_name=restaurant.name
            )
            for restaurant, matching in _matches(relaxed, deliver_to)
            for dish in matching
        ]
        if dishes:
            return sorted(dishes, key=_sort_key(sort_by))[:CLOSEST_DISHES]
    return []


def search(filters: SearchFilters, deliver_to: Location | None = None) -> SearchResults:
    left_out: Counter[str] = Counter()
    found = _matches(filters, deliver_to, left_out)
    sort_key = _sort_key(filters.sort_by)
    found.sort(key=lambda match: sort_key(match[1][0]))
    return SearchResults(
        restaurant_count=len(found),
        restaurants=[
            RestaurantResult(
                **restaurant_info(restaurant).model_dump(),
                matching_dish_count=len(dishes),
                top_dishes=dishes[:DISHES_PER_RESULT],
            )
            for restaurant, dishes in found[: filters.limit]
        ],
        closest_dishes=[] if found else _closest(filters, deliver_to),
        left_out=left_out,
    )


def find_restaurant(restaurant_id: str) -> Restaurant:
    restaurant = RESTAURANTS.get(restaurant_id.strip().upper())
    if restaurant is None:
        raise RequestError(f"There is no restaurant with the id '{restaurant_id}'.", 404)
    return restaurant


def find_dish(dish_id: str) -> Dish:
    dish = DISHES.get(dish_id.strip().upper())
    if dish is None:
        raise RequestError(f"There is no dish with the id '{dish_id}'.", 404)
    return dish


def get_menu(
    restaurant_id: str,
    deliver_to: Location | None = None,
    diet: Diet = Diet.NONVEG,
    allergens: list[Allergen] | None = None,
) -> Menu:
    restaurant = find_restaurant(restaurant_id)
    return Menu(
        restaurant=restaurant_info(restaurant),
        dishes=[
            MenuDish(
                **_dish_result(dish, restaurant, deliver_to).model_dump(),
                conflicts=conflicts(dish, diet, allergens or []),
            )
            for dish in MENUS[restaurant.id]
        ],
    )
