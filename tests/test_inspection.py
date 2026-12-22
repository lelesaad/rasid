from pathlib import Path

import pytest

from rasid.inspect import DatasetError, inspect_dataset, read_csv
from rasid.normalise import normalise
from rasid.pii import find_pii, mask_pii, redact_pii
from rasid.policy import decide

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="module")
def report():
    return inspect_dataset(read_csv((DATA / "training_programs.csv").read_bytes()))


@pytest.mark.parametrize("before, after", [
    ("البيانات الشخصيّة", "البيانات الشخصيه"), ("إفصاح", "افصاح"), ("البرنامج ١٠٢٣", "البرنامج 1023"),
    ("أكاديمـــية المهارات الرقمية", "اكاديميه المهارات الرقميه"), ("Open Data", "open data"),
])
def test_normalise_matches_notebook_output(before, after):
    assert normalise(before) == after


def test_sample_matches_totals_quoted_in_notebook(report):
    assert (report.rows, report.columns, len(report.findings)) == (123, 9, 34)
    assert report.counts() == {"missing": 8, "duplicate": 4, "date_format": 7,
                               "name_variant": 5, "outlier": 5, "pii": 5}


def test_error_rates_exclude_personal_data(report):
    assert report.error_rate == pytest.approx(29 / (123 * 9) * 100)
    assert report.row_error_rate == pytest.approx(26 / 123 * 100)


def test_personal_data_never_appears_unmasked(report):
    for f in report.findings:
        assert not find_pii(f.value) and not find_pii(f.note)


def test_sample_fails_on_pii_only_and_clean_sample_passes(report):
    quality, privacy = decide(report.error_rate, report.pii_count).conditions
    assert quality.passed and not privacy.passed
    clean = inspect_dataset(read_csv((DATA / "training_programs_clean.csv").read_bytes()))
    assert clean.findings == [] and decide(clean.error_rate, clean.pii_count).ready


@pytest.mark.parametrize("text, kind", [
    ("0500000001", "mobile"), ("٠٥٠٠٠٠٠٠٠١", "mobile"), ("+966 50 000 0001", "mobile"),
    ("00966500000001", "mobile"), ("500000001", "mobile"), ("050-000-0001", "mobile"),
    ("هويته 1000000001 تقريبًا", "national_id"), ("2000000002", "national_id"),
])
def test_pii_found_and_hidden(text, kind):
    assert [m.kind for m in find_pii(text)] == [kind]
    assert find_pii(mask_pii(text)) == [] and find_pii(redact_pii(text)) == []


@pytest.mark.parametrize("text", ["P1023", "2026-12-22", "18500", "123456789012", "3000000001", "0112345678", ""])
def test_ordinary_numbers_are_not_pii(text):
    assert find_pii(text) == []


@pytest.mark.parametrize("rate, pii, ready", [(5.0, 0, True), (5.0001, 0, False), (3.2, 1, False), (0, 0, True)])
def test_policy_boundaries(rate, pii, ready):
    assert decide(rate, pii).ready is ready


def test_failing_rate_is_not_displayed_as_the_limit():
    assert decide(5.0001, 0).conditions[0].actual == "5.0001%"


@pytest.mark.parametrize("rate, pii", [(-0.1, 0), (1, -1), (float("nan"), 0)])
def test_policy_rejects_impossible_input(rate, pii):
    with pytest.raises(ValueError):
        decide(rate, pii)


@pytest.mark.parametrize("data", [b"", b"  \n", b"a,b\n", b"PK\x03\x04\x00\x00"])
def test_unusable_files_give_a_clear_error(data):
    with pytest.raises(DatasetError):
        read_csv(data)


def test_reads_windows_arabic_semicolons_and_keeps_leading_zeros():
    df = read_csv("الجهة;رمز\nجدة;007\n".encode("cp1256"))
    assert list(df.columns) == ["الجهة", "رمز"] and df.iloc[0, 1] == "007"


def test_unknown_columns_work_and_every_pii_row_counts():
    df = read_csv("تاريخ البدء,ملاحظة\n2026-01-05,اتصل 0500000001\n5/1/2026,اتصل 0500000001\n".encode())
    assert inspect_dataset(df).counts() == {"date_format": 1, "pii": 2}
    dup = read_csv(b"a,b\nx,0500000001\nx,0500000001\n")
    assert inspect_dataset(dup).counts() == {"duplicate": 1, "pii": 2}
