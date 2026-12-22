import streamlit as st

import state
import ui
from rasid.guides import chunk
from rasid.policy import decide

ui.tour_bar(1)
ui.page_title("قرار النشر", "شرطان يجب أن يتحققا معًا. لا رأي لنموذج لغوي هنا، والنتيجة قابلة للمراجعة.")

name, report = ui.need_file()
decision = decide(report.error_rate, report.pii_count)
quality, privacy = (c.passed for c in decision.conditions)
reason = {
    (True, True): "نسبة الأخطاء ضمن المسموح، ولم نجد أرقام جوال أو هوية.",
    (True, False): "الجودة ضمن المسموح. احجب البيانات الشخصية ثم افحص الملف مرة ثانية.",
    (False, True): "لا توجد بيانات شخصية. صحح الأخطاء حتى تنزل النسبة إلى 5% أو أقل.",
    (False, False): "احجب البيانات الشخصية، وصحح الأخطاء حتى تنزل النسبة إلى 5% أو أقل.",
}[quality, privacy]

st.html(
    f'<section class="verdict {"ready" if decision.ready else "hold"}">{ui.icon("task_alt" if decision.ready else "front_hand")}'
    f'<div><h2>{"جاهز لموافقة مسؤول البيانات" if decision.ready else "غير جاهز للنشر بعد"}</h2><p>{reason}</p>'
    f'<p class="file">{ui.num(name)}</p></div></section>')

rows = []
for c in decision.conditions:
    rule = chunk(c.ref)
    rows.append(
        f'<article class="condition {"pass" if c.passed else "fail"}"><div class="head"><h3>{c.name}</h3>'
        f'{ui.badge("متحقق" if c.passed else "غير متحقق", "good" if c.passed else "bad")}</div>'
        f'<dl><div><dt>في ملفك</dt><dd>{ui.num(c.actual)}</dd></div><div><dt>المسموح</dt><dd>{ui.esc(c.allowed)}</dd></div></dl>'
        f'<blockquote>{ui.esc(rule.arabic)} {ui.ref(c.ref)}</blockquote></article>')
st.html(f'<div class="conditions">{"".join(rows)}</div>')

approval = chunk("G01.2")
st.html(f'<div class="notice">{ui.icon("person_check")}<p>حتى الملف الجاهز لا يُنشر تلقائيًا. {ui.esc(approval.arabic)} {ui.ref("G01.2")}</p></div>')

with st.expander("كيف يُحسب القرار؟"):
    st.html(f"<p>نسبة الأخطاء هي الخلايا الخاطئة على كل الخلايا: {ui.num(f'{report.faulty_cells:,} ÷ {report.cells:,} = {report.error_rate:.2f}%')}. "
            f"ولو حسبنا السجلات المتأثرة بدلًا منها لكانت {ui.num(f'{report.row_error_rate:.1f}%')}، وهي للاطلاع فقط.</p>")
    st.code("ready = error_rate <= 5 and pii_found == 0", language="python")

with st.container(key="next", horizontal=True):
    if st.button("ليش هذه القاعدة؟ اسأل الدليل", type="primary"):
        if state.in_tour(1):
            st.session_state.tour = 2
        st.switch_page("views/ask.py")
