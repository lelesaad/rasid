import datetime as dt
import re

import pytest
from conftest import ROOT

from rasid.pii import find_pii
from rasid.fixes import Change
from rasid.agent import Step
from rasid.inspect import inspect_dataset, read_csv
from rasid.policy import decide
from rasid.report import FOOTER, MAX_LISTED, fix_order, headline, to_html
from rasid.wording import Note, counted
from rasid.schema import QualityIssue

DATE = dt.date(2026, 12, 22)


def build(data: bytes):
    report = inspect_dataset(read_csv(data))
    return report, decide(report.error_rate, report.pii_count)


def page_of(name: str, data: bytes, notes=(), steps=()) -> str:
    return to_html(name, DATE, *build(data), notes, steps)


@pytest.fixture(scope="module")
def sample():
    return build((ROOT / "data" / "training_programs.csv").read_bytes())


def test_what_blocks_publishing_comes_first(sample):
    report, decision = sample
    order = fix_order(report, decision)
    assert order[0] == ("pii", 5, True) and not any(blocks for _, _, blocks in order[1:])
    report, decision = build(b"a,b\nx,\ny,1\n")
    assert fix_order(report, decision) == [("missing", 1, True)]


@pytest.mark.parametrize("data, expected", [
    (b"a,b\n" + b"".join(b"k%d,1\n" % i for i in range(9)), "الملف قابل للنشر، وتبقى موافقة مسؤول البيانات."),
    (b"a,b\nx,0500000001\ny,z\n", "لا يُنشر الملف قبل حجب رقم شخصي واحد."),
    (b"a,b\nx,\ny,z\n", "لا يُنشر الملف قبل خفض نسبة الأخطاء إلى 5%."),
    (b"a,b\nx,0500000001\ny,0500000002\nz,\n", "لا يُنشر الملف قبل حجب رقمين شخصيين وخفض نسبة الأخطاء إلى 5%."),
])
def test_headline_states_decision_and_reason(data, expected):
    report, decision = build(data)
    assert headline(report, decision) == expected


@pytest.mark.parametrize("n, noun", [(3, "few"), (10, "few"), (11, "many"), (99, "many"), (100, "hundreds"), (103, "few"), (123, "many")])
def test_arabic_number_agreement(n, noun):
    assert counted(n, "one", "two", "few", "many", "hundreds") == f"{n} {noun}"


def test_download_is_complete_and_self_contained(sample):
    notes = [Note("المدينة ناقصة", QualityIssue(program_id="P1045", issue_type="missing", fix_requested=False)), Note("غير واضح", None)]
    page = to_html("training_programs.csv", DATE, *sample, notes, [Step("pii", (Change(33, "contact", "رقم جوال كامل", "محجوب"),))])
    for text in ("training_programs.csv", "2026-12-22", headline(*sample), "ما أصلحناه بموافقتك", "محجوب", "G03.1", "G02.2", "G01.2",
                 "المطلوب إصلاحه", "P1045", "تنتظر مراجعة بشرية", "21.1%", FOOTER):
        assert text in page
    assert not re.search(r'(src|href)="?https?:|url\((?!data:)|<script', page)
    assert page.count("<tr>") == 34 + 6 + 2  # every finding, a heading row per issue type, and one approved change
    assert not find_pii(re.sub(r"base64,[^)]*", "", page))


def test_download_escapes_file_content():
    evil = "<script>alert(1)</script>"
    page = page_of(evil, f"{evil},date\n{evil},{evil}\n".encode(), [Note(evil, None)], [Step("x", (Change(0, evil, evil, evil),))])
    assert "<script" not in page and "&lt;script&gt;" in page


def test_download_says_when_the_list_is_cut():
    page = page_of("big.csv", ("a,b\n" + "".join(f"{i},\n" for i in range(5000))).encode())
    assert f"أول {MAX_LISTED} من 5,000" in page and page.count("<tr>") == MAX_LISTED + 1
