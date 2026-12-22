"""The publishing rule (notebook: Day 2, Lab 3/4). Plain code; no model takes part."""

import math
from dataclasses import dataclass

MAX_ERROR_RATE = 5.0
MAX_PII = 0


@dataclass(frozen=True)
class Condition:
    name: str
    passed: bool
    actual: str
    allowed: str
    ref: str


@dataclass(frozen=True)
class Decision:
    conditions: tuple[Condition, ...]

    @property
    def ready(self) -> bool:
        return all(c.passed for c in self.conditions)


def decide(error_rate: float, pii_found: int) -> Decision:
    """Ready only if the error rate is at most 5% AND no personal data was found."""
    if not math.isfinite(error_rate) or error_rate < 0 or pii_found < 0:
        raise ValueError("error_rate and pii_found must be finite and not negative")
    shown = f"{error_rate:.2f}%"
    if error_rate > MAX_ERROR_RATE and shown == f"{MAX_ERROR_RATE:.2f}%":
        shown = f"{error_rate:.4f}%"  # never display a failing rate as exactly 5.00%
    return Decision((
        Condition("نسبة الأخطاء", error_rate <= MAX_ERROR_RATE, shown, f"{MAX_ERROR_RATE:.0f}% أو أقل", "G03.1"),
        Condition("البيانات الشخصية", pii_found <= MAX_PII, str(pii_found), str(MAX_PII), "G02.2"),
    ))
