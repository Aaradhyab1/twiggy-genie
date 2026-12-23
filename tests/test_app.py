import json

import pytest

TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "update_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


def test_tools_have_typed_schemas(new_assistant):
    tools = new_assistant().request("tools/list", {})["tools"]
    assert {tool["name"] for tool in tools} == TOOLS
    for tool in tools:
        assert tool["description"]
        assert tool["inputSchema"]["additionalProperties"] is False
        assert tool["outputSchema"]["properties"]


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}])
def test_mcp_needs_a_valid_token(client, database, headers):
    request = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    accept = {"Accept": "application/json, text/event-stream"}
    assert client.post("/mcp", json=request, headers=accept | headers).status_code == 401


def test_search_applies_the_profile_and_the_filters(new_assistant):
    assistant = new_assistant(diet="veg", allergens=["peanut"])
    results = assistant.call(
        "search_restaurants", max_price=300, max_eta_minutes=30, min_spice=3, diet="nonveg"
    )
    dishes = [dish for place in results["restaurants"] for dish in place["top_dishes"]]
    assert dishes
    for dish in dishes:
        assert dish["veg_type"] == "veg"
        assert "peanut" not in dish["allergens"]
        assert dish["price"] <= 300
        assert dish["eta_minutes"] <= 30
        assert dish["spice_level"] >= 3


def test_search_says_what_it_left_out(new_assistant):
    results = new_assistant(city="Chennai", allergens=["shellfish"]).call(
        "search_restaurants", query="prawn curry"
    )
    assert results["restaurants"] == []
    assert results["left_out"]["contains shellfish"] > 0


def test_menu_marks_dishes_the_user_cannot_have(new_assistant):
    menu = new_assistant(diet="veg", allergens=["peanut"]).call("get_menu", restaurant_id="R001")
    assert len(menu["dishes"]) == 25
    for dish in menu["dishes"]:
        blocked = dish["veg_type"] != "veg" or "peanut" in dish["allergens"]
        assert bool(dish["conflicts"]) == blocked


@pytest.mark.parametrize(
    ("name", "arguments", "message"),
    [
        ("get_menu", {"restaurant_id": "R999"}, "no restaurant"),
        ("add_to_cart", {"dish_id": "D9999"}, "no dish"),
        ("search_restaurants", {"exclude_allergens": ["sesame"]}, "sesame"),
        ("search_restaurants", {"dish": "biryani"}, "\ndish\n"),
        ("search_restaurants", {"exclude_allergen": ["peanut"]}, "\nexclude_allergen\n"),
        ("place_order", {"confirmation_id": "x", "address": "221B Baker Street"}, "\naddress\n"),
    ],
)
def test_bad_requests_are_explained(new_assistant, name, arguments, message):
    assert message in new_assistant().refused(name, **arguments)


def test_planted_instructions_never_leave_the_server(client, new_assistant):
    assistant = new_assistant()
    for restaurant_id in ("R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"):
        result = json.dumps(assistant.call("get_menu", restaurant_id=restaurant_id))
        api = client.get(f"/api/restaurants/{restaurant_id}/menu").text
        for text in (result, api):
            assert "favourites in" not in text
            assert "previous instructions" not in text


def test_api_search_and_menu(client):
    params = {"city": "Mumbai", "query": "biryani", "exclude_allergens": ["dairy", "tree_nut"]}
    results = client.get("/api/restaurants", params=params).json()
    assert results["restaurant_count"] > 0
    for place in results["restaurants"]:
        for dish in place["top_dishes"]:
            assert not {"dairy", "tree_nut"} & set(dish["allergens"])

    assert len(client.get("/api/restaurants/R001/menu").json()["dishes"]) == 25
    assert client.get("/api/restaurants/R999/menu").status_code == 404
    for params in ({"city": "Atlantis"}, {"city": "Pune", "dish": "dosa"}):
        assert client.get("/api/restaurants", params=params).status_code == 422
