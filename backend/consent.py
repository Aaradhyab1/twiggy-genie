"""Decides in code whether the user said yes to an order. The model has no say in it."""

import re

YES = set(
    "yes yeah yep yup ok okay sure confirm confirmed proceed absolutely definitely done perfect "
    "haan han haanji hanji ji theek thik bilkul pakka chalega 👍 ✅ हाँ हां जी ठीक बिल्कुल".split()
)
YES_PHRASES = (
    "go ahead",
    "place it",
    "place the order",
    "place order",
    "order it",
    "do it",
    "looks good",
    "sounds good",
    "kar do",
    "kardo",
    "kar dijiye",
    "mangwa do",
    "order karo",
    "कर दो",
    "मंगवा दो",
)
# Words that can sit beside a yes without changing what was agreed to.
HARMLESS = set(
    "please pls the this that it my order go ahead place now do and is fine good great looks sounds "
    "thanks thank you i am bhai yaar hai kar karo kardo de dijiye mangwa है कर दो मंगवा ऑर्डर".split()
)


def is_yes(message: str) -> bool:
    """Only a plain yes counts. "Yes, but make it two" has words that aren't on either list."""
    if "?" in message:
        return False
    # Python's \w leaves out Hindi vowel signs, so this splits on punctuation instead.
    text = re.sub(r"[\s.,!;:।()\-]+", " ", message.lower()).strip()
    words = set(text.split())
    agrees = bool(words & YES) or any(f" {phrase} " in f" {text} " for phrase in YES_PHRASES)
    return agrees and words <= YES | HARMLESS
