"""Turn a free-text Arabic report into a QualityIssue candidate.

`rule_extractor` works offline. It reads the message literally first; when validation
fails, each repair widens the search. `llm_extractor` asks the configured model instead.
"""

import datetime as dt
import json
import re

from .llm import LLMClient
from .normalise import normalise, to_western_digits
from .pii import find_pii
from .repair import Extractor
from .schema import QualityIssue
from .search import Encoder

# Matched against normalised text, in priority order.
_LITERAL = (
    ("pii", r"جوال|هويه|هويات|بيانات شخصيه|\bpii\b"),
    ("encoding_issue", r"ترميز|encoding|رموز غريبه"),
    ("duplicate", r"مكرر|تكرار|متكرر|duplicate"),
    ("missing", r"ناقص|مفقود|فارغ|missing"),
    ("name_variant", r"اكثر من شكل|اكثر من طريقه|توحيد (?:ال)?(?:اسم|اسماء)|وحد (?:ال)?(?:اسم|اسماء)"),
    ("outlier", r"قيمه شاذه|outlier|(?<!\d)(?:1\d[1-9]|1[1-9]\d|[2-9]\d\d|\d{4,}) ?[%٪]"),
    ("date_format", r"صيغه (?:ال)?تاريخ|تاريخ\w* .{0,20}(?:صيغ|غلط|خطا|تنسيق)|date format"),
)
_WIDER = (
    ("pii", r"تلفون|موبايل|واتساب|شخصي|خصوصيه|phone"),
    ("duplicate", r"مرتين|نفس السجل|طالع مره ثانيه|متطابق|twice"),
    ("missing", r"ما في[هة]?\b|بدون|فاضي|خالي|ما انكتب|غير موجود|empty"),
    ("name_variant", r"اسم .{0,25}(?:مختلف|غلط|ثاني)|املاء"),
    ("outlier", r"غير منطقي|مبالغ|مو معقول|كبير[هة]? جدا|عاليه جدا|سالب"),
    ("date_format", r"تاريخ|تواريخ|\bdate\b"),
    ("encoding_issue", r"غير مقروء|حروف غريبه"),
    ("invalid_value", r"قيمه (?:غلط|خاطئه|غير صحيحه)|رقم غلط"),
)
_MEANING = {
    "missing": "معلومة غير موجودة في السجل", "duplicate": "السجل موجود أكثر من مرة",
    "name_variant": "الاسم مكتوب بطرق مختلفة", "date_format": "التاريخ مكتوب بصيغة خاطئة",
    "pii": "السجل يكشف معلومات شخص", "outlier": "الرقم غير معقول وبعيد عن الطبيعي",
    "encoding_issue": "النص يظهر كرموز غير مقروءة",
}
_MIN_MEANING = 0.45
_FIX = re.compile(r"(?:^|\s)[وف]?(?:صحح|احجب|احذف|امسح|وحدو?ا?\s|عدل|اصلح|كمل|ابي|ابغي|نبي|تصحيح|fix|correct|please)")


def rule_extractor(message: str, received: dt.date, encoder: Encoder | None = None) -> Extractor:
    text = normalise(message)

    def extract(attempt: int, _: str) -> dict:
        return {
            "program_id": _program_id(message, attempt),
            "start_date": _start_date(text, received, attempt),
            "issue_type": _issue_type(message, text, attempt, encoder),
            "fix_requested": bool(_FIX.search(text)),
        }

    return extract


def _program_id(message: str, attempt: int) -> str | None:
    match = re.search(r"(?<!\w)[Pp]\s?[-_]?\s?(\d+)(?!\w)", message)
    if match:
        return match.group() if attempt == 0 else "P" + match.group(1)
    match = re.search(r"برنامج\s+(?:رقم\s+)?(\d{4})(?!\w)", message)
    if match:
        return match.group(1) if attempt == 0 else "P" + match.group(1)
    return None


def _start_date(text: str, received: dt.date, attempt: int) -> str | None:
    if m := re.search(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)", text):
        return m.group()
    if m := re.search(r"(?<!\d)(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})(?!\d)", text):
        if attempt == 0:
            return m.group()
        day, month, year = m.groups()  # day first, as written in Saudi Arabia
        return f"{year}-{int(month):02d}-{int(day):02d}"
    for pattern, days in ((r"بعد (?:بكره|بكرا|غد)", 2), (r"\b(?:بكره|بكرا|غدا)\b", 1),
                          (r"\bامس\b", -1), (r"\bاليوم\b", 0)):
        if re.search(pattern, text):
            return (received + dt.timedelta(days=days)).isoformat()
    return None


def _issue_type(message: str, text: str, attempt: int, encoder: Encoder | None) -> str:
    if find_pii(message):
        return "pii"
    for kind, pattern in (*_LITERAL, *(_WIDER if attempt else ())):
        if re.search(pattern, text):
            return kind
    if attempt == 2 and encoder is not None:
        kinds = list(_MEANING)
        vectors = encoder([message, *_MEANING.values()])
        scores = vectors[1:] @ vectors[0]
        if scores.max() >= _MIN_MEANING:
            return kinds[int(scores.argmax())]
    return "unknown"


def llm_extractor(message: str, received: dt.date, llm: LLMClient) -> Extractor:
    history = [
        {"role": "system", "content": (
            "Extract data quality issue details as JSON only.\n"
            f"Received on {received.isoformat()}.\n"
            "Use null for a program_id or start_date the message does not mention.\n"
            f"Follow this schema: {json.dumps(QualityIssue.model_json_schema())}")},
        {"role": "user", "content": to_western_digits(message)},
    ]

    def extract(attempt: int, feedback: str) -> str:
        if attempt:
            history.append({"role": "user", "content": feedback})
        reply = llm.chat(history)
        history.append({"role": "assistant", "content": reply})
        return reply

    return extract
