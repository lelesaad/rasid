"""Presentation helpers. Every value that reaches HTML goes through esc()."""

import html
import math
from collections.abc import Iterable, Sequence

import streamlit as st

import state
from rasid.inspect import ISSUE_LABELS, Report

TYPE_LABELS = {**ISSUE_LABELS, "invalid_value": "قيمة غير صحيحة", "other": "أخرى"}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def num(value: object) -> str:
    """A number, code or reference that must read left to right inside Arabic text."""
    return f'<bdi class="num" dir="ltr">{esc(value)}</bdi>'


def counted(n: int, one: str, two: str, few: str, many: str, hundreds: str) -> str:
    """A number with the Arabic noun form that agrees with it."""
    if n == 1:
        return f"{one} واحد" if not one.endswith("ة") else f"{one} واحدة"
    if n == 2:
        return two
    rest = n % 100
    noun = few if 3 <= rest <= 10 or n == 0 else many if rest >= 11 else hundreds
    return f"{num(f'{n:,}')} {noun}"


def records(n: int) -> str:
    return counted(n, "سجل", "سجلين", "سجلات", "سجلًا", "سجل")


def icon(name: str) -> str:
    return f'<span class="ms" aria-hidden="true">{name}</span>'


def badge(text: str, kind: str = "quiet") -> str:
    """kind: good, bad, gold or quiet."""
    symbol = {"good": icon("check"), "bad": icon("close")}.get(kind, "")
    return f'<span class="badge {kind}">{symbol}{esc(text)}</span>'


def ref(code: str) -> str:
    return f'<bdi class="ref" dir="ltr">{esc(code)}</bdi>'


# ---------- page chrome ----------

def top_bar(pages: Sequence, current) -> None:
    with st.container(key="topbar", horizontal=True, vertical_alignment="center", gap="small"):
        st.html('<a class="wordmark" href="./" target="_self" aria-label="راصد، الصفحة الرئيسية">'
                f'<span class="mark" aria-hidden="true">{"<i></i>" * 12}</span><b>راصد</b></a>', width="content")
        with st.container(key="nav", horizontal=True, gap=None):
            for page in pages:
                with st.container(key="nav_current" if page == current else f"nav_{page.url_path or 'home'}", width="content"):
                    st.page_link(page)


def footer() -> None:
    st.html('<footer class="foot">عرض تعليمي ببيانات وأدلة تجريبية. تطوير ليان القرني.</footer>')


def page_title(title: str, lead: str) -> None:
    st.html(f'<header class="page-title"><h1>{esc(title)}</h1><p>{esc(lead)}</p></header>')


def section(title: str, note: str = "") -> None:
    extra = f"<p>{esc(note)}</p>" if note else ""
    st.html(f'<div class="section"><h2>{esc(title)}</h2>{extra}</div>')


def notice(text: str, symbol: str = "info", kind: str = "") -> None:
    st.html(f'<div class="notice {kind}" role="status">{icon(symbol)}<p>{esc(text)}</p></div>')


def tour_bar(step: int) -> None:
    """Shown at the top of a page while the guided tour is on it."""
    if not state.in_tour(step):
        return
    total = len(state.TOUR)
    dots = "".join(f'<i class="{"on" if i <= step else ""}"></i>' for i in range(total))
    with st.container(key="tour", horizontal=True, vertical_alignment="center"):
        st.html(f'<div class="tour-text"><div class="dots" aria-hidden="true">{dots}</div>'
                f'<p><b>الخطوة {num(step + 1)} من {num(total)}</b>{esc(state.TOUR[step][1])}</p></div>')
        last = step == total - 1
        if st.button("إنهاء الجولة" if last else "الخطوة التالية", type="primary", key="tour_next"):
            st.session_state.tour = None if last else step + 1
            st.switch_page("views/home.py" if last else state.TOUR[step + 1][0])


def need_file() -> tuple[str, Report]:
    """Return the current file, or show an empty state and stop."""
    if found := state.current():
        return found
    with st.container(key="empty"):
        st.html(f'<div class="empty">{icon("draft")}<h2>ما عندنا ملف بعد</h2>'
                "<p>القرار يحتاج نتيجة فحص. افحص ملفك، أو جرّب الملف التجريبي.</p></div>")
        with st.container(horizontal=True, horizontal_alignment="center"):
            if st.button("جرّب الملف التجريبي", type="primary"):
                state.load_sample()
                st.rerun()
            if st.button("افحص ملفي"):
                st.switch_page("views/inspection.py")
    footer()
    st.stop()


# ---------- the dial: one ray per record ----------

def dial(report: Report, max_rays: int = 240) -> str:
    kinds: dict[int, list[str]] = {}
    for f in report.findings:
        kinds.setdefault(f.row, []).append(f.issue_type)
    count = min(report.rows, max_rays)
    size = report.rows / count  # large files: one ray stands for several neighbouring records
    rays = []
    for i in range(count):
        rows = range(math.floor(i * size), max(math.floor((i + 1) * size), math.floor(i * size) + 1))
        found = [k for r in rows for k in kinds.get(r, [])]
        group = "pii" if "pii" in found else "fault" if found else "clean"
        label = "، ".join(dict.fromkeys(ISSUE_LABELS[k] for k in found)) or "سليم"
        where = f"السجل {rows[0] + 1}" if len(rows) == 1 else f"السجلات {rows[0] + 1} إلى {rows[-1] + 1}"
        rays.append(f'<i class="{group}" title="{where}: {label}" '
                    f'style="--angle:{-360 * i / count:.2f}deg;--delay:{i / count * 900:.0f}ms"></i>')
    total = len(report.findings)
    text = f"قرص الرصد. عدد الملاحظات {total}، وعدد السجلات {report.rows}، والبيانات الشخصية {report.pii_count}"
    return (f'<div class="dial"><div class="dial-face" role="img" aria-label="{text}">{"".join(rays)}'
            f'<div class="dial-center"><strong>{num(f"{total:,}")}</strong>'
            f"<span>{'ملاحظات' if 3 <= total % 100 <= 10 or not total else 'ملاحظة'} في {records(report.rows)}</span></div></div>"
            '<p class="key"><span class="clean">سليم</span><span class="fault">ملاحظة جودة</span>'
            '<span class="pii">بيانات شخصية</span></p></div>')


# ---------- tables and charts ----------

def table(headers: Sequence[str], rows: Iterable[Sequence[str]], caption: str, wide: bool = False,
          paired: bool = False) -> None:
    """Rows hold ready HTML. On phones a wide table becomes cards."""
    head = "".join(f'<th scope="col">{esc(h)}</th>' for h in headers)
    body = "".join("<tr>" + "".join(f'<td data-label="{esc(h)}"><div>{cell}</div></td>' for h, cell in zip(headers, row)) + "</tr>"
                   for row in rows)
    st.html(f'<div class="table-wrap {"wide" if wide else ""} {"paired" if paired else ""}"><table><caption class="sr">{esc(caption)}</caption>'
            f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>")


def bars(rows: Sequence[tuple[str, float, str]], maximum: float, color: str = "a") -> str:
    """Horizontal bars growing from the right: (label, value, shown value)."""
    return '<div class="bars">' + "".join(
        f'<div class="bar" title="{esc(label)}: {esc(shown)}"><span>{esc(label)}</span>'
        f'<div class="track"><i class="{color}" style="width:{value / maximum * 100 if maximum else 0:.1f}%"></i></div>'
        f"{num(shown)}</div>" for label, value, shown in rows) + "</div>"
