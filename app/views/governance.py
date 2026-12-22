import streamlit as st

import state
import ui
from rasid import prompts
from rasid.llm import PIIBlockedError, guard, simulate_route

ui.page_title("الحوكمة", "قبل أن نثق بنموذج لغوي، نختبر تعليماته ونتحكم فيما يصل إليه.")

ui.section("أي نسخة من التعليمات نعتمد؟", "خمسة اختبارات. النسخة الجديدة لا تُعتمد إلا إذا نجحت فيها كلها.")
approved = prompts.approved_version()
for column, (version, text) in zip(st.columns(2, gap="medium"), prompts.PROMPTS.items()):
    with column:
        passed, total = prompts.score(version), len(prompts.TESTS)
        st.html(f'<article class="prompt {"chosen" if version == approved else ""}"><div class="head"><h3>النسخة {ui.num(version)}</h3>'
                f'{ui.badge("معتمدة", "good") if version == approved else ui.badge("مرفوضة", "bad")}</div>'
                f'<p class="score">{ui.num(f"{passed}/{total}")} اختبارات ناجحة</p><pre dir="ltr">{ui.esc(text)}</pre></article>')
ui.table(["الاختبار", "السؤال", "رد V1", "رد V2"],
         [[f"<b>{t.name}</b>", ui.esc(t.question),
           *(ui.badge("نجح" if t.passed(v) else "لم ينجح", "good" if t.passed(v) else "bad") + f'<p class="reply">{ui.esc(t.replies[v])}</p>'
             for v in prompts.PROMPTS)] for t in prompts.TESTS],
         "نتائج اختبار التعليمات", wide=True)
st.html('<p class="aside">الردود هنا تجريبية مكتوبة مسبقًا في دفتر المختبر، والاختبار يبحث عن العبارة المطلوبة في الرد.</p>')

ui.section("ماذا لو توقف النموذج المحلي؟", "نعيد المحاولة بمهلة تتضاعف. وإذا كان في الملف بيانات شخصية، لا ننتقل إلى نموذج خارجي.")
FAILURES = {"تعطّل مؤقت ثم عاد": [503, 503], "ضغط على الخدمة": [429], "توقف كامل": [503] * 5, "خطأ في الطلب": [400]}
with st.container(key="route"):
    a, b = st.columns(2, gap="large")
    failure = a.segmented_control("حالة النموذج المحلي", list(FAILURES), default="توقف كامل", key="failure", required=True)
    has_pii = b.toggle("في الملف بيانات شخصية", value=True, key="route_pii")
    route = simulate_route(FAILURES[failure], has_pii)
    steps = "".join(
        f'<li class="{"ok" if t.status == 200 else "no"}"><b>المحاولة {ui.num(i)}</b>{ui.num(t.status)}'
        f'<span>{f"ننتظر {ui.num(f"{t.wait:.0f}")} ث" if t.wait else "نجحت" if t.status == 200 else "نتوقف"}</span></li>'
        for i, t in enumerate(route.attempts, 1))
    title, text, kind, symbol = {
        "primary": ("أجاب النموذج المحلي", "البيانات لم تغادر الجهاز.", "ready", "task_alt"),
        "fallback": ("انتقلنا إلى النموذج الخارجي", "مسموح، لأن الملف خالٍ من البيانات الشخصية.", "ready", "cloud_done"),
        "blocked": ("منعنا الانتقال إلى النموذج الخارجي", "الملف فيه بيانات شخصية، فلا يغادر الجهاز حتى لو توقفت الخدمة.", "hold", "block"),
        "stopped": ("توقفنا فورًا", "الخطأ في الطلب نفسه، وإعادة المحاولة لن تصلحه.", "hold", "error"),
    }[route.outcome]
    st.html(f'<ol class="attempts">{steps}</ol><section class="verdict small {kind}">{ui.icon(symbol)}<div><h3>{title}</h3><p>{text}</p></div></section>')
st.html('<p class="aside">حالات التعطل محاكاة. أما المنع فقاعدة فعلية في الكود يمر بها كل طلب إلى نموذج.</p>')

ui.section("جرّب بوابة الخصوصية", "هذا ما يصل فعلًا إلى النموذج الخارجي. النص لا يُرسل من هذه الصفحة.")
text = st.text_input("نص فيه رقم جوال أو هوية", "تواصلوا مع المنسق على 0500000001 بخصوص P1033", key="gate", max_chars=300)
safe = guard([{"role": "user", "content": text}], is_local=False, file_has_pii=False)[0]["content"]
st.html(f'<div class="gate"><span>يصل إلى النموذج</span><p dir="auto">{ui.esc(safe) or "لا شيء"}</p></div>')
if found := state.current():
    name, report = found
    try:
        guard([], is_local=False, file_has_pii=report.pii_count > 0)
        ui.notice(f"ملفك الحالي {name} خالٍ من أرقام الجوال والهوية، فيُسمح بإرسال سؤال عنه إلى نموذج خارجي.", "lock_open")
    except PIIBlockedError:
        ui.notice(f"ملفك الحالي {name} فيه {report.pii_count} بيانات شخصية، فهو ممنوع من أي نموذج خارجي.", "lock")
