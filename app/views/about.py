import streamlit as st

import ui

ui.page_title("عن المشروع", "راصد مشروع تعليمي يجيب عن سؤال واحد: هل ملف البيانات جاهز للنشر؟")

st.html(
    '<section class="credits"><p>تطوير: <b>ليان القرني</b> — ضمن مقرر «بناء أنظمة وكلاء الذكاء الاصطناعي» في أكاديمية سدايا، '
    "بإشراف المدربة <b>أ. لطيفة سعد</b>.</p>"
    '<p lang="en" dir="ltr">Developed by <b>Layan Alqarni</b> — built during the “Building AI Agent Systems” course at SDAIA Academy, '
    'under the supervision of trainer <bdi lang="ar">أ. لطيفة سعد</bdi>.</p></section>')
with st.container(horizontal=True, key="links"):
    st.link_button("GitHub", "https://github.com/lelesaad")
    st.link_button("LinkedIn", "https://www.linkedin.com/in/layan-saad-a3bb59210")
    st.link_button("أكاديمية سدايا", "https://sdaia.gov.sa")

ui.section("من المختبر إلى المنتج")
ui.table(["في المقرر", "في راصد"], [
    ["اليوم الأول: الرموز والتكلفة، والتعليمات، وإعادة المحاولة", "الأداء والتكلفة، والحوكمة"],
    ["اليوم الثاني: المخرجات المنظمة والتصحيح، والأدوات، وقاعدة النشر", "بلاغ مشكلة، وقرار النشر"],
    ["اليوم الثالث: توحيد النص العربي، والبحث، والاستشهاد", "فحص الملف، واسأل الدليل"]], "ربط المقرر بالصفحات")

ui.section("ما الذي لا يفعله راصد؟")
st.html(
    '<ul class="limits">'
    "<li>لا يكشف أسماء الأشخاص ولا البريد ولا العناوين. يكشف أرقام الجوال السعودية وأرقام الهوية فقط.</li>"
    "<li>الأدلة G01 إلى G04 أدلة تجريبية لأغراض العرض، وليست وثائق رسمية.</li>"
    "<li>دفتر المختبر استخدم ردودًا مكتوبة مسبقًا بدل نموذج لغوي، فأرقام التصحيح توضيحية. أرقام البحث مقاسة فعلًا على 40 سؤالًا.</li>"
    "<li>فحص دعم الاستشهاد للإجابات الحرة تقديري، ولا يغني عن قراءة المرجع.</li></ul>")
