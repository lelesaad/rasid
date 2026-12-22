import json

import streamlit as st

import state
import ui
from rasid.answer import answer_question
from rasid.citations import LAB_CASES, LAB_GIVEN, CitationCheck, check_answer
from rasid.guides import DATA, all_chunks
from rasid.llm import LLMError

METHODS = {"Vectors": "بالمعنى", "Hybrid (fixed)": "هجين معدّل", "BM25": "بالكلمات"}
EXAMPLES = ("كم نسبة الأخطاء المسموحة قبل النشر؟", "نشرنا ملف وطلع فيه أرقام جوالات، كم عندنا وقت نسحبه؟",
            "وش صيغة التاريخ المعتمدة؟", "Can we publish an Excel file as open data?")
CHECKS = (("cited", "فيها مرجع"), ("exists", "المرجع موجود"), ("given", "من المقاطع المعطاة"),
          ("in_force", "ساري المفعول"), ("supports", "يدعم الإجابة"))


def checks_html(check: CitationCheck) -> str:
    items = "".join(f'<li class="{"ok" if getattr(check, key) else "no"}">{ui.icon("check" if getattr(check, key) else "close")}'
                    f'{label}<span class="sr">: {"نعم" if getattr(check, key) else "لا"}</span></li>' for key, label in CHECKS)
    verdict = ui.badge("إجابة مقبولة", "good") if check.accepted else ui.badge("إجابة مرفوضة", "bad")
    return f'<div class="checks">{verdict}<ul>{items}</ul></div>'


def run(question: str, method: str) -> None:
    llm = state.llm()
    try:
        if llm:
            state.count_model_request()
        st.session_state.ask_result = (question, answer_question(question, search, method, llm), method)
        st.session_state.pop("ask_error", None)
    except LLMError as e:
        st.session_state.ask_error = str(e)
        st.session_state.ask_result = (question, answer_question(question, search, method), method)


ui.tour_bar(2)
ui.page_title("اسأل الدليل", "اسأل بالعربي أو بالإنجليزي عن قواعد النشر. كل إجابة تأتي بمرجعها، أو نقول لك إنها غير موجودة.")

with st.spinner("نجهّز البحث في الدليل. أول مرة تأخذ لحظات…"):
    search = state.guide_search()

if search.encoder is None:
    ui.notice("نموذج البحث بالمعنى غير متاح الآن، فنبحث بالكلمات فقط وقد تقل الدقة.", "cloud_off")

if state.in_tour(2) and "ask_result" not in st.session_state:
    st.session_state.question = EXAMPLES[0]
    run(EXAMPLES[0], next(iter(search.methods)))

picked = st.pills("أسئلة جاهزة", EXAMPLES, key="example")
if picked and st.session_state.get("last_example") != picked:
    st.session_state.question = picked
    run(picked, st.session_state.get("method") or next(iter(search.methods)))
st.session_state.last_example = picked

with st.form("ask_form", border=False):
    question = st.text_input("سؤالك", key="question", max_chars=300, placeholder="مثال: مين لازم يوافق قبل نشر الملف؟")
    left, right = st.columns([2, 1], vertical_alignment="bottom")
    method = left.segmented_control("طريقة البحث", list(search.methods), format_func=lambda m: METHODS[m],
                                    default=next(iter(search.methods)), key="method", required=True)
    asked = right.form_submit_button("ابحث في الدليل", type="primary", width="stretch")
if asked:
    if question.strip():
        with st.spinner("نبحث في الأدلة ونراجع المرجع…"):
            run(question.strip(), method)
    else:
        ui.notice("اكتب سؤالك أولًا، أو اختر واحدًا من الأسئلة الجاهزة.", "edit")

if message := st.session_state.get("ask_error"):
    ui.notice(f"{message} عرضنا لك نص الدليل بدلًا من صياغة النموذج.", "cloud_off", "bad")

if result := st.session_state.get("ask_result"):
    asked_question, answer, used = result
    by = "صاغها النموذج اللغوي من المقاطع" if answer.from_model else "نص الدليل كما هو، بدون نموذج لغوي"
    if answer.check is None:
        st.html(f'<section class="answer none"><p class="q">{ui.esc(asked_question)}</p><h2>لا نجد إجابة في الأدلة</h2>'
                "<p>راصد يجيب من أدلة النشر فقط. جرّب سؤالًا عن الجودة أو البيانات الشخصية أو صيغ الملفات.</p></section>")
    else:
        text = ui.esc(answer.text)
        for code in answer.check.refs:
            text = text.replace(f"[{ui.esc(code)}]", ui.ref(code))
        st.html(f'<section class="answer"><p class="q">{ui.esc(asked_question)}</p><p class="a" dir="auto">{text}</p>'
                f'{checks_html(answer.check)}<p class="aside">{by}.</p></section>')
        with st.expander("المقاطع التي بحثنا فيها"):
            st.html('<ol class="passages">' + "".join(
                f'<li>{ui.ref(c.ref)}<div><b>{ui.esc(c.heading)}</b><p dir="auto">{ui.esc(c.body)}</p></div>'
                f'{ui.num(f"{score:.3f}")}</li>' for score, c in answer.hits) + "</ol>")

ui.section("جرّب فاحص الاستشهادات", "غيّر الرقم أو المرجع في الإجابة وشوف أي فحص يرفضها.")
LABELS = ("إجابة صحيحة", "مرجع قديم", "بدون مرجع", "مرجع غير موجود", "رقم مختلف عن الدليل")
case = st.pills("حالات من المختبر", range(len(LAB_CASES)), format_func=lambda i: LABELS[i], default=1, key="case")
if case is not None and st.session_state.get("last_case") != case:
    st.session_state.trial = LAB_CASES[case]["answer"]
    st.session_state.last_case = case
trial = st.text_input("الإجابة التي نفحصها", key="trial", max_chars=300)
if trial.strip():
    match = next((c for c in LAB_CASES if c["answer"] == trial.strip()), None)
    check = check_answer(trial, LAB_GIVEN, match["expected"] if match else None, search.encoder)
    st.html(checks_html(check))
    if "G13.1" in check.refs:
        ui.notice("المرجع G13.1 من نسخة 2024 وكان يسمح بأخطاء حتى 10%. حلّ محله G03.1 بحد 5%، لذلك نرفض الاستشهاد به.", "history")
st.html('<p class="aside">فحص «يدعم الإجابة» تقديري للأسئلة الحرة: يطابق الأرقام ويقارن المعنى، وقد يفوته النفي.</p>')

ui.section("ليش اخترنا البحث بالمعنى؟", "نتائج دفتر المختبر على 40 سؤالًا: كم مرة جاء المرجع الصحيح أولًا.")
saved = json.loads((DATA / "notebook_results.json").read_text(encoding="utf-8"))["search"]
names = {"Vectors": "بالمعنى", "Hybrid (fixed)": "هجين معدّل", "Hybrid": "هجين أول نسخة", "BM25": "بالكلمات"}
st.html('<div class="chart"><div class="legend"><span class="a">أسئلة عربية</span><span class="b">أسئلة إنجليزية</span></div>' + "".join(
    f'<div class="pair"><b>{label}</b><div>'
    + "".join(f'<div class="bar" title="{label}، {lang}: {saved[key][field]:.2f}"><div class="track"><i class="{color}" '
              f'style="width:{saved[key][field] * 100:.0f}%"></i></div>{ui.num(f"{saved[key][field]:.2f}")}</div>'
              for field, lang, color in (("Arabic", "عربي", "a"), ("English", "إنجليزي", "b")))
    + "</div></div>" for key, label in names.items()) + "</div>")
with st.expander("كل الأرقام"):
    ui.table(["الطريقة", "Hit@1", "Hit@5", "MRR", "عربي", "إنجليزي"],
             [[names[k], *(ui.num(f"{saved[k][f]:.2f}") for f in ("Hit@1", "Hit@5", "MRR", "Arabic", "English"))] for k in names],
             "مقارنة طرق البحث")
    st.html("<p>تعديل البحث الهجين رفع دقته من 0.33 إلى 0.47، لكن البحث بالمعنى وحده بقي الأفضل بنتيجة 0.88، فهو الاختيار الافتراضي.</p>")

with st.expander("الأدلة كاملة"):
    ui.notice("أدلة تجريبية لأغراض العرض، وليست وثائق رسمية.", "info")
    ui.table(["المرجع", "العنوان", "النص", "الحالة"],
             [[ui.ref(c.ref), f'<bdi>{ui.esc(c.heading)}</bdi>', f'<bdi>{ui.esc(c.arabic)}</bdi>',
               ui.badge("ساري", "good") if c.in_force else ui.badge("نسخة قديمة", "quiet")] for c in all_chunks()],
             "الأدلة التجريبية", wide=True)

if state.llm() is None:
    ui.notice("راصد يعمل الآن بدون نموذج لغوي، فيعرض نص الدليل كما هو. البحث والفحوص تعمل كاملة.", "info")
