"""Small excerpts of the file: only affected rows, with the faulty cells marked."""

from collections import defaultdict
from dataclasses import dataclass

import pandas as pd

from .inspect import Report
from .pii import mask_pii

MAX_ROWS = 50
MIN_COLUMNS = 4


@dataclass(frozen=True)
class Cell:
    column: str
    value: str  # personal data is masked
    issue: str | None  # issue type, or None for a sound cell


@dataclass(frozen=True)
class Row:
    number: int  # as counted in the file, starting at 1
    cells: tuple[Cell, ...]
    reason: str


@dataclass(frozen=True)
class Excerpt:
    columns: tuple[str, ...]
    rows: tuple[Row, ...]


def excerpts(df: pd.DataFrame, report: Report) -> dict[str, Excerpt]:
    """One excerpt per issue type. This is all that is kept of an uploaded file."""
    issues = {(f.row, f.column): f.issue_type for f in report.findings}
    by_type: dict[str, dict[int, list]] = defaultdict(dict)
    for f in report.findings:
        rows = by_type[f.issue_type]
        if f.row in rows or len(rows) < MAX_ROWS:
            rows.setdefault(f.row, []).append(f)
    return {kind: _excerpt(df, kind, rows, issues) for kind, rows in by_type.items()}


def _excerpt(df: pd.DataFrame, kind: str, rows: dict[int, list], issues: dict) -> Excerpt:
    names = [str(c) for c in df.columns]
    faulty = {f.column for found in rows.values() for f in found}
    # The first column identifies the record; pad with others so the row reads as a row.
    keep = {names[0]} | faulty
    for name in names:
        if len(keep) >= MIN_COLUMNS:
            break
        keep.add(name)
    columns = [i for i, name in enumerate(names) if name in keep]
    out = []
    for number, found in rows.items():
        values = df.iloc[number]
        cells = []
        for i in columns:
            issue = issues.get((number, names[i]))
            # A cell can hold two problems; in this excerpt, show the one being explained.
            if any(f.column == names[i] for f in found):
                issue = kind
            cells.append(Cell(names[i], mask_pii(values.iloc[i]), issue))
        out.append(Row(number + 1, tuple(cells), "، ".join(dict.fromkeys(f.note for f in found))))
    return Excerpt(tuple(names[i] for i in columns), tuple(out))
