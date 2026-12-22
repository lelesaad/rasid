"""Presentation helpers. Every value that reaches HTML goes through esc()."""

import re
from collections.abc import Sequence

import streamlit as st

import state
from rasid.preview import Excerpt, Row
from rasid.report import esc, ltr, records

FIRST_ROWS = 5
MAX_COLUMNS = 8  # beyond this a table is unreadable, so only the faulty cells are listed


def icon(name: str) -> str:
    return f'<span class="ms" aria-hidden="true">{name}</span>'


def ref(code: str) -> str:
    return f'<bdi class="ref" dir="ltr">{esc(code)}</bdi>'


def notice(text: str, symbol: str = "info", kind: str = "") -> None:
    st.html(f'<div class="notice {kind}" role="status">{icon(symbol)}<p>{esc(text)}</p></div>')


def top_bar(check, about, current) -> None:
    with st.container(key="topbar", horizontal=True, vertical_alignment="center"):
        with st.container(key="wordmark"):
            st.page_link(check)
        if current == check and state.current():
            st.button("ملف جديد", key="new_file", type="tertiary", on_click=state.clear)
        with st.container(key="about_link", width="content"):
            st.page_link(about)


def excerpt_html(excerpt: Excerpt, issue: str) -> str:
    """The affected rows as a small table. On phones each row becomes a short block."""
    first, rest = excerpt.rows[:FIRST_ROWS], excerpt.rows[FIRST_ROWS:]
    # When every row has the same reason, the fix line above the table already says it.
    reasons = len(excerpt.rows) == 1 or len({r.reason for r in excerpt.rows}) > 1
    more = (f"<details><summary>اعرض {records(len(rest))} أخرى</summary>{_rows_table(excerpt.columns, rest, issue, reasons)}</details>"
            if rest else "")
    return f'<div class="excerpt">{_rows_table(excerpt.columns, first, issue, reasons)}{more}</div>'


def _cells_table(first: str, rows: Sequence[Row], issue: str) -> str:
    kind = "pii" if issue == "pii" else "fault"
    body = "".join(
        f'<tr><th scope="row"><span class="only-phone">السجل </span>{ltr(row.number)}</th><td class="id">{esc(row.cells[0].value)}</td><td class="cells">'
        + "".join(f'<span class="{kind}" data-label="{esc(c.column)}"><bdi>{esc(c.value) if c.value.strip() else "فارغة"}</bdi></span>'
                  for c in row.cells if c.issue == issue) + "</td></tr>" for row in rows)
    return (f'<table class="list"><thead><tr><th scope="col">السجل</th><th scope="col">{ltr(first)}</th>'
            f'<th scope="col">الخلايا</th></tr></thead><tbody>{body}</tbody></table>')


def _direction(value: str) -> str:
    """Decides which end of a long value is cut off."""
    return "rtl" if re.search(r"[\u0600-\u065F\u066E-\u06EF]", value) or not value.strip() else "ltr"


def _rows_table(columns: Sequence[str], rows: Sequence[Row], issue: str, reasons: bool) -> str:
    if len(columns) > MAX_COLUMNS:
        return _cells_table(columns[0], rows, issue)
    faulty = {c.column for row in rows for c in row.cells if c.issue == issue}
    head = "".join(f'<th scope="col" class="{"focus" if c in faulty and len(faulty) < 3 else ""}">'
                   f'<bdi dir="ltr">{esc(c).replace("_", "_<wbr>")}</bdi></th>' for c in columns)
    body = []
    for row in rows:
        cells = []
        for i, cell in enumerate(row.cells):
            kind = ("pii" if issue == "pii" else "fault") if cell.issue == issue else "id" if i == 0 else "context"
            value = f"<bdi>{esc(cell.value)}</bdi>" if cell.value.strip() else '<span class="blank">فارغة</span>'
            cells.append(f'<td class="{kind}" dir="{_direction(cell.value)}" data-label="{esc(cell.column)}" title="{esc(cell.value)}">{value}</td>')
        reason = f'<td class="reason">{esc(row.reason)}</td>' if reasons else ""
        body.append(f'<tr><th scope="row"><span class="only-phone">السجل </span>{ltr(row.number)}</th>{"".join(cells)}{reason}</tr>')
    last = '<th scope="col">السبب</th>' if reasons else ""
    dense = ' class="dense"' if len(columns) > 6 else ""
    return (f'<table{dense}><thead><tr><th scope="col">السجل</th>{head}{last}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table>')
