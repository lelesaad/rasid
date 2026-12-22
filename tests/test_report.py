import datetime as dt
import re

import pytest
from conftest import ROOT

from rasid.pii import find_pii
from rasid.preview import MAX_ROWS
from rasid.report import FOOTER, MAX_LISTED, Note, counted, fix_order, headline, inspect_file, to_html
from rasid.schema import QualityIssue

DATE = dt.date(2026, 12, 22)


def build(data: bytes):
    found = inspect_file("file.csv", data, DATE)
    return found.report, found.decision, found.excerpts


@pytest.fixture(scope="module")
def sample():
    return build((ROOT / "data" / "training_programs.csv").read_bytes())


def test_excerpt_marks_only_faulty_cells_and_masks_personal_data(sample):
    _, _, parts = sample
    pii = parts["pii"]
    assert [r.number for r in pii.rows] == [34, 61, 80, 93, 109]
    for row in pii.rows:
        assert [c.column for c in row.cells if c.issue == "pii"] == ["contact"]
    assert all(not find_pii(c.value) for part in parts.values() for r in part.rows for c in r.cells)
    assert pii.columns[0] == "program_id" and "contact" in pii.columns


def test_excerpts_cover_every_finding(sample):
    report, _, parts = sample
    for kind, n in report.counts().items():
        assert sum(c.issue == kind for r in parts[kind].rows for c in r.cells) == n


def test_excerpts_of_large_files_stay_small():
    _, _, parts = build(("a,b\n" + "".join(f"{i},\n" for i in range(5000))).encode())
    assert len(parts["missing"].rows) == MAX_ROWS


def test_what_blocks_publishing_comes_first(sample):
    report, decision, _ = sample
    order = fix_order(report, decision)
    assert order[0] == ("pii", 5, True) and not any(blocks for _, _, blocks in order[1:])
    report, decision, _ = build(b"a,b\nx,\ny,1\n")
    assert fix_order(report, decision) == [("missing", 1, True)]


@pytest.mark.parametrize("data, expected", [
    (b"a,b\n" + b"".join(b"k%d,1\n" % i for i in range(9)), "الملف جاهز، وتبقى موافقة مسؤول البيانات."),
    (b"a,b\nx,0500000001\ny,z\n", "لا يُنشر الملف قبل حجب رقم شخصي واحد."),
    (b"a,b\nx,\ny,z\n", "لا يُنشر الملف قبل خفض نسبة الأخطاء إلى 5%."),
    (b"a,b\nx,0500000001\ny,0500000002\nz,\n", "لا يُنشر الملف قبل حجب رقمين شخصيين وخفض نسبة الأخطاء إلى 5%."),
])
def test_headline_states_decision_and_reason(data, expected):
    report, decision, _ = build(data)
    assert headline(report, decision) == expected


@pytest.mark.parametrize("n, noun", [(3, "few"), (10, "few"), (11, "many"), (99, "many"), (100, "hundreds"), (103, "few"), (123, "many")])
def test_arabic_number_agreement(n, noun):
    assert counted(n, "one", "two", "few", "many", "hundreds") == f"{n} {noun}"


def test_download_is_complete_and_self_contained():
    found = inspect_file("training_programs.csv", (ROOT / "data" / "training_programs.csv").read_bytes(), DATE)
    notes = [Note("المدينة ناقصة", QualityIssue(program_id="P1045", issue_type="missing", fix_requested=False)), Note("غير واضح", None)]
    page = to_html(found, notes)
    for text in ("training_programs.csv", "2026-12-22", headline(found.report, found.decision), "G03.1", "G02.2", "G01.2",
                 "المطلوب إصلاحه", "P1045", "تنتظر مراجعة بشرية", "21.1%", FOOTER):
        assert text in page
    assert not re.search(r'(src|href)="?https?:|url\((?!data:)|<script', page)
    assert page.count("<tr>") == 34 + 6  # every finding, plus one heading row per issue type
    assert not find_pii(re.sub(r"base64,[^)]*", "", page))


def test_download_escapes_file_content():
    evil = "<script>alert(1)</script>"
    page = to_html(inspect_file(evil, f"{evil},date\n{evil},{evil}\n".encode(), DATE), [Note(evil, None)])
    assert "<script" not in page and "&lt;script&gt;" in page


def test_download_says_when_the_list_is_cut():
    page = to_html(inspect_file("big.csv", ("a,b\n" + "".join(f"{i},\n" for i in range(5000))).encode(), DATE))
    assert f"أول {MAX_LISTED} من 5,000" in page and page.count("<tr>") == MAX_LISTED + 1
