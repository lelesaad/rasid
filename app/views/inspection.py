import streamlit as st

import state
import ui
from rasid.inspect import ISSUE_LABELS, ISSUE_REFS, DatasetError

PAGE_SIZE = 8

ui.tour_bar(0)
ui.page_title("خلّنا نفحص ملفك", "ارفع ملف CSV، أو جرّب الملف التجريبي. لا نحفظ ملفك ولا نرسله لأي جهة.")

with st.container(key="source"):
    upload_side, sample_side = st.columns([1.6, 1], gap="large", vertical_alignment="center")
    with upload_side:
        upload = st.file_uploader("ملفك", type="csv", key="upload")
    with sample_side:
        st.html('<p class="field-label">ما عندك ملف الآن؟</p>')
        for name, label in state.SAMPLES.items():
            if st.button(f"جرّب {label}", key=f"sample_{name}", width="stretch"):
                state.load_sample(name)

if upload and st.session_state.get("upload_id") != upload.file_id:
    st.session_state.upload_id = upload.file_id
    st.session_state.pop("upload_error", None)
    try:
        with st.spinner("نقرأ السجلات ونفحصها…"):
            state.load_upload(upload.name, upload.getvalue())
        st.session_state.tour = None
    except DatasetError as e:
        st.session_state.upload_error = str(e)
        st.session_state.pop("report", None)
if not upload:
    st.session_state.pop("upload_error", None)
if message := st.session_state.get("upload_error"):
    ui.notice(message, "error", "bad")

if not (found := state.current()):
    if not message:
        st.html(f'<div class="empty">{ui.icon("troubleshoot")}<h2>نتيجة الفحص تظهر هنا</h2>'
                "<p>كل ملاحظة تأتي برقم السجل واسم العمود والسبب.</p></div>")
    ui.footer()
    st.stop()

name, report = found
total = len(report.findings)
headline = ("الملف سليم. ما وجدنا أي ملاحظة." if not total
            else "الملف يحتاج لمسة قبل النشر" if report.pii_count or report.error_rate > 5
            else "الملف قريب من الجاهزية")

with st.container(key="result"):
    picture, words = st.columns([1, 1.25], vertical_alignment="center", gap="large")
    with picture:
        st.html(ui.dial(report))
    with words:
        counts = "".join(
            f'<li class="{"pii" if kind == "pii" else ""}"><span>{ISSUE_LABELS[kind]}</span>{ui.num(f"{n:,}")}</li>'
            for kind, n in sorted(report.counts().items(), key=lambda x: (x[0] != "pii", -x[1])))
        st.html(f'<h2>{headline}</h2><p class="file">{ui.num(name)}<span>{ui.records(report.rows)} في '
                f'{ui.counted(report.columns, "عمود", "عمودين", "أعمدة", "عمودًا", "عمود")}</span></p><ul class="counts">{counts}</ul>')

st.html(
    '<div class="rates">'
    f'<div><strong>{ui.num(f"{report.error_rate:.2f}%")}</strong><h3>نسبة الأخطاء بالخلايا</h3>'
    f'<p>الخلايا الخاطئة {ui.num(f"{report.faulty_cells:,}")} من {ui.num(f"{report.cells:,}")}. هذه النسبة هي المعتمدة في القرار.</p></div>'
    f'<div class="soft"><strong>{ui.num(f"{report.row_error_rate:.1f}%")}</strong><h3>نسبة السجلات المتأثرة</h3>'
    f'<p>السجلات التي فيها خطأ {ui.num(f"{report.faulty_rows:,}")} من {ui.num(f"{report.rows:,}")}. للاطلاع فقط.</p></div></div>')
st.html('<p class="aside">البيانات الشخصية تُحسب وحدها ولا تدخل في النسبتين. والسجل المكرر يُحسب خلية واحدة.</p>')

if total:
    ui.section("تفاصيل الملاحظات", "الأرقام الشخصية محجوبة في هذا الجدول.")
    options = ["الكل", *(ISSUE_LABELS[k] for k in report.counts())]
    chosen = st.pills("نوع الملاحظة", options, default="الكل", key=f"filter_{name}") or "الكل"
    shown = [f for f in report.findings if chosen in ("الكل", ISSUE_LABELS[f.issue_type])]
    limit_key = f"limit_{name}_{chosen}"
    limit = st.session_state.get(limit_key, PAGE_SIZE)
    ui.table(
        ["السجل", "العمود", "الملاحظة", "القيمة", "السبب", "المرجع"],
        [[ui.num(f.row + 1), ui.num(f.column), ui.badge(ISSUE_LABELS[f.issue_type], "pii" if f.issue_type == "pii" else "gold"),
          f'<bdi class="value">{ui.esc(f.value)}</bdi>' if f.value else '<span class="muted">فارغة</span>',
          ui.esc(f.note), ui.ref(r) if (r := ISSUE_REFS.get(f.issue_type)) else '<span class="muted">فحص عام</span>']
         for f in shown[:limit]],
        "ملاحظات الفحص", wide=True, paired=True)
    if len(shown) > limit and st.button(f"اعرض المزيد (باقي {len(shown) - limit:,})", key="more_rows"):
        st.session_state[limit_key] = limit + 50
        st.rerun()

with st.container(key="next", horizontal=True):
    if st.button("شوف قرار النشر", type="primary"):
        if state.in_tour(0):
            st.session_state.tour = 1
        st.switch_page("views/decision.py")
ui.notice("الفحص يكشف أرقام الجوال السعودية وأرقام الهوية، ولا يكشف أسماء الأشخاص. راجع الأسماء بنفسك قبل النشر.", "visibility")
