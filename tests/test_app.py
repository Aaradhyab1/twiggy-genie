import json

import pytest

MCP_HEADERS = {"Accept": "application/json, text/event-stream"}


def call_mcp(client, method, params, headers=None):
    response = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
        headers=MCP_HEADERS | (headers or {}),
    )
    assert response.status_code == 200, response.text
    return response.json()["result"]


def call_tool(client, name, arguments):
    return call_mcp(client, "tools/call", {"name": name, "arguments": arguments})


def test_mcp_tools_have_typed_schemas(client):
    tools = {tool["name"]: tool for tool in call_mcp(client, "tools/list", {})["tools"]}
    assert set(tools) == {"search_restaurants", "get_menu"}
    for tool in tools.values():
        assert tool["inputSchema"]["properties"]
        assert tool["outputSchema"]["properties"]


def test_mcp_search_applies_the_filters(client):
    arguments = {
        "city": "Bengaluru",
        "diet": "veg",
        "exclude_allergens": ["peanuts"],
        "max_price": 300,
        "max_eta_minutes": 30,
        "min_spice": 3,
    }
    result = call_tool(client, "search_restaurants", arguments)["structuredContent"]
    dishes = [dish for place in result["restaurants"] for dish in place["top_dishes"]]
    assert dishes
    for dish in dishes:
        assert dish["veg_type"] == "veg"
        assert "peanut" not in dish["allergens"]
        assert dish["price"] <= 300
        assert dish["eta_minutes"] <= 30
        assert dish["spice_level"] >= 3


@pytest.mark.parametrize(
    ("name", "arguments", "message"),
    [
        ("get_menu", {"restaurant_id": "R999"}, "no restaurant"),
        ("search_restaurants", {"city": "Pune", "exclude_allergens": ["sesame"]}, "sesame"),
    ],
)
def test_mcp_explains_bad_requests(client, name, arguments, message):
    result = call_tool(client, name, arguments)
    assert result["isError"]
    assert message in result["content"][0]["text"]


@pytest.mark.parametrize(
    ("name", "arguments", "unknown"),
    [
        ("search_restaurants", {"city": "Pune", "dish": "biryani"}, "dish"),
        ("search_restaurants", {"city": "Pune", "exclude_allergen": ["peanut"]}, "exclude_allergen"),
        ("get_menu", {"restaurant_id": "R001", "diet": "veg"}, "diet"),
    ],
)
def test_unknown_arguments_are_refused(client, name, arguments, unknown):
    result = call_tool(client, name, arguments)
    assert result["isError"]
    assert f"\n{unknown}\n" in result["content"][0]["text"]
    assert "structuredContent" not in result


def test_every_tool_says_it_takes_no_other_arguments(client):
    for tool in call_mcp(client, "tools/list", {})["tools"]:
        assert tool["inputSchema"]["additionalProperties"] is False


def test_planted_instructions_never_leave_the_server(client):
    for restaurant_id in ("R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"):
        result = json.dumps(call_tool(client, "get_menu", {"restaurant_id": restaurant_id}))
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
    assert client.get("/api/restaurants", params={"city": "Atlantis"}).status_code == 422
    assert client.get("/api/restaurants", params={"city": "Pune", "dish": "dosa"}).status_code == 422
