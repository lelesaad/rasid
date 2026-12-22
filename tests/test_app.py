"""Runs the app without a browser."""

import sys
import threading
import time

import pytest
from conftest import ROOT
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(ROOT / "app"))


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    """No language model and no embedding model: the most limited setup must still work."""
    for name in ("BASE_URL", "API_KEY", "MODEL"):
        monkeypatch.delenv(name, raising=False)

    import state

    def unavailable():
        raise OSError("offline")

    monkeypatch.setattr(state, "load_encoder", unavailable)
    state._encoder.clear()


def run(page: AppTest) -> AppTest:
    page.run()
    assert not page.exception, page.exception
    return page


def open_app() -> AppTest:
    return run(AppTest.from_file(str(ROOT / "app" / "main.py"), default_timeout=20))


def html(page: AppTest) -> str:
    return " ".join(str(e.proto.body) for e in page.get("html"))


def click(page: AppTest, label: str) -> AppTest:
    next(b for b in page.button if b.label == label).click()
    return run(page)


def upload(page: AppTest, name: str, data: bytes) -> AppTest:
    page.file_uploader[0].set_value((name, data, "text/csv"))
    return run(page)


@pytest.fixture
def sample():
    return click(open_app(), "جرّب بملف جاهز")


def test_start_screen_asks_one_question():
    page = open_app()
    assert "هل ملفك جاهز للنشر؟" in html(page)
    assert [b.label for b in page.button] == ["جرّب بملف جاهز"]


def test_one_click_shows_the_decision_with_its_basis(sample):
    text = html(sample)
    assert "لا يُنشر الملف قبل حجب 5 أرقام شخصية." in text
    assert all(part in text for part in ("2.62%", "21.1%", "G03.1", "G02.2", "G01.2"))
    assert "0500000001" not in text


def test_only_what_blocks_publishing_opens_by_default(sample):
    assert [e.proto.expanded for e in sample.expander] == [True, False, False, False, False, False]
    assert "بيانات شخصية" in sample.expander[0].label and "يمنع النشر" in sample.expander[0].label


def test_fixed_sample_is_ready_and_leads_back(sample):
    page = click(sample, "شاهد التقرير بعد إصلاح الملف")
    assert "الملف جاهز، وتبقى موافقة مسؤول البيانات." in html(page) and not page.expander
    assert "لا يُنشر الملف قبل حجب" in html(click(page, "ارجع إلى الملف قبل الإصلاح"))


def test_new_file_returns_to_the_start_and_forgets_everything(sample):
    sample.text_area(key="note").set_value("البرنامج P1045 ناقص اسم المدينة")
    page = click(click(sample, "أضفها"), "ملف جديد")
    assert "هل ملفك جاهز للنشر؟" in html(page)
    assert not any(key in page.session_state for key in ("inspection", "notes", "answer"))


def test_uploaded_file_replaces_the_start_screen():
    page = upload(open_app(), "mine.csv", b"a,b\nx,\ny,z\n")
    assert "mine.csv" in html(page) and "لا يُنشر الملف قبل خفض نسبة الأخطاء إلى 5%." in html(page)
    assert page.expander[0].proto.expanded and "ملف تجريبي ببيانات غير حقيقية" not in html(page)


def test_bad_upload_explains_itself_and_keeps_the_start_screen():
    page = upload(open_app(), "empty.csv", b"")
    assert 'class="notice bad"' in html(page) and "هل ملفك جاهز للنشر؟" in html(page)


def test_files_with_many_columns_list_only_the_faulty_cells():
    header = ",".join(f"c{i}" for i in range(30))
    rows = "\n".join(",".join("" if (i + j) % 4 == 1 else "v" for j in range(30)) for i in range(4))
    text = html(upload(open_app(), "wide.csv", f"{header}\n{rows}\n".encode()))
    assert 'class="list"' in text and 'data-label="c1"' in text


def test_uploaded_content_is_escaped():
    page = upload(open_app(), "x.csv", "<img src=x>,b\n<img src=x>,\nz,1\n".encode())
    assert "<img" not in html(page) and "&lt;img" in html(page)


def test_guide_answers_without_any_model(sample):
    sample.text_input(key="question").set_value("What must the data dictionary include for each column?")
    text = html(click(sample, "اسأل"))
    assert "G04.2" in text and "المرجع ساري ويدعم الإجابة" in text and "بحثنا بالكلمات فقط" in text


def test_note_joins_the_report_without_changing_the_decision(sample):
    sample.text_area(key="note").set_value("برنامج ١٠٤٥ خانة المدينة فيه فاضية، كمّلوها")
    page = click(sample, "أضفها")
    assert "ملاحظات مضافة" in html(page) and "P1045" in html(page) and "مطلوب تصحيحها" in html(page)
    assert "لا يُنشر الملف قبل حجب 5 أرقام شخصية." in html(page)
    assert "ملاحظات مضافة" not in html(click(page, "احذف"))


def test_unclear_note_waits_for_a_person_masked_and_escaped(sample):
    sample.text_area(key="note").set_value("السجل مو مضبوط <b>x</b>")
    text = html(click(sample, "أضفها"))
    assert "تنتظر مراجعة بشرية" in text and "<b>x</b>" not in text and "&lt;b&gt;x&lt;/b&gt;" in text
    sample.text_area(key="note").set_value("كلمني على 0500000001")
    assert "0500000001" not in html(click(sample, "أضفها"))


def test_about_page_opens():
    page = run(AppTest.from_file(str(ROOT / "app" / "views" / "about.py"), default_timeout=20))
    assert "أ. لطيفة سعد" in html(page)


def test_stalled_model_download_delays_the_page_only_once(monkeypatch):
    import state

    release = threading.Event()
    monkeypatch.setattr(state, "load_encoder", release.wait)
    monkeypatch.setattr(state, "MODEL_WAIT_SECONDS", 0.5)
    state._encoder.clear()
    try:
        assert state.guide_search().encoder is None
        started = time.monotonic()
        assert state.guide_search().encoder is None
        assert time.monotonic() - started < 0.3
    finally:
        release.set()
        state._encoder.clear()
