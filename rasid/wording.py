"""Arabic wording shared by the agent and the report."""

from dataclasses import dataclass

from .inspect import ISSUE_LABELS
from .schema import QualityIssue

TYPE_LABELS = {**ISSUE_LABELS, "invalid_value": "قيمة غير صحيحة", "other": "أخرى"}
_NOUNS = {
    "pii": ("رقم شخصي واحد", "رقمين شخصيين", "أرقام شخصية", "رقمًا شخصيًا", "رقم شخصي"),
    "duplicate": ("سجل مكرر واحد", "سجلين مكررين", "سجلات مكررة", "سجلًا مكررًا", "سجل مكرر"),
    "date_format": ("تاريخ واحد", "تاريخين", "تواريخ", "تاريخًا", "تاريخ"),
    "name_variant": ("اسم واحد", "اسمين", "أسماء", "اسمًا", "اسم"),
    "record": ("سجل واحد", "سجلين", "سجلات", "سجلًا", "سجل"),
    "column": ("عمود واحد", "عمودين", "أعمدة", "عمودًا", "عمود"),
}


@dataclass(frozen=True)
class Note:
    """Something the person reported. `issue` is None while it waits for a human reviewer."""

    text: str  # personal data is masked
    issue: QualityIssue | None


def counted(n: int, one: str, two: str, few: str, many: str, hundreds: str) -> str:
    """A number with the Arabic noun form that agrees with it."""
    if n == 1:
        return one
    if n == 2:
        return two
    rest = n % 100
    return f"{n:,} {few if 3 <= rest <= 10 or n == 0 else many if rest >= 11 else hundreds}"


def kind_count(kind: str, n: int) -> str:
    return counted(n, *_NOUNS[kind])


def records(n: int) -> str:
    return kind_count("record", n)


def other_cells(n: int) -> str:
    return counted(n, "خلية أخرى", "خليتين أخريين", "خلايا أخرى", "خلية أخرى", "خلية أخرى")


def other_records(n: int) -> str:
    return counted(n, "سجلًا آخر", "سجلين آخرين", "سجلات أخرى", "سجلًا آخر", "سجل آخر")


def findings_count(n: int) -> str:
    if n == 0:
        return "لا ملاحظات"
    return counted(n, "ملاحظة واحدة", "ملاحظتين", "ملاحظات", "ملاحظة", "ملاحظة")


def note_text(note: Note) -> str:
    """The structured reading of a note."""
    if note.issue is None:
        return "تنتظر مراجعة بشرية"
    parts = [TYPE_LABELS[note.issue.issue_type]]
    if note.issue.program_id:
        parts.append(f"البرنامج {note.issue.program_id}")
    if note.issue.start_date:
        parts.append(f"يبدأ في {note.issue.start_date}")
    if note.issue.fix_requested:
        parts.append("مطلوب تصحيحها")
    return "، ".join(parts)
