import hashlib
import json
import secrets
from datetime import datetime, timedelta
from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow
from pydantic import BaseModel, Field

from backend import db
from backend.accounts import User
from backend.carts import Cart, lock_user, read_cart
from backend.catalog import DISHES, RESTAURANTS
from backend.errors import RequestError
from backend.order_status import CAN_CANCEL, OrderStatus, status_at, timeline
from backend.rules import CONFIRM_AGAIN_ABOVE, SpendingReason, reasons_to_ask_again

CONFIRMATION_LIFETIME = timedelta(minutes=10)
# No letters or digits that are easy to mix up.
ORDER_ID_CHARACTERS = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


class OrderPreview(BaseModel):
    confirmation_id: str = Field(description="Pass this to place_order after the user says yes")
    expires_at: datetime
    cart: Cart
    address: str
    ask_again_because: list[str] = Field(
        description="When this isn't empty, the user must say yes a second time"
    )


class OrderItem(BaseModel):
    dish_id: str
    name: str
    quantity: int
    price: int


class StatusTime(BaseModel):
    status: OrderStatus
    at: datetime


class Order(BaseModel):
    id: str
    status: OrderStatus
    can_cancel: bool
    restaurant_name: str
    items: list[OrderItem]
    total: int
    address: str
    placed_at: datetime
    eta_minutes: int
    timeline: list[StatusTime] = Field(
        description="When each status was or will be reached. This demo runs faster than the ETA."
    )


def _hash_cart(cart: Cart, user: User) -> str:
    details = {
        "items": [(item.dish_id, item.quantity, item.price) for item in cart.items],
        "total": cart.total,
        "address": [user.address, user.lat, user.lng],
    }
    return hashlib.sha256(json.dumps(details).encode()).hexdigest()


def _ask_again_because(cart: Cart, user: User) -> list[str]:
    messages = {
        SpendingReason.OVER_STATED_LIMIT: f"₹{cart.total} is over the ₹{cart.order_limit} limit.",
        SpendingReason.OVER_PROFILE_BUDGET: (
            f"₹{cart.total} is over the usual budget of ₹{user.budget}."
        ),
        SpendingReason.LARGE_ORDER: f"₹{cart.total} is above ₹{CONFIRM_AGAIN_ABOVE}.",
    }
    return [
        messages[reason]
        for reason in reasons_to_ask_again(cart.total, cart.order_limit, user.budget)
    ]


def _refuse_problems(cart: Cart) -> None:
    if not cart.items:
        raise RequestError("The cart is empty.")
    if cart.problems:
        raise RequestError(f"This cart can't be ordered. {' '.join(cart.problems)}")


def preview_order(user_id: UUID) -> OrderPreview:
    with db.pool().connection() as connection:
        user = lock_user(connection, user_id)
        cart = read_cart(connection, user)
        _refuse_problems(cart)
        row = connection.execute(
            """
            INSERT INTO confirmations (id, user_id, cart_hash, expires_at)
            VALUES (%s, %s, %s, now() + %s)
            RETURNING id, expires_at
            """,
            (secrets.token_urlsafe(16), user_id, _hash_cart(cart, user), CONFIRMATION_LIFETIME),
        ).fetchone()
    return OrderPreview(
        confirmation_id=row["id"],
        expires_at=row["expires_at"],
        cart=cart,
        address=user.address,
        ask_again_because=_ask_again_because(cart, user),
    )


def place_order(user_id: UUID, confirmation_id: str, confirmed_again: bool = False) -> Order:
    with db.pool().connection() as connection:
        user = lock_user(connection, user_id)
        confirmation = connection.execute(
            """
            SELECT cart_hash, used_at, expires_at <= now() AS expired
            FROM confirmations WHERE id = %s AND user_id = %s
            """,
            (confirmation_id, user_id),
        ).fetchone()
        if confirmation is None:
            raise RequestError("That confirmation id isn't valid. Preview the order first.")
        if confirmation["used_at"]:
            raise RequestError("That confirmation id was already used to place an order.")
        if confirmation["expired"]:
            raise RequestError("That confirmation id has expired. Preview the order again.")

        cart = read_cart(connection, user)
        if _hash_cart(cart, user) != confirmation["cart_hash"]:
            raise RequestError(
                "The cart or address changed after the preview. Preview the order again."
            )
        _refuse_problems(cart)
        reasons = _ask_again_because(cart, user)
        if reasons and not confirmed_again:
            raise RequestError(
                f"The user must say yes a second time. {' '.join(reasons)} "
                "If they do, try again with confirmed_again=true."
            )

        order_id = "TW" + "".join(secrets.choice(ORDER_ID_CHARACTERS) for _ in range(8))
        prep_minutes = max(DISHES[item.dish_id].prep_minutes for item in cart.items)
        connection.execute(
            """
            INSERT INTO orders (id, user_id, confirmation_id, restaurant_id, address, total,
                                prep_minutes, travel_minutes)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                order_id,
                user_id,
                confirmation_id,
                cart.restaurant.id,
                user.address,
                cart.total,
                prep_minutes,
                cart.eta_minutes - prep_minutes,
            ),
        )
        for item in cart.items:
            connection.execute(
                """
                INSERT INTO order_items (order_id, dish_id, name, price, quantity)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (order_id, item.dish_id, item.name, item.price, item.quantity),
            )
        connection.execute(
            "UPDATE confirmations SET used_at = now() WHERE id = %s", (confirmation_id,)
        )
        connection.execute("DELETE FROM carts WHERE user_id = %s", (user_id,))
        connection.execute("DELETE FROM group_links WHERE user_id = %s", (user_id,))
        return _read_orders(connection, user_id, order_id)[0]


def _read_orders(
    connection: Connection[DictRow], user_id: UUID, order_id: str | None = None, limit: int = 1
) -> list[Order]:
    rows = connection.execute(
        """
        SELECT orders.*, now() AS now,
            (SELECT json_agg(json_build_object('dish_id', dish_id, 'name', name,
                                               'price', price, 'quantity', quantity)
                             ORDER BY dish_id)
             FROM order_items WHERE order_id = orders.id) AS items
        FROM orders
        WHERE user_id = %(user_id)s AND (%(order_id)s::text IS NULL OR id = %(order_id)s)
        ORDER BY placed_at DESC LIMIT %(limit)s
        """,
        {"user_id": user_id, "order_id": order_id, "limit": limit},
    ).fetchall()
    return [_order(row) for row in rows]


def _order(row: DictRow) -> Order:
    placed_at, prep, travel = row["placed_at"], row["prep_minutes"], row["travel_minutes"]
    cancelled_at = row["cancelled_at"]
    status = status_at(row["now"], placed_at, prep, travel, cancelled_at)
    steps = timeline(placed_at, prep, travel)
    if cancelled_at:
        steps = {name: at for name, at in steps.items() if at <= cancelled_at}
        steps[OrderStatus.CANCELLED] = cancelled_at
    return Order(
        id=row["id"],
        status=status,
        can_cancel=status in CAN_CANCEL,
        restaurant_name=RESTAURANTS[row["restaurant_id"]].name,
        items=row["items"],
        total=row["total"],
        address=row["address"],
        placed_at=placed_at,
        eta_minutes=prep + travel,
        timeline=[StatusTime(status=name, at=at) for name, at in steps.items()],
    )


def track_order(user_id: UUID, order_id: str | None = None) -> Order:
    with db.pool().connection() as connection:
        orders = _read_orders(connection, user_id, order_id and order_id.strip().upper())
    if not orders:
        raise RequestError(
            "You have no order with that id." if order_id else "You have no orders yet.", 404
        )
    return orders[0]


def list_orders(user_id: UUID) -> list[Order]:
    with db.pool().connection() as connection:
        return _read_orders(connection, user_id, limit=20)


def cancel_order(user_id: UUID, order_id: str) -> Order:
    order_id = order_id.strip().upper()
    with db.pool().connection() as connection:
        lock_user(connection, user_id)
        orders = _read_orders(connection, user_id, order_id)
        if not orders:
            raise RequestError("You have no order with that id.", 404)
        if orders[0].status == OrderStatus.CANCELLED:
            raise RequestError("That order is already cancelled.")
        if not orders[0].can_cancel:
            raise RequestError(
                f"It's too late to cancel. The order is {orders[0].status}, and orders can only "
                "be cancelled before cooking starts."
            )
        connection.execute("UPDATE orders SET cancelled_at = now() WHERE id = %s", (order_id,))
        return _read_orders(connection, user_id, order_id)[0]
