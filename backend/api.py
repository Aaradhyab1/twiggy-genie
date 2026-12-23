from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, Field

from backend import accounts, carts, catalog, orders
from backend.errors import RequestError

COOKIE = "twiggy_session"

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
    user = accounts.log_in(credentials)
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
