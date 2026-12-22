import streamlit as st

with st.container(key="about"):
    st.html(
        "<h1>عن المشروع</h1><p>راصد يجيب عن سؤال واحد: هل ملف البيانات جاهز للنشر؟ يفحص الجودة والبيانات الشخصية، "
        "ثم تقرر قاعدة ثابتة، ويذكر المرجع لكل شرط.</p>"
        '<section class="credits"><p>تطوير: <b>ليان القرني</b> — ضمن مقرر «بناء أنظمة وكلاء الذكاء الاصطناعي» في أكاديمية سدايا، '
        "بإشراف المدربة <b>أ. لطيفة سعد</b>.</p>"
        '<p lang="en" dir="ltr">Developed by <b>Layan Alqarni</b> — built during the "Building AI Agent Systems" course at SDAIA Academy, '
        'under the supervision of trainer <bdi lang="ar">أ. لطيفة سعد</bdi>.</p></section>')
    with st.container(horizontal=True, key="links"):
        st.link_button("GitHub", "https://github.com/lelesaad")
        st.link_button("LinkedIn", "https://www.linkedin.com/in/layan-saad-a3bb59210")
        st.link_button("أكاديمية سدايا", "https://sdaia.gov.sa")
    st.html(
        "<h2>حدود راصد</h2><ul>"
        "<li>يكشف أرقام الجوال السعودية وأرقام الهوية فقط. لا يكشف الأسماء ولا البريد ولا العناوين.</li>"
        "<li>الأدلة G01 إلى G04 أدلة تجريبية لأغراض العرض، وليست وثائق رسمية.</li>"
        "<li>يعمل بدون نموذج لغوي ما لم يُضف مفتاح: يعرض نص الدليل كما هو، ويقرأ الملاحظات بقواعد لغوية.</li>"
        "<li>التأكد من أن المرجع يدعم الإجابة تقديري، ولا يغني عن قراءة المرجع.</li></ul>")
