import secrets
from datetime import datetime, timedelta
from typing import Annotated
from uuid import UUID

from psycopg.errors import ForeignKeyViolation
from pydantic import BaseModel, Field, StringConstraints

from backend import carts, db
from backend.accounts import USER_COLUMNS, User
from backend.catalog import DISHES, DishResult, find_dish, get_menu
from backend.errors import RequestError
from backend.rules import Allergen, Diet, conflicts, stricter_diet

LINK_LIFETIME = timedelta(hours=3)
MOST_ADDITIONS = 30
MOST_AT_ONCE = 5


class Addition(BaseModel):
    friend: str
    name: str
    quantity: int


class GroupLink(BaseModel):
    code: str
    expires_at: datetime
    additions: list[Addition]


class GroupItem(BaseModel):
    name: str
    quantity: int


class GroupOrder(BaseModel):
    """What friends see. It leaves out who the owner is, their address and their allergies."""

    restaurant_name: str
    items: list[GroupItem]
    additions: list[Addition]
    total: int
    dishes: list[DishResult] = Field(
        description="Only what the owner and this friend can both have"
    )


class FriendsItem(BaseModel):
    friend: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    dish_id: str
    quantity: int = Field(1, ge=1, le=MOST_AT_ONCE)
    diet: Diet = Diet.NONVEG
    allergens: list[Allergen] = []


def _read_additions(code: str) -> list[Addition]:
    with db.pool().connection() as connection:
        rows = connection.execute(
            "SELECT friend, dish_id, quantity FROM group_additions WHERE code = %s ORDER BY id",
            (code,),
        ).fetchall()
    return [
        Addition(friend=row["friend"], name=DISHES[row["dish_id"]].name, quantity=row["quantity"])
        for row in rows
    ]


def open_link(user_id: UUID) -> GroupLink:
    """Friends choose from the restaurant that's already in the cart, so there has to be one."""
    if not carts.view_cart(user_id).items:
        raise RequestError("Add a dish first, so your friends know which restaurant it is.")
    with db.pool().connection() as connection:
        connection.execute("DELETE FROM group_links WHERE user_id = %s", (user_id,))
        row = connection.execute(
            "INSERT INTO group_links (user_id, code, expires_at) VALUES (%s, %s, now() + %s) "
            "RETURNING code, expires_at",
            (user_id, secrets.token_urlsafe(16), LINK_LIFETIME),
        ).fetchone()
    return GroupLink(**row, additions=[])


def current_link(user_id: UUID) -> GroupLink | None:
    with db.pool().connection() as connection:
        row = connection.execute(
            "SELECT code, expires_at FROM group_links WHERE user_id = %s AND expires_at > now()",
            (user_id,),
        ).fetchone()
    return GroupLink(**row, additions=_read_additions(row["code"])) if row else None


def close_link(user_id: UUID) -> None:
    with db.pool().connection() as connection:
        connection.execute("DELETE FROM group_links WHERE user_id = %s", (user_id,))


def _owner(code: str) -> User:
    with db.pool().connection() as connection:
        row = connection.execute(
            f"""
            SELECT {USER_COLUMNS} FROM users
            WHERE id = (SELECT user_id FROM group_links WHERE code = %s AND expires_at > now())
            """,
            (code,),
        ).fetchone()
    if row is None:
        raise RequestError("This group order is closed. Ask your friend for a new link.", 404)
    return User(**row)


def view_group(
    code: str, diet: Diet = Diet.NONVEG, allergens: tuple[Allergen, ...] = ()
) -> GroupOrder:
    owner = _owner(code)
    cart = carts.view_cart(owner.id)
    if cart.restaurant is None:
        raise RequestError("The cart is empty right now. Ask your friend to add a dish.")
    menu = get_menu(
        cart.restaurant.id,
        owner.location,
        stricter_diet(cart.diet, diet),
        [*cart.avoid_allergens, *allergens],
    )
    return GroupOrder(
        restaurant_name=cart.restaurant.name,
        items=[GroupItem(name=item.name, quantity=item.quantity) for item in cart.items],
        additions=_read_additions(code),
        total=cart.total,
        dishes=[dish for dish in menu.dishes if not dish.conflicts],
    )


def add_for_friend(code: str, item: FriendsItem) -> GroupOrder:
    """The owner's rules apply as always. The friend's own are checked for their dish only."""
    owner = _owner(code)
    dish = find_dish(item.dish_id)
    cart = carts.view_cart(owner.id)
    if cart.restaurant is None or cart.restaurant.id != dish.restaurant_id:
        raise RequestError("That dish isn't from the restaurant in this group order.")
    if conflicts(
        dish, stricter_diet(cart.diet, item.diet), [*cart.avoid_allergens, *item.allergens]
    ):
        raise RequestError(f"{dish.name} doesn't suit everyone in this group order.")
    if len(_read_additions(code)) >= MOST_ADDITIONS:
        raise RequestError("This group order is full.")
    total = cart.total + dish.price * item.quantity
    if cart.order_limit and total > cart.order_limit:
        raise RequestError("That would go over the limit your friend set for this order.")

    carts.add_to_cart(owner.id, dish.id, item.quantity)
    try:
        with db.pool().connection() as connection:
            connection.execute(
                "INSERT INTO group_additions (code, friend, dish_id, quantity) "
                "VALUES (%s, %s, %s, %s)",
                (code, item.friend, dish.id, item.quantity),
            )
    except ForeignKeyViolation:
        # Closed a moment ago. The owner sees the dish in the cart and can remove it.
        raise RequestError("This group order has just closed.", 404) from None
    return view_group(code, item.diet, tuple(item.allergens))
