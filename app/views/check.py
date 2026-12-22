"""The product: a start screen, then the readiness report in its place."""

import streamlit as st

import state
import ui
from rasid.answer import Answer, answer_question
from rasid.extract import llm_extractor, rule_extractor
from rasid.guides import chunk
from rasid.inspect import ISSUE_LABELS, ISSUE_REFS, DatasetError
from rasid.llm import LLMError
from rasid.pii import mask_pii
from rasid.repair import run_repair
from rasid.report import (FIXES, FOOTER, MOCK_GUIDES, SCOPE, Inspection, Note, esc, fix_order, fixes_title, headline, ltr,
                          note_details, rate_note, suggested_questions, summary, to_html)

NEAR = 0.6  # how close to the best match another rule must score to be worth showing
CHECKS = (("cited", "في الإجابة مرجع"), ("exists", "المرجع موجود في الأدلة"), ("given", "المرجع من نتائج البحث"),
          ("in_force", "المرجع ساري"), ("supports", "نص المرجع يدعم الإجابة"))


# ---------- start ----------

def start_screen() -> None:
    with st.container(key="start"):
        st.html("<h1>هل ملفك جاهز للنشر؟</h1><p>ارفع ملف البيانات، ويعطيك راصد القرار وسببه.</p>")
        upload = st.file_uploader("ملف البيانات", type="csv", label_visibility="collapsed",
                                  key=f"upload_{st.session_state.get('upload_round', 0)}")
        if upload:
            try:
                with st.spinner("نفحص الملف…"):
                    state.load(upload.name, upload.getvalue())
                st.rerun()
            except DatasetError as e:
                ui.notice(str(e), "error", "bad")
        st.button("جرّب بملف جاهز", key="sample", type="tertiary", on_click=state.load_sample)
        st.html('<p class="fine">لا نحفظ ملفك ولا نرسله لأي جهة.</p>')


# ---------- report ----------

def report_paper(found: Inspection) -> None:
    report, decision = found.report, found.decision
    st.html(f'<div class="paper-head"><b>تقرير الجاهزية للنشر</b><span>{ltr(found.file_name)}</span>'
            f"<span>{ltr(found.date.isoformat())}</span></div>"
            f'<h1 class="{"ready" if decision.ready else "hold"}">{esc(headline(report, decision))}</h1>'
            f'<p class="muted">{esc(summary(report))}</p>')

    clauses = "".join(
        f'<li><span class="{"ok" if c.passed else "no"}">{ui.icon("check" if c.passed else "close")}'
        f'{"متحقق" if c.passed else "غير متحقق"}</span>'
        f"<span>{c.name}: <b>{ltr(c.actual)}</b>، والحد {esc(c.allowed)}</span>{ui.ref(c.ref)}</li>" for c in decision.conditions)
    st.html(f'<h2>أساس القرار</h2><ul class="clauses">{clauses}</ul>'
            f'<p class="small muted">{"<br>".join(esc(line) for line in rate_note(report))}</p>'
            '<p class="jump"><a href="#ask-rules" target="_self">اسأل عن القواعد أو أضف ملاحظة</a></p>')

    fixes = fix_order(report, decision)
    if fixes:
        st.html(f"<h2>{fixes_title(decision)}</h2>")
        with st.container(key="fixes", gap=None):
            for i, (kind, count, blocks) in enumerate(fixes):
                label = f"**{count:,}**  {ISSUE_LABELS[kind]}" + ("  :red[يمنع النشر]" if blocks else "")
                with st.expander(label, expanded=blocks and i == 0):
                    source = f" {ui.ref(ISSUE_REFS[kind])}" if kind in ISSUE_REFS else ""
                    st.html(f'<p class="fix">{FIXES[kind]}{source}</p>{ui.excerpt_html(found.excerpts[kind], kind)}')
                    shown = len(found.excerpts[kind].rows)
                    if len({f.row for f in report.findings if f.issue_type == kind}) > shown:
                        st.html(f'<p class="small muted">المعاينة لأول {shown} سجلًا فقط. نزّل التقرير لقائمة أطول.</p>')

    notes = st.session_state.get("notes", [])
    if notes:
        st.html('<h2>ملاحظات مضافة</h2><p class="small muted">لا تغيّر القرار، وتُحفظ خلال زيارتك فقط.</p>')
        for i, note in enumerate(notes):
            with st.container(key=f"note_{i}", horizontal=True, vertical_alignment="center"):
                st.html(f'<div class="note {"" if note.issue else "person"}"><b>{note_details(note)}</b><p dir="auto">{esc(note.text)}</p></div>')
                st.button("احذف", key=f"delete_{i}_{len(notes)}", type="tertiary", on_click=notes.pop, args=(i,))

    st.html(f'<h2>قبل النشر</h2><p>{esc(chunk("G01.2").arabic)} {ui.ref("G01.2")}</p>')
    st.download_button("نزّل التقرير", to_html(found, notes), f"rasid-report-{found.date.isoformat()}.html", "text/html",
                       type="primary", on_click="ignore", key="download")
    st.html(f'<p class="small muted paper-foot">{SCOPE}<br>{MOCK_GUIDES}<br>{FOOTER}</p>')


# ---------- margin: ask ----------

def ask(question: str) -> None:
    search = state.guide_search()
    method = next(iter(search.methods))  # vectors when available: the best method in the lab's evaluation
    llm, failed = state.llm(), False
    try:
        if llm:
            state.count_model_request()
        answer = answer_question(question, search, method, llm)
    except LLMError:
        answer, failed = answer_question(question, search, method), True
    st.session_state.answer = (mask_pii(question), answer, search.encoder is not None, failed)


def answer_html(question: str, answer: Answer, by_meaning: bool, model_failed: bool) -> str:
    asked = f'<p class="muted" dir="auto">{esc(question)}</p>'
    if answer.check is None:
        return (f'<div class="answer" role="status">{asked}<p class="a">لا نجد إجابة في الأدلة. '
                "اسأل عن الجودة أو البيانات الشخصية أو صيغ الملفات.</p></div>")
    text = esc(answer.text)
    for code in answer.check.refs:
        text = text.replace(f"[{esc(code)}]", ui.ref(code))
    checks = "".join(f'<li class="{"ok" if (ok := getattr(answer.check, key)) else "no"}">{ui.icon("check" if ok else "close")}'
                     f'{label}<span class="sr">: {"نعم" if ok else "لا"}</span></li>' for key, label in CHECKS)
    accepted = answer.check.accepted
    line = "المرجع ساري ويدعم الإجابة" if accepted else "لم نتأكد من هذه الإجابة، فراجع المرجع"
    source = "صاغ الإجابة نموذج لغوي من الأدلة." if answer.from_model else "هذا نص الدليل كما هو، بدون نموذج لغوي."
    if model_failed:
        source = "تعذر الوصول إلى النموذج اللغوي، فعرضنا نص الدليل كما هو."
    if not by_meaning:
        source += " بحثنا بالكلمات فقط لأن البحث بالمعنى غير متاح الآن، وقد تقل الدقة."
    best = answer.hits[0][0]
    near = [c for score, c in answer.hits if c.ref not in answer.check.refs and score >= NEAR * best][:2]
    others = "".join(f"<li>{ui.ref(c.ref)}<span>{esc(c.arabic)}</span></li>" for c in near)
    others = f'<p class="small"><b>قواعد قريبة</b></p><ul class="others">{others}</ul>' if near else ""
    return (f'<div class="answer" role="status">{asked}<p class="a" dir="auto">{text}</p>'
            f'<details><summary class="{"ok" if accepted else "no"}">{ui.icon("check" if accepted else "error")}{line}</summary>'
            f'<ul>{checks}</ul><p class="small muted">{source} الفحص يتأكد من المرجع، ولا يضمن أنه القاعدة الأقرب لسؤالك.</p>'
            f'{others}</details></div>')


def ask_margin(found: Inspection) -> None:
    st.html('<h2 id="ask-rules">اسأل عن القواعد</h2>')
    asked = None
    for i, question in enumerate(suggested_questions(found.report, found.decision)):
        if st.button(question, key=f"suggest_{i}", type="tertiary"):
            asked = question
    with st.form("ask_form", border=False, clear_on_submit=True):
        typed = st.text_input("سؤالك", key="question", max_chars=300, placeholder="اكتب سؤالك", label_visibility="collapsed")
        if st.form_submit_button("اسأل") and typed.strip():
            asked = typed.strip()
    if asked:
        with st.spinner("نبحث في الأدلة…"):
            ask(asked)
    if saved := st.session_state.get("answer"):
        st.html(answer_html(*saved))


# ---------- margin: note ----------

def read_note(text: str) -> Note:
    """Turn free text into a structured note; unclear text waits for a person."""
    received, llm = state.today(), state.llm()
    result = None
    if llm:
        try:
            state.count_model_request()
            result = run_repair(llm_extractor(text, received, llm))
        except LLMError:
            pass  # fall back to the offline rules
    result = result or run_repair(rule_extractor(text, received))
    return Note(mask_pii(text), result.issue)


def note_margin() -> None:
    st.html("<h2>أضف ملاحظة إلى التقرير</h2>")
    with st.form("note_form", border=False, clear_on_submit=True):
        text = st.text_area("ملاحظتك", key="note", max_chars=600, height=96, label_visibility="collapsed",
                            placeholder="مثال: برنامج ١٠٤٥ خانة المدينة فيه فاضية، كمّلوها")
        sent = st.form_submit_button("أضفها")
    if sent and text.strip():
        with st.spinner("نرتب الملاحظة…"):
            note = read_note(text.strip())
        st.session_state.setdefault("notes", []).append(note)
        st.session_state.note_status = ("أضفناها إلى التقرير." if note.issue
                                        else "أضفناها، وتنتظر مراجعة بشرية لأن نوع المشكلة غير واضح.")
        st.rerun()
    if status := st.session_state.pop("note_status", None):
        ui.notice(status, "check")


def report_screen(found: Inspection) -> None:
    if found.file_name in (state.SAMPLE, state.FIXED_SAMPLE):
        with st.container(key="sample_bar", horizontal=True, vertical_alignment="center"):
            st.html("<p>هذا ملف تجريبي ببيانات غير حقيقية.</p>", width="content")
            other, label = ((state.FIXED_SAMPLE, "شاهد التقرير بعد إصلاح الملف") if found.file_name == state.SAMPLE
                            else (state.SAMPLE, "ارجع إلى الملف قبل الإصلاح"))
            st.button(label, key="switch_sample", type="tertiary", on_click=state.load_sample, args=(other,))
    paper, margin = st.columns([2.6, 1], gap="large")
    with paper, st.container(key="paper"):
        report_paper(found)
    with margin, st.container(key="margin"):
        with st.container(key="ask"):
            ask_margin(found)
        with st.container(key="add_note"):
            note_margin()


if inspection := state.current():
    report_screen(inspection)
else:
    start_screen()
