"""The agent's fixing tools. Each one only proposes; `apply` runs after a person approves.

A tool never invents a value. When the right value is not certain it returns a Question.
"""

import datetime as dt
import re
from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass

import pandas as pd

from .inspect import Finding, Report
from .normalise import normalise, to_western_digits
from .pii import hide_pii

STEPS = ("pii", "duplicate", "date_format", "name_variant", "outlier")
TOOLS = {"pii": "mask_personal_data", "duplicate": "remove_duplicates", "date_format": "standardise_dates",
         "name_variant": "unify_names", "outlier": "flag_outliers"}


@dataclass(frozen=True)
class Change:
    row: int
    column: str
    before: str  # safe to show: personal data is described, not printed
    after: str | None  # None deletes the row


@dataclass(frozen=True)
class Proposal:
    kind: str
    changes: tuple[Change, ...]
    unclear: tuple[str, ...] = ()  # values this step leaves alone and will ask about


@dataclass(frozen=True)
class Option:
    label: str
    changes: tuple[Change, ...]


@dataclass(frozen=True)
class Question:
    """A value only a person can settle."""

    kind: str
    finding: Finding
    options: tuple[Option, ...]
    cells: tuple[tuple[int, str], ...]  # left alone if the person skips


def propose(kind: str, df: pd.DataFrame, report: Report, left: Collection[tuple[int, str]] = ()) -> Proposal | Question | None:
    """The next thing to do for one issue type, or None when nothing is left to decide."""
    found = [f for f in report.findings if f.issue_type == kind and (f.row, f.column) not in left]
    if not found:
        return None
    if kind == "pii":
        what = {f: "رقم جوال كامل" if f.note == "رقم جوال" else "رقم هوية كامل" for f in found}
        return Proposal(kind, tuple(Change(f.row, f.column, what[f], hide_pii(df.at[f.row, f.column])) for f in found))
    if kind == "duplicate":
        return Proposal(kind, tuple(Change(f.row, f.column, f.note.replace("مطابق للسجل", "نسخة من السجل"), None) for f in found))
    if kind == "date_format":
        return _dates(found)
    if kind == "name_variant":
        clear = [f for f in found if len(f.options) == 1]
        if clear:
            return Proposal(kind, tuple(Change(f.row, f.column, f.value, f.options[0]) for f in clear))
        f = found[0]
        return Question(kind, f, tuple(Option(o, _unify(df, f, o)) for o in f.options), ((f.row, f.column),))
    f = found[0]
    return Question(kind, f, (Option("فرّغ الخلية", (Change(f.row, f.column, f.value, ""),)),), ((f.row, f.column),))


def set_value(question: Question, value: str) -> Proposal:
    """A value typed by the person. It still goes through approval."""
    f = question.finding
    return Proposal(question.kind, (Change(f.row, f.column, f.value, value),))


def apply(df: pd.DataFrame, changes: Collection[Change]) -> pd.DataFrame:
    """Return a new table with exactly these changes."""
    out = df.copy()
    for c in changes:
        if c.after is not None:
            out.at[c.row, c.column] = c.after
    return out.drop(index=[c.row for c in changes if c.after is None])


def _unify(df: pd.DataFrame, finding: Finding, spelling: str) -> tuple[Change, ...]:
    return tuple(Change(i, finding.column, v, spelling) for i, v in df[finding.column].items()
                 if v in finding.options and v != spelling)


# ---------- dates ----------

_MONTHS = {normalise(name): number for number, names in enumerate((
    ("يناير", "كانون الثاني", "january", "jan"), ("فبراير", "شباط", "february", "feb"), ("مارس", "آذار", "march", "mar"),
    ("أبريل", "إبريل", "نيسان", "april", "apr"), ("مايو", "أيار", "may"), ("يونيو", "حزيران", "june", "jun"),
    ("يوليو", "تموز", "july", "jul"), ("أغسطس", "آب", "august", "aug"), ("سبتمبر", "أيلول", "september", "sep"),
    ("أكتوبر", "تشرين الأول", "october", "oct"), ("نوفمبر", "تشرين الثاني", "november", "nov"),
    ("ديسمبر", "كانون الأول", "december", "dec")), 1) for name in names}


def read_date(value: str) -> tuple[tuple[str, ...], bool]:
    """(possible ISO dates, certain?). Two readings, or a swapped one, are never certain."""
    text = re.sub(r"[T ]00:00(:00)?$", "", normalise(value).strip())
    if m := re.fullmatch(r"(\d{4})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{1,2})", text):
        y, a, b = map(int, m.groups())
        if usual := _iso(y, a, b):
            return (usual,), True
        return tuple(filter(None, (_iso(y, b, a),))), False
    if m := re.fullmatch(r"(\d{1,2})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{4})", text):
        a, b, y = map(int, m.groups())
        options = tuple(dict.fromkeys(filter(None, (_iso(y, b, a), _iso(y, a, b)))))
        return options, len(options) == 1
    if (m := re.fullmatch(r"(\d{1,2})\s+(\D+?)\s*,?\s+(\d{4})", text)) and (month := _MONTHS.get(m[2])):
        options = tuple(filter(None, (_iso(int(m[3]), month, int(m[1])),)))
        return options, bool(options)
    return (), False


def _iso(year: int, month: int, day: int) -> str | None:
    if not 1900 <= year <= 2100:  # a Hijri year must not be written as a Gregorian one
        return None
    try:
        return dt.date(year, month, day).isoformat()
    except ValueError:
        return None


def _dates(found: list[Finding]) -> Proposal | Question:
    read = {f: read_date(f.value) for f in found}
    clear = [f for f in found if read[f][1]]
    if clear:
        return Proposal("date_format", tuple(Change(f.row, f.column, f.value, read[f][0][0]) for f in clear),
                        tuple(f.value for f in found if not read[f][1]))
    # Day-first or month-first is one question for the whole column, not one per cell.
    either: dict[str, list[Finding]] = defaultdict(list)
    for f in found:
        if len(read[f][0]) == 2:
            either[f.column].append(f)
    f = found[0]
    if len(group := either.get(f.column, [])) > 1:
        if f not in group:
            f = group[0]
        options = tuple(Option(label, tuple(Change(g.row, g.column, g.value, read[g][0][i]) for g in group))
                        for i, label in enumerate(("اليوم أولًا", "الشهر أولًا")))
        return Question("date_format", f, options, tuple((g.row, g.column) for g in group))
    return Question("date_format", f, tuple(Option(o, (Change(f.row, f.column, f.value, o),)) for o in read[f][0]),
                    ((f.row, f.column),))


def typed_value(question: Question, text: str) -> str | None:
    """Read a typed reply as the value for this question, or None if it is something else."""
    text = to_western_digits(text).strip()
    if question.kind == "date_format":
        options, certain = read_date(text)
        return options[0] if certain else None
    if question.kind == "outlier":
        m = re.fullmatch(r"(?:(?:القيمه|القيمة|الصحيح|الصحيحة|هي|قيمتها|خلها|اكتب)\s+)*(-?\d+(?:\.\d+)?)\s*[%٪]?", text)
        return m[1] if m else None
    return None


