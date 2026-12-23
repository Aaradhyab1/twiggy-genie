from concurrent.futures import ThreadPoolExecutor

import pytest

from backend import catalog, db, orders
from backend.accounts import Profile, create_user
from backend.carts import add_to_cart
from backend.errors import RequestError

# All at Sweet Corner 85 in Bengaluru, except LEMON_RICE and OTHER_RESTAURANT.
MYSORE_DOSA = "D2114"  # ₹272, spice 4
MASALA_DOSA = "D2118"  # ₹272, spice 2


def dish_id(city="Bengaluru", is_open=True, **wanted):
    return next(
        dish.id
        for dish in catalog.DISHES.values()
        if catalog.RESTAURANTS[dish.restaurant_id].city == city
        and catalog.RESTAURANTS[dish.restaurant_id].is_open == is_open
        and all(getattr(dish, name) == value for name, value in wanted.items())
    )


LEMON_RICE = dish_id(name="Lemon Rice")
OTHER_RESTAURANT = dish_id(restaurant_id="R001")


def age_order(order_id, seconds):
    with db.pool().connection() as connection:
        connection.execute(
            "UPDATE orders SET placed_at = placed_at - make_interval(secs => %s) WHERE id = %s",
            (seconds, order_id),
        )


def test_order_from_cart_to_delivery(new_assistant):
    assistant = new_assistant()
    cart = assistant.call("add_to_cart", dish_id=MYSORE_DOSA)
    assert cart["total"] == 272
    preview = assistant.call("preview_order")
    assert preview["ask_again_because"] == []
    assert preview["address"] == "Bengaluru city centre"

    order = assistant.call("place_order", confirmation_id=preview["confirmation_id"])
    assert (order["status"], order["total"]) == ("PLACED", 272)
    assert assistant.call("view_cart")["items"] == []

    for seconds, status in [(20, "ACCEPTED"), (40, "PREPARING"), (3600, "DELIVERED")]:
        age_order(order["id"], seconds)
        assert assistant.call("track_order")["status"] == status


@pytest.mark.parametrize("confirmation_id", ["", "yes", "made-up-id"])
def test_no_order_without_a_real_confirmation(new_assistant, confirmation_id):
    assistant = new_assistant()
    assistant.call("add_to_cart", dish_id=MYSORE_DOSA)
    assert "isn't valid" in assistant.refused("place_order", confirmation_id=confirmation_id)


def test_a_confirmation_works_once(new_assistant):
    assistant = new_assistant()
    assistant.call("add_to_cart", dish_id=MYSORE_DOSA)
    confirmation_id = assistant.call("preview_order")["confirmation_id"]
    assistant.call("place_order", confirmation_id=confirmation_id)
    assistant.call("add_to_cart", dish_id=MYSORE_DOSA)
    assert "already used" in assistant.refused("place_order", confirmation_id=confirmation_id)


def test_a_confirmation_expires(new_assistant):
    assistant = new_assistant()
    assistant.call("add_to_cart", dish_id=MYSORE_DOSA)
    confirmation_id = assistant.call("preview_order")["confirmation_id"]
    with db.pool().connection() as connection:
        connection.execute(
            "UPDATE confirmations SET expires_at = now() WHERE id = %s", (confirmation_id,)
        )
    assert "expired" in assistant.refused("place_order", confirmation_id=confirmation_id)


def test_a_confirmation_is_for_the_cart_that_was_shown(new_assistant):
    assistant = new_assistant()
    assistant.call("add_to_cart", dish_id=MYSORE_DOSA)
    confirmation_id = assistant.call("preview_order")["confirmation_id"]
    assistant.call("update_cart", dish_id=MYSORE_DOSA, quantity=2)
    assert "changed" in assistant.refused("place_order", confirmation_id=confirmation_id)


def test_a_confirmation_belongs_to_one_user(new_assistant):
    owner, stranger = new_assistant(), new_assistant()
    for assistant in (owner, stranger):
        assistant.call("add_to_cart", dish_id=MYSORE_DOSA)
    confirmation_id = owner.call("preview_order")["confirmation_id"]
    assert "isn't valid" in stranger.refused("place_order", confirmation_id=confirmation_id)


def test_users_cannot_see_each_others_orders(new_assistant):
    owner, stranger = new_assistant(), new_assistant()
    owner.call("add_to_cart", dish_id=MYSORE_DOSA)
    assert stranger.call("view_cart")["items"] == []
    confirmation_id = owner.call("preview_order")["confirmation_id"]
    order_id = owner.call("place_order", confirmation_id=confirmation_id)["id"]
    assert "no order" in stranger.refused("track_order", order_id=order_id)
    assert "no order" in stranger.refused("cancel_order", order_id=order_id)


def test_two_yeses_at_once_make_one_order(database):
    user = create_user(Profile(diet="nonveg", city="Bengaluru"))
    add_to_cart(user.id, MYSORE_DOSA)
    confirmation_id = orders.preview_order(user.id).confirmation_id

    def place(_):
        try:
            return orders.place_order(user.id, confirmation_id)
        except RequestError:
            return None

    with ThreadPoolExecutor(5) as threads:
        placed = [order for order in threads.map(place, range(5)) if order]
    assert len(placed) == 1
    assert len(orders.list_orders(user.id)) == 1


def test_allergens_and_diet_are_refused(new_assistant):
    assistant = new_assistant(diet="veg", allergens=["peanut"])
    assert "contains peanut" in assistant.refused("add_to_cart", dish_id=LEMON_RICE)
    biryani = dish_id(city="Mumbai", name="Mutton Biryani")
    assert "veg diet" in assistant.refused("add_to_cart", dish_id=biryani)
    assert assistant.call("view_cart")["items"] == []


def test_the_chat_can_only_make_the_rules_stricter(new_assistant):
    assistant = new_assistant(diet="veg")
    egg_dish = dish_id(veg_type="egg")
    assert "veg diet" in assistant.refused("add_to_cart", dish_id=egg_dish, diet="nonveg")

    refusal = assistant.refused("add_to_cart", dish_id=LEMON_RICE, avoid_allergens=["peanut"])
    assert "contains peanut" in refusal
    assert "contains peanut" in assistant.refused("add_to_cart", dish_id=LEMON_RICE)


def test_a_profile_change_is_checked_again_before_ordering(client, new_assistant):
    assistant = new_assistant()
    assistant.call("add_to_cart", dish_id=LEMON_RICE)
    confirmation_id = assistant.call("preview_order")["confirmation_id"]
    client.put(
        "/api/profile",
        json={"diet": "nonveg", "allergens": ["peanut"], "city": "Bengaluru"},
        headers={"Authorization": f"Bearer {assistant.token}"},
    )
    assert "contains peanut" in assistant.refused("place_order", confirmation_id=confirmation_id)
    assert "contains peanut" in assistant.refused("preview_order")


def test_closed_and_far_away_restaurants_are_refused(new_assistant):
    assistant = new_assistant()
    assert "closed" in assistant.refused("add_to_cart", dish_id=dish_id(is_open=False))
    assert "can't deliver" in assistant.refused("add_to_cart", dish_id=dish_id(city="Mumbai"))


def test_one_restaurant_per_cart(new_assistant):
    assistant = new_assistant()
    assistant.call("add_to_cart", dish_id=MYSORE_DOSA)
    assert "replace_cart" in assistant.refused("add_to_cart", dish_id=OTHER_RESTAURANT)
    cart = assistant.call("add_to_cart", dish_id=OTHER_RESTAURANT, replace_cart=True)
    assert [item["dish_id"] for item in cart["items"]] == [OTHER_RESTAURANT]


def test_a_refused_replacement_keeps_the_old_cart(new_assistant):
    assistant = new_assistant(allergens=["peanut"])
    assistant.call("add_to_cart", dish_id=MYSORE_DOSA)
    assistant.refused("add_to_cart", dish_id=LEMON_RICE, replace_cart=True)
    assert assistant.call("view_cart")["total"] == 272


def test_a_stated_limit_blocks_until_it_is_raised(new_assistant):
    assistant = new_assistant()
    assistant.call("add_to_cart", dish_id=MYSORE_DOSA, order_limit=300)
    refusal = assistant.refused("update_cart", dish_id=MYSORE_DOSA, quantity=2)
    assert "₹544" in refusal and "₹300" in refusal
    assert assistant.call("view_cart")["total"] == 272

    cart = assistant.call("update_cart", dish_id=MYSORE_DOSA, quantity=2, order_limit=544)
    assert cart["total"] == 544
    assert assistant.call("preview_order")["ask_again_because"] == []


def test_around_a_limit_leaves_some_room(new_assistant):
    assistant = new_assistant()
    assert "over" in assistant.refused("add_to_cart", dish_id=MYSORE_DOSA, order_limit=250)
    cart = assistant.call(
        "add_to_cart", dish_id=MYSORE_DOSA, order_limit=250, limit_is_approximate=True
    )
    assert cart["order_limit"] == 275


@pytest.mark.parametrize(
    ("budget", "quantity", "reasons"),
    [(500, 2, 1), (None, 7, 0), (None, 8, 1), (500, 8, 2)],
)
def test_when_a_second_yes_is_needed(new_assistant, budget, quantity, reasons):
    assistant = new_assistant(budget=budget)
    assistant.call("add_to_cart", dish_id=MYSORE_DOSA, quantity=quantity)
    preview = assistant.call("preview_order")
    assert len(preview["ask_again_because"]) == reasons

    confirmation = {"confirmation_id": preview["confirmation_id"]}
    if reasons:
        assert "second time" in assistant.refused("place_order", **confirmation)
        confirmation["confirmed_again"] = True
    assert assistant.call("place_order", **confirmation)["status"] == "PLACED"


def test_swapping_one_of_two_dishes(new_assistant):
    assistant = new_assistant()
    assistant.call("add_to_cart", dish_id=MYSORE_DOSA, quantity=2)
    cart = assistant.call(
        "update_cart", dish_id=MYSORE_DOSA, quantity=1, replace_with_dish_id=MASALA_DOSA
    )
    quantities = {item["dish_id"]: item["quantity"] for item in cart["items"]}
    assert quantities == {MYSORE_DOSA: 1, MASALA_DOSA: 1}


def test_removing_the_last_dish_clears_the_limit(new_assistant):
    assistant = new_assistant()
    assistant.call("add_to_cart", dish_id=MYSORE_DOSA, order_limit=300)
    cart = assistant.call("update_cart", dish_id=MYSORE_DOSA, quantity=0)
    assert (cart["items"], cart["order_limit"]) == ([], None)
    assert "empty" in assistant.refused("preview_order")


def test_cancelling_stops_when_cooking_starts(new_assistant):
    assistant = new_assistant()
    order_ids = []
    for _ in range(2):
        assistant.call("add_to_cart", dish_id=MYSORE_DOSA)
        confirmation_id = assistant.call("preview_order")["confirmation_id"]
        order_ids.append(assistant.call("place_order", confirmation_id=confirmation_id)["id"])

    order = assistant.call("cancel_order", order_id=order_ids[0])
    assert (order["status"], order["can_cancel"]) == ("CANCELLED", False)
    assert "already" in assistant.refused("cancel_order", order_id=order_ids[0])
    age_order(order_ids[1], 60)
    assert "too late" in assistant.refused("cancel_order", order_id=order_ids[1])


def test_the_web_api_shares_the_cart(client, new_assistant):
    assistant = new_assistant()
    headers = {"Authorization": f"Bearer {assistant.token}"}
    item = {"dish_id": MYSORE_DOSA, "quantity": 2}
    assert client.post("/api/cart/items", json=item, headers=headers).json()["total"] == 544
    assert assistant.call("view_cart")["total"] == 544

    change = {"quantity": 1}
    url = f"/api/cart/items/{MYSORE_DOSA}"
    assert client.patch(url, json=change, headers=headers).json()["total"] == 272
    preview = client.post("/api/orders/preview", headers=headers).json()
    details = {"confirmation_id": preview["confirmation_id"]}
    order = client.post("/api/orders", json=details, headers=headers)
    assert order.status_code == 201
    assert client.post("/api/orders", json=details, headers=headers).status_code == 409
    assert client.get("/api/orders", headers=headers).json()[0]["id"] == order.json()["id"]
    assert client.get("/api/cart").status_code == 401
