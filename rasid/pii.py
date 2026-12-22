"""Detection and masking of Saudi mobile numbers and national IDs.

People's names are NOT detected, although guide G02.1 counts them as personal data.
"""

import re
from dataclasses import dataclass

from .normalise import to_western_digits

_SEP = r"[\s\-.]?"
_MOBILE = re.compile(rf"(?<!\d)(?:(?:\+|00)?966{_SEP}0?|0)?5(?:{_SEP}\d){{8}}(?!\d)")
_NATIONAL_ID = re.compile(r"(?<!\d)[12]\d{9}(?!\d)")


@dataclass(frozen=True)
class PIIMatch:
    kind: str  # "mobile" or "national_id"
    start: int
    end: int


def find_pii(text: str) -> list[PIIMatch]:
    """Return every mobile number or national ID in the text, in order."""
    western = to_western_digits(text)  # one-to-one, so offsets still fit the original
    found = [PIIMatch("mobile", *m.span()) for m in _MOBILE.finditer(western)]
    taken = [(m.start, m.end) for m in found]
    for m in _NATIONAL_ID.finditer(western):
        if not any(m.start() < end and start < m.end() for start, end in taken):
            found.append(PIIMatch("national_id", *m.span()))
    return sorted(found, key=lambda m: m.start)


def mask_pii(text: str) -> str:
    """Replace all but the first two characters of each match with bullets."""
    for m in reversed(find_pii(text)):
        value = text[m.start : m.end]
        text = text[: m.start] + value[:2] + "•" * (len(value) - 2) + text[m.end :]
    return text


MASKED = "محجوب"


def hide_pii(text: str) -> str:
    """Replace each match with one fixed word; this is what the fixed file contains."""
    for m in reversed(find_pii(text)):
        text = text[: m.start] + MASKED + text[m.end :]
    return text


def redact_pii(text: str) -> str:
    """Remove matches completely; used before text goes to a hosted model."""
    labels = {"mobile": "[رقم جوال محجوب]", "national_id": "[رقم هوية محجوب]"}
    for m in reversed(find_pii(text)):
        text = text[: m.start] + labels[m.kind] + text[m.end :]
    return text
