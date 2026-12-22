import streamlit as st

import state
import ui

with st.container(key="hero"):
    words, picture = st.columns([1.15, 1], vertical_alignment="center", gap="large")
    with words:
        st.html(
            "<h1>هل ملفك جاهز للنشر؟<br>راصد يعطيك القرار وسببه.</h1>"
            "<p>يدقق جودة البيانات المفتوحة، ويكشف أرقام الجوال والهوية، ثم يقرر بقاعدة ثابتة لها مرجع في الدليل.</p>"
            '<p class="en" lang="en" dir="ltr">Rasid checks open datasets for quality issues and personal data, '
            "then decides if they are ready to publish, citing the rule behind it.</p>")
        with st.container(horizontal=True, key="hero_actions"):
            if st.button("ابدأ جولة سريعة", type="primary", icon=":material/play_arrow:"):
                state.start_tour()
                st.switch_page(state.TOUR[0][0])
            if st.button("افحص ملفك"):
                st.switch_page("views/inspection.py")
        st.html('<p class="aside">الجولة دقيقة واحدة، بملف جاهز.</p>')
    with picture:
        st.html(ui.dial(state.sample_report("training_programs.csv")))

ui.section("من الملف إلى القرار", "أربع خطوات، وكل خطوة تعمل وحدها.")
STEPS = (
    ("views/inspection.py", "troubleshoot", "فحص الملف", "نواقص، وتكرار، وتواريخ، وقيم شاذة، وبيانات شخصية."),
    ("views/decision.py", "gavel", "قرار النشر", "شرطان واضحان، ونتيجة كل شرط أمامك."),
    ("views/ask.py", "menu_book", "اسأل الدليل", "إجابة بمرجعها، بعد خمسة فحوص للاستشهاد."),
    ("views/report.py", "edit_note", "بلاغ مشكلة", "اكتب بطريقتك، وراصد يرتّب البلاغ."),
)
with st.container(key="steps"):
    for column, (path, symbol, title, text) in zip(st.columns(4, gap="small"), STEPS):
        with column:
            st.html(f'<div class="step">{ui.icon(symbol)}<h3>{title}</h3><p>{text}</p></div>')
            st.page_link(path, label=f"افتح {title}")

ui.section("ما الذي يجعل القرار موثوقًا؟")
st.html(
    '<dl class="promises">'
    "<div><dt>القاعدة تقرر، لا النموذج</dt><dd>نسبة الأخطاء 5% أو أقل، ولا بيانات شخصية. النتيجة نفسها في كل مرة.</dd></div>"
    "<div><dt>بياناتك الشخصية لا تخرج</dt><dd>أي ملف فيه أرقام جوال أو هوية يُمنع من الوصول إلى نموذج خارجي.</dd></div>"
    "<div><dt>الإنسان له الكلمة الأخيرة</dt><dd>البلاغ غير الواضح يذهب للمراجعة، والنشر يحتاج موافقة مسؤول البيانات.</dd></div>"
    "</dl>")
with st.container(horizontal=True, key="more"):
    st.page_link("views/performance.py", label="كم يكلّف تشغيل راصد؟", icon=":material/payments:")
    st.page_link("views/governance.py", label="كيف نختبر تعليمات النموذج؟", icon=":material/verified_user:")
