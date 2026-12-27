import pytest

from backend.language import reply_language


@pytest.mark.parametrize(
    "messages, language",
    [
        (["I want prawn curry"], "English"),
        (["order something spicy under 300 that arrives in 30 minutes"], "English"),
        (["hi"], "English"),
        (["Kuch halka khana hai, ₹250 ke andar"], "Hinglish"),
        (["मुझे डोसा चाहिए"], "Hindi"),
        # A bare yes keeps the language the chat was already in.
        (["mujhe dosa chahiye", "Yes"], "Hinglish"),
        (["I want a dosa", "yes"], "English"),
        (["mujhe dosa chahiye", "actually make it two please"], "English"),
        (["I want a dosa", "haan kar do"], "Hinglish"),
    ],
)
def test_reply_language(messages, language):
    assert reply_language(messages) == language
