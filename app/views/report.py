import datetime as dt

import streamlit as st

import state
import ui
from rasid.extract import llm_extractor, rule_extractor
from rasid.llm import LLMError
from rasid.pii import mask_pii
from rasid.repair import LAB_SCENARIOS, RepairResult, run_repair, scripted
from rasid.schema import ISSUE_TYPES

FIELDS = {"program_id": "رقم البرنامج", "start_date": "تاريخ البداية", "issue_type": "نوع المشكلة",
          "fix_requested": "طلب التصحيح", "reply": "صيغة الرد"}
EXAMPLES = ("البرنامج P١٠٢٣ يبدأ بكرة بس تاريخه مكتوب بصيغة غلط وأبي تصححه", "برنامج ١٠٤٥ وصفه فاضي",
            "البرنامج P1078 فيه رقم جوال في عمود التواصل احجبه", "السجل حق أمس مو مضبوط")
TOUR_MESSAGE = "برنامج ١٠٤٥ يبدأ بتاريخ 22/12/2026 وخانة المدينة فاضية، كمّلوها"


def rule_text(field: str) -> str:
    return {"program_id": "يجب أن يكون حرف P وبعده أربعة أرقام، مثل P1023",
            "start_date": "يجب أن يكون تاريخًا صحيحًا بصيغة " + ui.num("YYYY-MM-DD"),
            "issue_type": "يجب أن يكون واحدًا من الأنواع المعتمدة"}.get(field, "الرد لا يطابق النموذج المطلوب")


def read_value(reply: dict | str, field: str) -> str:
    value = reply.get(field) if isinstance(reply, dict) else None
    return "لم يتضح" if value in (None, "", "unknown") else ui.num(mask_pii(str(value)))


def tries_html(result: RepairResult) -> str:
    items = []
    for i, t in enumerate(result.tries):
        title = "القراءة الأولى" if i == 0 else f"التصحيح {ui.num(i)}"
        if t.errors:
            text = "".join(f"<p><b>{FIELDS.get(f, f)}</b> {read_value(t.reply, f)}. {rule_text(f)}</p>" for f, _ in t.errors)
        else:
            text = "<p>كل الحقول صحيحة</p>"
        items.append(f'<li class="{"no" if t.errors else "ok"}">{ui.icon("close" if t.errors else "check")}<div><h4>{title}</h4>{text}</div></li>')
    if result.issue is None:
        items.append(f'<li class="person">{ui.icon("person")}<div><h4>المراجعة البشرية</h4><p>لم ينجح التصحيح مرتين، فأحلنا البلاغ إلى شخص.</p></div></li>')
    return f'<ol class="tries">{"".join(items)}</ol>'


def submit(message: str) -> None:
    received = dt.date.today()
    llm = state.llm()
    st.session_state.pop("report_error", None)
    offline = rule_extractor(message, received)
    try:
        if llm:
            state.count_model_request()
            result = run_repair(llm_extractor(message, received, llm))
        else:
            result = run_repair(offline)
    except LLMError as e:
        st.session_state.report_error = str(e)
        result = run_repair(offline)
    st.session_state.report_result = (mask_pii(message), result)
    if result.issue is None:
        st.session_state.setdefault("queue", []).append(mask_pii(message))


ui.tour_bar(3)
ui.page_title("وش لاحظت في البيانات؟", "اكتب بطريقتك، حتى بالعامية. راصد يحوّل كلامك إلى بلاغ منظم يقدر الفريق يتعامل معه.")

if state.in_tour(3) and "report_result" not in st.session_state:
    st.session_state.message = TOUR_MESSAGE
    with st.spinner("نقرأ البلاغ…"):
        submit(TOUR_MESSAGE)

picked = st.pills("أمثلة", EXAMPLES, key="report_example")
if picked and st.session_state.get("last_report_example") != picked:
    st.session_state.message = picked
st.session_state.last_report_example = picked

with st.form("report_form", border=False):
    message = st.text_area("البلاغ", key="message", max_chars=600, height=110,
                           placeholder="مثال: البرنامج P1045 ناقص اسم المدينة")
    sent = st.form_submit_button("أرسل البلاغ", type="primary")
if sent:
    if message.strip():
        with st.spinner("نقرأ البلاغ ونتحقق من الحقول…"):
            submit(message.strip())
    else:
        ui.notice("اكتب البلاغ أولًا، أو اختر مثالًا جاهزًا.", "edit")

if error := st.session_state.get("report_error"):
    ui.notice(f"{error} استخدمنا القراءة بالقواعد بدلًا منه.", "cloud_off", "bad")

if saved := st.session_state.get("report_result"):
    original, result = saved
    form, path = st.columns([1.1, 1], gap="large")
    with form:
        if issue := result.issue:
            values = (("رقم البرنامج", ui.num(issue.program_id) if issue.program_id else '<span class="muted">لم يُذكر</span>'),
                      ("نوع المشكلة", ui.TYPE_LABELS[issue.issue_type]),
                      ("تاريخ البداية", ui.num(issue.start_date) if issue.start_date else '<span class="muted">لم يُذكر</span>'),
                      ("طلب التصحيح", "نعم" if issue.fix_requested else "لا"))
            st.html('<section class="ticket"><h2>البلاغ جاهز</h2><dl>'
                    + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in values)
                    + f'</dl><blockquote dir="auto">{ui.esc(original)}</blockquote></section>')
        else:
            st.html('<section class="ticket person"><h2>أحلناه إلى المراجعة البشرية</h2>'
                    "<p>ما قدرنا نحدد كل الحقول بثقة، فلن نخمّن. ستجده في قائمة المراجعة أدناه.</p>"
                    f'<blockquote dir="auto">{ui.esc(original)}</blockquote></section>')
    with path:
        st.html(f'<h3 class="tries-title">كيف وصلنا لها</h3>{tries_html(result)}')

queue = st.session_state.setdefault("queue", [])
ui.section("قائمة المراجعة البشرية", "البلاغات التي تحتاج عينًا بشرية. تبقى خلال زيارتك هذه فقط.")
if not queue:
    st.html(f'<div class="empty small">{ui.icon("inbox")}<p>القائمة فارغة. البلاغات غير الواضحة تظهر هنا.</p></div>')
for i, item in enumerate(list(queue)):
    with st.container(key=f"queue_{i}"):
        st.html(f'<p class="queued" dir="auto">{ui.esc(item)}</p>')
        with st.container(horizontal=True, vertical_alignment="bottom"):
            kind = st.selectbox("نوع المشكلة", ISSUE_TYPES, format_func=ui.TYPE_LABELS.get, key=f"kind_{i}_{len(queue)}")
            if st.button("اعتمد التصنيف", key=f"approve_{i}_{len(queue)}"):
                queue.pop(i)
                st.toast(f"اعتُمد التصنيف: {ui.TYPE_LABELS[kind]}")
                st.rerun()

with st.expander("سيناريوهات المختبر الخمسة"):
    ui.notice("ردود النموذج هنا مكتوبة مسبقًا في دفتر المختبر، لتوضيح مسار التصحيح.", "science")
    outcomes = {"valid": ("صحيح من أول مرة", "good"), "repaired": ("صحّ بعد التصحيح", "gold"), "human_review": ("مراجعة بشرية", "bad")}
    rows = []
    for s in LAB_SCENARIOS:
        r = run_repair(scripted(s))
        rows.append([ui.esc(s["message"]), ui.num(" → ".join(t.reply["issue_type"] for t in r.tries)), ui.badge(*outcomes[r.outcome])])
    ui.table(["البلاغ", "محاولات النموذج", "النتيجة"], rows, "سيناريوهات التصحيح", wide=True)
    st.html("<p>في مثال المختبر الافتراضي على 100 رسالة، رفع التصحيح نسبة الردود الصحيحة من 80% إلى 97%، "
            "أي أقل بقليل من الهدف 98%، وذهبت 3 رسائل للمراجعة. هذه أرقام توضيحية وليست قياسًا على نموذج.</p>")

if state.llm() is None:
    ui.notice("راصد يقرأ البلاغات الآن بقواعد لغوية بدون نموذج لغوي. التحقق والتصحيح والمراجعة تعمل كاملة.", "info")
