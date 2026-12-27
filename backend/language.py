"""Works out which language to reply in. Left to itself, the model answered English in Hinglish."""

import re

DEVANAGARI = re.compile(r"[\u0900-\u097f]")
# Common Hindi words in English letters. None of them is also an English word.
HINGLISH = set(
    "aaj abhi accha acha achha andar aur bhai bhejo bhook bhookh batao chahiye chahie chalega "
    "dikhao dijiye ek haan hain hai halka jaldi kar karo kardo karke kaun kaunsa ke khana khaana "
    "ki koi kripya kuch kya kyun lagi mangao mangwa mangwao mein mera meri mujhe nahi nahin sasta "
    "teekha theek thik thoda wala wali yaar zyada".split()
)
# Fewer words than this, as in "yes" or "ok do it", don't show a change of language.
ENOUGH_WORDS = 3


def hinglish_words(text: str) -> int:
    return sum(word in HINGLISH for word in re.findall(r"[a-z]+", text.lower()))


def reply_language(messages: list[str]) -> str:
    """Goes by the user's newest message that shows a language."""
    for message in reversed(messages):
        if DEVANAGARI.search(message):
            return "Hindi"
        if hinglish_words(message):
            return "Hinglish"
        if len(message.split()) >= ENOUGH_WORDS:
            return "English"
    return "English"
