"""Citation checker (notebook: Day 3, Lab 3/4)."""

import re
from collections.abc import Collection
from dataclasses import dataclass

from .guides import chunk
from .normalise import to_western_digits, tokens
from .search import Encoder

NO_ANSWER = "لا تتوفر هذه المعلومة في المقاطع."
MIN_SIMILARITY = 0.35
MIN_OVERLAP = 0.5


@dataclass(frozen=True)
class CitationCheck:
    refs: tuple[str, ...]
    cited: bool
    exists: bool
    given: bool
    in_force: bool
    supports: bool

    @property
    def accepted(self) -> bool:
        return all((self.cited, self.exists, self.given, self.in_force, self.supports))


def extract_refs(answer: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(r.strip() for r in re.findall(r"\[([^\[\]]+)\]", to_western_digits(answer))))


def check_answer(answer: str, given: Collection[str], expected: str | None = None,
                 encoder: Encoder | None = None) -> CitationCheck:
    """Check every reference in the answer.

    With `expected` (the lab cases) "Supports" is exact, as in the notebook. Otherwise it is
    a heuristic: the answer's numbers must appear in the cited text, and the wording must be
    close to it. It cannot catch a negation or a number written as a word.
    """
    refs = extract_refs(answer)
    found = [chunk(r) for r in refs]
    exists = bool(refs) and all(found)
    return CitationCheck(
        refs=refs,
        cited=bool(refs),
        exists=exists,
        given=bool(refs) and all(r in given for r in refs),
        in_force=exists and all(c.in_force for c in found),
        supports=exists and _supports(answer, " ".join(c.body for c in found), expected, encoder),
    )


def _supports(answer: str, source: str, expected: str | None, encoder: Encoder | None) -> bool:
    if expected is not None:
        return expected in answer and expected in source
    claim = re.sub(r"\[[^\[\]]*\]", " ", to_western_digits(answer)).strip()
    claimed, sourced = _numbers(claim), _numbers(source)
    if not claimed <= sourced:
        return False
    words = set(tokens(claim))
    if not words:
        return False
    if len(words & set(tokens(source))) / len(words) >= MIN_OVERLAP:
        return True
    if encoder is None:  # an Arabic answer citing an English rule shares only its numbers
        return bool(claimed)
    a, b = encoder([claim, source])
    return float(a @ b) >= MIN_SIMILARITY


def _numbers(text: str) -> set[float]:
    return {float(n) for n in re.findall(r"\d+(?:\.\d+)?", to_western_digits(text))}


LAB_GIVEN = ("G03.1", "G13.1", "G02.3")
LAB_CASES = (
    {"question": "كم نسبة الأخطاء المسموحة؟", "answer": "لا تتجاوز 5%. [G03.1]", "expected": "5%"},
    {"question": "كم نسبة الأخطاء المسموحة؟", "answer": "لا تتجاوز 10%. [G13.1]", "expected": "5%"},
    {"question": "كم نسبة الأخطاء المسموحة؟", "answer": "لا تتجاوز 5%.", "expected": "5%"},
    {"question": "كم نسبة الأخطاء المسموحة؟", "answer": "لا تتجاوز 5%. [G09.1]", "expected": "5%"},
    {"question": "كم ساعة عندنا نسحب الملف؟", "answer": "خلال 48 ساعة. [G02.3]", "expected": "24 ساعة"},
)
