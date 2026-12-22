"""The readiness report: its wording, and the downloadable HTML file."""

import base64
import datetime as dt
import html
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from .guides import chunk
from .inspect import ISSUE_LABELS, ISSUE_REFS, Report, inspect_dataset, read_csv
from .policy import MAX_ERROR_RATE, Decision, decide
from .preview import Excerpt, excerpts
from .schema import QualityIssue

FONTS = Path(__file__).resolve().parent.parent / "app" / "static" / "fonts"
FOOTER = "تقرير تجريبي — راصد"
SCOPE = "الفحص يكشف أرقام الجوال السعودية وأرقام الهوية، ولا يكشف أسماء الأشخاص. راجع الأسماء قبل النشر."
MOCK_GUIDES = "المراجع من أدلة تجريبية لأغراض العرض، وليست وثائق رسمية."
FIXES = {
    "pii": "احجب الأرقام أو احذفها.",
    "missing": "أكمل القيم من المصدر.",
    "duplicate": "احذف النسخة المكررة.",
    "date_format": "اكتب التاريخ بصيغة YYYY-MM-DD.",
    "name_variant": "وحّد كتابة الاسم.",
    "outlier": "تأكد من القيمة في المصدر، ولا تغيّرها بالتخمين.",
    "encoding_issue": "احفظ الملف بترميز UTF-8.",
}
TYPE_LABELS = {**ISSUE_LABELS, "invalid_value": "قيمة غير صحيحة", "other": "أخرى"}


MAX_LISTED = 500  # findings per issue type in the downloaded file


@dataclass(frozen=True)
class Inspection:
    """Everything kept about a file: findings and small excerpts, never the file itself."""

    file_name: str
    date: dt.date
    report: Report
    decision: Decision
    excerpts: dict[str, Excerpt]


def inspect_file(name: str, data: bytes, date: dt.date) -> Inspection:
    df = read_csv(data)
    report = inspect_dataset(df)
    return Inspection(name, date, report, decide(report.error_rate, report.pii_count), excerpts(df, report))


@dataclass(frozen=True)
class Note:
    """A note the reader added. `issue` is None while it waits for a person."""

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


def records(n: int) -> str:
    return counted(n, "سجل واحد", "سجلين", "سجلات", "سجلًا", "سجل")


def headline(report: Report, decision: Decision) -> str:
    """The decision as one sentence."""
    if decision.ready:
        return "الملف جاهز، وتبقى موافقة مسؤول البيانات."
    quality, privacy = (c.passed for c in decision.conditions)
    steps = []
    if not privacy:
        steps.append("حجب " + counted(report.pii_count, "رقم شخصي واحد", "رقمين شخصيين", "أرقام شخصية",
                                      "رقمًا شخصيًا", "رقم شخصي"))
    if not quality:
        steps.append(f"خفض نسبة الأخطاء إلى {MAX_ERROR_RATE:.0f}%")
    return f"لا يُنشر الملف قبل {' و'.join(steps)}."


def summary(report: Report) -> str:
    columns = counted(report.columns, "عمود واحد", "عمودين", "أعمدة", "عمودًا", "عمود")
    if not report.findings:
        return f"فحصنا {records(report.rows)} في {columns}، ولم نجد أي ملاحظة."
    found = counted(len(report.findings), "ملاحظة واحدة", "ملاحظتين", "ملاحظات", "ملاحظة", "ملاحظة")
    return f"فحصنا {records(report.rows)} في {columns}، ووجدنا {found}."


def fix_order(report: Report, decision: Decision) -> list[tuple[str, int, bool]]:
    """(issue type, count, blocks publishing), what blocks publishing first."""
    quality, _ = (c.passed for c in decision.conditions)
    items = [(kind, n, kind == "pii" or not quality) for kind, n in report.counts().items()]
    return sorted(items, key=lambda item: (item[0] != "pii", not item[2], -item[1]))


def fixes_title(decision: Decision) -> str:
    return "ملاحظات لا تمنع النشر" if decision.ready else "المطلوب إصلاحه"


def suggested_questions(report: Report, decision: Decision) -> tuple[str, str]:
    """Questions that fit the result. Tests confirm each one finds the right rule."""
    if decision.ready:
        return "مين لازم يوافق قبل نشر الملف؟", "كم نسبة الأخطاء المسموحة قبل النشر؟"
    if report.pii_count:
        return "وش يعتبر بيانات شخصية؟", "نشرنا ملف وطلع فيه أرقام جوالات، كم عندنا وقت نسحبه؟"
    return "كم نسبة الأخطاء المسموحة قبل النشر؟", "وش صيغة التاريخ المعتمدة؟"


def rate_note(report: Report) -> tuple[str, str]:
    """One line for each way of counting errors."""
    return (
        f"نسبة الأخطاء هي الخلايا الخاطئة من كل الخلايا: {report.faulty_cells:,} من {report.cells:,}. "
        "البيانات الشخصية تُحسب وحدها.",
        f"للاطلاع فقط: {report.row_error_rate:.1f}% من السجلات فيها خطأ واحد على الأقل "
        f"({report.faulty_rows:,} من {report.rows:,}).",
    )


# ---------- downloadable file ----------

_CSS = """
*{box-sizing:border-box;margin:0}
body{font:400 15px/1.75 Plex,Tahoma,sans-serif;color:#1C2B26;background:#F8F4EA;padding:32px 16px}
main{max-width:800px;margin:auto;background:#fff;border:1px solid #DDD2BA;padding:44px 48px}
bdi{unicode-bidi:isolate}
header{display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;border-bottom:3px double #A67C2D;padding-bottom:12px}
h1{font-size:28px;line-height:1.5;margin:22px 0 4px;color:#7E3222}h1.ready{color:#16493B}
h2{font-size:19px;margin:28px 0 6px;color:#0E3329;break-after:avoid}h3{font-size:16px;margin:18px 0 2px}h3,h3+p{break-after:avoid}
.muted{color:#5C675F}.small{font-size:13px}.ok{color:#1B533E;font-weight:700}.no{color:#83301E;font-weight:700}
.clause{padding:10px 0;border-bottom:1px solid #E6DCC6;break-inside:avoid}
.ref{border:1px solid #CDB985;color:#6E4F14;border-radius:5px;padding:0 6px;font-weight:700;font-size:13px}
table{width:100%;border-collapse:collapse;margin-top:6px;font-size:13.5px}thead{display:table-header-group}
th{text-align:start;background:#F0E9D9}th,td{padding:6px 8px;border-bottom:1px solid #E6DCC6;vertical-align:top;overflow-wrap:anywhere}
tr{break-inside:avoid}
footer{margin-top:32px;padding-top:12px;border-top:1px solid #DDD2BA;text-align:center;color:#5C675F;font-size:13px}
@media(max-width:600px){body{padding:0}main{border:0;padding:24px 16px}h1{font-size:23px}}
@page{size:A4;margin:16mm}
@media print{body{background:#fff;padding:0;font-size:11pt;-webkit-print-color-adjust:exact;print-color-adjust:exact}main{border:0;padding:0;max-width:none}}
"""


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def ltr(value: object) -> str:
    """A number, code or name that must read left to right inside Arabic."""
    return f'<bdi class="num" dir="ltr">{esc(value)}</bdi>'


def to_html(inspection: Inspection, notes: Sequence[Note] = ()) -> str:
    """The whole report as one file with no outside dependencies."""
    file_name, date = inspection.file_name, inspection.date
    report, decision = inspection.report, inspection.decision
    fonts = "".join(
        f"@font-face{{font-family:Plex;font-weight:{weight};src:url(data:font/woff2;base64,{_font(name)}) format('woff2')}}"
        for weight, name in ((400, "Regular"), (700, "Bold")))
    clauses = "".join(
        f'<div class="clause"><span class="{"ok" if c.passed else "no"}">{"متحقق" if c.passed else "غير متحقق"}</span> '
        f'{c.name}: {ltr(c.actual)}، والحد {esc(c.allowed)}<br><span class="muted">{esc(chunk(c.ref).arabic)}</span> '
        f'<bdi class="ref" dir="ltr">{c.ref}</bdi></div>' for c in decision.conditions)
    fixes = "".join(_fix_section(kind, blocks, report) for kind, n, blocks in fix_order(report, decision))
    approval = chunk("G01.2")
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>تقرير الجاهزية للنشر - {esc(file_name)}</title><style>{fonts}{_CSS}</style></head><body><main>
<header><strong>تقرير الجاهزية للنشر</strong><span class="muted">{ltr(file_name)}</span><span class="muted">{ltr(date.isoformat())}</span></header>
<h1 class="{'ready' if decision.ready else ''}">{esc(headline(report, decision))}</h1><p class="muted">{esc(summary(report))}</p>
<h2>أساس القرار</h2>{clauses}
<p class="muted small">{'<br>'.join(esc(line) for line in rate_note(report))}</p>
{f'<h2>{fixes_title(decision)}</h2>{fixes}' if fixes else ''}
{_notes_section(notes)}
<h2>قبل النشر</h2><p>{esc(approval.arabic)} <bdi class="ref" dir="ltr">G01.2</bdi></p>
<p class="muted small">{SCOPE}<br>{MOCK_GUIDES}</p>
<footer>{FOOTER}</footer></main></body></html>"""


def _fix_section(kind: str, blocks: bool, report: Report) -> str:
    found = [f for f in report.findings if f.issue_type == kind]
    source = f' <bdi class="ref" dir="ltr">{ISSUE_REFS[kind]}</bdi>' if kind in ISSUE_REFS else ""
    body = "".join(f"<tr><td>{ltr(f.row + 1)}</td><td>{ltr(f.column)}</td>"
                   f'<td>{f"<bdi>{esc(f.value)}</bdi>" if str(f.value).strip() else "فارغة"}</td><td>{esc(f.note)}</td></tr>'
                   for f in found[:MAX_LISTED])
    more = (f'<p class="muted small">يعرض التقرير أول {MAX_LISTED} من {len(found):,}.</p>' if len(found) > MAX_LISTED else "")
    return (f'<h3>{ISSUE_LABELS[kind]} ({len(found):,}){" <span class=no>يمنع النشر</span>" if blocks else ""}</h3>'
            f"<p>{FIXES[kind]}{source}</p><table><thead><tr><th>السجل</th><th>العمود</th><th>القيمة</th><th>السبب</th></tr></thead>"
            f"<tbody>{body}</tbody></table>{more}")


def note_details(note: Note) -> str:
    """The structured reading of a note, as HTML."""
    if note.issue is None:
        return "تنتظر مراجعة بشرية"
    parts = [TYPE_LABELS[note.issue.issue_type]]
    if note.issue.program_id:
        parts.append(f"البرنامج {ltr(note.issue.program_id)}")
    if note.issue.start_date:
        parts.append(f"يبدأ في {ltr(note.issue.start_date)}")
    if note.issue.fix_requested:
        parts.append("مطلوب تصحيحها")
    return "، ".join(parts)


def _notes_section(notes: Sequence[Note]) -> str:
    if not notes:
        return ""
    items = "".join(f'<div class="clause"><strong>{note_details(n)}</strong><br><span class="muted">{esc(n.text)}</span></div>'
                    for n in notes)
    return f'<h2>ملاحظات مضافة</h2><p class="muted small">أضافها قارئ التقرير، ولا تغيّر القرار.</p>{items}'


def _font(name: str) -> str:
    return base64.b64encode((FONTS / f"IBMPlexSansArabic-{name}.woff2").read_bytes()).decode()
