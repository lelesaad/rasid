"""The product: a start screen, then a conversation with the readiness report beside it."""

import streamlit as st

import state
import ui
from rasid.agent import ASK_DATES, ASK_WHY, Agent
from rasid.fixes import Question
from rasid.inspect import DatasetError
from rasid.report import to_html

PRIVACY = ("يُعالَج ملفك في ذاكرة الجلسة فقط ويُمسح عند الخروج أو عند «ملف جديد». لا تُرسل صفوف الملف لأي نموذج لغوي. "
           "هذا عرض تجريبي — يُرجى عدم رفع بيانات حقيقية حساسة.")
CHAT, REPORT = "المحادثة", "التقرير"


def start_screen() -> None:
    with st.container(key="start"):
        st.html("<h1>هل ملفك جاهز للنشر؟</h1><p>ارفع ملف البيانات، ويصلحه راصد معك خطوة بخطوة. لا يتغير شيء بدون موافقتك.</p>")
        upload = st.file_uploader("ملف البيانات", type="csv", label_visibility="collapsed",
                                  key=f"upload_{st.session_state.get('upload_round', 0)}")
        if upload:
            try:
                with st.spinner("راصد يفحص الملف…"):
                    state.load(upload.name, upload.getvalue())
                st.rerun()
            except DatasetError as e:
                ui.notice(str(e), "error", "bad")
        st.button("جرّب بملف جاهز", key="sample", type="tertiary", on_click=state.load_sample)
        st.html(f'<p class="fine">{PRIVACY}</p>')


# ---------- conversation ----------

def replies(agent: Agent) -> None:
    """The buttons under the newest message. Keys change every turn, so an old click cannot act on a new step."""
    turn, pending = len(agent.messages), agent.pending
    with st.container(key="replies", horizontal=True):
        if isinstance(pending, Question):
            for i, option in enumerate(pending.options):
                st.button(option.label, key=f"option_{i}_{turn}", on_click=agent.choose, args=(option,))
            st.button("اتركها كما هي", key=f"skip_{turn}", on_click=agent.skip)
            st.button("وضّح لي", key=f"explain_{turn}", on_click=agent.explain)
            if sum(f.issue_type == pending.kind for f in agent.report.findings) > len(pending.cells):
                st.button("اترك الباقي كله", key=f"rest_{turn}", type="tertiary", on_click=agent.skip_rest)
        elif pending:
            st.button("نفّذ", key=f"approve_{turn}", type="primary", on_click=agent.approve)
            st.button("تخطَّ", key=f"skip_{turn}", on_click=agent.skip)
            st.button("وضّح لي", key=f"explain_{turn}", on_click=agent.explain)
        elif agent.has_skipped:
            st.button("كمّل باقي الخطوات", key=f"resume_{turn}", on_click=agent.resume)
        if agent.unclear:
            st.button("أرسلها للمراجعة البشرية", key=f"person_{turn}", on_click=agent.send_to_person)


def shortcuts(agent: Agent) -> None:
    turn = len(agent.messages)
    with st.container(key="shortcuts", horizontal=True):
        if agent.can_undo:
            st.button("تراجع عن آخر خطوة", key=f"undo_{turn}", type="tertiary", on_click=agent.undo)
        if turn == 1 or agent.unclear:
            for i, question in enumerate((ASK_WHY, ASK_DATES)):
                st.button(question, key=f"ask_{i}_{turn}", type="tertiary", on_click=agent.say, args=(question,))


def downloads(agent: Agent, place: str) -> None:
    stem = agent.file_name.removesuffix(".csv")
    with st.container(key=f"downloads_{place}", horizontal=True):
        st.download_button("نزّل الملف المصلح" if agent.steps else "نزّل الملف", agent.csv, f"{stem}-rasid.csv", "text/csv",
                           on_click="ignore", key=f"csv_{place}", type="primary" if place == "chat" else "secondary")
        st.download_button("نزّل التقرير", lambda: to_html(agent.file_name, agent.date, agent.report, agent.decision, agent.notes, agent.steps),
                           f"rasid-report-{agent.date.isoformat()}.html", "text/html", on_click="ignore", key=f"report_{place}")


def conversation(agent: Agent) -> None:
    with st.container(key="log", height=560, border=False, autoscroll=True):
        *earlier, newest = agent.messages
        st.html(f'<div class="log" role="log">{"".join(map(_with_card, earlier))}{ui.message_html(newest)}</div>')
        if newest.card:
            with st.container(key="card"):
                st.html(ui.card_html(newest.card))
                replies(agent)
        else:
            if newest.downloads:
                downloads(agent, "chat")
            replies(agent)
        shortcuts(agent)
    if text := st.chat_input("اكتب لراصد…", key="message", max_chars=600):
        with st.spinner("راصد يفكّر…" if state.llm() else "راصد يبحث…"):
            agent.say(text)
        st.rerun()


def _with_card(message) -> str:
    card = f'<div class="past">{ui.card_html(message.card)}</div>' if message.card else ""
    return ui.message_html(message) + card


def workspace(agent: Agent) -> None:
    version = len(agent.steps) + len(agent.notes)
    if st.session_state.get("view") == REPORT:
        st.session_state.seen_steps = version
    changed = version != st.session_state.get("seen_steps", 0)
    view = st.segmented_control("العرض", (CHAT, REPORT), default=CHAT, required=True, key="view", label_visibility="collapsed", width="stretch",
                                format_func=lambda v: f"{v} ●" if v == REPORT and changed else v)
    hidden = "chat" if view == REPORT else "report"
    st.html(f"<style>@media(max-width:900px){{[data-testid=stColumn]:has(.st-key-{hidden}){{display:none}}}}</style>")
    chat, report = st.columns([1.75, 1], gap="large")
    with chat, st.container(key="chat"):
        conversation(agent)
    with report, st.container(key="report"), st.container(key="paper"):
        st.html(ui.report_html(agent))
        downloads(agent, "report")
        st.html(ui.report_foot())


if agent := state.current():
    workspace(agent)
else:
    start_screen()
