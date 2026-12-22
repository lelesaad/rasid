"""Rule-based dataset inspection: every finding points at one cell."""

import csv
import datetime as dt
import io
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

import pandas as pd

from .normalise import entity_key, normalise, to_western_digits
from .pii import MASKED, find_pii, mask_pii

ISSUE_LABELS = {
    "missing": "قيمة ناقصة",
    "duplicate": "سجل مكرر",
    "date_format": "صيغة تاريخ",
    "name_variant": "اسم بأكثر من شكل",
    "outlier": "قيمة شاذة",
    "encoding_issue": "مشكلة ترميز",
    "pii": "بيانات شخصية",
}
ISSUE_REFS = {
    "duplicate": "G03.3",
    "date_format": "G03.2",
    "name_variant": "G03.4",
    "encoding_issue": "G01.3",
    "pii": "G02.2",
}

MAX_ROWS = 50_000
_MISSING = {"", "-", "--", "n/a", "na", "null", "none", "nan", "غير متوفر", "لا يوجد"}
_DATE_NAME = re.compile(r"date|تاريخ", re.I)
_PERCENT_NAME = re.compile(r"rate|percent|pct|%|نسب", re.I)
_ID_NAME = re.compile(r"(^|_|\s)(id|code|رقم|رمز)($|_|\s)", re.I)
_ISO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_DATE_LIKE = re.compile(r"\d{1,4}\s*[-/.]\s*\d{1,2}\s*[-/.]\s*\d{1,4}")
_MOJIBAKE = re.compile(r"\ufffd|(?:[ØÙ][^\s\w]?.?){2,}")


class DatasetError(ValueError):
    """The uploaded file cannot be inspected. The message is shown to the user."""


@dataclass(frozen=True)
class Finding:
    row: int  # zero-based position in the original file, kept after rows are deleted
    column: str
    issue_type: str
    value: str  # personal data is already masked
    note: str
    options: tuple[str, ...] = ()  # name variants: the most common spelling, or several if tied


@dataclass
class Report:
    rows: int
    columns: int
    findings: list[Finding] = field(default_factory=list)

    @property
    def cells(self) -> int:
        return self.rows * self.columns

    @property
    def quality(self) -> list[Finding]:
        """Findings that count towards the error rate (everything but personal data)."""
        return [f for f in self.findings if f.issue_type != "pii"]

    @property
    def pii_count(self) -> int:
        return sum(f.issue_type == "pii" for f in self.findings)

    @property
    def faulty_cells(self) -> int:
        return len({(f.row, f.column) for f in self.quality})

    @property
    def faulty_rows(self) -> int:
        return len({f.row for f in self.quality})

    @property
    def error_rate(self) -> float:
        """Faulty cells as a percentage of all cells. This is what the policy uses."""
        return self.faulty_cells / self.cells * 100

    @property
    def row_error_rate(self) -> float:
        """Rows with at least one fault, as a percentage. Shown for context only."""
        return self.faulty_rows / self.rows * 100

    def counts(self) -> dict[str, int]:
        found = Counter(f.issue_type for f in self.findings)
        return {t: found[t] for t in ISSUE_LABELS if found[t]}


def read_csv(data: bytes) -> pd.DataFrame:
    """Read CSV bytes as text cells, so leading zeros and odd dates survive."""
    if not data.strip():
        raise DatasetError("الملف فارغ. اختر ملف CSV فيه صف عناوين وسجل واحد على الأقل.")
    if b"\x00" in data[:4096]:
        raise DatasetError("هذا الملف ليس CSV نصيًا. احفظه من Excel بصيغة CSV UTF-8 ثم ارفعه.")
    for encoding in ("utf-8-sig", "cp1256"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise DatasetError("تعذّرت قراءة ترميز الملف. احفظه بترميز UTF-8 ثم ارفعه.")

    header = text.lstrip().splitlines()[0]
    delimiter = max(",;\t|", key=header.count)
    try:
        df = pd.read_csv(
            io.StringIO(text), sep=delimiter, dtype=str, keep_default_na=False,
            nrows=MAX_ROWS + 1, quoting=csv.QUOTE_MINIMAL, index_col=False,
        )
    except (pd.errors.ParserError, pd.errors.EmptyDataError) as e:
        raise DatasetError("بنية الملف غير منتظمة. تأكد أن كل الصفوف لها عدد الأعمدة نفسه.") from e
    if df.empty:
        raise DatasetError("الملف فيه عناوين فقط. أضف سجلًا واحدًا على الأقل.")
    if len(df) > MAX_ROWS:
        raise DatasetError(f"الملف أكبر من حد العرض ({MAX_ROWS:,} سجل). جرّب جزءًا منه.")
    df.columns = _unique(str(c).strip() for c in df.columns)
    return df.fillna("").astype(str)


def _unique(names) -> list[str]:
    """Trimming can make two headers equal; a cell address must stay unambiguous."""
    out: list[str] = []
    for name in names:
        candidate, n = name, 1
        while candidate in out:
            candidate, n = f"{name}.{n}", n + 1
        out.append(candidate)
    return out


def _is_missing(value: str) -> bool:
    return value.strip().lower() in _MISSING


def _number(value: str) -> float | None:
    try:
        return float(to_western_digits(value).replace("%", "").replace("٪", "").replace(",", ""))
    except ValueError:
        return None


def _is_iso_date(value: str) -> bool:
    if not _ISO.fullmatch(value.strip()):
        return False
    try:
        dt.date.fromisoformat(value.strip())
        return True
    except ValueError:
        return False


def _check_dates(name: str, cells: dict[int, str]) -> list[Finding]:
    return [Finding(i, name, "date_format", v, "الصيغة المعتمدة YYYY-MM-DD")
            for i, v in cells.items() if not _is_iso_date(v)]


def _check_numbers(name: str, cells: dict[int, str]) -> list[Finding]:
    numbers = {i: n for i, v in cells.items() if (n := _number(v)) is not None}
    if _PERCENT_NAME.search(name):
        low, high, note = 0.0, 100.0, "النسبة يجب أن تكون بين 0 و100"
    else:
        series = pd.Series(list(numbers.values()))
        q1, q3 = series.quantile(0.25), series.quantile(0.75)
        if len(series) < 8 or q3 == q1:
            return []
        low, high = q1 - 3 * (q3 - q1), q3 + 3 * (q3 - q1)
        note = "بعيدة جدًا عن بقية قيم العمود"
    return [Finding(i, name, "outlier", cells[i], note)
            for i, n in numbers.items() if not low <= n <= high]


def _check_names(name: str, cells: dict[int, str]) -> list[Finding]:
    groups: dict[str, Counter] = defaultdict(Counter)
    for value in cells.values():
        groups[entity_key(value)][value] += 1
    if len(groups) > len(cells) / 2:  # mostly unique text is not a category
        return []
    usual = {key: spellings.most_common(1)[0][0] for key, spellings in groups.items()}
    top = {key: tuple(s for s, n in spellings.items() if n == max(spellings.values())) for key, spellings in groups.items()}
    findings = []
    for i, v in cells.items():
        key = entity_key(v)
        if v != usual[key]:
            note = f"الكتابة الأكثر تكرارًا: {usual[key]}" if len(top[key]) == 1 else "كتابتان بالتكرار نفسه"
            findings.append(Finding(i, name, "name_variant", v, note, top[key]))
    return findings


def inspect_dataset(df: pd.DataFrame, original: pd.DataFrame | None = None) -> Report:
    """Run every check. A duplicate row counts as one faulty cell (its first column).

    Masked cells take no part in any check. For duplicates they are compared by their
    original value when `original` is given, and otherwise never count as equal.
    """
    columns = [str(c) for c in df.columns]

    def key_part(row: int, column: str, value: str) -> object:
        if MASKED not in value:
            return normalise(value).strip()
        return normalise(original.at[row, column]).strip() if original is not None else (row, column)

    findings: list[Finding] = []
    seen: dict[tuple, int] = {}
    duplicates: set[int] = set()
    for i, row in zip(df.index, df.itertuples(index=False, name=None)):
        key = tuple(key_part(i, c, v) for c, v in zip(columns, row))
        if key in seen:
            duplicates.add(i)
            findings.append(Finding(i, str(df.columns[0]), "duplicate", mask_pii(row[0]),
                                    f"مطابق للسجل {seen[key] + 1}"))
        else:
            seen[key] = i

    for pos, name in enumerate(df.columns):
        cells: dict[int, str] = {}
        for i, value in zip(df.index, df.iloc[:, pos]):
            if i in duplicates:  # already reported once as a duplicate
                if kinds := find_pii(value):
                    findings.append(_pii_finding(i, name, value, kinds[0].kind))
                continue
            if _is_missing(value):
                findings.append(Finding(i, name, "missing", "", "الخلية فارغة"))
            elif kinds := find_pii(value):
                findings.append(_pii_finding(i, name, value, kinds[0].kind))
            elif MASKED in value:
                continue
            elif _MOJIBAKE.search(value):
                findings.append(Finding(i, name, "encoding_issue", value, "النص غير مقروء"))
            else:
                cells[i] = value
        if not cells:
            continue
        date_like = sum(bool(_DATE_LIKE.fullmatch(to_western_digits(v).strip())) for v in cells.values())
        numeric = sum(_number(v) is not None for v in cells.values())
        if _DATE_NAME.search(name) or date_like > len(cells) / 2:
            findings += _check_dates(name, cells)
        elif numeric >= len(cells) * 0.8:
            if not _ID_NAME.search(name):
                findings += _check_numbers(name, cells)
        else:
            findings += _check_names(name, cells)

    findings.sort(key=lambda f: (f.row, list(ISSUE_LABELS).index(f.issue_type)))
    return Report(rows=len(df), columns=len(df.columns), findings=findings)


def _pii_finding(row: int, column: str, value: str, kind: str) -> Finding:
    note = "رقم جوال" if kind == "mobile" else "رقم هوية وطنية أو إقامة"
    return Finding(row, column, "pii", mask_pii(value), note)
