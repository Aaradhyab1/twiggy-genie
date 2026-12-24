import pytest

from backend.consent import is_yes


@pytest.mark.parametrize(
    "message",
    [
        "yes",
        "Yes!",
        "ok, place the order please",
        "go ahead",
        "sounds good",
        "haan bhai, kar do",
        "theek hai",
        "bilkul",
        "हाँ, ऑर्डर कर दो",
        "👍",
    ],
)
def test_a_plain_yes(message):
    assert is_yes(message)


@pytest.mark.parametrize(
    "message",
    [
        "",
        "no",
        "nahi",
        "yes?",
        "is it ok for my peanut allergy?",
        "yes but make it two",
        "ok wait",
        "haan lekin kam spicy",
        "not sure",
        "please add the masala dosa",
        "my order",
    ],
)
def test_anything_else_is_not_a_yes(message):
    assert not is_yes(message)
