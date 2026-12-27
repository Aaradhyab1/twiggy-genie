import json
from datetime import datetime, timedelta

import pytest

from backend import db, genie
from backend.llm import ModelError, Reply

MYSORE_DOSA = "D2114"  # ₹272
LEMON_RICE = "D2103"  # has peanuts


@pytest.fixture
def model(monkeypatch):
    """Stands in for the AI model. Replies with the script, one step at a time."""

    class ScriptedModel:
        script = []
        seen = []

        async def ask(self, messages, tools):
            self.seen.append((messages, tools))
            step = self.script.pop(0) if self.script else ModelError("nothing left")
            if isinstance(step, ModelError):
                raise step
            if isinstance(step, str):
                yield step
                yield Reply({"role": "assistant", "content": step}, "test")
                return
            calls = [
                {
                    "id": f"call-{len(self.seen)}-{index}",
                    "type": "function",
                    "function": {"name": name, "arguments": json.dumps(arguments)},
                }
                for index, (name, arguments) in enumerate(step)
            ]
            yield Reply({"role": "assistant", "content": "", "tool_calls": calls}, "test")

    monkeypatch.setattr(genie, "Model", ScriptedModel)
    return ScriptedModel


@pytest.fixture
def say(client, model, new_assistant):
    assistant = new_assistant(diet="veg", allergens=["peanut"])
    headers = {"Authorization": f"Bearer {assistant.token}"}

    def send(message, *script):
        model.script = list(script)
        response = client.post("/api/chat", json={"message": message}, headers=headers)
        assert response.status_code == 200, response.text
        lines = response.text.splitlines()
        return [json.loads(line[6:]) for line in lines if line.startswith("data: ")]

    send.assistant, send.headers = assistant, headers
    return send


def results(events):
    return [(event["ok"], event["result"]) for event in events if event["type"] == "tool_result"]


ADD_AND_PREVIEW = (
    [("add_to_cart", {"dish_id": MYSORE_DOSA})],
    [("preview_order", {})],
    "One Mysore Masala Dosa, ₹272. Shall I place it?",
)
PLACE = [("place_order", {"confirmation_id": "made up by the model"})]


def test_an_order_from_chat(client, say):
    events = say("order me a mysore dosa", *ADD_AND_PREVIEW)
    assert [event["name"] for event in events if event["type"] == "tool"] == [
        "add_to_cart",
        "preview_order",
    ]
    assert all(ok for ok, _ in results(events))
    assert events[-1] == {"type": "done"}

    [(ok, order)] = results(say("yes", PLACE, "It's on the way."))
    assert ok and order["total"] == 272
    assert say.assistant.call("track_order")["id"] == order["id"]

    history = client.get("/api/chat", headers=say.headers).json()
    assert [message["role"] for message in history] == ["user", "assistant"] * 2
    assert [tool["name"] for tool in history[1]["tools"]] == ["add_to_cart", "preview_order"]
    assert history[3]["text"] == "It's on the way."
    assert history[3]["tools"][0]["result"]["id"] == order["id"]


def test_the_model_cannot_order_without_a_yes(say):
    # In the same turn as the preview, even though the message sounds like a yes.
    events = say("yes order a mysore dosa", *ADD_AND_PREVIEW[:2], PLACE, "Shall I?")
    assert "hasn't said yes" in results(events)[-1][1]

    for message in ("what's in it?", "yes but make it two", "no"):
        [(ok, reason)] = results(say(message, PLACE, "Shall I?"))
        assert not ok and "hasn't said yes" in reason
    assert "no orders" in say.assistant.refused("track_order")


def test_a_large_order_needs_two_yeses(say):
    add = [("add_to_cart", {"dish_id": MYSORE_DOSA, "quantity": 8})]
    say("8 mysore dosas", add, [("preview_order", {})], "₹2,176. Shall I?")
    # Trying twice in one turn is still one yes.
    events = say("yes", PLACE, PLACE, "That's above ₹2,000. Are you sure?")
    assert [ok for ok, _ in results(events)] == [False, False]
    [(ok, order)] = results(say("yes", PLACE, "Done."))
    assert ok and order["total"] == 2176


def test_showing_the_same_cart_again_keeps_the_yes(say):
    add = [("add_to_cart", {"dish_id": MYSORE_DOSA, "quantity": 8})]
    preview = [("preview_order", {})]
    say("8 mysore dosas", add, preview, "₹2,176. Shall I?")
    say("yes", PLACE, preview, "That's above ₹2,000. Are you sure?")
    [(ok, _)] = results(say("yes", PLACE, "Done."))
    assert ok

    # Not for a different cart, or for the same one after it was ordered.
    say("order a mysore dosa", *ADD_AND_PREVIEW)
    more = [("update_cart", {"dish_id": MYSORE_DOSA, "quantity": 2})]
    assert [ok for ok, _ in results(say("yes", more, preview, PLACE, "Two now. Shall I?"))] == [
        True,
        True,
        False,
    ]


def test_a_yes_does_not_cover_a_changed_cart(say):
    say("order a mysore dosa", *ADD_AND_PREVIEW)
    say.assistant.call("update_cart", dish_id=MYSORE_DOSA, quantity=3)
    [(ok, _)] = results(say("yes", PLACE, "The cart changed."))
    assert not ok


def test_a_refused_tool_is_reported_to_the_model(client, say, model):
    events = say("add it", [("add_to_cart", {"dish_id": LEMON_RICE})], "That has peanuts.")
    [(ok, reason)] = results(events)
    assert not ok
    sent = model.seen[-1][0][-1]
    assert sent["role"] == "tool" and reason in sent["content"]
    [_, reply] = client.get("/api/chat", headers=say.headers).json()
    assert reply["tools"][0] | {"ok": False, "result": reason} == reply["tools"][0]


def test_bad_tool_calls_do_not_break_the_chat(say):
    events = say(
        "hi", [("no_such_tool", {}), ("get_menu", {"wrong": 1}), ("view_cart", [])], "Sorry."
    )
    assert [ok for ok, _ in results(events)] == [False] * 3
    assert events[-1] == {"type": "done"}


def test_the_model_being_down_is_explained(client, say):
    events = say("hi", ModelError("busy"))
    assert [event["type"] for event in events] == ["error", "done"]
    history = client.get("/api/chat", headers=say.headers).json()
    assert [message["text"] for message in history] == ["hi", genie.MODEL_IS_DOWN]
    # The rest of Twiggy still works.
    assert say.assistant.call("add_to_cart", dish_id=MYSORE_DOSA)["total"] == 272


def test_the_chat_stops_after_too_many_steps(say):
    events = say("hi", *[[("view_cart", {})]] * genie.MAX_STEPS, "never reached")
    assert events[-2]["text"] == genie.TOO_MANY_STEPS


def test_what_the_model_is_sent(say, model):
    say("hi", "Hello!")
    messages, tools = model.seen[-1]
    assert "veg diet; allergens: peanut" in messages[0]["content"]
    assert len(tools) == 9
    # Neither provider accepts these.
    for word in ("$ref", "$defs", "anyOf", "additionalProperties"):
        assert f'"{word}"' not in json.dumps(tools)


def test_the_model_is_told_which_language_to_use(say, model):
    for message, language in [
        ("I want a dosa please", "English"),
        ("mujhe dosa chahiye", "Hinglish"),
        ("yes", "Hinglish"),
    ]:
        say(message, "Hello!")
        assert model.seen[-1][0][0]["content"].endswith(f"Reply language: {language}.")


def test_only_recent_messages_are_sent():
    turn = [
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "", "tool_calls": []},
        {"role": "tool", "content": "a long menu"},
    ]
    sent = genie._recent(turn * 12)
    assert len(sent) == genie.TURNS_SENT * 3
    assert [message["content"] for message in sent[2::3]] == (
        ["(An older result, left out.)"] * 6 + ["a long menu"] * 2
    )


def test_clearing_the_chat_also_forgets_the_preview(client, say):
    say("order a mysore dosa", *ADD_AND_PREVIEW)
    assert client.delete("/api/chat", headers=say.headers).status_code == 204
    assert client.get("/api/chat", headers=say.headers).json() == []
    [(ok, _)] = results(say("yes", PLACE, "Yes to what?"))
    assert not ok


def test_chat_needs_a_login(client, database):
    client.cookies.clear()
    assert client.post("/api/chat", json={"message": "hi"}).status_code == 401
    assert client.get("/api/orders/TW12345678/events").status_code == 401


def test_following_an_order(client, new_assistant):
    assistant = new_assistant()
    assistant.call("add_to_cart", dish_id=MYSORE_DOSA)
    preview = assistant.call("preview_order")
    order = assistant.call("place_order", confirmation_id=preview["confirmation_id"])
    # Half a second before it's delivered, so the last change happens while watching.
    placed, *_, delivered = (datetime.fromisoformat(step["at"]) for step in order["timeline"])
    with db.pool().connection() as connection:
        connection.execute(
            "UPDATE orders SET placed_at = now() - %s WHERE id = %s",
            (delivered - placed - timedelta(seconds=0.5), order["id"]),
        )

    url = f"/api/orders/{order['id']}/events"
    response = client.get(url, headers={"Authorization": f"Bearer {assistant.token}"})
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line]
    assert [event["status"] for event in events] == ["OUT_FOR_DELIVERY", "DELIVERED"]

    stranger = {"Authorization": f"Bearer {new_assistant().token}"}
    assert client.get(url, headers=stranger).status_code == 404
