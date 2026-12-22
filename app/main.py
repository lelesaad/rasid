"""Entry point: streamlit run app/main.py"""

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import state  # noqa: E402
import ui  # noqa: E402

st.set_page_config(page_title="راصد | هل ملفك جاهز للنشر؟", page_icon=":material/target:", layout="wide",
                   initial_sidebar_state="collapsed")

PAGES = [
    st.Page("views/home.py", title="الرئيسية", default=True),
    st.Page("views/inspection.py", title="فحص الملف", url_path="inspect"),
    st.Page("views/decision.py", title="قرار النشر", url_path="decision"),
    st.Page("views/ask.py", title="اسأل الدليل", url_path="ask"),
    st.Page("views/report.py", title="بلاغ مشكلة", url_path="report"),
    st.Page("views/performance.py", title="الأداء والتكلفة", url_path="performance"),
    st.Page("views/governance.py", title="الحوكمة", url_path="governance"),
    st.Page("views/about.py", title="عن المشروع", url_path="about"),
]

page = st.navigation(PAGES, position="hidden")
st.html(Path(__file__).parent / "theme.css")
if (st.context.locale or "").split("-")[0] in {"ar", "fa", "he", "ur"}:
    st.html("<style>.stSlider [role=group]>div>div:first-child{transform:scaleX(-1)}"
            "[data-testid=stSliderTickBar]{direction:rtl}</style>")  # Streamlit mirrors the handle but not the fill
state.warm_up()
ui.top_bar(PAGES, page)
page.run()
ui.footer()
