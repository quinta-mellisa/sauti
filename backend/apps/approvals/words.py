"""Approval words matched IN CODE (never by the model). "No" always wins; anything else is 'unclear'."""
import re

YES = {"yes", "confirm", "approve", "ndio", "ndiyo", "sawa", "endelea", "fanya", "ok", "okay"}
YES_PHRASES = ("go ahead",)
NO = {"no", "cancel", "stop", "hapana", "acha", "sitaki", "wacha"}


def classify(text: str) -> str:
    """Returns 'yes', 'no' or 'unclear'."""
    words = set(re.findall(r"[a-z']+", (text or "").lower()))
    if words & NO:
        return "no"               # a "no" anywhere beats any "yes" ("ndio hapana" -> no)
    if words & YES or any(p in (text or "").lower() for p in YES_PHRASES):
        return "yes"
    return "unclear"
