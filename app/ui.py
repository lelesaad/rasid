"""Presentation helpers. Every value that reaches HTML goes through esc()."""

import re
from collections.abc import Sequence

import streamlit as st

import state
from rasid.agent import Agent, Message, Trace, title
from rasid.fixes import Change, Proposal, Question
from rasid.inspect import ISSUE_LABELS, ISSUE_REFS
from rasid.report import FOOTER, MOCK_GUIDES, SCOPE, esc, fix_order, ltr, rate_note
from rasid.wording import kind_count, note_text, other_cells, other_records, records

SHOWN_ROWS = 3
MAX_ROWS = 100
_MARKS = re.compile(r"\[(G\d\d\.\d)\]|((?<![\w.])-?\d[\d.,/:\-]*\d%?|(?<![\w.])\d%?)")


def icon(name: str) -> str:
    return f'<span class="ms" aria-hidden="true">{name}</span>'


def ref(code: str) -> str:
    return f'<bdi class="ref" dir="ltr">{esc(code)}</bdi>'


def rich(text: str) -> str:
    """Escape text, then set references as badges and keep numbers left to right."""
    out, end = [], 0
    for m in _MARKS.finditer(text):
        out += [esc(text[end:m.start()]), ref(m[1]) if m[1] else ltr(m[2])]
        end = m.end()
    return "".join(out) + esc(text[end:])


def notice(text: str, symbol: str = "info", kind: str = "") -> None:
    st.html(f'<div class="notice {kind}" role="status">{icon(symbol)}<p>{esc(text)}</p></div>')


def top_bar(home, about, current) -> None:
    model = state.model_name()
    with st.container(key="topbar", horizontal=True, vertical_alignment="center"):
        with st.container(key="wordmark"):
            st.page_link(home)
        st.html(f'<span class="mode">{ltr(model) if model else "وضع العرض"}</span>', width="content")
        if current == home and state.current():
            st.button("ملف جديد", key="new_file", type="tertiary", on_click=state.clear)
        with st.container(key="about_link", width="content"):
            st.page_link(about)
    if model:
        st.html('<p class="mode-note">في وضع النموذج تُرسل رسائلك وأسماء الأعمدة وأعداد المشاكل ونصوص الأدلة التجريبية فقط — ولا تُرسل صفوف الملف.</p>')


# ---------- conversation ----------

def message_html(message: Message) -> str:
    if message.role == "user":
        return f'<div class="user"><p dir="auto">{esc(message.text)}</p></div>'
    lead = f'<b class="done">{rich(message.lead)}</b> ' if message.lead else ""
    first, *lines = message.text.split("\n")
    body = f"<p>{lead}{rich(first)}</p>" + "".join(
        f'<p class="verdict {"hold" if "غير" in line else "ready"}">{esc(line)}</p>' if line.startswith("النتيجة:") else f"<p>{rich(line)}</p>"
        for line in lines if line.strip())
    return f'<div class="agent">{"".join(map(_trace, message.traces))}{body}</div>'


def _trace(trace: Trace) -> str:
    line = f'<span class="gear" aria-hidden="true">⚙&#xFE0E;</span>{ltr(trace.tool)} · {rich(trace.result)}'
    if not trace.details:
        return f'<p class="trace">{line}</p>'
    return f'<details class="trace"><summary>{line}</summary><ul>{"".join(f"<li>{rich(d)}</li>" for d in trace.details)}</ul></details>'


def card_html(card: Proposal | Question) -> str:
    return _question(card) if isinstance(card, Question) else _proposal(card)


def _proposal(card: Proposal) -> str:
    columns = list(dict.fromkeys(c.column for c in card.changes))
    source = f" {ref(ISSUE_REFS[card.kind])}" if card.kind in ISSUE_REFS else ""
    where = f"في عمود {ltr(columns[0])}" if len(columns) == 1 and card.kind != "duplicate" else ""
    named = len(columns) > 1
    rest = card.changes[SHOWN_ROWS:]
    more = ""
    if rest:
        cut = '<p class="muted small">وغيرها. القائمة الكاملة تظهر في التقرير بعد التنفيذ.</p>' if len(rest) > MAX_ROWS else ""
        more = (f"<details><summary>اعرض {(other_cells if named else other_records)(len(rest))}</summary>"
                f"{_changes(rest[:MAX_ROWS], named, False)}{cut}</details>")
    unclear = ""
    if card.unclear:
        shown = "، ".join(f"<bdi>{esc(v)}</bdi>" for v in card.unclear[:3])
        unclear = f'<p class="muted small">لن ألمس قيمًا غير واضحة، وسأسألك عنها بعدها: {shown}{" وغيرها" if len(card.unclear) > 3 else ""}.</p>'
    return (f'<h3>{rich(title(card.kind, card.changes))}</h3><p class="muted small">{where}{source}</p>'
            f"{_changes(card.changes[:SHOWN_ROWS], named, True)}{more}{unclear}")


def _changes(changes: Sequence[Change], named: bool, head: bool) -> str:
    rows = "".join(
        f'<tr><th scope="row">{ltr(c.row + 1)}</th><td>{f"<small>{ltr(c.column)}</small>" if named else ""}<bdi class="old">{esc(c.before)}</bdi></td>'
        f'<td class="to" aria-hidden="true">←</td><td><bdi class="new">{"يُحذف" if c.after is None else esc(c.after) or "فارغة"}</bdi></td></tr>'
        for c in changes)
    top = '<thead><tr><th scope="col">السجل</th><th scope="col">قبل</th><td></td><th scope="col">بعد</th></tr></thead>' if head else ""
    return f'<table class="changes">{top}<tbody>{rows}</tbody></table>'


def _question(card: Question) -> str:
    f = card.finding
    source = f" {ref(ISSUE_REFS[card.kind])}" if card.kind in ISSUE_REFS else ""
    many = f"<p class='muted small'>ينطبق جوابك على {records(len(card.cells))} في العمود، وتراها قبل التنفيذ.</p>" if len(card.cells) > 1 else ""
    return (f"<h3>{ISSUE_LABELS[card.kind]}{source}</h3>"
            f'<table class="changes"><tbody><tr><th scope="row">{ltr(f.row + 1)}</th><td>{ltr(f.column)}</td>'
            f'<td><bdi class="old">{esc(f.value)}</bdi></td></tr></tbody></table><p class="muted small">{rich(f.note)}</p>{many}')


# ---------- live report ----------

def report_html(agent: Agent) -> str:
    report, decision = agent.report, agent.decision
    failed = [c for c in decision.conditions if not c.passed]
    if decision.ready:
        head, sub = "قابل للنشر", "الشرطان متحققان، وتبقى موافقة مسؤول البيانات " + ref("G01.2")
    else:
        head = "غير قابل للنشر بعد"
        sub = " و".join({"G02.2": f"فيه {kind_count('pii', report.pii_count)}",
                         "G03.1": "نسبة الأخطاء أعلى من الحد"}[c.ref] for c in reversed(failed)) + "."
    clauses = "".join(
        f'<li><span class="{"ok" if c.passed else "no"}">{icon("check" if c.passed else "close")}<span class="sr">{"متحقق" if c.passed else "غير متحقق"}</span></span>'
        f"<span>{c.name} <b>{ltr(c.actual)}</b>، والحد {rich(c.allowed.split()[0])}</span>{ref(c.ref)}</li>" for c in decision.conditions)

    items = fix_order(report, decision)
    blocking = "".join(_issue(agent, kind, n) for kind, n, blocks in items if blocks)
    optional = "".join(_issue(agent, kind, n) for kind, n, blocks in items if not blocks)
    fixed: dict[str, int] = {}
    for step in agent.steps:
        name = title(step.kind, step.changes).split()[0] + " " + ISSUE_LABELS[step.kind]
        fixed[name] = fixed.get(name, 0) + len(step.changes)
    done = "".join(f'<li><span class="ok">{icon("check")}</span><span>{esc(k)}</span><b>{ltr(n)}</b></li>' for k, n in fixed.items())
    notes = "".join(f'<li class="note"><span><b>{rich(note_text(n))}</b><br><span class="muted" dir="auto">{esc(n.text)}</span></span></li>'
                    for n in agent.notes)
    return (f'<div class="paper-head"><b>تقرير الجاهزية</b><span>{ltr(agent.file_name)}</span></div>'
            f'<h1 class="{"ready" if decision.ready else "hold"}">{head}</h1><p>{sub}</p>'
            f"<h2>أساس القرار</h2><ul>{clauses}</ul>"
            f'<details class="why"><summary>كيف حسبنا النسبة؟</summary><p class="small muted">{_rates(agent)}</p></details>'
            + _section("يمنع النشر", blocking)
            + _section("ما أصلحناه بموافقتك", done)
            + _section("تحسينات اختيارية", optional, "لا تمنع النشر.")
            + _section("ملاحظات مضافة", notes, "لا تغيّر القرار."))


def _section(name: str, items: str, note: str = "") -> str:
    extra = f'<p class="small muted">{note}</p>' if note else ""
    return f"<h2>{name}</h2>{extra}<ul>{items}</ul>" if items else ""


def _rates(agent: Agent) -> str:
    return "<br>".join(rich(line) for line in rate_note(agent.report))


def _issue(agent: Agent, kind: str, count: int) -> str:
    """One issue type; it opens to show which cells are affected."""
    found = [f for f in agent.report.findings if f.issue_type == kind]
    cells = "".join(f'<li>{ltr(f.row + 1)}<span>{ltr(f.column)}</span><bdi>{esc(f.value) or "فارغة"}</bdi></li>' for f in found[:20])
    more = '<li class="muted">والبقية في التقرير المنزّل.</li>' if count > 20 else ""
    hint = {"outlier": "تحتاج قرارك", "missing": "تُكمَل من المصدر"}.get(kind, "")
    if agent.pending and agent.pending.kind == kind:
        hint = "الخطوة الحالية"
    return (f'<li class="issue"><details><summary><span>{ISSUE_LABELS[kind]}</span><small>{hint}</small><b>{ltr(f"{count:,}")}</b></summary>'
            f"<ol>{cells}{more}</ol></details></li>")


def report_foot() -> str:
    return f'<p class="small muted paper-foot">{SCOPE} {MOCK_GUIDES}<br>{FOOTER}</p>'
