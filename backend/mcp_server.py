from collections.abc import Callable
from typing import Annotated, Any, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.mcpserver.tools import Tool
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import Field

from backend import catalog
from backend.rules import Diet, parse_allergens


def strict_tool(function: Callable[..., Any]) -> Tool:
    """The SDK drops arguments it doesn't know, so a mistyped allergen filter would go unnoticed."""
    tool = Tool.from_function(function)
    arguments = tool.fn_metadata.arg_model
    arguments.model_config["extra"] = "forbid"
    arguments.model_rebuild(force=True)
    tool.parameters["additionalProperties"] = False
    return tool


def search_restaurants(
    city: catalog.City,
    query: Annotated[
        str,
        Field(max_length=100, description="Dish, cuisine or restaurant name, such as 'masala dosa'"),
    ] = "",
    cuisine: catalog.Cuisine | None = None,
    diet: Diet = Diet.NONVEG,
    exclude_allergens: Annotated[
        list[str], Field(description="Dishes with any of these are left out, e.g. ['peanut']")
    ] = [],
    max_price: Annotated[int | None, Field(ge=1, description="Rupees, per dish")] = None,
    price_is_approximate: Annotated[
        bool, Field(description="True for 'around 300', false for 'under 300'")
    ] = False,
    min_rating: Annotated[float | None, Field(ge=0, le=5, description="Restaurant rating")] = None,
    max_eta_minutes: Annotated[
        int | None, Field(ge=1, description="Preparation plus travel time")
    ] = None,
    min_spice: Annotated[int, Field(ge=0, le=5, description="Use 3 or more for 'spicy'")] = 0,
    max_spice: Annotated[int, Field(ge=0, le=5, description="Use 2 or less for 'mild'")] = 5,
    sort_by: Literal["rating", "price", "eta"] = "rating",
    limit: Annotated[int, Field(ge=1, le=20)] = 10,
) -> catalog.SearchResults:
    """Find open restaurants in a city, with the dishes that match every filter."""
    try:
        allergens = parse_allergens(exclude_allergens)
    except ValueError as error:
        raise ToolError(str(error)) from error
    return catalog.search(
        catalog.SearchFilters(
            city=city,
            query=query,
            cuisine=cuisine,
            diet=diet,
            exclude_allergens=allergens,
            max_price=max_price,
            price_is_approximate=price_is_approximate,
            min_rating=min_rating,
            max_eta_minutes=max_eta_minutes,
            min_spice=min_spice,
            max_spice=max_spice,
            sort_by=sort_by,
            limit=limit,
        )
    )


def get_menu(
    restaurant_id: Annotated[str, Field(description="Such as 'R001'")],
) -> catalog.Menu:
    """List every dish at one restaurant, with prices, allergens and delivery times."""
    try:
        return catalog.get_menu(restaurant_id)
    except catalog.NotFoundError as error:
        raise ToolError(str(error)) from error


mcp = MCPServer(
    "Twiggy",
    version="0.1.0",
    tools=[strict_tool(search_restaurants), strict_tool(get_menu)],
)

# Stateless: Vercel can send each request to a different instance.
# The SDK only accepts localhost as the host by default, so that check is off.
mcp_app = mcp.streamable_http_app(
    streamable_http_path="/mcp",
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)
