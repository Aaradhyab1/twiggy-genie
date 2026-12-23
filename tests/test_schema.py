import psycopg
import pytest

from backend import db


@pytest.fixture
def connection(database):
    with db.pool().connection() as connection:
        yield connection
        connection.rollback()


def add_user(connection, **changes):
    user = {"email": None, "password_hash": None, "diet": "veg", "budget": 500} | changes
    return connection.execute(
        """
        INSERT INTO users (email, password_hash, diet, budget, city, address, lat, lng)
        VALUES (%(email)s, %(password_hash)s, %(diet)s, %(budget)s, 'Pune', 'Baner', 18.5, 73.8)
        RETURNING id
        """,
        user,
    ).fetchone()["id"]


def add_order(connection, user_id, order_id):
    connection.execute(
        """
        INSERT INTO orders
            (id, user_id, confirmation_id, restaurant_id, address, total, prep_minutes, travel_minutes)
        VALUES (%s, %s, 'confirmation', 'R023', 'Baner', 300, 15, 5)
        """,
        (order_id, user_id),
    )


def test_tables_can_be_created_again(database):
    db.create_tables()


@pytest.mark.parametrize(
    "changes",
    [
        {"diet": "keto"},
        {"budget": 0},
        {"email": "Someone@example.com", "password_hash": "hash"},
        {"email": "someone@example.com"},
    ],
)
def test_bad_users_are_refused(connection, changes):
    with pytest.raises(psycopg.errors.CheckViolation):
        add_user(connection, **changes)


def test_one_confirmation_makes_one_order(connection):
    user_id = add_user(connection)
    connection.execute(
        """
        INSERT INTO confirmations (id, user_id, cart_hash, expires_at)
        VALUES ('confirmation', %s, 'hash', now() + interval '10 minutes')
        """,
        (user_id,),
    )
    add_order(connection, user_id, "first")
    with pytest.raises(psycopg.errors.UniqueViolation):
        add_order(connection, user_id, "second")


@pytest.mark.parametrize("quantity", [0, 51])
def test_cart_quantity_has_limits(connection, quantity):
    user_id = add_user(connection)
    connection.execute("INSERT INTO carts (user_id) VALUES (%s)", (user_id,))
    with pytest.raises(psycopg.errors.CheckViolation):
        connection.execute(
            "INSERT INTO cart_items (user_id, dish_id, quantity) VALUES (%s, 'D0001', %s)",
            (user_id, quantity),
        )
