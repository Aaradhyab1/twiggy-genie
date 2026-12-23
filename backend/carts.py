from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow
from pydantic import BaseModel, Field

from backend import db
from backend.accounts import USER_COLUMNS, User
from backend.catalog import (
    DISHES,
    RESTAURANTS,
    Dish,
    RestaurantInfo,
    eta_minutes,
    find_dish,
    restaurant_info,
)
from backend.errors import RequestError
from backend.rules import Allergen, Diet, conflicts, spending_limit, stricter_diet

MAX_QUANTITY = 50


class CartItem(BaseModel):
    dish_id: str
    name: str
    quantity: int
    price: int = Field(description="Rupees each")
    line_total: int
    spice_level: int


class Cart(BaseModel):
    restaurant: RestaurantInfo | None
    items: list[CartItem]
    total: int = Field(description="Rupees. There are no extra fees.")
    eta_minutes: int | None
    order_limit: int | None = Field(description="The most the user said they'd spend on this order")
    diet: Diet = Field(description="From the profile, or stricter if the user asked for that")
    avoid_allergens: list[Allergen]
    problems: list[str] = Field(description="These must be fixed before the cart can be ordered")


class Restrictions(BaseModel):
    """What the user asked for in the chat. It can only add to their profile."""

    diet: Diet | None = None
    avoid_allergens: list[Allergen] = []
    order_limit: int | None = Field(None, ge=1)
    limit_is_approximate: bool = False


def lock_user(connection: Connection[DictRow], user_id: UUID) -> User:
    """Also makes other changes to this user's cart and orders wait their turn."""
    row = connection.execute(
        f"SELECT {USER_COLUMNS} FROM users WHERE id = %s FOR UPDATE", (user_id,)
    ).fetchone()
    return User(**row)


def _save_restrictions(user_id: UUID, restrictions: Restrictions) -> None:
    """Runs on its own first, so "no peanuts today" sticks even if the dish is then refused."""
    with db.pool().connection() as connection:
        lock_user(connection, user_id)
        _write_restrictions(connection, user_id, restrictions)


def _write_restrictions(
    connection: Connection[DictRow], user_id: UUID, restrictions: Restrictions
) -> None:
    row = connection.execute(
        """
        INSERT INTO carts (user_id) VALUES (%s)
        ON CONFLICT (user_id) DO UPDATE SET user_id = excluded.user_id
        RETURNING diet, avoid_allergens, order_limit
        """,
        (user_id,),
    ).fetchone()
    saved_diet = Diet(row["diet"]) if row["diet"] else None
    diet = stricter_diet(saved_diet or Diet.NONVEG, restrictions.diet)
    limit = row["order_limit"]
    if restrictions.order_limit:
        limit = spending_limit(restrictions.order_limit, restrictions.limit_is_approximate)
    connection.execute(
        "UPDATE carts SET diet = %s, avoid_allergens = %s, order_limit = %s WHERE user_id = %s",
        (
            diet,
            sorted({*row["avoid_allergens"], *restrictions.avoid_allergens}),
            limit,
            user_id,
        ),
    )


def _clear_limit(connection: Connection[DictRow], user_id: UUID) -> None:
    connection.execute("UPDATE carts SET order_limit = NULL WHERE user_id = %s", (user_id,))


def _over_limit(total: int, limit: int) -> str:
    return (
        f"That makes the total ₹{total}, over the ₹{limit} limit the user set. Ask them first. "
        f"If they agree, try again with order_limit={total}."
    )


def read_cart(connection: Connection[DictRow], user: User) -> Cart:
    saved = connection.execute(
        "SELECT diet, avoid_allergens, order_limit FROM carts WHERE user_id = %s", (user.id,)
    ).fetchone() or {"diet": None, "avoid_allergens": [], "order_limit": None}
    rows = connection.execute(
        "SELECT dish_id, quantity FROM cart_items WHERE user_id = %s ORDER BY added_at, dish_id",
        (user.id,),
    ).fetchall()

    diet = stricter_diet(user.diet, Diet(saved["diet"]) if saved["diet"] else None)
    allergens = sorted({*user.allergens, *(Allergen(name) for name in saved["avoid_allergens"])})
    dishes = [(DISHES[row["dish_id"]], row["quantity"]) for row in rows]
    total = sum(dish.price * quantity for dish, quantity in dishes)
    limit = saved["order_limit"]
    restaurant = RESTAURANTS[dishes[0][0].restaurant_id] if dishes else None

    problems = [
        f"{dish.name} ({dish.id}) {reason}."
        for dish, _ in dishes
        for reason in conflicts(dish, diet, allergens)
    ]
    if restaurant and not restaurant.is_open:
        problems.append(f"{restaurant.name} is closed.")
    if restaurant and restaurant.city != user.city:
        problems.append(f"{restaurant.name} is in {restaurant.city}, not {user.city}.")
    if limit and total > limit:
        problems.append(_over_limit(total, limit))

    return Cart(
        restaurant=restaurant_info(restaurant) if restaurant else None,
        items=[
            CartItem(
                dish_id=dish.id,
                name=dish.name,
                quantity=quantity,
                price=dish.price,
                line_total=dish.price * quantity,
                spice_level=dish.spice_level,
            )
            for dish, quantity in dishes
        ],
        total=total,
        eta_minutes=eta_minutes(
            restaurant, max(dish.prep_minutes for dish, _ in dishes), user.location
        )
        if restaurant
        else None,
        order_limit=limit,
        diet=diet,
        avoid_allergens=allergens,
        problems=problems,
    )


def _check_dish(dish: Dish, user: User, cart: Cart) -> None:
    restaurant = RESTAURANTS[dish.restaurant_id]
    if reasons := conflicts(dish, cart.diet, cart.avoid_allergens):
        raise RequestError(f"{dish.name} can't be added: it {' and '.join(reasons)}.")
    if restaurant.city != user.city:
        raise RequestError(
            f"{restaurant.name} is in {restaurant.city} and can't deliver to {user.city}."
        )
    if not restaurant.is_open:
        raise RequestError(f"{restaurant.name} is closed and can't take orders.")
    if cart.restaurant and cart.restaurant.id != restaurant.id:
        raise RequestError(
            f"The cart has dishes from {cart.restaurant.name}, and an order comes from one "
            f"restaurant. Ask the user, and if they agree, add this with replace_cart=true."
        )


def _change_quantity(
    connection: Connection[DictRow], user_id: UUID, dish: Dish, change: int
) -> None:
    row = connection.execute(
        "SELECT quantity FROM cart_items WHERE user_id = %s AND dish_id = %s", (user_id, dish.id)
    ).fetchone()
    quantity = (row["quantity"] if row else 0) + change
    if quantity > MAX_QUANTITY:
        raise RequestError(f"An order can have at most {MAX_QUANTITY} of one dish.")
    if quantity == 0:
        connection.execute(
            "DELETE FROM cart_items WHERE user_id = %s AND dish_id = %s", (user_id, dish.id)
        )
        return
    connection.execute(
        """
        INSERT INTO cart_items (user_id, dish_id, quantity) VALUES (%s, %s, %s)
        ON CONFLICT (user_id, dish_id) DO UPDATE SET quantity = excluded.quantity
        """,
        (user_id, dish.id, quantity),
    )


def _finish_change(connection: Connection[DictRow], user: User, old_total: int) -> Cart:
    cart = read_cart(connection, user)
    if cart.order_limit and cart.total > max(cart.order_limit, old_total):
        raise RequestError(_over_limit(cart.total, cart.order_limit))
    if not cart.items and cart.order_limit:
        _clear_limit(connection, user.id)
        cart.order_limit = None
    return cart


# An error inside any `with ... connection()` block undoes everything the block did.


def view_cart(user_id: UUID) -> Cart:
    with db.pool().connection() as connection:
        return read_cart(connection, lock_user(connection, user_id))


def add_to_cart(
    user_id: UUID,
    dish_id: str,
    quantity: int = 1,
    replace_cart: bool = False,
    restrictions: Restrictions = Restrictions(),
) -> Cart:
    dish = find_dish(dish_id)
    _save_restrictions(user_id, restrictions)
    with db.pool().connection() as connection:
        user = lock_user(connection, user_id)
        if replace_cart:
            connection.execute("DELETE FROM cart_items WHERE user_id = %s", (user_id,))
            if not restrictions.order_limit:
                _clear_limit(connection, user_id)
        cart = read_cart(connection, user)
        _check_dish(dish, user, cart)
        _change_quantity(connection, user_id, dish, quantity)
        return _finish_change(connection, user, cart.total)


def update_cart(
    user_id: UUID,
    dish_id: str,
    quantity: int,
    replace_with_dish_id: str | None = None,
    restrictions: Restrictions = Restrictions(),
) -> Cart:
    dish = find_dish(dish_id)
    _save_restrictions(user_id, restrictions)
    with db.pool().connection() as connection:
        user = lock_user(connection, user_id)
        cart = read_cart(connection, user)
        current = next((item.quantity for item in cart.items if item.dish_id == dish.id), 0)
        if not current:
            raise RequestError(f"{dish.name} isn't in the cart.", 404)

        if quantity > current:
            _check_dish(dish, user, cart)
        if replace_with_dish_id:
            if quantity >= current:
                raise RequestError(
                    f"To swap, set quantity to how many {dish.name} to keep, below {current}."
                )
            replacement = find_dish(replace_with_dish_id)
            _check_dish(replacement, user, cart)
            _change_quantity(connection, user_id, replacement, current - quantity)
        _change_quantity(connection, user_id, dish, quantity - current)
        return _finish_change(connection, user, cart.total)
