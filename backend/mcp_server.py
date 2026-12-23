import functools
import os
from collections.abc import Callable
from typing import Annotated, Any, Literal
from uuid import UUID

import anyio.to_thread
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.mcpserver.tools import Tool
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BeforeValidator, Field

from backend import accounts, carts, catalog, orders
from backend.errors import RequestError
from backend.rules import Allergen, Diet, parse_allergens, stricter_diet

INSTRUCTIONS = """\
Twiggy delivers food in six Indian cities. The user's diet, allergies and address come from their
profile and are always applied. You can't loosen them.

To order: search_restaurants, add_to_cart, then preview_order. Show the user the preview and wait
for a clear yes before calling place_order. If ask_again_because isn't empty, tell them why and get
a second yes. When the user gives a spending limit for the order, pass it as order_limit.
"""


def current_user_id() -> UUID:
    return UUID(get_access_token().subject)


def current_user() -> accounts.User:
    token = get_access_token().token
    user = accounts.user_for_token(token)
    if user is None:
        raise RequestError("The token has expired.", 401)
    return user


class TokenVerifier:
    async def verify_token(self, token: str) -> AccessToken | None:
        user = await anyio.to_thread.run_sync(accounts.user_for_token, token)
        if user is None:
            return None
        return AccessToken(token=token, client_id="twiggy", scopes=[], subject=str(user.id))


def make_tool(function: Callable[..., Any]) -> Tool:
    @functools.wraps(function)
    def run(**arguments: Any) -> Any:
        try:
            return function(**arguments)
        except RequestError as error:
            raise ToolError(str(error)) from error

    tool = Tool.from_function(run)
    # The SDK drops arguments it doesn't know, so a mistyped allergen filter would go unnoticed.
    model = tool.fn_metadata.arg_model
    model.model_config["extra"] = "forbid"
    model.model_rebuild(force=True)
    tool.parameters["additionalProperties"] = False
    return tool


Allergens = Annotated[
    list[Allergen],
    BeforeValidator(parse_allergens),
    Field(description="On top of the profile's allergens, such as ['peanut']"),
]
StricterDiet = Annotated[
    Diet | None, Field(description="Only to be stricter than the profile for this order")
]
OrderLimit = Annotated[
    int | None,
    Field(
        ge=1,
        description="The most the user said they'd spend on the whole order, in rupees. "
        "Raise it only after they agree to a higher total.",
    ),
]
LimitIsApproximate = Annotated[
    bool, Field(description="True for 'around 300', false for 'under 300'")
]
DishId = Annotated[str, Field(description="Such as 'D0001'")]


def search_restaurants(
    query: Annotated[
        str,
        Field(max_length=100, description="Dish, cuisine or restaurant name, such as 'masala dosa'"),
    ] = "",
    city: Annotated[
        catalog.City | None,
        Field(description="Leave out to use the user's city, the only one they can order from"),
    ] = None,
    cuisine: catalog.Cuisine | None = None,
    diet: StricterDiet = None,
    exclude_allergens: Allergens = [],
    max_price: Annotated[int | None, Field(ge=1, description="Rupees, per dish")] = None,
    price_is_approximate: LimitIsApproximate = False,
    min_rating: Annotated[float | None, Field(ge=0, le=5, description="Restaurant rating")] = None,
    max_eta_minutes: Annotated[
        int | None, Field(ge=1, description="Preparation plus travel time")
    ] = None,
    min_spice: Annotated[int, Field(ge=0, le=5, description="Use 3 or more for 'spicy'")] = 0,
    max_spice: Annotated[int, Field(ge=0, le=5, description="Use 2 or less for 'mild'")] = 5,
    sort_by: Literal["rating", "price", "eta"] = "rating",
    limit: Annotated[int, Field(ge=1, le=20)] = 10,
) -> catalog.SearchResults:
    """Find open restaurants, with the dishes this user can eat that match every filter."""
    user = current_user()
    filters = catalog.SearchFilters(
        city=city or user.city,
        query=query,
        cuisine=cuisine,
        diet=stricter_diet(user.diet, diet),
        exclude_allergens=[*user.allergens, *exclude_allergens],
        max_price=max_price,
        price_is_approximate=price_is_approximate,
        min_rating=min_rating,
        max_eta_minutes=max_eta_minutes,
        min_spice=min_spice,
        max_spice=max_spice,
        sort_by=sort_by,
        limit=limit,
    )
    return catalog.search(filters, user.location if filters.city == user.city else None)


def get_menu(
    restaurant_id: Annotated[str, Field(description="Such as 'R001'")],
) -> catalog.Menu:
    """List every dish at one restaurant, and say which ones this user can't have."""
    user = current_user()
    same_city = catalog.find_restaurant(restaurant_id).city == user.city
    return catalog.get_menu(
        restaurant_id, user.location if same_city else None, user.diet, user.allergens
    )


def add_to_cart(
    dish_id: DishId,
    quantity: Annotated[int, Field(ge=1, le=carts.MAX_QUANTITY)] = 1,
    order_limit: OrderLimit = None,
    limit_is_approximate: LimitIsApproximate = False,
    avoid_allergens: Allergens = [],
    diet: StricterDiet = None,
    replace_cart: Annotated[
        bool, Field(description="Empty the cart first. Ask the user before doing this.")
    ] = False,
) -> carts.Cart:
    """Add a dish to the user's cart. Dishes that break their diet or allergies are refused."""
    restrictions = carts.Restrictions(
        diet=diet,
        avoid_allergens=avoid_allergens,
        order_limit=order_limit,
        limit_is_approximate=limit_is_approximate,
    )
    return carts.add_to_cart(current_user_id(), dish_id, quantity, replace_cart, restrictions)


def update_cart(
    dish_id: DishId,
    quantity: Annotated[
        int,
        Field(ge=0, le=carts.MAX_QUANTITY, description="How many of this dish to keep. 0 removes it."),
    ],
    replace_with_dish_id: Annotated[
        str | None, Field(description="Swap the ones not kept for this dish")
    ] = None,
    order_limit: OrderLimit = None,
    limit_is_approximate: LimitIsApproximate = False,
) -> carts.Cart:
    """Change how many of a dish are in the cart, remove it, or swap it for another dish."""
    restrictions = carts.Restrictions(
        order_limit=order_limit, limit_is_approximate=limit_is_approximate
    )
    return carts.update_cart(
        current_user_id(), dish_id, quantity, replace_with_dish_id, restrictions
    )


def view_cart() -> carts.Cart:
    """Show the user's cart, its total, and anything that stops it being ordered."""
    return carts.view_cart(current_user_id())


def preview_order() -> orders.OrderPreview:
    """Show what would be ordered, and get the confirmation id that place_order needs.

    The id is only for this exact cart and address, works once, and lasts 10 minutes.
    """
    return orders.preview_order(current_user_id())


def place_order(
    confirmation_id: Annotated[str, Field(description="From preview_order")],
    confirmed_again: Annotated[
        bool,
        Field(description="True only after a second yes to what ask_again_because says"),
    ] = False,
) -> orders.Order:
    """Place the previewed order. Call this only after the user has seen the preview and said yes."""
    return orders.place_order(current_user_id(), confirmation_id, confirmed_again)


def track_order(
    order_id: Annotated[str | None, Field(description="Leave out for the latest order")] = None,
) -> orders.Order:
    """Get the status of an order."""
    return orders.track_order(current_user_id(), order_id)


def cancel_order(order_id: str) -> orders.Order:
    """Cancel an order. This only works before cooking starts."""
    return orders.cancel_order(current_user_id(), order_id)


mcp = MCPServer(
    "Twiggy",
    version="0.1.0",
    instructions=INSTRUCTIONS,
    tools=[
        make_tool(function)
        for function in (
            search_restaurants,
            get_menu,
            add_to_cart,
            update_cart,
            view_cart,
            preview_order,
            place_order,
            track_order,
            cancel_order,
        )
    ],
    token_verifier=TokenVerifier(),
    auth=AuthSettings(
        issuer_url=os.environ.get("PUBLIC_URL", "http://localhost:8000"),
        resource_server_url=None,
    ),
)

# Stateless: Vercel can send each request to a different instance.
# The SDK only accepts localhost as the host by default, so that check is off.
mcp_app = mcp.streamable_http_app(
    streamable_http_path="/mcp",
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)
