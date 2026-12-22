"""Entry point: streamlit run app/main.py"""

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import state  # noqa: E402
import ui  # noqa: E402

st.set_page_config(page_title="راصد | هل ملفك جاهز للنشر؟", page_icon=":material/fact_check:", layout="wide",
                   initial_sidebar_state="collapsed")

check = st.Page("views/check.py", title="راصد", default=True)
about = st.Page("views/about.py", title="عن المشروع", url_path="about")

page = st.navigation([check, about], position="hidden")
st.html(Path(__file__).parent / "theme.css")
state.warm_up()
ui.top_bar(check, about, page)
page.run()
