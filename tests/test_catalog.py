import pytest

from backend import catalog
from backend.catalog import City, Cuisine, SearchFilters, search
from backend.rules import Allergen, Diet


def all_dishes(results):
    return [dish for place in results.restaurants for dish in place.top_dishes]


def test_the_whole_dataset_loads():
    assert len(catalog.RESTAURANTS) == 120
    assert len(catalog.DISHES) == 3000
    assert all(len(menu) == 25 for menu in catalog.MENUS.values())


def test_eta_is_preparation_plus_travel():
    restaurant = catalog.RESTAURANTS["R085"]
    at_the_door = catalog.Location(lat=restaurant.lat, lng=restaurant.lng)
    assert catalog.eta_minutes(restaurant, 12, at_the_door) == 12

    # One degree of latitude is about 111.2 km, so 0.1 degrees takes about 26.7 minutes.
    further_away = catalog.Location(lat=restaurant.lat + 0.1, lng=restaurant.lng)
    assert catalog.eta_minutes(restaurant, 12, further_away) == 39


def test_closed_restaurants_are_hidden_unless_asked_for():
    closed = {r.id for r in catalog.RESTAURANTS.values() if not r.is_open}
    for city in City:
        filters = SearchFilters(city=city, limit=20)
        shown = {place.id for place in search(filters).restaurants}
        assert not shown & closed
        filters.include_closed = True
        assert search(filters).restaurant_count == 20


@pytest.mark.parametrize("query", ["masala dosa", "Masala Dosas", "dosa"])
def test_query_matches_dish_names(query):
    dishes = all_dishes(search(SearchFilters(city=City.BENGALURU, query=query)))
    assert dishes
    assert all("Dosa" in dish.name for dish in dishes)


def test_query_can_name_a_restaurant():
    results = search(SearchFilters(city=City.BENGALURU, query="Dosa Junction 7"))
    assert [place.id for place in results.restaurants] == ["R007"]
    assert results.restaurants[0].matching_dish_count == 25


def test_query_can_name_a_cuisine():
    results = search(SearchFilters(city=City.DELHI, query="chinese food"))
    assert {place.cuisine for place in results.restaurants} == {Cuisine.CHINESE}


def test_no_chicken_biryani_in_pune():
    results = search(SearchFilters(city=City.PUNE, query="chicken biryani"))
    assert results.restaurant_count == 0
    assert results.closest_dishes == []


def test_rating_filter_is_for_the_restaurant():
    results = search(SearchFilters(city=City.CHENNAI, min_rating=4.5))
    assert results.restaurants
    assert all(place.rating >= 4.5 for place in results.restaurants)


def test_around_a_price_allows_a_little_more_than_under_it():
    exact = SearchFilters(city=City.BENGALURU, max_price=300, sort_by="price", limit=20)
    around = exact.model_copy(update={"price_is_approximate": True})
    assert all(dish.price <= 300 for dish in all_dishes(search(exact)))
    assert search(around).restaurant_count >= search(exact).restaurant_count
    assert all(dish.price <= 330 for dish in all_dishes(search(around)))


def test_closest_dishes_miss_only_the_price():
    results = search(
        SearchFilters(
            city=City.BENGALURU,
            query="dosa",
            max_price=50,
            diet=Diet.VEG,
            exclude_allergens=[Allergen.PEANUT],
        )
    )
    assert results.restaurant_count == 0
    assert len(results.closest_dishes) == 3
    prices = [dish.price for dish in results.closest_dishes]
    assert prices == sorted(prices)
    assert all("Dosa" in dish.name for dish in results.closest_dishes)


def test_closest_dishes_never_ignore_an_allergy():
    results = search(
        SearchFilters(
            city=City.CHENNAI, query="prawn", max_price=50, exclude_allergens=[Allergen.SHELLFISH]
        )
    )
    assert results.restaurant_count == 0
    assert results.closest_dishes == []
    assert set(results.left_out) == {"contains shellfish"}


@pytest.mark.parametrize("sort_by", ["price", "eta", "rating"])
def test_sorting(sort_by):
    results = search(SearchFilters(city=City.MUMBAI, sort_by=sort_by))
    field = "eta_minutes" if sort_by == "eta" else sort_by
    values = [getattr(place.top_dishes[0], field) for place in results.restaurants]
    assert values == sorted(values, reverse=sort_by == "rating")
