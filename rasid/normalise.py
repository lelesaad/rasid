"""Arabic text normalisation (notebook: Day 3, Lab 1)."""

import re

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def to_western_digits(text: str) -> str:
    """Convert Arabic-Indic (and Persian) digits to 0-9."""
    return text.translate(_DIGITS)


def normalise(text: str) -> str:
    """Unify digits, strip diacritics and tatweel, and fold alef, teh marbuta and alef maqsura."""
    text = to_western_digits(text)
    text = re.sub(r"[\u064B-\u0652\u0640]", "", text)
    text = re.sub("[أإآ]", "ا", text)
    text = text.replace("ة", "ه").replace("ى", "ي")
    return text.lower()


def tokens(text: str) -> list[str]:
    """Split normalised text into word tokens."""
    return re.findall(r"\w+", normalise(text))


def entity_key(text: str) -> str:
    """Key under which spelling variants of the same name compare equal."""
    return " ".join(tokens(text))
