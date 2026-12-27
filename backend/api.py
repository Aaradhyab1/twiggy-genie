import asyncio
import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend import accounts, carts, catalog, genie, groups, orders, suggestions
from backend.errors import RequestError
from backend.order_status import OrderStatus
from backend.rules import Allergen, Diet

COOKIE = "twiggy_session"
FINISHED = {OrderStatus.DELIVERED, OrderStatus.CANCELLED}
SECONDS_BETWEEN_CHECKS = 5

router = APIRouter(prefix="/api")


class Token(BaseModel):
    token: str


class NewCartItem(carts.Restrictions):
    dish_id: str
    quantity: int = Field(1, ge=1, le=carts.MAX_QUANTITY)
    replace_cart: bool = False


class CartItemChange(carts.Restrictions):
    quantity: int = Field(ge=0, le=carts.MAX_QUANTITY)
    replace_with_dish_id: str | None = None


class ChatMessage(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


class PlaceOrder(BaseModel):
    confirmation_id: str
    confirmed_again: bool = False


def request_token(request: Request) -> str | None:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() == "bearer":
        return token.strip()
    return request.cookies.get(COOKIE)


def signed_in_user(request: Request) -> accounts.User:
    token = request_token(request)
    user = accounts.user_for_token(token) if token else None
    if user is None:
        raise RequestError("Log in first.", 401)
    return user


CurrentUser = Annotated[accounts.User, Depends(signed_in_user)]


def start_session(request: Request, response: Response, user: accounts.User) -> None:
    response.set_cookie(
        COOKIE,
        accounts.create_token(user.id),
        max_age=int(accounts.SESSION_LIFETIME.total_seconds()),
        httponly=True,
        # Browsers won't keep a secure cookie on http://localhost.
        secure=request.url.hostname not in ("localhost", "127.0.0.1"),
        samesite="lax",
    )


def stream(events: AsyncIterator[dict[str, Any]]) -> StreamingResponse:
    async def lines() -> AsyncIterator[str]:
        async for event in events:
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        lines(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/signup", status_code=201)
def sign_up(details: accounts.SignUp, request: Request, response: Response) -> accounts.User:
    user = accounts.sign_up(details)
    start_session(request, response, user)
    return user


@router.post("/login")
def log_in(
    credentials: accounts.Credentials, request: Request, response: Response
) -> accounts.User:
    # Vercel sets this header itself, so a caller can't fake it there.
    address = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    user = accounts.log_in(credentials, address or "unknown")
    start_session(request, response, user)
    return user


@router.post("/logout", status_code=204)
def log_out(request: Request, response: Response) -> None:
    if token := request_token(request):
        accounts.delete_token(token)
    response.delete_cookie(COOKIE)


@router.get("/profile")
def get_profile(user: CurrentUser) -> accounts.User:
    return user


@router.put("/profile")
def update_profile(profile: accounts.Profile, user: CurrentUser) -> accounts.User:
    return accounts.update_profile(user.id, profile)


@router.post("/tokens", status_code=201)
def create_token(user: CurrentUser) -> Token:
    """Make a token for connecting an outside assistant to this account."""
    return Token(token=accounts.create_token(user.id))


@router.post("/eval/token")
def create_test_token(profile: accounts.Profile) -> Token:
    """Make a new user with this profile and return a token for it. Used by automated tests."""
    user = accounts.create_user(profile)
    return Token(token=accounts.create_token(user.id, accounts.TEST_TOKEN_LIFETIME))


@router.get("/restaurants")
def search_restaurants(
    filters: Annotated[catalog.SearchFilters, Query()],
) -> catalog.SearchResults:
    return catalog.search(filters)


@router.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str) -> catalog.Menu:
    return catalog.get_menu(restaurant_id)


@router.get("/suggestions")
def get_suggestions(user: CurrentUser) -> suggestions.Suggestions:
    """Dishes for the time of day and the weather, and the user's usual."""
    return suggestions.suggest(user)


@router.get("/dishes/surprise")
def surprise_dish(user: CurrentUser) -> suggestions.SuggestedDish | None:
    """One random dish the user can have, or nothing if none fits."""
    return suggestions.surprise(user)


@router.get("/cuisines")
def list_cuisines(user: CurrentUser) -> list[catalog.Cuisine]:
    """The cuisines worth showing this user on the opening screen."""
    return suggestions.cuisines(user)


@router.get("/dishes")
def pick_dishes(
    user: CurrentUser,
    cuisine: catalog.Cuisine | None = None,
    max_price: Annotated[int | None, Query(ge=1)] = None,
    max_eta_minutes: Annotated[int | None, Query(ge=1)] = None,
    min_spice: Annotated[int, Query(ge=0, le=5)] = 0,
    max_spice: Annotated[int, Query(ge=0, le=5)] = 5,
) -> suggestions.Picks:
    """Dishes the user can have that fit the choices tapped on the opening screen."""
    return suggestions.pick(user, cuisine, max_price, max_eta_minutes, min_spice, max_spice)


@router.get("/cart")
def view_cart(user: CurrentUser) -> carts.Cart:
    return carts.view_cart(user.id)


@router.post("/cart/items")
def add_to_cart(item: NewCartItem, user: CurrentUser) -> carts.Cart:
    return carts.add_to_cart(user.id, item.dish_id, item.quantity, item.replace_cart, item)


@router.patch("/cart/items/{dish_id}")
def update_cart(dish_id: str, change: CartItemChange, user: CurrentUser) -> carts.Cart:
    return carts.update_cart(
        user.id, dish_id, change.quantity, change.replace_with_dish_id, change
    )


@router.post("/group", status_code=201)
def open_group(user: CurrentUser) -> groups.GroupLink:
    """Make a link that lets friends add to this user's cart. It replaces any earlier one."""
    return groups.open_link(user.id)


@router.get("/group")
def current_group(user: CurrentUser) -> groups.GroupLink | None:
    return groups.current_link(user.id)


@router.delete("/group", status_code=204)
def close_group(user: CurrentUser) -> None:
    groups.close_link(user.id)


# Friends don't need an account. Having the link is enough to add a dish, but not to order.
@router.get("/group/{code}")
def view_group(
    code: str,
    diet: Diet = Diet.NONVEG,
    allergens: Annotated[list[Allergen], Query()] = [],
) -> groups.GroupOrder:
    return groups.view_group(code, diet, tuple(allergens))


@router.post("/group/{code}/items")
def add_to_group(code: str, item: groups.FriendsItem) -> groups.GroupOrder:
    return groups.add_for_friend(code, item)


@router.post("/orders/preview")
def preview_order(user: CurrentUser) -> orders.OrderPreview:
    return orders.preview_order(user.id)


@router.post("/orders", status_code=201)
def place_order(details: PlaceOrder, user: CurrentUser) -> orders.Order:
    return orders.place_order(user.id, details.confirmation_id, details.confirmed_again)


@router.get("/orders")
def list_orders(user: CurrentUser) -> list[orders.Order]:
    return orders.list_orders(user.id)


@router.get("/orders/{order_id}")
def track_order(order_id: str, user: CurrentUser) -> orders.Order:
    return orders.track_order(user.id, order_id)


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: str, user: CurrentUser) -> orders.Order:
    return orders.cancel_order(user.id, order_id)


@router.get("/orders/{order_id}/events")
async def follow_order(order_id: str, user: CurrentUser) -> StreamingResponse:
    """Sends the order now and each time its status changes, until it's delivered or cancelled."""
    order = await run_in_threadpool(orders.track_order, user.id, order_id)

    async def events() -> AsyncIterator[dict[str, Any]]:
        latest, shown = order, None
        while True:
            if latest.status != shown:
                yield latest.model_dump(mode="json")
                shown = latest.status
            if shown in FINISHED:
                return
            # Wakes up for the next status, but checks sooner in case the order gets cancelled.
            now = datetime.now(UTC)
            waits = [(step.at - now).total_seconds() for step in latest.timeline if step.at > now]
            await asyncio.sleep(min([*waits, SECONDS_BETWEEN_CHECKS]) + 0.1)
            latest = await run_in_threadpool(orders.track_order, user.id, order_id)

    return stream(events())


@router.post("/chat")
async def chat(body: ChatMessage, user: CurrentUser, request: Request) -> StreamingResponse:
    return stream(genie.chat(user, request_token(request), body.message))


@router.get("/chat")
def get_chat(user: CurrentUser) -> list[dict[str, Any]]:
    return genie.visible_history(user.id)


@router.delete("/chat", status_code=204)
def clear_chat(user: CurrentUser) -> None:
    genie.clear_history(user.id)
