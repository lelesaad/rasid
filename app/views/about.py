import streamlit as st

with st.container(key="about"):
    st.html(
        "<h1>عن المشروع</h1><p>راصد وكيل يجهّز معك ملف البيانات للنشر. يفحص الملف، ويقترح إصلاحًا واحدًا كل مرة، "
        "ولا يغيّر شيئًا قبل موافقتك. قرار النشر قاعدة ثابتة، وكل شرط بمرجعه.</p>"
        '<section class="credits"><p>تطوير: <b>ليان القرني</b> — ضمن مقرر «بناء أنظمة وكلاء الذكاء الاصطناعي» في أكاديمية سدايا، '
        "بإشراف المدربة <b>أ. لطيفة سعد</b>.</p>"
        '<p lang="en" dir="ltr">Developed by <b>Layan Alqarni</b> — built during the "Building AI Agent Systems" course at SDAIA Academy, '
        'under the supervision of trainer <bdi lang="ar">أ. لطيفة سعد</bdi>.</p></section>')
    with st.container(horizontal=True, key="links"):
        st.link_button("GitHub", "https://github.com/lelesaad")
        st.link_button("LinkedIn", "https://www.linkedin.com/in/layan-saad-a3bb59210")
        st.link_button("أكاديمية سدايا", "https://github.com/SDAIAAcademy")
    st.html(
        "<h2>حدود راصد</h2><ul>"
        "<li>يكشف أرقام الجوال السعودية وأرقام الهوية فقط. لا يكشف الأسماء ولا البريد ولا العناوين.</li>"
        "<li>الأدلة G01 إلى G04 أدلة تجريبية لأغراض العرض، وليست وثائق رسمية.</li>"
        "<li>«وضع العرض» ليس نموذجًا لغويًا: خطوات ثابتة وفهم لعبارات معروفة. إذا أُضيف نموذج، فهو يختار الأداة فقط، والموافقة تبقى لك.</li>"
        "<li>لا يكمل القيم الناقصة، ولا يصحح القيم الشاذة من عنده. التأكد من المرجع تقديري، ولا يغني عن قراءته.</li></ul>")
