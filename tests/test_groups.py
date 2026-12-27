import pytest

from backend import db

MYSORE_DOSA = "D2114"  # ₹272
MASALA_DOSA = "D2118"  # ₹272, same restaurant
LEMON_RICE = "D2103"  # same restaurant, has peanuts
RAVA_UPMA = "D2115"  # same restaurant, has gluten
ELSEWHERE = "D0001"


@pytest.fixture
def group(client, new_assistant):
    """A vegetarian with a peanut allergy who has shared a cart with one dosa in it."""
    owner = new_assistant(diet="veg", allergens=["peanut"])
    owner.headers = {"Authorization": f"Bearer {owner.token}"}
    owner.call("add_to_cart", dish_id=MYSORE_DOSA)
    response = client.post("/api/group", headers=owner.headers)
    assert response.status_code == 201
    owner.link = f"/api/group/{response.json()['code']}"
    client.cookies.clear()
    return owner


def add(client, group, dish_id, **changes):
    item = {"friend": "Meera", "dish_id": dish_id} | changes
    return client.post(f"{group.link}/items", json=item)


def test_a_friend_adds_without_an_account(client, group):
    response = add(client, group, MASALA_DOSA, quantity=2)
    assert response.status_code == 200
    assert response.json()["total"] == 816
    assert response.json()["additions"][0]["friend"] == "Meera"
    assert group.call("view_cart")["total"] == 816
    mine = client.get("/api/group", headers=group.headers).json()
    assert mine["additions"] == [{"friend": "Meera", "name": "Masala Dosa (Large)", "quantity": 2}]


def test_the_owners_rules_apply_to_friends(client, group):
    response = add(client, group, LEMON_RICE)
    assert response.status_code == 409
    # The refusal doesn't tell friends about the owner's allergy.
    assert "peanut" not in response.text
    dishes = client.get(group.link).json()["dishes"]
    assert dishes and all("peanut" not in dish["allergens"] for dish in dishes)
    assert all(dish["veg_type"] == "veg" for dish in dishes)


def test_a_friends_own_allergy_counts_too(client, group):
    safe = client.get(group.link, params={"allergens": ["gluten"]}).json()["dishes"]
    assert RAVA_UPMA not in [dish["id"] for dish in safe]
    assert add(client, group, RAVA_UPMA, allergens=["gluten"]).status_code == 409
    # It's only for that friend, so the owner can still have it.
    assert add(client, group, RAVA_UPMA).status_code == 200


def test_an_addition_needs_a_new_preview(client, group):
    preview = group.call("preview_order")
    assert add(client, group, MASALA_DOSA).status_code == 200
    refusal = group.refused("place_order", confirmation_id=preview["confirmation_id"])
    assert "changed" in refusal


def test_the_owners_limit_holds(client, group):
    group.call("update_cart", dish_id=MYSORE_DOSA, quantity=1, order_limit=300)
    assert "limit" in add(client, group, MASALA_DOSA).json()["detail"]
    assert group.call("view_cart")["total"] == 272


def test_other_restaurants_and_bad_input_are_refused(client, group):
    assert add(client, group, ELSEWHERE).status_code == 409
    assert add(client, group, MASALA_DOSA, friend=" ").status_code == 422
    assert add(client, group, MASALA_DOSA, quantity=50).status_code == 422


def test_friends_never_see_who_the_owner_is(client, group):
    assert set(client.get(group.link).json()) == {
        "restaurant_name",
        "items",
        "additions",
        "total",
        "dishes",
    }


def test_ordering_closes_the_link(client, group):
    preview = group.call("preview_order")
    group.call("place_order", confirmation_id=preview["confirmation_id"])
    assert client.get(group.link).status_code == 404
    assert add(client, group, MASALA_DOSA).status_code == 404
    assert client.get("/api/group", headers=group.headers).json() is None


def test_closed_expired_and_made_up_links(client, group):
    assert client.get("/api/group/made-up").status_code == 404
    with db.pool().connection() as connection:
        connection.execute("UPDATE group_links SET expires_at = now()")
    assert client.get(group.link).status_code == 404
    link = client.post("/api/group", headers=group.headers).json()["code"]
    assert client.delete("/api/group", headers=group.headers).status_code == 204
    assert client.get(f"/api/group/{link}").status_code == 404


def test_sharing_needs_a_login_and_a_dish(client, new_assistant):
    client.cookies.clear()
    assert client.post("/api/group").status_code == 401
    headers = {"Authorization": f"Bearer {new_assistant().token}"}
    assert client.post("/api/group", headers=headers).status_code == 409
