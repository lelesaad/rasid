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


def labels(page: AppTest) -> list[str]:
    return [b.label for b in page.button]


def click(page: AppTest, label: str) -> AppTest:
    next(b for b in page.button if b.label == label).click()
    return run(page)


def say(page: AppTest, text: str) -> AppTest:
    page.chat_input[0].set_value(text)
    return run(page)


def upload(page: AppTest, name: str, data: bytes) -> AppTest:
    page.file_uploader[0].set_value((name, data, "text/csv"))
    return run(page)


@pytest.fixture
def sample():
    return click(open_app(), "جرّب بملف جاهز")


def test_start_screen_is_simple_and_precise_about_privacy():
    page = open_app()
    assert "هل ملفك جاهز للنشر؟" in html(page) and labels(page) == ["جرّب بملف جاهز"]
    assert "يُعالَج ملفك في ذاكرة الجلسة فقط ويُمسح عند الخروج أو عند «ملف جديد»" in html(page)
    assert "وضع العرض" in html(page) and "في وضع النموذج" not in html(page)


def test_agent_opens_the_conversation(sample):
    text = html(sample)
    assert "نبدأ بحجبها؟" in text and "inspect_file" in text and "غير قابل للنشر بعد" in text
    assert {"نفّذ", "تخطَّ", "وضّح لي"} <= set(labels(sample)) and "0500000001" not in text


def test_approval_updates_the_report_and_undo_restores_it(sample):
    page = click(sample, "نفّذ")
    assert '<h1 class="ready">قابل للنشر</h1>' in html(page) and "ما أصلحناه بموافقتك" in html(page)
    assert "تحسينات اختيارية" in html(page) and "يمنع النشر" not in html(page)
    page = click(page, "تراجع عن آخر خطوة")
    assert "غير قابل للنشر بعد" in html(page) and "ما أصلحناه بموافقتك" not in html(page)


def test_whole_conversation_reaches_the_downloads(sample):
    page = sample
    for _ in range(20):
        wanted = next((b for b in ("نفّذ", "اتركها كما هي") if b in labels(page)), None)
        if wanted is None:
            break
        page = click(page, wanted)
    assert "النتيجة: قابل للنشر." in html(page)
    assert [d.label for d in page.get("download_button")].count("نزّل الملف المصلح") == 2


def test_typed_question_is_answered_with_its_reference(sample):
    page = say(sample, "وش يقول الدليل عن التواريخ؟")
    assert ">G03.2</bdi>" in html(page) and "نفّذ" in labels(page)


def test_unclear_text_gets_buttons_and_human_review(sample):
    page = say(sample, "بلا بلا <b>x</b>")
    assert "لم أفهم" in html(page) and "<b>x</b>" not in html(page)
    page = click(page, "أرسلها للمراجعة البشرية")
    assert "تنتظر مراجعة بشرية" in html(page) and "نفّذ" in labels(page)


def test_new_file_forgets_everything(sample):
    page = click(click(sample, "نفّذ"), "ملف جديد")
    assert "هل ملفك جاهز للنشر؟" in html(page) and "agent" not in page.session_state


def test_uploaded_file_starts_its_own_conversation():
    page = upload(open_app(), "mine.csv", b"a,b\nx,\ny,z\n")
    assert "mine.csv" in html(page) and "أعلى من الحد" in html(page) and "تُكمَل من المصدر" in html(page)


def test_bad_upload_explains_itself_and_keeps_the_start_screen():
    page = upload(open_app(), "empty.csv", b"")
    assert 'class="notice bad"' in html(page) and "هل ملفك جاهز للنشر؟" in html(page)


def test_uploaded_content_is_escaped():
    page = upload(open_app(), "x.csv", "id,<img src=x>\n<img src=x>,100/1/1\n<img src=x>,0500000001\nz,\n".encode())
    assert "<img" not in html(page) and "&lt;img" in html(page)


def test_model_mode_is_labelled_and_says_what_is_sent(monkeypatch):
    monkeypatch.setenv("BASE_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setenv("MODEL", "test-model")
    page = open_app()
    assert "test-model" in html(page) and "وضع العرض" not in html(page)
    assert "في وضع النموذج تُرسل رسائلك وأسماء الأعمدة وأعداد المشاكل ونصوص الأدلة التجريبية فقط — ولا تُرسل صفوف الملف." in html(page)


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
