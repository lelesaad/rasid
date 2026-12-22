"""Runs the pages without a browser."""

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


def open_page(name: str, **session) -> AppTest:
    page = AppTest.from_file(str(ROOT / "app" / "views" / f"{name}.py"), default_timeout=20)
    for key, value in session.items():
        page.session_state[key] = value
    page.run()
    assert not page.exception, page.exception
    return page


def html(page: AppTest) -> str:
    return " ".join(str(e.proto.body) for e in page.get("html"))


def click(page: AppTest, label: str) -> AppTest:
    next(b for b in page.button if b.label == label).click()
    page.run()
    assert not page.exception, page.exception
    return page


def test_home_opens_through_the_entry_point():
    page = AppTest.from_file(str(ROOT / "app" / "main.py"), default_timeout=20).run()
    assert not page.exception and "هل ملفك جاهز للنشر؟" in html(page)


@pytest.mark.parametrize("name", ["inspection", "ask", "report", "performance", "governance", "about"])
def test_pages_open(name):
    open_page(name)


def test_sample_goes_from_inspection_to_decision():
    page = click(open_page("inspection"), "جرّب ملف البرامج التدريبية")
    assert "2.62%" in html(page) and "21.1%" in html(page) and "0500000001" not in html(page)
    decision = open_page("decision", report=page.session_state.report, file_name="training_programs.csv")
    assert "غير جاهز للنشر بعد" in html(decision) and "G03.1" in html(decision) and "G02.2" in html(decision)


def test_clean_sample_is_ready():
    page = click(open_page("inspection"), "جرّب النسخة السليمة منه")
    decision = open_page("decision", report=page.session_state.report, file_name="clean.csv")
    assert "جاهز لموافقة مسؤول البيانات" in html(decision)


def test_decision_without_a_file_shows_the_empty_state():
    assert "ما عندنا ملف بعد" in html(open_page("decision"))


def test_guide_answers_without_any_model():
    page = open_page("ask")
    assert "نبحث بالكلمات فقط" in html(page)
    page.text_input(key="question").set_value("What must the data dictionary include for each column?")
    click(page, "ابحث في الدليل")
    assert "G04.2" in html(page) and "إجابة مقبولة" in html(page)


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


def test_superseded_rule_is_rejected_with_an_explanation():
    assert "إجابة مرفوضة" in html(open_page("ask")) and "نسخة 2024" in html(open_page("ask"))


def test_unclear_report_reaches_the_queue_masked_and_can_be_classified():
    page = open_page("report")
    page.text_area(key="message").set_value("السجل P10234 مو مضبوط <b>x</b>")
    click(page, "أرسل البلاغ")
    assert page.session_state.queue == ["السجل P10234 مو مضبوط <b>x</b>"]
    assert "<b>x</b>" not in html(page) and "&lt;b&gt;x&lt;/b&gt;" in html(page)
    click(page, "اعتمد التصنيف")
    assert page.session_state.queue == []


def test_privacy_gate_hides_the_number():
    page = open_page("governance")
    gate = next(str(e.proto.body) for e in page.get("html") if 'class="gate"' in str(e.proto.body))
    assert "رقم جوال محجوب" in gate and "0500000001" not in gate

